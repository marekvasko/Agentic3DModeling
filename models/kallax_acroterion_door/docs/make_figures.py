"""Regenerate the figures in this folder (run from the repo root):

    uv run python models/kallax_acroterion_door/docs/make_figures.py

front_elevation.png  the 2D layout for approval: backlit look, dimensioned outline, and
                     the outline over the (scaled) reference photo
crown.png            the 3D crown (raking light, head-on and oblique) beside the photo,
                     with the measured hole lines
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from build123d import Align, Box, Pos
from matplotlib.patches import PathPatch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
from PIL import Image

from tools.mesh import to_trimesh
from tools.registry import load_model
from tools.sketch import _face_path

sys.path.insert(0, str(HERE.parent / "references"))
import trace_crown as C
import trace_outline as T

M = load_model("kallax_acroterion_door")


def _patches(ax, sk, **kw):
    for f in sk.faces():
        ax.add_patch(PathPatch(_face_path(f), **kw))


def front_elevation(p=None):
    p = p or M.Params()
    fe = M.front_elevation(p)
    mo = M.motif(p).bounding_box()
    fig, axs = plt.subplots(1, 3, figsize=(19, 7), dpi=120)
    lim = p.door_w / 2 + 12

    ax = axs[0]
    ax.set_facecolor("#f4ecd8")
    _patches(ax, fe, facecolor="#2b2b2b", edgecolor="none")
    ax.set_title("backlit (opal glazing behind the openwork)")

    ax = axs[1]
    _patches(ax, fe, facecolor="#c8d2e6", edgecolor="#203050", lw=0.6)
    ax.grid(True, lw=0.3, alpha=0.6)
    ax.annotate("", (-p.door_w / 2, -lim + 4), (p.door_w / 2, -lim + 4),
                arrowprops={"arrowstyle": "<->", "lw": 0.7})
    ax.text(0, -lim + 6, f"door {p.door_w:.0f}", ha="center", fontsize=8)
    ax.annotate("", (mo.min.X, -p.inner_h / 2 - 6), (mo.max.X, -p.inner_h / 2 - 6),
                arrowprops={"arrowstyle": "<->", "lw": 0.7, "color": "C3"})
    ax.text(0, -p.inner_h / 2 - 4, f"motif {mo.size.X:.0f} x {mo.size.Y:.0f}",
            ha="center", fontsize=8, color="C3")
    ax.set_title(f"front_elevation: {p.door_w:.0f} x {p.door_h:.0f} mm, frame "
                 f"{p.frame_w:.0f} mm, motif {mo.size.X:.0f} x {mo.size.Y:.0f} mm "
                 f"({mo.size.X / mo.size.Y:.3f} : 1)", fontsize=9)

    ax = axs[2]
    im = Image.open(T.PHOTO)
    axis_x = T.axis_x(T.mask()[0])
    k = M._k(p)                                         # the motif scale
    s = k * T.MOTIF_H / (T.FOOT_Y - T.APEX_Y)          # mm per px
    foot = -p.inner_h / 2
    ax.imshow(im, extent=[-axis_x * s, (im.width - axis_x) * s,
                          foot - (im.height - T.FOOT_Y) * s, foot + T.FOOT_Y * s])
    _patches(ax, fe, facecolor="none", edgecolor="red", lw=0.8)
    ax.set_title("traced outline over the photo (same scale, CC0)", fontsize=9)

    for ax in axs:
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
    out = HERE / "front_elevation.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def _raking(tris: np.ndarray, light=(-0.55, 0.55, 0.62)) -> np.ndarray:
    """Plaster colour, Lambert-lit from the upper left so relief reads head-on."""
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    li = np.asarray(light) / np.linalg.norm(light)
    i = 0.25 + 0.75 * np.clip(n @ li, 0, 1)
    return np.clip(np.array([0.93, 0.89, 0.80])[None] * i[:, None], 0, 1)


def crown(p=None):
    p = p or M.Params()
    k = M._k(p)
    y0 = -p.inner_h / 2 + k * M.OUTLINE_H / 2              # outline y = 0 in the door
    lo, hi = y0 + k * 30, p.inner_h / 2 + p.frame_w
    win = Pos(0, (lo + hi) / 2) * Box(2 * k * 85, hi - lo, 3 * p.frame_h,
                                       align=(Align.CENTER, Align.CENTER, Align.MIN))
    m = to_trimesh(M.front_body(p) & win, tolerance=0.05, angular_tolerance=0.1)
    tris = m.vertices[m.faces]
    fig = plt.figure(figsize=(21, 7.5), dpi=110)

    ax = fig.add_subplot(1, 3, 1)
    im = Image.open(T.PHOTO)
    _m, px, axis_x, *_ = C.images()                         # as crown_layout.py
    e = [-axis_x / px, (im.width - axis_x) / px, -T.MOTIF_H / 2 + (T.FOOT_Y - im.height) / px,
         -T.MOTIF_H / 2 + T.FOOT_Y / px]                    # outline mm
    ax.imshow(im, extent=[k * e[0], k * e[1], y0 + k * e[2], y0 + k * e[3]])
    for h in p.crown_holes:                                  # the measured hole lines
        for side in (1, -1):
            pts = [M.hole_point(p, h, r) for r in np.linspace(p.groove_r0, h.r_top, 12)]
            xs, ys = zip(*pts)
            ax.plot([side * -k * x for x in xs], [y0 + k * y for y in ys], "-",
                    color="orange", lw=0.7)
    ax.set_xlim(-k * 85, k * 85)
    ax.set_ylim(lo, hi)
    ax.set_aspect("equal")
    ax.set_title("photo, with the measured hole lines (orange)", fontsize=10)

    for i, (view, title) in enumerate((((90, -90), "model, head-on, light from upper left"),
                                       ((35, -70), "model, oblique"))):
        ax = fig.add_subplot(1, 3, 2 + i, projection="3d")
        pc = Poly3DCollection(tris, linewidths=0)
        pc.set_facecolor(_raking(tris))
        ax.add_collection3d(pc)
        c, r = ((lo + hi) / 2), (hi - lo) / 2
        ax.set_xlim(-r, r)
        ax.set_ylim(c - r, c + r)
        ax.set_zlim(-r, r)
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(*view)
        ax.set_proj_type("ortho")
        ax.set_axis_off()
        ax.set_title(title, fontsize=10)
    fig.suptitle(f"crown: 7 ribs + 6 ridges per half, hole above each ridge; rib top "
                 f"{p.rib_h} mm, rim {p.rim_h} mm, groove floor {p.crown_floor_h} mm, "
                 f"flat relief {p.relief_h} mm", fontsize=11)
    out = HERE / "crown.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


if __name__ == "__main__":
    for name in sys.argv[1:] or ["front_elevation", "crown"]:
        print(globals()[name]())
