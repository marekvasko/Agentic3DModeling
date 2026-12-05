"""Tessellate parts for the web viewer (three-cad-viewer) of the model registry.

``three-cad-viewer`` (the viewer behind the OCP CAD Viewer VS Code extension) does not
read STL/STEP; it renders pre-tessellated B-rep data (faces + edges + face/edge
types), which ``ocp-tessellate`` produces from build123d shapes. The build writes one
scene per printable part plus one for the assembly:

    exports/<model>/viewer/<part>.json       part as it lies on the print bed
    exports/<model>/viewer/assembly.json     assembly() if the model has one

The file is the viewer's *instanced* format ``{"instances": [...], "shapes": {...}}``
with base64 float32/uint32 buffers; the page decodes it with ``decodeInstancedFormat``.
"""
from __future__ import annotations

import json
from pathlib import Path

PALETTE = ["#b0b8c8", "#d9a46a", "#8fbf8f", "#c98f8f", "#9fa8da", "#e0d080"]
REF_COLOR, REF_ALPHA = "#9aa0a6", 0.35
ASSEMBLY = "assembly"


def scene(objs: dict, first_color: int = 0,
          styles: dict[str, tuple[str, float]] | None = None) -> dict:
    """Viewer scene for named shapes; ``ref_*`` entries are drawn translucent grey.

    ``styles``: ``{name: (colour, opacity)}`` for entries that get a look of their own.
    """
    from ocp_tessellate.convert import tessellate_group, to_ocpgroup
    from ocp_tessellate.utils import numpy_to_buffer_json

    names = list(objs)
    colors, alphas = [], []
    for i, n in enumerate(names):
        if styles and n in styles:
            colors.append(styles[n][0])
            alphas.append(styles[n][1])
            continue
        ref = n.startswith("ref_")
        colors.append(REF_COLOR if ref else PALETTE[(first_color + i) % len(PALETTE)])
        alphas.append(REF_ALPHA if ref else 1.0)
    group, instances = to_ocpgroup(*objs.values(), names=names, colors=colors, alphas=alphas)
    instances, shapes, _ = tessellate_group(group, instances)
    return numpy_to_buffer_json({"instances": instances, "shapes": shapes})


def export_viewer(mod, parts: dict, out: Path) -> dict[str, str]:
    """Write the viewer scenes of one model; returns ``{scene name: relative path}``."""
    if ASSEMBLY in parts:
        raise ValueError(f"a part cannot be named {ASSEMBLY!r}: that scene name is reserved")
    out.mkdir(parents=True, exist_ok=True)
    scenes: dict[str, dict] = {}
    assembly_fn = getattr(mod, "assembly", None)
    if assembly_fn is not None:
        scenes[ASSEMBLY] = scene(assembly_fn())
    for i, (name, shape) in enumerate(parts.items()):
        scenes[name] = scene({name: shape}, first_color=i)
    written = {}
    for name, data in scenes.items():
        (out / f"{name}.json").write_text(json.dumps(data, separators=(",", ":")))
        written[name] = f"{out.name}/{name}.json"
    return written
