"""Regenerate the figures in this folder (run from the repo root):

    uv run python models/acroterion_parts/docs/make_figures.py

parts_over_photo.png  every part's footprint (colour) over the reference photo and the
                      traced outline (black): how the fitted parts match the source
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
DOOR = ROOT / "models" / "kallax_acroterion_door" / "references"
sys.path.insert(0, str(DOOR))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from build123d import Plane
from PIL import Image

from tools.registry import load_model
from tools.sketch import import_reference, section_2d

M = load_model("acroterion_parts")


def _outline(ax, sk, **kw):
    for f in sk.faces():
        for w in [f.outer_wire(), *f.inner_wires()]:
            pts = np.array([(v.X, v.Y) for e in w.edges()
                            for v in (e @ t for t in np.linspace(0, 1, 40))])
            ax.fill(pts[:, 0], pts[:, 1], **kw)


def parts_over_photo(p=None):
    import trace_crown as C
    import trace_outline as T
    p = p or M.Params()
    fig, ax = plt.subplots(figsize=(13, 13), dpi=90)
    if T.PHOTO.exists():
        im = np.asarray(Image.open(T.PHOTO).convert("RGB"))
        _m, px, axis_x, *_ = C.images()
        ax.imshow(im, alpha=0.6, extent=[
            -axis_x / px, (im.shape[1] - axis_x) / px,
            -T.MOTIF_H / 2 + (T.FOOT_Y - im.shape[0]) / px, -T.MOTIF_H / 2 + T.FOOT_Y / px])
    _outline(ax, import_reference(DOOR / "acroterion_outline.dxf"), fill=False, ec="k", lw=0.6)
    for k, (name, part) in enumerate(M.assembly(p).items()):
        foot = section_2d(part, Plane.XY.offset(p.wall_h / 2))
        _outline(ax, foot, fc=f"C{k // 2 % 10}", alpha=0.45, ec=f"C{k // 2 % 10}", lw=1.2)
    ax.set_xlim(-95, 95)
    ax.set_ylim(-105, 78)
    ax.set_aspect("equal")
    ax.grid(lw=0.3)
    ax.set_title("acroterion_parts: footprints (colour) over the photo and the traced "
                 "outline (black); outline mm", fontsize=10)
    out = HERE / "parts_over_photo.png"
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


if __name__ == "__main__":
    for name in sys.argv[1:] or ["parts_over_photo"]:
        print(globals()[name]())
