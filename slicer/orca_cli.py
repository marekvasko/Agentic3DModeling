"""Entry point of the slicer image: OrcaSlicer's CLI with profile inheritance resolved.

Orca's CLI resolves a profile's ``"inherits"`` only for printers installed through the
GUI's config, which a fresh container does not have. This wrapper flattens every file
given to ``--load-settings`` / ``--load-filaments``: it merges the file over its
``inherits`` chain from the release's own JSON profiles (``$ORCA_SYSTEM``, copied into
the image from the same tag) and passes Orca the flat copies. Every other argument is
passed through unchanged.

So a committed profile only says what differs from a stock preset:
    {"type": "process", "name": "...", "inherits": "0.20mm Standard @Creality Ender3S1",
     "enable_support": "1"}
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ORCA = os.environ.get("ORCA_BIN", "/opt/orca/AppRun")
DATADIR = os.environ.get("ORCA_DATADIR", "/opt/orca-data")
SYSTEM = Path(os.environ.get("ORCA_SYSTEM", f"{DATADIR}/system"))
FLAT_DIR = Path(os.environ.get("ORCA_FLAT_DIR", "/tmp/orca-flat"))
# keys that describe a preset's place in the hierarchy, not a setting
_META = {"inherits", "instantiation", "setting_id", "from", "base_id", "filament_id"}


# Orca looks a parent up in the child's own vendor first, then in the shared library.
_LIBRARY = "OrcaFilamentLibrary"
Index = dict[str, dict[str, Path]]  # vendor -> preset name -> file


def _index(system: Path) -> Index:
    """Every system preset's JSON file, by vendor and name."""
    index: Index = {}
    for path in system.glob("*/**/*.json"):
        try:
            name = json.loads(path.read_text(encoding="utf-8")).get("name")
        except (ValueError, UnicodeDecodeError):
            continue
        vendor = path.relative_to(system).parts[0]
        if name:
            index.setdefault(vendor, {}).setdefault(name, path)
    return index


def _find(name: str, vendor: str | None, index: Index) -> tuple[str, Path]:
    order = [vendor, _LIBRARY] if vendor else [_LIBRARY, *sorted(index)]
    for v in order:
        if v and name in index.get(v, {}):
            return v, index[v][name]
    raise SystemExit(f"orca_cli: unknown parent preset {name!r}")


def flatten(data: dict, index: Index) -> dict:
    """``data`` merged over its whole ``inherits`` chain, parents first."""
    chain = [data]
    seen: set[tuple[str | None, str]] = set()
    vendor: str | None = None
    parent = data.get("inherits")
    while parent:
        if (vendor, parent) in seen:
            raise SystemExit(f"orca_cli: inheritance loop at {parent!r}")
        seen.add((vendor, parent))
        vendor, path = _find(parent, vendor, index)
        node = json.loads(path.read_text(encoding="utf-8"))
        chain.append(node)
        parent = node.get("inherits")
    flat: dict = {}
    for node in reversed(chain):
        flat.update({k: v for k, v in node.items() if k not in _META})
    flat["from"] = "User"
    flat["name"] = data.get("name", flat.get("name", "flattened"))
    return flat


def _flatten_list(arg: str, index: Index) -> str:
    out = []
    for item in arg.split(";"):
        src = Path(item)
        data = json.loads(src.read_text(encoding="utf-8"))
        if "inherits" not in data:
            out.append(item)
            continue
        FLAT_DIR.mkdir(parents=True, exist_ok=True)
        dst = FLAT_DIR / f"{len(list(FLAT_DIR.iterdir()))}-{src.name}"
        dst.write_text(json.dumps(flatten(data, index), indent=1), encoding="utf-8")
        out.append(str(dst))
    return ";".join(out)


def main(argv: list[str]) -> None:
    args = list(argv)
    index: Index | None = None
    for i, a in enumerate(args[:-1]):
        if a in ("--load-settings", "--load-filaments"):
            index = index if index is not None else _index(SYSTEM)
            args[i + 1] = _flatten_list(args[i + 1], index)
    os.execv(ORCA, [ORCA, "--datadir", DATADIR, *args])


if __name__ == "__main__":
    main(sys.argv[1:])
