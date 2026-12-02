"""Relief drawings of the medal -> ``docs/preview.png``, ``docs/detail.png``, ``docs/laurel.png``, ``docs/edges.png``.

    uv run python -m models.quiz_medal.drawings

`tools.render` shades by face direction only, so a low relief seen from above is one flat
colour. Here every face is tinted by its height above the field (higher = lighter) and
side walls are shaded by a light from the upper left, which shows the relief levels.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.collections import PolyCollection
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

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


def draw_edge(ax, part, p, title: str):
    """Oblique close-up of the lower front of the edge (a 3D view: the edge pattern is
    on the side wall, which the top views above do not show)."""
    mesh = to_trimesh(part, tolerance=0.02, angular_tolerance=0.15)
    centre = mesh.triangles_center
    keep = (centre[:, 1] < -p.radius * 0.72) & (np.abs(centre[:, 0]) < p.radius * 0.45)
    tri, n = mesh.vertices[mesh.faces][keep], mesh.face_normals[keep]
    light = np.array([-0.35, -0.75, 0.55])
    shade = 0.30 + 0.70 * np.clip(n @ (light / np.linalg.norm(light)), 0, 1)
    pc = Poly3DCollection(tri, linewidths=0)
    pc.set_facecolor(np.clip(GOLD[None, :] * shade[:, None], 0, 1))
    ax.add_collection3d(pc)
    lo, hi = tri.reshape(-1, 3).min(0), tri.reshape(-1, 3).max(0)
    mid, span = (lo + hi) / 2, (hi - lo).max() / 2
    for k, setlim in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
        setlim(mid[k] - span, mid[k] + span)
    ax.set_box_aspect((1, 1, 1), zoom=1.9)
    ax.view_init(28, -90)
    ax.set_proj_type("ortho")
    ax.set_axis_off()
    ax.set_title(title, fontsize=10)


def main() -> None:
    p = M.Params()
    parts = M.build(p)
    DOCS.mkdir(exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 8.6), dpi=140)
    draw_face(ax, parts["medal"], p, f"medal   Ø{p.diameter:g} x {p.thickness:g} mm, "
                                     f"field {p.field_thickness:g} mm")
    fig.tight_layout()
    fig.savefig(DOCS / "preview.png", bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 9), dpi=140)
    draw_face(ax, parts["medal"], p, "monogram",
              zoom=(-27, 25, -12, 40))
    fig.savefig(DOCS / "detail.png", bbox_inches="tight")
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(6, 9), dpi=140)
    draw_face(ax, parts["medal"], p, "laurel", zoom=(-41, -20, -20, 30))
    fig.savefig(DOCS / "laurel.png", bbox_inches="tight")
    plt.close(fig)
    styles = [st for st in M.EDGE_STYLES if st != "plain"]
    fig = plt.figure(figsize=(5.5 * len(styles), 4), dpi=140)
    for i, style in enumerate(styles):
        q = replace(p, edge_style=style)
        draw_edge(fig.add_subplot(1, len(styles), i + 1, projection="3d"), M.medal(q), q,
                  f'edge_style = "{style}"' + ("  (default)" if style == p.edge_style else ""))
    fig.savefig(DOCS / "edges.png", bbox_inches="tight")
    plt.close(fig)
    print(DOCS / "preview.png", DOCS / "detail.png")


if __name__ == "__main__":
    main()
