"""Layout and section drawings of the room sensor -> ``docs/layout.png``, ``docs/sections.png``.

    uv run python -m models.room_sensor.drawings

``layout.png``  front view: where every module sits on the perfboard (hole columns /
                rows numbered as on the stock board), cavity, battery pocket, window.
``sections.png`` cuts through the assembled case in the case frame (Z = depth).
``exploded.png`` assembly order, front to the left.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from build123d import Plane
from matplotlib.patches import Circle, PathPatch, Rectangle
from matplotlib.path import Path as MplPath

from tools.registry import load_model
from tools.sketch import section_2d

M = load_model("room_sensor")
DOCS = Path(__file__).parent / "docs"
COL = {"base": "#8d99ae", "carrier": "#e9c46a", "cover": "#2a9d8f", "board": "#2f6f4f",
       "xiao": "#577590", "radar": "#f3722c", "display": "#43aa8b", "bme280": "#9b5de5",
       "battery": "#cfcfcf", "antenna": "#b08968", "battery_header": "#e63946"}


def draw_layout(p, out: Path) -> Path:
    L = M.layout(p)
    pb = p.parts.board
    fig, ax = plt.subplots(figsize=(7, 9), dpi=150)
    ax.add_patch(Rectangle((L.ox0, 0), L.width, L.height, fc="#eef0f4", ec="black", lw=1.2))
    ax.add_patch(Rectangle((L.x_lo, L.ym0), L.x_hi - L.x_lo, L.ym1 - L.ym0, fc="white",
                           ec="#555555", lw=0.8))
    ax.add_patch(Rectangle((L.x_lo, L.y_bay0), L.x_hi - L.x_lo, L.y_bay1 - L.y_bay0,
                           fc="#f6efff", ec="#555555", lw=0.8))
    ax.add_patch(Rectangle((L.px0, L.py0), L.px1 - L.px0, L.py1 - L.py0, fill=False,
                           ec="#999999", ls="--", lw=0.8))
    ax.text(L.px1 - 0.5, L.py0 + 0.6, "battery pocket (behind)", fontsize=6, ha="right",
            color="#777777")
    bx0 = L.board_x - pb.w / 2
    ax.add_patch(Rectangle((bx0, L.by0), pb.w, L.by1 - L.by0, fc=COL["board"], alpha=0.35,
                           ec=COL["board"], lw=1.0))
    used = {(round(x, 2), round(y, 2)) for m in (L.xiao, L.radar, L.display)
            for x, y in m.pins()}
    for c in range(pb.cols):
        for r in range(max(p.snap_top_row, 0), min(p.snap_bottom_row, pb.rows - 1) + 1):
            x, y = pb.hole_xy(c, r)
            x, y = x + L.board_x, y + L.board_y
            hit = (round(x, 2), round(y, 2)) in used
            ax.add_patch(Circle((x, y), 0.55 if hit else 0.35, fc="#d00000" if hit else "white",
                                ec="#333333", lw=0.3, zorder=5))
            if c == pb.cols - 1:
                ax.text(bx0 + pb.w + 0.4, y, f"r{r}", fontsize=4.5, va="center")
            if r == min(p.snap_bottom_row, pb.rows - 1):
                ax.text(x, L.by0 - 1.2, f"{c}", fontsize=4.5, ha="center")
    for name, m in (("xiao", L.xiao), ("radar", L.radar), ("display", L.display)):
        ax.add_patch(Rectangle((m.x0, m.y0), m.x1 - m.x0, m.y1 - m.y0, fc=COL[name], alpha=0.45,
                               ec=COL[name], lw=1.2))
        ax.text(m.x, m.y0 + 1.0 if name != "display" else m.y1 - 0.6,
                f"{m.c.name} {m.x1 - m.x0:.1f} x {m.y1 - m.y0:.1f}", fontsize=6, ha="center",
                va="bottom" if name != "display" else "top", zorder=6)
    for m, names in ((L.radar, ("OT2", "RX", "OT1", "GND", "3V3")),
                     (L.display, ("GND", "VCC", "SCK", "SDA", "RES", "DC", "BLK"))):
        for (x, y), nm in zip(m.pins(), names):
            side = m is L.display
            ax.text(x + (1.0 if side else 0), y + (0 if side else -1.0), nm, fontsize=4.5,
                    color="#d00000", ha="left" if side else "center",
                    va="center" if side else "top", zorder=7,
                    bbox={"fc": "white", "ec": "none", "pad": 0.3, "alpha": 0.8})
    wx0, wx1, wy0, wy1 = M.window(p, L)
    ax.add_patch(Rectangle((wx0, wy0), wx1 - wx0, wy1 - wy0, fc="#101010", alpha=0.75))
    ax.text((wx0 + wx1) / 2, (wy0 + wy1) / 2, f"window\n{wx1 - wx0:.1f} x {wy1 - wy0:.1f}",
            color="white", fontsize=7, ha="center", va="center")
    ux0, ux1, _, _ = M.usb_opening(p, L)
    ax.add_patch(Rectangle((ux0, L.ym1), ux1 - ux0, p.wall, fc="#d00000", alpha=0.6))
    ax.text((ux0 + ux1) / 2, L.height + 0.8, "USB-C (XIAO 5V/GND/3V3 pin row on the right)",
            fontsize=6, ha="center")
    bm = p.parts.bme
    ax.add_patch(Rectangle((p.bme_x - bm.w / 2, L.bme_y - bm.t), bm.w, bm.t, fc=COL["bme280"]))
    ax.text(p.bme_x + bm.w / 2 + 1, L.bme_y - bm.t / 2,
            "BME280 edge-on, sensor facing the end-wall vents", fontsize=6, va="center")
    ay0, _, _, _ = M.antenna_zone(p, L)
    a = p.parts.antenna
    ax.add_patch(Rectangle((L.x_hi - 0.5, ay0 + p.antenna_fit), 0.5, a.l, fc=COL["antenna"],
                           zorder=8))
    fy, _ = M.antenna_feed(p, L)
    ax.add_patch(Rectangle((L.x_hi - a.t - a.feed_h, fy - a.feed_l / 2), a.feed_h, a.feed_l,
                           fc="#7a5c3a", zorder=8))
    ax.text(L.ox1 + 0.6, fy, "FPC antenna on the\nright wall, blob\n= coax feed", fontsize=5.5,
            va="center")
    j = p.parts.battery_header
    jb = M.components(p)["battery_header"].bounding_box()
    ax.add_patch(Rectangle((jb.min.X, jb.min.Y), j.l, jb.size.Y, fc=COL["battery_header"],
                           alpha=0.8, zorder=6))
    ax.add_patch(Rectangle((jb.min.X + j.l, jb.min.Y), j.plug_out, jb.size.Y, fc="#f4a3a8",
                           zorder=6))
    ax.text(jb.max.X + 0.8, L.jst_y, "JST-PH header, plug slides in from the right ->",
            fontsize=5.5, va="center", zorder=7)
    for x, y in M.jst_holes(p, L):
        ax.add_patch(Circle((x, y), 0.55, fc="#d00000", ec="#333333", lw=0.3, zorder=7))
    nx0, nx1, ny0, ny1 = M.lead_notch(p, L)
    ax.add_patch(Rectangle((nx0, ny0), nx1 - nx0, ny1 - ny0, fc="#e63946", alpha=0.35,
                           zorder=6))
    ax.text(L.ox1 + 0.6, (ny0 + ny1) / 2, "battery leads\ncome up here", fontsize=5.5,
            va="center")
    rx0, rx1, ry0, ry1 = M.rest_wall(p, L)
    ax.add_patch(Rectangle((rx0, ry0), rx1 - rx0, ry1 - ry0, fc=COL["carrier"], ec="black",
                           lw=0.4))
    ax.text((rx0 + rx1) / 2, (ry0 + ry1) / 2, "display rest", fontsize=5.5, ha="center",
            va="center")
    ax.annotate("", (L.ox0, -3), (L.ox1, -3), arrowprops={"arrowstyle": "<->", "lw": 0.8})
    ax.text(L.xc, -4.2, f"{L.width:.1f}", ha="center", va="top", fontsize=8)
    ax.annotate("", (L.ox0 - 3, 0), (L.ox0 - 3, L.height),
                arrowprops={"arrowstyle": "<->", "lw": 0.8})
    ax.text(L.ox0 - 4, L.height / 2, f"{L.height:.1f}", rotation=90, ha="right", va="center",
            fontsize=8)
    ax.set_xlim(L.ox0 - 9, L.ox1 + 12)
    ax.set_ylim(-8, L.height + 4)
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, alpha=0.4)
    ax.tick_params(labelsize=6)
    ax.set_title(f"room_sensor - front view layout (mm), depth {L.depth:.1f}\n"
                 f"red holes = solder the header pins here; board cut {pb.pitch:g} mm outside "
                 f"hole rows r{p.snap_top_row + 1} and r{p.snap_bottom_row - 1}", fontsize=8)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def _wire_pts(w) -> list[tuple[float, float]]:
    """Wire as a closed polyline; each edge is flipped as needed to continue the last."""
    pts: list[tuple[float, float]] = []
    for e in w.order_edges():
        n = 2 if e.geom_type.name == "LINE" else 12
        seg = [(v.X, v.Y) for v in (e.position_at(i / (n - 1)) for i in range(n))]
        if pts:
            d0 = (seg[0][0] - pts[-1][0]) ** 2 + (seg[0][1] - pts[-1][1]) ** 2
            d1 = (seg[-1][0] - pts[-1][0]) ** 2 + (seg[-1][1] - pts[-1][1]) ** 2
            if d1 < d0:
                seg.reverse()
        pts.extend(seg)
    edges = w.order_edges()
    k = 2 if edges[0].geom_type.name == "LINE" else 12
    if len(pts) > k:   # the first edge may itself have been the wrong way round
        (ax_, ay_), (bx_, by_), nxt = pts[0], pts[k - 1], pts[k]
        if (ax_ - nxt[0]) ** 2 + (ay_ - nxt[1]) ** 2 < (bx_ - nxt[0]) ** 2 + (by_ - nxt[1]) ** 2:
            pts[:k] = reversed(pts[:k])
    return pts


def _face_path(f) -> MplPath:
    verts, codes = [], []
    for w in [f.outer_wire(), *f.inner_wires()]:
        xy = _wire_pts(w)
        verts.extend([*xy, xy[0]])
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(xy) - 1) + [MplPath.CLOSEPOLY])
    return MplPath(verts, codes)


def _section(ax, shapes: dict, axis: str, at: float, title: str):
    plane = Plane.YZ.offset(at) if axis == "x" else Plane.XZ.offset(-at)
    lo, hi = [1e9, 1e9], [-1e9, -1e9]
    for name, shape in shapes.items():
        bb = shape.bounding_box()
        lo_, hi_ = (bb.min.X, bb.max.X) if axis == "x" else (bb.min.Y, bb.max.Y)
        if not lo_ + 1e-3 < at < hi_ - 1e-3:   # part not cut by this plane
            continue
        sk = section_2d(shape, plane)
        for f in sk.faces():
            ax.add_patch(PathPatch(_face_path(f), fc=COL[name], ec="black", lw=0.4,
                                   label=name))
        bb = sk.bounding_box()
        lo = [min(lo[0], bb.min.X), min(lo[1], bb.min.Y)]
        hi = [max(hi[0], bb.max.X), max(hi[1], bb.max.Y)]
    ax.set_xlim(lo[0] - 2, hi[0] + 2)
    ax.set_ylim(lo[1] - 2, hi[1] + 2)
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3, alpha=0.4)
    ax.tick_params(labelsize=6)
    ax.set_title(title, fontsize=8)


def draw_sections(p, out: Path) -> Path:
    L = M.layout(p)
    shapes = {"base": M.base(p), "carrier": M.carrier(p), "cover": M.cover(p),
              **M.components(p)}
    fig, axes = plt.subplots(2, 2, figsize=(13, 9), dpi=150)
    # Plane.YZ: local x = case Y, local y = case Z ; Plane.XZ: local x = X, local y = Z
    xa = L.jst_x + 3
    _section(axes[0, 0], shapes, "x", xa,
             f"A: lengthwise through XIAO and battery header (x = {xa:.1f}); front is up")
    nx0, _, _, _ = M.lead_notch(p, L)
    xb = (nx0 + L.px1) / 2
    _section(axes[0, 1], shapes, "x", xb,
             f"B: lengthwise through the battery-lead notch (x = {xb:.1f})")
    yb = L.bme_y - p.parts.bme.t / 2
    _section(axes[1, 0], shapes, "y", yb,
             f"C: across the sensor bay through the BME280 PCB (y = {yb:.1f})")
    fy, _ = M.antenna_feed(p, L)
    _section(axes[1, 1], shapes, "y", fy,
             f"D: across XIAO + radar through the antenna feed (y = {fy:.1f})")
    handles, labels = [], []
    for ax in axes.flat:
        for h, lab in zip(*ax.get_legend_handles_labels()):
            if lab not in labels:
                handles.append(h)
                labels.append(lab)
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), fontsize=7)
    fig.suptitle("room_sensor - sections (case frame: Z = 0 is the tape face)", fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def draw_exploded(p, out: Path) -> Path:
    """Exploded view along the assembly direction (everything goes in from the front)."""
    import shutil
    import tempfile

    from build123d import Pos

    from tools.mesh import to_trimesh
    from tools.render import render_meshes

    c = M.components(p)
    steps = [("base", M.base(p), 0), ("ref_battery", c["battery"], 22),
             ("ref_antenna", c["antenna"], 22), ("carrier", M.carrier(p), 40),
             ("ref_board", c["board"], 58), ("ref_bme280", c["bme280"], 58),
             ("ref_xiao", c["xiao"], 70), ("ref_radar", c["radar"], 70),
             ("ref_battery_header", c["battery_header"], 70),
             ("ref_display", c["display"], 70), ("cover", M.cover(p), 92)]
    meshes = {n: to_trimesh(M._to_wall(Pos(0, 0, dz) * part), 0.1, 0.3)
              for n, part, dz in steps}
    with tempfile.TemporaryDirectory() as d:
        render_meshes(meshes, Path(d), "exploded", ["iso", "right", "iso_back"], size=7.0)
        shutil.copy(Path(d) / "exploded.png", out)
    return out


def main() -> None:
    p = M.Params()
    DOCS.mkdir(exist_ok=True)
    print(draw_layout(p, DOCS / "layout.png"))
    print(draw_sections(p, DOCS / "sections.png"))
    print(draw_exploded(p, DOCS / "exploded.png"))


if __name__ == "__main__":
    main()
