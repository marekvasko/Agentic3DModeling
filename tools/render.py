"""Headless PNG renders (matplotlib, no GPU / display needed).

Usage:
    uv run python -m tools.render <model> [--out renders/] [--views iso,front,top,right]

Produces a contact sheet ``<out>/<model>.png`` plus one PNG per view. Agents MUST
open these PNGs (Read tool) and visually verify the geometry after every change.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from tools.mesh import to_trimesh
from tools.registry import ROOT, load_model

# (elev, azim) in degrees; model convention: X width, Y depth (+Y = back), Z height
VIEWS = {
    "front": (0, -90),
    "back": (0, 90),
    "top": (90, -90),
    "right": (0, 0),
    "iso": (25, -60),
    "iso_back": (25, 120),
}
PALETTE = ["#b0b8c8", "#d9a46a", "#8fbf8f", "#c98f8f", "#9fa8da", "#e0d080"]


def _shade(mesh: trimesh.Trimesh, base: str) -> np.ndarray:
    light = np.array([0.4, -0.8, 0.6])
    light /= np.linalg.norm(light)
    n = mesh.face_normals
    intensity = 0.35 + 0.65 * np.clip(np.abs(n @ light), 0, 1)
    rgb = np.array(matplotlib.colors.to_rgb(base))
    return np.clip(rgb[None, :] * intensity[:, None], 0, 1)


def render_meshes(meshes: dict[str, trimesh.Trimesh], out: Path, title: str,
                  views: list[str], size: float = 6.0) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    allv = np.vstack([m.vertices for m in meshes.values()])
    lo, hi = allv.min(0), allv.max(0)
    ctr, span = (lo + hi) / 2, (hi - lo).max() / 2 * 1.05
    written: list[Path] = []

    # One collection for all parts: matplotlib depth-sorts polygons only *within* a
    # collection, so separate collections per part occlude each other wrongly.
    # Reference geometry (``ref_*``: glass, furniture) is drawn semi-transparent.
    tris = np.vstack([m.vertices[m.faces] for m in meshes.values()])
    cols = []
    for i, (name, m) in enumerate(meshes.items()):
        rgb = _shade(m, PALETTE[i % len(PALETTE)])
        alpha = 0.35 if name.startswith("ref_") else 1.0
        cols.append(np.hstack([rgb, np.full((len(rgb), 1), alpha)]))
    rgba = np.vstack(cols)

    def draw(ax, view):
        pc = Poly3DCollection(tris, linewidths=0)
        pc.set_facecolor(rgba)
        ax.add_collection3d(pc)
        for k, setlim in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
            setlim(ctr[k] - span, ctr[k] + span)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(*VIEWS[view])
        ax.set_proj_type("ortho")
        ax.set_axis_off()
        ax.set_title(view, fontsize=9)

    for v in views:
        fig = plt.figure(figsize=(size, size), dpi=150)
        draw(fig.add_subplot(projection="3d"), v)
        fig.suptitle(f"{title} — {v}", fontsize=10)
        p = out / f"{title}_{v}.png"
        fig.savefig(p, bbox_inches="tight")
        plt.close(fig)
        written.append(p)

    cols = min(3, len(views))
    rows = int(np.ceil(len(views) / cols))
    fig = plt.figure(figsize=(cols * 4, rows * 4), dpi=130)
    for i, v in enumerate(views):
        draw(fig.add_subplot(rows, cols, i + 1, projection="3d"), v)
    ext = hi - lo
    fig.suptitle(f"{title}   bbox {ext[0]:.1f} x {ext[1]:.1f} x {ext[2]:.1f} mm", fontsize=11)
    p = out / f"{title}.png"
    fig.savefig(p, bbox_inches="tight")
    plt.close(fig)
    written.append(p)
    return written


def render_model(name: str, out: Path, views: list[str]) -> list[Path]:
    mod = load_model(name)
    builder = getattr(mod, "assembly", None) or mod.build
    parts = builder()
    if not parts:
        return []  # sketch-only model: previews come from tools.build (exports/<m>/sketches)
    meshes = {k: to_trimesh(v, tolerance=0.2, angular_tolerance=0.3) for k, v in parts.items()}
    return render_meshes(meshes, out / name, name, views)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--out", type=Path, default=ROOT / "renders")
    ap.add_argument("--views", default="front,iso,top,right,iso_back,back")
    a = ap.parse_args()
    for p in render_model(a.model, a.out, a.views.split(",")):
        print(p)


if __name__ == "__main__":
    main()
