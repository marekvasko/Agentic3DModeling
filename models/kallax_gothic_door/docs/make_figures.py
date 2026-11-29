"""Regenerate the figures in this folder (run from the repo root):

    uv run python models/kallax_gothic_door/docs/make_figures.py

front_elevation.png             current 2D layout (sketch-first approval image)
front_elevation_comparison.png  #1-approved layout (332 x 327, gap_tb 4.5) vs current
holders.png                     ledge section, corner view, bottom / top holder
preview.png                     door, rose boss, ledge section, assembly contact sheet
"""
from __future__ import annotations

import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from build123d import Box, Pos

from tools.mesh import to_trimesh
from tools.registry import load_model
from tools.render import VIEWS, render_meshes, render_model
from tools.sketch import render_sketch

DOCS = Path(__file__).resolve().parent
M = load_model("kallax_gothic_door")
P = M.Params()
VIEWS.update({"oblique": (15, -55), "iso_lo": (30, -60), "iso_r": (25, -20), "side": (0, 0)})


def _panel(images, titles, out, ratios=None, size=(20, 7)):
    fig, axes = plt.subplots(1, len(images), figsize=size, dpi=100,
                             gridspec_kw={"width_ratios": ratios} if ratios else None)
    for ax, img, title in zip(axes, images, titles, strict=True):
        ax.imshow(mpimg.imread(img))
        ax.axis("off")
        ax.set_title(title, fontsize=11)
    plt.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def _crop(parts, box):
    out = {}
    for k, v in parts.items():
        c = v & box
        if c is not None and c.volume > 0:
            out[k] = to_trimesh(c, 0.05, 0.1)
    return out


def main() -> None:
    tmp = Path(tempfile.mkdtemp())
    render_sketch(M.front_elevation(P), DOCS / "front_elevation.png",
                  title=f"front_elevation {P.door_w:.0f} x {P.door_h:.0f} mm", size=9)
    old = M.Params(gap_tb=4.5, mount="magnet_holders")
    render_sketch(M.front_elevation(old), tmp / "old.png",
                  title=f"approved in #1: {old.door_w:.0f} x {old.door_h:.0f} mm", size=9)
    _panel([tmp / "old.png", DOCS / "front_elevation.png"],
           ["approved in #1 (4.5 mm top/bottom gap)", "current (2 mm gap all round, #7)"],
           DOCS / "front_elevation_comparison.png", size=(18, 9))

    asm = M.assembly(P)
    asm.pop("ref_kallax_cell")
    x0, x1, _, _ = M.ledge_pockets(P)[0]
    sec = _crop(asm, Pos((x0 + x1) / 2, 20, -P.cell_h / 2 + 20) * Box(4, 50, 40))
    render_meshes(sec, tmp, "section", ["side"], size=6)
    corner = _crop(asm, Pos(-P.cell_w / 2 + 30, 25, -P.cell_h / 2 + 30) * Box(60, 70, 60))
    render_meshes(corner, tmp, "corner", ["iso_r"], size=6)
    render_meshes({"b": to_trimesh(M.ledge_holder(P), 0.05, 0.1)}, tmp, "hb", ["iso_r"], 5)
    render_meshes({"t": to_trimesh(M.ledge_holder(P, True), 0.05, 0.1)}, tmp, "ht",
                  ["iso_lo"], 5)
    _panel([tmp / "section_side.png", tmp / "corner_iso_r.png", tmp / "hb_iso_r.png",
            tmp / "ht_iso_lo.png"],
           ["section through a bottom ledge (door front at left)", "bottom-left corner",
            "bottom holder: ledge + magnet", "top holder: magnet"],
           DOCS / "holders.png", size=(22, 6))

    door = {k: to_trimesh(v, 0.1, 0.2) for k, v in M.assembly(P).items()
            if k.startswith("front_")}
    render_meshes(door, tmp, "door", ["oblique"], size=11)
    x, y, _ = M.layout(P).rose
    rose = {k: to_trimesh(v & (Pos(x, 0, y + M.mount(P).door_z) * Box(80, 100, 80)),
                          0.05, 0.1)
            for k, v in M.assembly(P).items() if k == "front_rose"}
    render_meshes(rose, tmp, "rose", ["oblique"], size=7)
    render_model("kallax_gothic_door", tmp, ["front", "iso", "top", "right", "iso_back",
                                             "back"])
    _panel([tmp / "door_oblique.png", tmp / "rose_oblique.png", tmp / "section_side.png",
            tmp / "kallax_gothic_door" / "kallax_gothic_door.png"],
           ["front: 4 quarters + rose piece", "rose hub boss = grip", "hidden ledge",
            "assembly in the KALLAX cell"],
           DOCS / "preview.png", ratios=[0.9, 0.55, 0.55, 1.4], size=(24, 8))


if __name__ == "__main__":
    main()
