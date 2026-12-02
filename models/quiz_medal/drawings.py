"""Relief drawings of the medal -> ``docs/preview.png`` (both rim styles), ``docs/detail.png``.

    uv run python -m models.quiz_medal.drawings

`tools.render` shades by face direction only, so a low relief seen from above is one flat
colour. Here every face is tinted by its height above the field (higher = lighter) and
side walls are shaded by a light from the upper left, which shows the relief levels.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection

from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("quiz_medal")
DOCS = Path(__file__).parent / "docs"
GOLD = np.array([0.93, 0.74, 0.25])
LIGHT = np.array([-0.55, 0.65, 0.52])


def draw_face(ax, part, p, title: str, zoom: tuple[float, float, float, float] | None = None):
    """Top view of one medal: triangles painted bottom-up, tinted by height."""
    mesh = to_trimesh(part, tolerance=0.02, angular_tolerance=0.15)
    tri, n = mesh.vertices[mesh.faces], mesh.face_normals
    up = n[:, 2] > 0.5
    z = tri[:, :, 2].mean(axis=1)
    level = np.clip((z - p.field_thickness) / p.rim_height, 0, 1)
    shade = np.where(up, 0.50 + 0.50 * level, 0.25 + 0.55 * np.clip(n @ LIGHT, 0, 1))
    keep = n[:, 2] > -0.1
    order = np.argsort(z[keep], kind="stable")
    ax.add_collection(PolyCollection(tri[keep][order][:, :, :2],
                                     facecolors=np.clip(GOLD[None, :] * shade[keep][order, None], 0, 1),
                                     edgecolors="face", linewidths=0.15))
    x0, x1, y0, y1 = zoom or (-p.radius - 2, p.radius + 2, -p.radius - 2,
                              p.radius + (p.loop_rise if p.loop else 0) + 2)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.set_axis_off()
    ax.set_title(title, fontsize=10)


def main() -> None:
    p = M.Params()
    parts = M.build(p)
    DOCS.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(13, 7.2), dpi=140)
    for ax, (name, part) in zip(axes, parts.items()):
        draw_face(ax, part, p, f"{name}   Ø{p.diameter:g} x {p.thickness:g} mm, "
                               f"field {p.field_thickness:g} mm")
    fig.tight_layout()
    fig.savefig(DOCS / "preview.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 9), dpi=140)
    draw_face(ax, parts["medal_grooved"], p, "monogram (grooved rim)",
              zoom=(-27, 25, -11, 41))
    fig.savefig(DOCS / "detail.png", bbox_inches="tight")
    plt.close(fig)
    print(DOCS / "preview.png", DOCS / "detail.png")


if __name__ == "__main__":
    main()
