"""Detail drawings of the trophy -> ``docs/plaque.png`` (and ``docs/helix.png``).

    uv run python -m models.quiz_trophy.drawings

`tools.render` shades by face direction only and draws the whole trophy, so the low
relief of the plaque is a few pixels. Here the base is seen square-on to the plaque,
every face tinted by its height above the plaque (higher = lighter, side walls shaded by
a light from the upper left), which shows the lettering and the logo's two levels.
`helix.png` is the stem and the cup's foot, large, from the front.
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

M = load_model("quiz_trophy")
DOCS = Path(__file__).parent / "docs"
GOLD = np.array([0.93, 0.74, 0.25])
GREY = np.array([0.62, 0.66, 0.74])


def _paint(n, view_dir, depth, colour, light):
    """Painter's algorithm on an orthographic view: triangles facing the viewer, far to
    near, tinted by `depth` (0..1) on faces looking at the viewer, by `light` on walls."""
    facing = n @ view_dir > 0.5
    shade = np.where(facing, 0.45 + 0.55 * depth, 0.25 + 0.6 * np.clip(n @ light, 0, 1))
    keep = n @ view_dir > -0.05
    order = np.argsort(depth[keep], kind="stable")
    cols = np.clip(colour[None, :] * shade[keep][order][:, None], 0, 1)
    return order, keep, cols


def plaque(p) -> None:
    part = M.assembly(p)["base"]
    mesh = to_trimesh(part, tolerance=0.02, angular_tolerance=0.1)
    pl = M.plaque_plane(p)
    x, y, z = (np.array(tuple(d)) for d in (pl.x_dir, pl.y_dir, pl.z_dir))
    o = np.array(tuple(pl.origin))
    v = mesh.vertices - o
    local = np.stack([v @ x, v @ y, v @ z], axis=-1)
    tri, n = local[mesh.faces], np.stack([mesh.face_normals @ x, mesh.face_normals @ y,
                                         mesh.face_normals @ z], axis=-1)
    h = tri[:, :, 2].mean(axis=1)
    near = h > -2.0                                  # the plaque and what stands on it
    tri, n, h = tri[near], n[near], h[near]
    depth = np.clip(h / (p.text_relief + p.logo_extra), 0, 1)
    light = np.array([-0.55, 0.65, 0.52])
    order, keep, cols = _paint(n, np.array([0, 0, 1.0]), depth, GOLD, light)
    fig, ax = plt.subplots(figsize=(8, 7), dpi=200)
    ax.add_collection(PolyCollection(tri[keep][order][:, :, :2], facecolors=cols,
                                     edgecolors=cols, linewidths=0.1))
    w = M.plaque_half_width(p, M.plaque_height(p) / 2) + 4
    ax.set_xlim(-w, w)
    ax.set_ylim(-3, M.plaque_height(p) + 3)
    ax.set_aspect("equal")
    ax.set_title(f"plaque, square-on (tilted back {p.plaque_tilt:g} deg); "
                 f"relief {p.text_relief:g} mm, logo front strand +{p.logo_extra:g} mm",
                 fontsize=9)
    ax.set_xlabel("mm")
    fig.savefig(DOCS / "plaque.png", bbox_inches="tight")
    plt.close(fig)


def helix(p) -> None:
    part = M.assembly(p)["trophy"]
    mesh = to_trimesh(part, tolerance=0.05, angular_tolerance=0.1)
    tri, n = mesh.vertices[mesh.faces], mesh.face_normals
    # leave out the socket inside the collar (the painter's algorithm would show it)
    c = tri.mean(axis=1)
    socket_r = p.peg_r + p.joint_clearance + p.socket_chamfer + 0.1
    socket_top = p.base_h + p.peg_h + p.joint_clearance + socket_r
    hidden = (c[:, 2] < socket_top) & (np.hypot(c[:, 0], c[:, 1]) < socket_r)
    tri, n = tri[~hidden], n[~hidden]
    # front view: x right, z up, looking along +Y; nearer = lower Y
    yc = tri[:, :, 1].mean(axis=1)
    depth = np.clip((p.cup_rim_r - (yc + p.cup_rim_r)) / (2 * p.cup_rim_r) + 0.5, 0, 1)
    light = np.array([-0.5, -0.6, 0.62])
    view = np.array([0, -1.0, 0])
    facing = n @ view
    keep = facing > -0.05
    shade = 0.3 + 0.7 * np.clip(n @ (light / np.linalg.norm(light)), 0, 1)
    order = np.argsort(-yc[keep], kind="stable")
    cols = np.clip(GOLD[None, :] * shade[keep][order][:, None] * (0.8 + 0.2 * depth[keep][order][:, None]), 0, 1)
    fig, ax = plt.subplots(figsize=(6, 9), dpi=170)
    ax.add_collection(PolyCollection(tri[keep][order][:, :, [0, 2]], facecolors=cols,
                                     edgecolors=cols, linewidths=0.1))
    ax.set_xlim(-p.cup_rim_r - 4, p.cup_rim_r + 4)
    ax.set_ylim(p.base_h - 2, p.rim_z + 4)
    ax.set_aspect("equal")
    ax.set_title("trophy part from the front: double helix, rungs, cup", fontsize=9)
    fig.savefig(DOCS / "helix.png", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    DOCS.mkdir(exist_ok=True)
    p = M.Params()
    plaque(p)
    helix(p)
    for name in ("plaque", "helix"):
        print(DOCS / f"{name}.png")


if __name__ == "__main__":
    main()
