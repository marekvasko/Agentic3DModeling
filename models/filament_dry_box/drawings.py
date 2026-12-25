"""Section drawings and renders of the dry box -> ``docs/sections.png``,
``docs/cartridge.png``, ``docs/cartridge_renders.png``.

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
       "bearing": "#c9c9c9", "spool": "#d7a3a3", "cord": "#f2d0e0",
       "cartridge": "#6d9dc5", "cartridge_lid": "#e9c46a"}


def _radial_plane(x: float, y: float, ang: float) -> Plane:
    """Plane through (x, y) holding the Z axis: local x = direction ``ang``, local y = Z."""
    a = math.radians(ang)
    return Plane(origin=(x, y, 0), x_dir=(math.cos(a), math.sin(a), 0),
                 z_dir=(math.sin(a), -math.cos(a), 0))


def _cut(ax, shapes: dict, plane: Plane) -> None:
    for name, shape in shapes.items():
        col = COL.get(name) or COL[name.split("_")[0] if not name.startswith("ref_") else name.split("_")[1]]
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
    plane = _radial_plane(site.position.X, site.position.Y, site.orientation.Z)
    fig, axes = plt.subplots(1, 3, figsize=(17, 8.5), dpi=150,
                             gridspec_kw={"width_ratios": [1.0, 1.25, 1.0]})

    # ---------------------------------------------------------------- A latch
    ax = axes[0]
    _cut(ax, {"tub": pl["tub"], "cover": pl["cover"], "clip": pl[f"clip_{i}"]}, plane)
    _cord(ax, p)
    z0, zc = p.z_hook, p.z_cover + p.cover_t
    ns = p.catch_proud + p.clip_play
    nc = -p.wall + p.notch_off
    _frame(ax, (-16, 21), (z0 - 18, zc + 12), "A  latch: clip, catch, cover edge (cut at a latch)",
           "mm from the tub's outer wall  (inside of the box  <-  ->  outside)")
    _note(ax, "tub wall", (-p.wall / 2, z0 + 20), (-15.5, z0 + 20))
    _note(ax, "cover", (-9, p.z_cover + p.cover_t / 2), (-15.5, zc + 3.5))
    from matplotlib.patches import Polygon as MplPolygon

    z1 = z0 + p.catch_t
    ax.add_patch(MplPolygon([(0, z0 - p.catch_proud), (p.catch_proud, z0), (0, z0 + p.hook_rise)], closed=True,
                            fill=False, ec="#1d3557", ls="--", lw=1.0, zorder=6))
    _note(ax, "catch ledge, printed with the tub", (p.catch_proud / 2, z0 + p.catch_t / 2), (-15.5, z0 + 5.5))
    _note(ax, "wedge above the ledge, full width:\nbraces it against the clip's pull", (1.2, z1 + 2.5), (-15.5, z0 + 11))
    _note(ax, "dashed: 45° gusset ramps below the\nledge, one each side of the jaw (out of\nthis cut). They grow out of the wall,\nso the ledge is never printed in the air",
          (1.0, z0 - 2.2), (-15.5, z0 - 9.5))
    _note(ax, f"hook face rises {p.hook_rise} mm towards the\nwall: the lower jaw sits in an undercut",
          (2.6, M.hook_z(p, 2.6)), (11, z0 - 6.5), ha="left")
    _note(ax, f"nub ({p.nub_h} mm) clicks into a V-notch\nthat runs all round the cover's\nouter face, over the inner rib",
          (nc, zc - p.nub_h / 2), (-15.5, zc + 9))
    _note(ax, "wedge + rounded corner:\nthickest where the bending\nstress is highest", (ns + p.clip_t_top - 2.0, zc + p.clip_jaw_root - 2.0), (4, zc + 10), ha="left")
    _note(ax, "spine = the spring,\ntapers downwards", (ns + p.clip_t / 2, z0 + 10), (12.5, z0 + 10), ha="left")
    _note(ax, f"upper jaw presses the cover down:\n{p.clip_preload} mm preload, about {p.clip_force:.0f} N per clip",
          (0.5, zc + 1.5), (-15.5, z0 + 16))
    _note(ax, "fillet at the root of\nthe lower jaw", (ns - 0.7, z0 - p.clip_jaw_low - 0.7), (-15.5, z0 - 14.2))
    _note(ax, "pull tab: pull outwards\nto release", (ns + p.clip_t / 2, z0 - p.clip_jaw_low - p.clip_tab / 2), (11, z0 - 14), ha="left")
    _dim(ax, (ns + p.clip_t_top + 1.5, z0), (ns + p.clip_t_top + 1.5, zc), f"{p.clip_span:g}", off=(1.6, 0))
    _dim(ax, (ns, z0 + 2), (ns + p.clip_t, z0 + 2), f"{p.clip_t:g}", off=(0, 1.2))
    _dim(ax, (ns, zc - 3), (ns + p.clip_t_top - 0.3, zc - 3), f"{p.clip_t_top:g}", off=(0, -1.2))
    ax.text(-15.5, z0 - 17, "To fit: hook the lower jaw under the catch, then push the upper jaw over the\n"
            f"cover edge until the nub clicks into the notch (jaws open {p.clip_fit_opening:g} mm).", fontsize=6.5)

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


def draw_cartridge(p, out: Path) -> Path:
    """Silica gel cartridge: where it lies, and how the lid's spin lock works."""
    from matplotlib.patches import Polygon as MplPolygon
    from matplotlib.patches import Rectangle

    pl, ref = M.placed(p), M.reference(p)
    zc = p.back_t
    z_top = zc + p.cart_len
    plane = _radial_plane(0, 0, M.lug_angles(p)[0])     # through the spool axis and one lug
    shapes = {"tub": pl["tub"], "cover": pl["cover"], "ref_spool": ref["ref_spool"],
              "cartridge": pl["cartridge"], "cartridge_lid": pl["cartridge_lid"]}
    r, ri = p.cart_od / 2, p.cart_od / 2 - p.cart_wall
    fig, axes = plt.subplots(1, 4, figsize=(22, 8), dpi=150, gridspec_kw={"width_ratios": [1.15, 1.0, 1.0, 1.1]})

    # ---------------------------------------------------------------- D in the hub
    ax = axes[0]
    _cut(ax, shapes, plane)
    _frame(ax, (-58, 62), (-5, p.z_cover + p.cover_t + 9),
           "D  cartridge in the spool hub (cut along the spool axis)", "mm from the spool axis")
    zm = p.back_t + p.depth / 2
    _note(ax, "cartridge body:\nperforated cup, filled\nthrough the open end", (-r + 0.5, zm - 8), (-18, zm - 12), ha="left")
    _note(ax, "lid (spin lock, see E, F)", (5, z_top - 0.6), (-57, p.z_cover + 6))
    _note(ax, "spool hub", (p.spool_bore / 2 + 6, zm), (38, zm + 6), ha="left")
    _note(ax, "spool hub", (-p.spool_bore / 2 - 8, zm), (-56, zm + 6))
    _note(ax, f"fixed to the back face, on the\nspool axis; the {p.spool_bore:g} mm hub\nturns round it without touching",
          (-r, zm + 14), (-18, zm + 12), ha="left")
    _note(ax, f"{p.cart_play:g} mm of air\nall round", (r + p.cart_play / 2, zm - 4), (-18, zm - 2), ha="left")
    _note(ax, "mount ring on the back\nface (spin lock, see G)", (r + 1.0, zc + 2), (-18, zc + 11), ha="left")
    _note(ax, "back face of the tub", (30, p.back_t / 2), (36, 12), ha="left")
    _note(ax, "cover", (40, p.z_cover + p.cover_t / 2), (36, p.z_cover + 6), ha="left")
    _dim(ax, (-r, zc + 16), (r, zc + 16), f"{p.cart_od:g}", off=(-6, 1.8))
    _dim(ax, (8, zc), (8, z_top), f"{p.cart_len:g}", off=(2.5, 8))
    ax.text(-57, -3.6, f"Holds about {M.silica_capacity_g(p):.0f} g of gel. Gap between lid and cover: "
            f"{p.cart_end_play:g} mm.", fontsize=6.5)

    # ---------------------------------------------------------------- E lug zoom
    ax = axes[1]
    _cut(ax, {"cartridge": pl["cartridge"], "cartridge_lid": pl["cartridge_lid"]}, plane)
    zl1 = z_top - p.cart_wall - p.lug_top               # flat side of the lug (towards the rim)
    zl0 = zl1 - p.lug_h
    _frame(ax, (ri - 6.5, r + 3.5), (z_top - 11.5, z_top + 1.6),
           "E  lid locked: cut through one of the 3 lugs", "mm from the cartridge axis")
    _note(ax, "lid disc sits on\nthe body's rim", (ri - 3, z_top - p.cart_wall / 2), (ri - 6.2, z_top + 1.0))
    _note(ax, "body wall", (ri + p.cart_wall / 2, z_top - 10), (r + 0.6, z_top - 10.6), ha="left")
    _note(ax, f"lug on the body's inner wall\n({p.lug_r:g} mm proud, {p.lug_w:g} mm wide)",
          (ri - p.lug_r / 2, (zl0 + zl1) / 2), (r + 0.4, zl1 + 0.1), ha="left")
    _note(ax, "45° cone under the lug:\nprints without support and is\nthe face that holds the lid",
          (ri - 0.45, zl0 - 0.55), (r + 0.4, zl0 - 2.2), ha="left")
    _note(ax, "roof of the groove sits behind\nthe lug: the lid cannot be\npulled off",
          (ri - 0.7, zl0 - 2.0), (ri - 6.2, zl0 - 5.2))
    _note(ax, f"lid's plug ring, {p.lid_ring_t:g} mm thick.\nThe J-slot is a blind groove:\nbehind it the ring is a closed\nband over the full height",
          (ri - 2.2, (zl0 + zl1) / 2), (ri - 6.2, zl1 - 1.6))
    ax.text(ri - 6.2, z_top - 11.2, f"Axial play of the locked lid: {p.slot_play:g} mm.", fontsize=6.5)

    # ---------------------------------------------------------------- G mount zoom
    ax = axes[2]
    _cut(ax, {"tub": pl["tub"], "cartridge": pl["cartridge"]}, plane)
    _frame(ax, (ri - 6.5, r + 5.5), (-1.0, zc + 9.6),
           "G  cartridge locked on the back face: cut through a foot lug", "mm from the spool axis")
    _note(ax, "back face of the tub", (ri - 3, p.back_t / 2), (ri - 6.2, -0.6))
    _note(ax, "cartridge floor", (ri - 3, zc + p.cart_wall / 2), (ri - 6.2, zc + 2.6))
    _note(ax, "cartridge wall", (ri + p.cart_wall / 2, zc + 8), (ri - 6.2, zc + 8.6))
    _note(ax, f"foot lug on the cartridge\n({p.lug_r:g} mm proud), cone on top", (r + p.lug_r / 2, zc + p.lug_h / 2), (ri - 6.2, zc + 5.2))
    _note(ax, "mount ring, printed with\nthe tub: blind J-groove on\nits inside, closed band outside", (r + 1.3, zc + p.mount_h - 0.5), (r + 1.4, zc + 7.6), ha="left")
    ax.text(ri - 6.2, zc + 9.1, "Same J-slot as the lid (F): lower the cartridge in, turn it clockwise until it clicks.", fontsize=6.5)

    # ---------------------------------------------------------------- F unrolled slot
    ax = axes[3]
    g = M.groove_layout(p)
    # drawn as seen from inside the ring, so the lug moves left to right into the lock
    lay = {"entry_lo": -g["entry_hi"], "entry_hi": -g["entry_lo"], "det_lo": -g["det_hi"],
           "det_hi": -g["det_lo"], "leg_hi": -g["leg_lo"], "z_floor": g["z_floor"], "z_roof": g["z_roof"]}
    k = math.radians(1.0) * p.lid_r                     # mm of ring circumference per degree
    half = p._deg(p.lug_w) / 2
    x0, x1 = (lay["entry_lo"] - 8) * k, (lay["leg_hi"] + 8) * k
    hgt = p.lid_plug_h
    roof_edge = lay["z_roof"] + p.lug_r + p.lid_fit / 2   # roof height at the ring's outer face
    ax.add_patch(Rectangle((x0, 0), x1 - x0, hgt, fc=COL["cartridge_lid"], ec="black", lw=0.6))
    ax.add_patch(Rectangle((x0, -p.cart_wall), x1 - x0, p.cart_wall, fc=COL["cartridge_lid"], ec="black", lw=0.6))
    slot = [(lay["entry_lo"] * k, hgt), (lay["entry_lo"] * k, lay["z_floor"]), (lay["det_lo"] * k, lay["z_floor"]),
            (lay["det_lo"] * k, lay["z_floor"] + p.detent_h), (lay["det_hi"] * k, lay["z_floor"] + p.detent_h),
            (lay["det_hi"] * k, lay["z_floor"]), (lay["leg_hi"] * k, lay["z_floor"]), (lay["leg_hi"] * k, roof_edge),
            (lay["entry_hi"] * k, roof_edge), (lay["entry_hi"] * k, hgt)]
    ax.add_patch(MplPolygon(slot, closed=True, fc="white", ec="black", lw=0.6))

    def lug(centre_deg: float, z: float, **kw) -> None:
        pts = [((centre_deg - half) * k, z), ((centre_deg + half) * k, z), ((centre_deg + half) * k, z + p.lug_h),
               ((centre_deg - half) * k, z + p.lug_h)]
        ax.add_patch(MplPolygon(pts, closed=True, **kw))

    lug(0, p.lug_top, fc=COL["cartridge"], ec="black", lw=0.6)
    lug(-p.lock_angle, p.lug_top, fill=False, ec=COL["cartridge"], ls="--", lw=1.0)
    lug(-p.lock_angle, hgt + 1.2, fill=False, ec=COL["cartridge"], ls="--", lw=1.0)
    ec = -p.lock_angle * k
    ax.annotate("", xy=(ec, p.lug_top + p.lug_h + 0.3), xytext=(ec, hgt + 1.1),
                arrowprops={"arrowstyle": "->", "lw": 1.0, "color": "#b00020"})
    ax.annotate("", xy=(-half * k - 0.2, p.lug_top + p.lug_h / 2), xytext=(ec + half * k + 0.2, p.lug_top + p.lug_h / 2),
                arrowprops={"arrowstyle": "->", "lw": 1.0, "color": "#b00020"})
    ax.text(ec + 0.4, hgt + 3.4, "1  drop in", fontsize=7, color="#b00020", ha="center")
    ax.text((ec + 0) / 2, p.lug_top + p.lug_h + 0.45, f"2  turn {p.lock_angle:.0f}°", fontsize=7, color="#b00020", ha="center")
    _frame(ax, (x0, x1), (-p.cart_wall - 2.6, hgt + 4.4), "F  the J-groove (lid ring and mount ring), unrolled, lug shown moving",
           "mm along the ring's circumference")
    _note(ax, "lug, locked", (0.5, p.lug_top + 0.4), (x1 - 5.6, -2.0), ha="left")
    _note(ax, f"detent bump ({p.detent_h:g} mm):\nthe lug clicks over it", ((lay["det_lo"] + lay["det_hi"]) / 2 * k, lay["z_floor"] + 0.2), (x0 + 0.3, -2.0))
    _note(ax, "roof: holds the lid on", (lay["leg_hi"] * k - 3.0, roof_edge + 0.5), (x1 - 6.5, hgt + 2.6), ha="left")
    ax.text((x0 + x1) / 2, -p.cart_wall - 2.2, "White = groove (blind, about 1.3 mm deep); the ring is solid behind it.",
            fontsize=6.5, ha="center")
    _note(ax, "entry slot,\nopen to the edge", (lay["entry_lo"] * k + 0.6, hgt - 0.8), (x0 + 0.3, hgt + 2.6))
    ax.text(x0 + 0.3, -p.cart_wall / 2, "lid disc", fontsize=6.5, va="center")
    ax.text(x0 + 0.3, hgt - 0.45, "plug ring", fontsize=6.5, va="center")

    fig.suptitle("filament_dry_box - silica gel cartridge (lid at the top)", fontsize=10)
    fig.tight_layout()
    DOCS.mkdir(exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def _render(ax, shapes: dict, elev: float, azim: float, title: str, tol: float = 0.02) -> None:
    """Shaded 3D view of ``{colour key: shape}`` (same shading as tools.render)."""
    import numpy as np
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    from tools.mesh import to_trimesh
    from tools.render import _shade

    meshes = {k: to_trimesh(v, tol, 0.08) for k, v in shapes.items()}
    tris = np.vstack([m.vertices[m.faces] for m in meshes.values()])
    cols = np.vstack([_shade(m, COL.get(k) or COL[k.split("_")[0]]) for k, m in meshes.items()])
    pc = Poly3DCollection(tris, linewidths=0)
    pc.set_facecolor(np.hstack([cols, np.ones((len(cols), 1))]))
    ax.add_collection3d(pc)
    allv = tris.reshape(-1, 3)
    lo, hi = allv.min(0), allv.max(0)
    ctr, span = (lo + hi) / 2, (hi - lo).max() / 2 * 0.8
    for i, setlim in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
        setlim(ctr[i] - span, ctr[i] + span)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev, azim)
    ax.set_proj_type("ortho")
    ax.set_axis_off()
    ax.set_title(title, fontsize=9)


def draw_renders(p, out: Path) -> Path:
    """Renders of the cartridge, its lid and the mount ring on the tub's back face."""
    from build123d import Box, Pos, Rot

    b = M.build(p)
    pl = M.placed(p)
    tub = pl["tub"]
    cart, lid = b["cartridge"], b["cartridge_lid"]
    ro = p.cart_od / 2 + p.mount_ring_t + 6
    patch = tub & Pos(0, 0, p.back_t + p.mount_h / 2) * Box(2 * ro, 2 * ro, p.mount_h + 2 * p.back_t + 1)
    back_half = Pos(0, 100, 0) * Box(400, 200, 400)          # keeps y > 0: cut along the axis
    fig = plt.figure(figsize=(18, 11.5), dpi=140)
    ax = [fig.add_subplot(2, 3, i + 1, projection="3d") for i in range(6)]
    _render(ax[0], {"cartridge": cart}, 28, -60,
            "1  cartridge body, open end up: 3 lugs inside the rim hold the lid")
    _render(ax[1], {"cartridge": Rot(180, 0, 0) * cart}, 28, -60,
            "2  cartridge body upside down: 3 foot lugs clip into the mount ring")
    _render(ax[2], {"cartridge_lid": lid}, 38, -60,
            "3  lid, inner side up: thick plug ring with 3 blind J-grooves")
    _render(ax[3], {"tub": patch & back_half}, 40, -78,
            "4  mount ring on the tub's back face, near half cut away to show the J-grooves")
    _render(ax[4], {"tub": patch & back_half, "cartridge": pl["cartridge"] & back_half
                    & Pos(0, 0, p.back_t + 9) * Box(200, 200, 18)}, 22, -78,
            "5  cut-away: cartridge foot locked in the mount ring")
    _render(ax[5], {"tub": patch & back_half, "cartridge": pl["cartridge"] & back_half,
                    "cartridge_lid": pl["cartridge_lid"] & back_half}, 18, -78,
            "6  cut-away: cartridge and lid on the back face", tol=0.04)
    fig.suptitle("filament_dry_box - silica gel cartridge, lid and mount", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def draw_catch(p, out: Path) -> Path:
    """Renders of one latch catch on the tub wall, as printed (back face / bed is down)."""
    from build123d import Box, Pos, Rot

    pl = M.placed(p)
    i = 2                                           # a latch with nothing else nearby
    site = M.latch_sites(p)[i]
    x, y, ang = site.position.X, site.position.Y, site.orientation.Z
    zc = p.z_hook
    # bring the latch to the origin with the wall normal along -Y (towards the viewer)
    def local(shape):
        return Rot(0, 0, -90 - ang) * Pos(-x, -y, -zc) * shape

    box = Pos(0, -2, 6) * Box(34, 26, 44)
    tub = local(pl["tub"]) & box
    clip = local(pl[f"clip_{i}"])
    cover = local(pl["cover"]) & Pos(0, -2, 20) * Box(34, 26, 30)
    fig = plt.figure(figsize=(18, 6.5), dpi=140)
    ax = [fig.add_subplot(1, 3, k + 1, projection="3d") for k in range(3)]
    _render(ax[0], {"tub": tub}, 12, -62, "catch seen from the side: wedge above, gusset ramps below the ledge")
    _render(ax[1], {"tub": tub}, -28, -70, "seen from below (from the bed side): two ramps, the hook face bridges between them")
    _render(ax[2], {"tub": tub, "cover": cover, "clip": clip}, 12, -62, "with cover and clip fitted")
    fig.suptitle("filament_dry_box - latch catch on the tub wall (print direction: bottom to top)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    print(draw_sections(M.Params(), DOCS / "sections.png"))
    print(draw_cartridge(M.Params(), DOCS / "cartridge.png"))
    print(draw_renders(M.Params(), DOCS / "cartridge_renders.png"))
    print(draw_catch(M.Params(), DOCS / "catch.png"))


if __name__ == "__main__":
    main()
