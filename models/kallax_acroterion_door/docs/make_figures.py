"""Regenerate the figures in this folder (run from the repo root):

    uv run python models/kallax_acroterion_door/docs/make_figures.py

front_elevation.png  the 2D layout for approval: backlit look, dimensioned outline, and
                     the outline over the (scaled) reference photo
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
from matplotlib.patches import PathPatch
from PIL import Image

from tools.registry import load_model
from tools.sketch import _face_path

M = load_model("kallax_acroterion_door")
REF = HERE.parent / "references" / "acroterion_reconstruction_acropolis_museum.jpg"
# measured on the reference copy (references/SOURCES.md), px
REF_AXIS_X, REF_TOP_Y, REF_FOOT_Y = 350.0, 54.0, 1183.0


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
    im = Image.open(REF)
    s = mo.size.Y / (REF_FOOT_Y - REF_TOP_Y)          # mm per px
    top = mo.max.Y
    ax.imshow(im, extent=[-REF_AXIS_X * s, (im.width - REF_AXIS_X) * s,
                          top - (im.height - REF_TOP_Y) * s, top + REF_TOP_Y * s])
    _patches(ax, fe, facecolor="none", edgecolor="red", lw=0.8)
    ax.set_title("outline over the reference (same scale, CC0 photo)", fontsize=9)

    for ax in axs:
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_aspect("equal")
    out = HERE / "front_elevation.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


if __name__ == "__main__":
    print(front_elevation())
