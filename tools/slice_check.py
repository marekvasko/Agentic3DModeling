"""Printability check by slicing: every exported part through OrcaSlicer in Docker.

Usage:
    uv run python -m tools.build example_bracket          # STLs first
    uv run python -m tools.slice_check example_bracket    # then slice them
    uv run python -m tools.slice_check --all --json       # every exported model

Each part is sliced twice with the committed Ender 3 S1 profiles (slicer/profiles/):

1. **No supports, ``--strict``.** Orca then reports what it would otherwise only log:
   floating cantilevers, floating regions, parts outside the print volume, empty
   slices. Any of these fails the part.
2. **Auto supports at 45°** (§6 of AGENTS.md), with ``--export-statistics``. Reports
   print time, filament, and how much support, overhang wall and bridge the part
   needs, with the Z ranges where support is generated, so it can be traced back to a
   feature. Support is a warning unless the model sets a limit (below).

Per-model settings, optional, in ``models/<name>/slice.json``::

    {"filament": "pla",                         # petg (default) | pla
     "parts": {"medal": {"supports": true,      # part is meant to print on supports
                         "max_support_mm3": 0}}} # fail above this support volume

The slicer only exists in the Docker image built from ``slicer/`` (built on first use,
see docs/slicer.md); nothing is installed on the host. Output: exports/<model>/slice/
(G-code, statistics, report.json).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SLICER_DIR = ROOT / "slicer"
PROFILES = SLICER_DIR / "profiles"
EXPORTS = ROOT / "exports"
ORCA_VERSION = "2.5.3"
IMAGE = os.environ.get("SLICER_IMAGE", f"agentic3d/orca-slicer:{ORCA_VERSION}")
FILAMENTS = {"petg": "filament_petg.json", "pla": "filament_pla.json"}
MACHINE = "machine_ender3s1.json"
# Support layers interleave with object layers and are not printed on every one, so
# heights closer than this are reported as one range.
Z_MERGE_MM = 1.0
BED_XY = (220.0, 220.0)  # tools.checks.BED; not imported to keep build123d out of this tool
_COORD = re.compile(r"([XY])(-?[\d.]+)")


@dataclass
class PartReport:
    model: str
    part: str
    ok: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    print_time_min: float | None = None
    filament_g: float | None = None
    layers: int | None = None
    support_mm3: float = 0.0
    overhang_wall_mm3: float = 0.0
    bridge_mm3: float = 0.0
    support_z_ranges: list[tuple[float, float]] = field(default_factory=list)
    overhang_z_ranges: list[tuple[float, float]] = field(default_factory=list)


# --- docker -----------------------------------------------------------------------


def _docker() -> str:
    exe = shutil.which("docker")
    if exe is None:
        raise SystemExit("slice_check: docker not found; the slicer runs only in Docker")
    return exe


def image_exists(image: str = IMAGE) -> bool:
    r = subprocess.run([_docker(), "image", "inspect", image], check=False, capture_output=True)
    return r.returncode == 0


def ensure_image(image: str = IMAGE) -> None:
    """Build the slicer image from slicer/ unless it exists (or SLICER_IMAGE is set)."""
    if image_exists(image):
        return
    print(f"slice_check: building {image} from slicer/ (first run, a few minutes)")
    subprocess.run(
        [_docker(), "build", "--build-arg", f"ORCA_VERSION={ORCA_VERSION}",
         "-t", image, str(SLICER_DIR)],
        check=True,
    )


def _user_args() -> list[str]:
    """Run as the caller so outputs are not root-owned; rootless Docker maps root already."""
    info = subprocess.run([_docker(), "info", "-f", "{{.SecurityOptions}}"],
                          check=False, capture_output=True, text=True).stdout
    if "rootless" in info or not hasattr(os, "getuid"):
        return []
    return ["--user", f"{os.getuid()}:{os.getgid()}"]


def run_orca(work: Path, args: list[str], image: str = IMAGE) -> subprocess.CompletedProcess:
    """Run the image's Orca CLI with ``work`` mounted at /work (also mounts profiles)."""
    cmd = [
        _docker(), "run", "--rm", "--init", "--network", "none", *_user_args(),
        "-v", f"{work}:/work", "-v", f"{PROFILES}:/profiles:ro",
        image, *args,
    ]
    return subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=900)


# --- one part -----------------------------------------------------------------------


def _ranges(zs: list[float], gap: float) -> list[tuple[float, float]]:
    """Group sorted layer heights into contiguous [z0, z1] runs."""
    out: list[tuple[float, float]] = []
    for z in sorted(zs):
        if out and z - out[-1][1] <= gap:
            out[-1] = (out[-1][0], z)
        else:
            out.append((z, z))
    return [(round(a, 2), round(b, 2)) for a, b in out]


def off_bed_features(gcode: Path, bed: tuple[float, float] = BED_XY) -> dict[str, list[float]]:
    """Extrusions outside the bed, by G-code feature type: {type: [x0, x1, y0, y1]}.

    Orca's "G-code in unprintable area" error does not say what is outside; this does
    (usually skirt or brim around a part that fills the bed).
    """
    out: dict[str, list[float]] = {}
    feature = "?"
    with gcode.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith(";TYPE:"):
                feature = line[6:].strip()
            elif line.startswith(("G1 ", "G2 ", "G3 ")) and " E" in line:
                xy = dict(_COORD.findall(line.split(";")[0]))
                x, y = float(xy.get("X", -1e9)), float(xy.get("Y", -1e9))
                bad = (x != -1e9 and not 0 <= x <= bed[0]) or (y != -1e9 and not 0 <= y <= bed[1])
                if bad:
                    box = out.setdefault(feature, [1e9, -1e9, 1e9, -1e9])
                    if x != -1e9:
                        box[0], box[1] = min(box[0], x), max(box[1], x)
                    if y != -1e9:
                        box[2], box[3] = min(box[2], y), max(box[3], y)
    return {k: [round(v, 1) for v in b] for k, b in out.items()}


def _explain_failure(work: Path, outdir: str) -> str:
    gcode = work / outdir / "plate_1.gcode"
    if not gcode.exists():
        return ""
    off = off_bed_features(gcode)
    if not off:
        return ""
    parts = [f"{k} reaches X {b[0]}..{b[1]}, Y {b[2]}..{b[3]}" for k, b in off.items()]
    return f"; off the {BED_XY[0]:g} x {BED_XY[1]:g} bed: " + "; ".join(parts)


def _feature(stats: dict, name: str) -> float:
    return float(stats["summary"]["features"].get(name, {}).get("volume", 0.0))


def _slice(work: Path, stl: str, process: str, filament: str, outdir: str,
           extra: list[str]) -> tuple[dict, subprocess.CompletedProcess]:
    out = work / outdir
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    proc = run_orca(work, [
        "--load-settings", f"/profiles/{MACHINE};/profiles/{process}",
        "--load-filaments", f"/profiles/{filament}",
        "--arrange", "1", "--slice", "0", "--outputdir", outdir, *extra, stl,
    ])
    result_file = out / "result.json"
    result = json.loads(result_file.read_text()) if result_file.exists() else {}
    return result, proc


def check_part(model: str, part: str, stl: Path, cfg: dict) -> PartReport:
    rep = PartReport(model, part)
    part_cfg = cfg.get("parts", {}).get(part, {})
    filament = FILAMENTS[cfg.get("filament", "petg").lower()]
    work = stl.parent / "slice" / part
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy2(stl, work / stl.name)

    # 1. strict, no supports: Orca's own printability warnings
    if not part_cfg.get("supports", False):
        res, proc = _slice(work, stl.name, "process_no_support.json", filament,
                           "no_support", ["--strict"])
        if not res:
            rep.errors.append(f"slicer crashed: {proc.stderr.strip()[-500:]}")
        for w in res.get("warnings", []):
            rep.errors.append(f"[{w.get('class', 'warning')}] {w.get('text', '').strip()}")
        if res and res.get("return_code", 0) != 0 and not res.get("warnings"):
            rep.errors.append(f"slicing failed ({res['return_code']}): {res.get('error_string')}"
                              + _explain_failure(work, "no_support"))

    # 2. auto supports: statistics
    res, proc = _slice(work, stl.name, "process_support.json", filament, "support",
                       ["--export-statistics"])
    if res.get("return_code", -1) != 0:
        msg = res.get("error_string") or proc.stderr.strip()[-500:]
        rep.errors.append(f"slicing with supports failed: {msg}"
                          + _explain_failure(work, "support"))
    else:
        stats = json.loads((work / "support" / "plate_1.statistics.json").read_text())
        s = stats["summary"]
        rep.print_time_min = round(s["time"] / 60, 1)
        rep.filament_g = round(s["weight"], 1)
        rep.layers = s["layer_count"]
        rep.support_mm3 = round(sum(o.get("support_volume", 0.0) for o in stats["objects"]), 1)
        rep.overhang_wall_mm3 = round(_feature(stats, "Overhang wall"), 1)
        rep.bridge_mm3 = round(_feature(stats, "Bridge"), 1)
        sup = [L["z"] for L in stats["layers"]
               if {"Support", "Support interface"} & L["features"].keys()]
        ovh = [L["z"] for L in stats["layers"] if "Overhang wall" in L["features"]]
        rep.support_z_ranges = _ranges(sup, Z_MERGE_MM)
        rep.overhang_z_ranges = _ranges(ovh, Z_MERGE_MM)
        limit = part_cfg.get("max_support_mm3")
        if rep.support_mm3 > 0:
            zs = ", ".join(f"Z {a}-{b}" for a, b in rep.support_z_ranges)
            msg = f"needs {rep.support_mm3} mm3 of support at {zs}"
            if limit is not None and rep.support_mm3 > limit:
                rep.errors.append(f"{msg} (limit {limit} mm3)")
            elif not part_cfg.get("supports", False):
                rep.warnings.append(msg)
    rep.ok = not rep.errors
    return rep


# --- models -------------------------------------------------------------------------


def model_config(model: str) -> dict:
    f = ROOT / "models" / model / "slice.json"
    return json.loads(f.read_text()) if f.exists() else {}


def check_model(model: str, exports: Path = EXPORTS) -> list[PartReport]:
    manifest_file = exports / model / "manifest.json"
    if not manifest_file.exists():
        raise SystemExit(f"slice_check: {manifest_file} missing; run tools.build {model} first")
    manifest = json.loads(manifest_file.read_text())
    cfg = model_config(model)
    reports = [check_part(model, part, exports / model / entry["stl"], cfg)
               for part, entry in manifest.items() if "stl" in entry]
    out = exports / model / "slice" / "report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps([asdict(r) for r in reports], indent=2))
    return reports


def format_report(r: PartReport) -> str:
    head = f"{'PASS' if r.ok else 'FAIL'}  {r.model}/{r.part}"
    if r.print_time_min is not None:
        head += (f"  {r.print_time_min} min, {r.filament_g} g, {r.layers} layers;"
                 f" support {r.support_mm3} mm3, overhang wall {r.overhang_wall_mm3} mm3,"
                 f" bridge {r.bridge_mm3} mm3")
    lines = [head]
    lines += [f"    error: {e}" for e in r.errors]
    lines += [f"    warning: {w}" for w in r.warnings]
    if r.overhang_z_ranges:
        zs = ", ".join(f"Z {a}-{b}" for a, b in r.overhang_z_ranges)
        lines.append(f"    overhang walls at {zs}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Slice exported parts with OrcaSlicer in Docker.")
    ap.add_argument("models", nargs="*", help="model names (exports/<name>/ must exist)")
    ap.add_argument("--all", action="store_true", help="every model in exports/")
    ap.add_argument("--json", action="store_true", help="print the reports as JSON")
    args = ap.parse_args(argv)
    models = args.models
    if args.all:
        models = sorted(p.parent.name for p in EXPORTS.glob("*/manifest.json"))
    if not models:
        ap.error("name models or pass --all")
    ensure_image()
    reports = [r for m in models for r in check_model(m)]
    if args.json:
        print(json.dumps([asdict(r) for r in reports], indent=2))
    else:
        print("\n".join(format_report(r) for r in reports) or "no printable parts")
    return 0 if all(r.ok for r in reports) else 1


if __name__ == "__main__":
    sys.exit(main())
