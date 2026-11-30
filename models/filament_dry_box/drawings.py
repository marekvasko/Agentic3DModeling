"""Section drawings of the dry box -> ``docs/sections.png``.

    uv run python -m models.filament_dry_box.drawings

All three panels are real cuts through the assembled model (``section_2d``), only the
sponge cord is drawn in (it is bought, not modelled). Horizontal axis: distance from the
tub's outer wall (A, B) or from the roller axis (C); vertical axis: tub Z = depth,
cover at the top.
"""
from __future__ import annotations

import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from build123d import Plane
from matplotlib.patches import Circle, Ellipse, PathPatch

from tools.registry import load_model
from tools.sketch import _face_path, section_2d

M = load_model("filament_dry_box")
DOCS = Path(__file__).parent / "docs"
COL = {"tub": "#8d99ae", "cover": "#e9a15b", "clip": "#5a9367", "roller": "#7fb7be",
       "bearing": "#c9c9c9", "spool": "#d7a3a3", "cord": "#f2d0e0"}


def _radial_plane(x: float, y: float, ang: float) -> Plane:
    """Plane through (x, y) holding the Z axis: local x = direction ``ang``, local y = Z."""
    a = math.radians(ang)
    return Plane(origin=(x, y, 0), x_dir=(math.cos(a), math.sin(a), 0),
                 z_dir=(math.sin(a), -math.cos(a), 0))


def _cut(ax, shapes: dict, plane: Plane) -> None:
    for name, shape in shapes.items():
        col = COL[name.split("_")[0] if not name.startswith("ref_") else name.split("_")[1]]
        for f in section_2d(shape, plane).faces():
            ax.add_patch(PathPatch(_face_path(f), fc=col, ec="black", lw=0.5))


def _note(ax, text: str, xy, xytext, **kw) -> None:
    ax.annotate(text, xy=xy, xytext=xytext, fontsize=7, va="center",
                arrowprops={"arrowstyle": "-", "lw": 0.6, "color": "#333333"}, **kw)


def _dim(ax, a, b, text: str, off=(0.0, 0.0)) -> None:
    ax.annotate("", xy=a, xytext=b, arrowprops={"arrowstyle": "<->", "lw": 0.7, "color": "#b00020"})
    ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, fontsize=6.5,
            color="#b00020", ha="center", va="center",
            bbox={"fc": "white", "ec": "none", "pad": 0.6, "alpha": 0.85})


def _frame(ax, xlim, ylim, title: str, xlabel: str) -> None:
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, alpha=0.4)
    ax.tick_params(labelsize=6)
    ax.set_title(title, fontsize=8.5)
    ax.set_xlabel(xlabel, fontsize=7)


def _cord(ax, p, squeezed: bool = True) -> None:
    n_mid = -p.wall / 2
    w = p.wall + 2 * p.groove_play
    h = p.cord_d - p.cord_squeeze
    if squeezed:
        ax.add_patch(Ellipse((n_mid, p.z_rim + h / 2), w - 0.1, h, fc=COL["cord"], ec="#a03060", lw=0.8))
    ax.add_patch(Circle((n_mid, p.z_cover - p.cord_d / 2), p.cord_d / 2, fill=False,
                        ec="#a03060", ls="--", lw=0.7))


def draw_sections(p, out: Path) -> Path:
    pl, ref = M.placed(p), M.reference(p)
    i = 1                                            # latch on the round top, at 65 deg
    site = M.latch_sites(p)[i]
    plane = _radial_plane(*site)
    fig, axes = plt.subplots(1, 3, figsize=(17, 8.5), dpi=150,
                             gridspec_kw={"width_ratios": [1.0, 1.25, 1.0]})

    # ---------------------------------------------------------------- A latch
    ax = axes[0]
    _cut(ax, {"tub": pl["tub"], "cover": pl["cover"], "clip": pl[f"clip_{i}"]}, plane)
    _cord(ax, p)
    z0, zc = p.z_hook, p.z_cover + p.cover_t
    ns = p.catch_proud + p.clip_play
    _frame(ax, (-14, 17), (z0 - 16, zc + 7), "A  latch: clip, catch, cover edge (cut at a latch)",
           "mm from the tub's outer wall  (inside of the box  <-  ->  outside)")
    _note(ax, "tub wall", (-p.wall / 2, z0 - 10), (-13, z0 - 10))
    _note(ax, "cover", (-8, p.z_cover + p.cover_t / 2), (-13, zc + 4))
    _note(ax, "catch: ledge on two gussets,\nprinted with the tub", (p.catch_proud / 2, z0 + p.catch_t / 2), (-13.5, z0 + 8))
    _note(ax, f"hook face rises {p.hook_rise} mm towards the\nwall: the jaw sits in an undercut\nand cannot slide off by itself",
          (1.5, M.hook_z(p, 1.5)), (-13.5, z0 - 3.5))
    _note(ax, "clip (separate part)\nspine = the spring", (ns + p.clip_t / 2, z0 + 9), (9.5, z0 + 9), ha="left")
    _note(ax, f"upper jaw presses the cover\ndown: {p.clip_preload} mm preload,\nabout {p.clip_force:.0f} N per clip",
          (0.5, zc + p.clip_jaw_t / 2), (3, zc + 5.5), ha="left")
    _note(ax, "pull tab: pull outwards\nto release", (ns + p.clip_t / 2, z0 - p.clip_jaw_t - p.clip_tab / 2), (9.5, z0 - 12), ha="left")
    _dim(ax, (ns + p.clip_t + 1.5, z0), (ns + p.clip_t + 1.5, zc), f"{p.clip_span:g}", off=(1.6, 5))
    _dim(ax, (ns, z0 + 15), (ns + p.clip_t, z0 + 15), f"{p.clip_t:g}", off=(0, 1.2))
    _dim(ax, (0, z0 + p.catch_t + 1.0), (p.catch_proud, z0 + p.catch_t + 1.0), f"{p.catch_proud:g}", off=(-1.0, 1.2))
    ax.text(-13.5, z0 - 14.5, "To fit: hook the lower jaw under the catch, then push the upper jaw\n"
            "over the cover edge (45° lead-in). The jaws open by "
            f"{p.clip_preload + p.hook_rise:g} mm.", fontsize=6.5)

    # ---------------------------------------------------------------- B groove
    ax = axes[1]
    _cut(ax, {"tub": pl["tub"], "cover": pl["cover"]}, plane)
    _cord(ax, p)
    gw = p.wall + 2 * p.groove_play
    zr, zi, zb = p.z_rim, p.z_cover, p.z_cover - p.groove_depth
    n_in, n_out = -p.wall - p.groove_play, p.groove_play
    _frame(ax, (-6.2, 4.6), (zr - 4.2, zi + 2.6), "B  seal: sponge cord in the cover groove, tub rim as the tongue",
           "mm from the tub's outer wall  (inside of the box  <-  ->  outside)")
    _note(ax, "tub wall = tongue", (-p.wall / 2, zr - 3), (-6, zr - 3.6))
    _note(ax, "cover plate", (-4.5, zi + p.cover_t / 2), (-6, zi + 2.0))
    _note(ax, "inner rib", (n_in - p.rib_t / 2, zb + 1.2), (-6, zb - 0.8))
    _note(ax, "outer rib", (n_out + p.rib_t / 2, zb + 1.2), (2.7, zb - 0.8), ha="left")
    _note(ax, f"cord squeezed\n(closed, {p.cord_squeeze / p.cord_d:.0%})", (-p.wall / 2, zr + 1.0), (2.4, zr + 1.2), ha="left")
    _note(ax, f"cord as bought,\n{p.cord_d:g} mm round (dashed)", (-p.wall / 2 + 1.0, zi - 0.25), (2.4, zi + 2.0), ha="left")
    _dim(ax, (n_in, zb - 0.5), (n_out, zb - 0.5), f"groove {gw:g}", off=(0, -0.35))
    _dim(ax, (-p.wall, zr - 1.6), (0, zr - 1.6), f"wall {p.wall:g}", off=(0, -0.35))
    _dim(ax, (n_out + p.rib_t + 0.7, zb), (n_out + p.rib_t + 0.7, zi), f"{p.groove_depth:g}", off=(0.45, 0))
    _dim(ax, (n_in - p.rib_t - 0.7, zr), (n_in - p.rib_t - 0.7, zi), f"{zi - zr:g}", off=(-0.5, 0))
    _dim(ax, (n_in - p.rib_t - 2.0, zb), (n_in - p.rib_t - 2.0, zr), f"{zr - zb:g}", off=(-0.5, 0))
    _dim(ax, (0, zb + 0.5), (n_out, zb + 0.5), f"{p.groove_play:g}", off=(0, 0.35))
    ax.text(-6.0, zr - 4.0, f"The rim enters the groove {zr - zb:g} mm (locates the cover) and squeezes the "
            f"{p.cord_d:g} mm cord to {zi - zr:g} mm.", fontsize=6.5)

    # ---------------------------------------------------------------- C roller
    ax = axes[2]
    bx, by = p.bearing_xy
    hub = math.degrees(math.atan2(-by, -bx))            # local +x points at the spool hub
    shapes = {"tub": pl["tub"], "cover": pl["cover"], "roller": pl["roller_r"],
              "ref_bearing_a": ref["ref_bearing_back_r"], "ref_bearing_b": ref["ref_bearing_front_r"],
              "ref_spool": ref["ref_spool"]}
    _cut(ax, shapes, _radial_plane(bx, by, hub))
    ro = p.roller_od / 2
    _frame(ax, (-ro - 9, ro + 16), (-4, p.z_cover + p.cover_t + 4),
           f"C  roller on its axle (spool_w = {p.spool_w:g})", "mm from the roller axis  (wall  <-  ->  spool hub)")
    zm = p.back_t + p.depth / 2
    _note(ax, "axle, printed\nwith the tub", (0, zm), (-ro - 8.5, zm + 6))
    _note(ax, "roller tube", (ro - 0.6, zm - 8), (-ro - 8.5, zm - 12))
    _note(ax, "608 bearing", (7, p.z_bearing_back + 3.5), (-ro - 8.5, p.z_bearing_back + 9))
    _note(ax, "608 bearing", (7, p.z_bearing_front + 3.5), (-ro - 8.5, p.z_bearing_front - 5))
    _note(ax, "cover socket\nsteadies the axle tip", (4.9, p.z_cover - 2), (-ro - 8.5, p.z_cover + 3.5))
    _note(ax, "spool flange\nrests on the roller", (ro + 3, p.back_t + p.pad_ax + 2), (ro + 4, p.back_t + 14), ha="left")
    _note(ax, "spool flange", (ro + 3, p.z_cover - p.pad_ax - 2), (ro + 4, p.z_cover - 12), ha="left")
    _dim(ax, (ro + 12, p.back_t), (ro + 12, p.z_cover), f"depth {p.depth:g}\n= spool_w + {2 * p.pad_ax:g}", off=(0, 0))

    fig.suptitle("filament_dry_box - sections (tub Z upwards, cover at the top)", fontsize=10)
    fig.tight_layout()
    DOCS.mkdir(exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    print(draw_sections(M.Params(), DOCS / "sections.png"))


if __name__ == "__main__":
    main()
