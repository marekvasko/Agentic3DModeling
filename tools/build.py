"""Export every model's printable parts to STL + STEP and render previews.

Usage:
    uv run python -m tools.build                # all models
    uv run python -m tools.build kallax_door    # selected models
    uv run python -m tools.build --no-render

Output: exports/<model>/<part>.stl|.step, exports/<model>/sketches/<name>.svg|.dxf|.png,
        exports/<model>/viewer/<scene>.json (web viewer scenes, see tools/viewer.py),
        exports/<model>/buildtree.json (what build() did, step by step: tools/buildtree.py),
        exports/<model>/steps.zip (a viewer scene per step of that tree: tools/steps.py),
        renders/<model>/*.png
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from build123d import export_step, export_stl

from tools.buildtree import trace_build
from tools.registry import MODELS_DIR, ROOT, load_model, model_names

BUILD_TREE = "buildtree.json"
STEP_SCENES = "steps.zip"


def export_step_scenes(name: str, tree: dict, shapes: dict, d: Path) -> None:
    """Pack the 3D scene of every step; a model that defeats it is built without them."""
    from tools.steps import export_steps

    try:
        index = export_steps(tree, shapes, d / STEP_SCENES)
    except Exception as e:  # noqa: BLE001 - the model itself is fine
        (d / STEP_SCENES).unlink(missing_ok=True)
        print(f"  {name}: no step scenes: {type(e).__name__}: {e}")
        return
    size = (d / STEP_SCENES).stat().st_size / 1e6
    print(f"  {name}: {len(index['steps'])} step scenes in {index['seconds']} s, {size:.1f} MB"
          + (f" ({index['skipped']} steps without one)" if index["skipped"] else ""))


def export_model(name: str, out: Path) -> dict:
    mod = load_model(name)
    # build() runs under a profile hook that records its calls; the model is not changed
    parts, tree, step_shapes = trace_build(mod.build, [MODELS_DIR])
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    if tree is not None:
        (d / BUILD_TREE).write_text(json.dumps(tree, separators=(",", ":")))
        print(f"  {name}: build tree with {tree['steps']} steps")
        export_step_scenes(name, tree, step_shapes, d)
    else:
        (d / BUILD_TREE).unlink(missing_ok=True)     # not the tree of an earlier build
        (d / STEP_SCENES).unlink(missing_ok=True)
    manifest = {}
    for part, shape in parts.items():
        stl, step = d / f"{part}.stl", d / f"{part}.step"
        export_stl(shape, str(stl), tolerance=0.02, angular_tolerance=0.1)
        export_step(shape, str(step))
        bb = shape.bounding_box()
        manifest[part] = {
            "stl": stl.name,
            "step": step.name,
            "bbox_mm": [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)],
            "volume_cm3": round(shape.volume / 1000, 2),
        }
        print(f"  {name}/{part}: bbox {manifest[part]['bbox_mm']} mm, {manifest[part]['volume_cm3']} cm3")
    if parts or hasattr(mod, "assembly"):   # sketch-only models may still have an assembly
        from tools.viewer import export_viewer

        export_viewer(mod, parts, d / "viewer")
    sketches_fn = getattr(mod, "sketches", None)
    if sketches_fn is not None:
        from tools.sketch import export_sketch

        for sname, sk in sketches_fn().items():
            export_sketch(sk, d / "sketches", sname)
            bb = sk.bounding_box()
            manifest[f"sketch:{sname}"] = {
                "svg": f"sketches/{sname}.svg",
                "dxf": f"sketches/{sname}.dxf",
                "bbox_mm": [round(bb.size.X, 2), round(bb.size.Y, 2)],
                "area_cm2": round(sk.area / 100, 2),
            }
            print(f"  {name}/sketch {sname}: bbox {manifest[f'sketch:{sname}']['bbox_mm']} mm")
    (d / "manifest.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("models", nargs="*")
    ap.add_argument("--out", type=Path, default=ROOT / "exports")
    ap.add_argument("--renders", type=Path, default=ROOT / "renders")
    ap.add_argument("--no-render", action="store_true")
    a = ap.parse_args()
    names = a.models or model_names()
    for n in names:
        print(f"[build] {n}")
        export_model(n, a.out)
        if not a.no_render:
            from tools.render import render_model
            render_model(n, a.renders, ["front", "iso", "top", "right", "iso_back", "back"])


if __name__ == "__main__":
    main()
