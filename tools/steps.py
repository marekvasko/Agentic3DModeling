"""3D scenes of the steps of a build tree: what each step removed and what it added.

``tools/buildtree.py`` records the calls of a model's ``build()`` and hands over the
shape every step made. From those, this module makes one viewer scene per step
(three-cad-viewer's format, like ``tools/viewer.py``) with some of these named objects:

    kept      what the step left as it was (the target and the result have it in common)
    removed   what was in the target before the step and is gone after it
    added     what is new after the step
    before    the target of a step that does not change material: where a placed /
              moved shape was, or the sketch an extrusion started from
    result    the result of a step with nothing to compare it with (a new object, or a
              step whose target no recorded step made); its ``inputs`` are then shown
              as ``input_<id>``

``kept`` + ``added`` is the step's result. A step that leaves nothing (a cut that takes
all) is its target as ``removed``. A step whose difference OCCT cannot work out is drawn
as ``result`` with its target as ``before`` - never as a guess at what changed. The scenes are computed once per build and
packed into ``exports/<model>/steps.zip``: ``<step id>.json.gz`` each (gzip, stored in
the archive as it is, so the registry can send a member without touching it) plus
``index.json``::

    {"format": 1, "steps": [1, 2, ...],          # the steps that have a scene
     "boxes": {"1": [xmin, ymin, zmin, xmax, ymax, zmax], ...},   # of each step's result
     "skipped": 0, "seconds": 1.3}

A viewer shows a step together with the results of the earlier steps that are still
there (no later step has used them); it draws those from their own scenes (``kept`` +
``added`` / ``result``) and uses ``boxes`` to keep one frame for all steps of a part.
Nothing of the archive goes into the download zip.

Why packed at build time and not made when a step is looked at: the shapes of the steps
only exist while ``build()`` runs. Measured (see docs/registry.md, *Step view*): making
one step's scene takes milliseconds for almost every step, but getting the shapes back
means running the traced build again - under a second for a small model, about 45 s and
several GB of memory for a large one.
"""
from __future__ import annotations

import gzip
import json
import time
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

FORMAT = 1
ARCHIVE = "steps.zip"
INDEX = "index.json"
BUDGET_S = 900.0         # a build stops making step scenes after this long; the rest have none
MIN_SIZE = 1e-4          # mm3 / mm2: smaller differences are numerical noise, not material
REL_SIZE = 1e-7          # ... or this fraction of the result, whichever is larger

# name -> (colour, opacity) in the viewer
STYLES = {
    "kept": ("#b0b8c8", 1.0),
    "result": ("#b0b8c8", 1.0),
    "added": ("#3fa34d", 1.0),
    "removed": ("#e5484d", 0.45),
    "before": ("#8a94a6", 0.3),
}
INPUT_STYLE = ("#8a94a6", 0.3)


def iter_nodes(tree: dict) -> Iterator[dict]:
    """Every node of a build tree, in id order (the order the calls started in)."""
    todo = [tree["root"]]
    while todo:
        n = todo.pop()
        yield n
        todo.extend(reversed(n.get("children", ())))


def _dim(shape) -> int:
    """3 for solids, 2 for faces, 1 for edges / wires, 0 for nothing drawable."""
    try:
        if shape.solids():
            return 3
        if shape.faces():
            return 2
        return 1 if shape.edges() else 0
    except Exception:  # noqa: BLE001 - an empty or broken intermediate shape
        return 0


def _size(shape, dim: int) -> float:
    try:
        return float(shape.volume if dim == 3 else shape.area)
    except Exception:  # noqa: BLE001
        return 0.0


class BooleanFailed(Exception):
    """OCCT could not do a boolean: what the step changed is not known."""


def _boolean(op: str, a, b, dim: int, floor: float):
    """``a - b`` / ``a & b`` as one shape; None when nothing real is left.

    Raises BooleanFailed when the operation itself fails, which is not "no difference".
    """
    from build123d import Compound

    try:
        out = a - b if op == "cut" else a & b
        if isinstance(out, (list, tuple)):
            out = Compound(list(out)) if out else None
    except Exception as e:  # whatever OCCT / build123d raised
        raise BooleanFailed(f"{type(e).__name__}: {e}") from e
    try:
        if out is None or out.wrapped is None or _size(out, dim) <= floor:
            return None
    except Exception:  # noqa: BLE001 - an empty compound asserts on .wrapped
        return None
    return out


def _plain(shape):
    """A shape as one object for the viewer.

    A Compound that has children (an assembly) would be exported as a group of its
    children under their own names, and the names are what a viewer goes by.
    """
    from build123d import Compound

    if isinstance(shape, Compound) and getattr(shape, "children", None):
        return Compound(shape.wrapped)
    return shape


def step_objects(node: dict, shapes: dict[int, Any]) -> dict[str, Any]:
    """The named shapes to draw for one step (see the module docstring); {} if none."""
    result = shapes.get(node["id"])
    dim = _dim(result) if result is not None else 0
    target = shapes.get(node.get("target")) if node.get("target") is not None else None
    if target is result or (target is not None and not _dim(target)):
        target = None
    if not dim:
        # nothing left: all of the target is gone (a step with no shape at all has no scene)
        return {"removed": target} if result is not None and target is not None else {}
    if target is None:
        objs = {"result": result}
        for i in node.get("inputs", ()):
            shape = shapes.get(i)
            if shape is not None and shape is not result and _dim(shape):
                objs[f"input_{i}"] = shape
        return objs
    if node.get("kind") == "transform":
        return {"result": result, "before": target}
    if _dim(target) != dim or dim < 2:
        # a sketch extruded to a solid, a solid cut down to a face, ...: all of it is new
        return {"added": result, "before": target}
    floor = max(MIN_SIZE, REL_SIZE * _size(result, dim))
    try:
        removed = _boolean("cut", target, result, dim, floor)
        added = _boolean("cut", result, target, dim, floor)
    except BooleanFailed:
        return {"result": result, "before": target}
    if added is None:
        kept = result
    elif removed is None:
        kept = target
    else:
        try:
            kept = _boolean("intersect", target, result, dim, floor)
        except BooleanFailed:
            return {"result": result, "before": target}
    objs = {"kept": kept, "removed": removed, "added": added}
    return {k: v for k, v in objs.items() if v is not None}


def result_box(shape) -> list[float] | None:
    """Bounding box of a step's result: [xmin, ymin, zmin, xmax, ymax, zmax] in mm."""
    try:
        bb = shape.bounding_box()
        box = [bb.min.X, bb.min.Y, bb.min.Z, bb.max.X, bb.max.Y, bb.max.Z]
    except Exception:  # noqa: BLE001 - an empty or broken intermediate shape
        return None
    return [round(v, 3) for v in box] if all(abs(v) < 1e9 for v in box) else None


def step_scene(node: dict, shapes: dict[int, Any]) -> dict | None:
    """Viewer scene of one step, None when the step has nothing to draw."""
    from tools.viewer import scene

    objs = {name: _plain(shape) for name, shape in step_objects(node, shapes).items()}
    if not objs:
        return None
    return scene(objs, styles={n: STYLES.get(n, INPUT_STYLE) for n in objs})


def export_steps(tree: dict, shapes: dict[int, Any], out: Path,
                 budget: float = BUDGET_S) -> dict:
    """Write ``out`` (steps.zip) with the scene of every step; returns its index.

    A step whose scene cannot be made is left out, as are the steps that are still to do
    when ``budget`` seconds are used up (``skipped`` in the index counts both).
    """
    tmp = out.with_name(out.name + ".tmp")
    try:
        index = _pack(tree, shapes, tmp, budget)
        tmp.replace(out)
    finally:
        tmp.unlink(missing_ok=True)      # whatever went wrong, no half-written archive is left
    return index


def _pack(tree: dict, shapes: dict[int, Any], tmp: Path, budget: float) -> dict:
    started = time.monotonic()
    done: list[int] = []
    boxes: dict[str, list[float]] = {}
    skipped = 0
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for node in iter_nodes(tree):
            if node.get("kind") == "function":
                continue
            if time.monotonic() - started > budget:
                skipped += 1
                continue
            try:
                data = step_scene(node, shapes)
            except Exception:  # noqa: BLE001 - one odd step must not cost the others
                data = None
            if data is None:
                skipped += 1
                continue
            text = json.dumps(data, separators=(",", ":")).encode()
            z.writestr(f"{node['id']}.json.gz", gzip.compress(text, 6, mtime=0))
            done.append(node["id"])
            if (box := result_box(shapes[node["id"]])) is not None:
                boxes[str(node["id"])] = box
        index = {"format": FORMAT, "steps": done, "boxes": boxes, "skipped": skipped,
                 "seconds": round(time.monotonic() - started, 1)}
        z.writestr(INDEX, json.dumps(index, separators=(",", ":")))
    return index
