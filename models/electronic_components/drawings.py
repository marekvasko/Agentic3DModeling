"""Dimensioned drawings of the reference components -> ``docs/<component>.png``.

    uv run python -m models.electronic_components.drawings

Each sheet shows the top view (parts side), the side view along Y and the table of
every dimension the 3D reference body is built from, so a calliper check of the real
part against the model is one glance.
"""
from __future__ import annotations

import dataclasses
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

from tools.registry import load_model

M = load_model("electronic_components")
DOCS = Path(__file__).parent / "docs"

PCB, PART, PIN, DIM = "#2f6f4f", "#9aa4b5", "#c9a227", "#b03030"


def _dim(ax, a, b, off, text=None, vertical=False):
    """Dimension line between a and b (data units), offset sideways by ``off``."""
    if vertical:
        x = off
        ax.annotate("", (x, a), (x, b), arrowprops={"arrowstyle": "<->", "color": DIM, "lw": 0.8})
        ax.text(x, (a + b) / 2, text or f"{abs(b - a):.2f}", color=DIM, fontsize=7,
                rotation=90, ha="right", va="center")
    else:
        y = off
        ax.annotate("", (a, y), (b, y), arrowprops={"arrowstyle": "<->", "color": DIM, "lw": 0.8})
        ax.text((a + b) / 2, y, text or f"{abs(b - a):.2f}", color=DIM, fontsize=7,
                ha="center", va="bottom")


def _table(ax, c):
    ax.axis("off")
    rows = []
    for f in dataclasses.fields(c):
        v = getattr(c, f.name)
        # cut_overshoot is a modelling aid, not a dimension of the bought part
        if f.name in ("name", "header", "cut_overshoot") or not isinstance(v, (int, float)):
            continue
        rows.append(f"{f.name:<24}{v:>8g}")
    src = M.SOURCES.get(c.name, "")
    ax.text(0, 1, "Params (mm)\n" + "\n".join(rows), family="monospace", fontsize=6.5,
            va="top", transform=ax.transAxes)
    ax.text(0, 0, "Source: " + textwrap.fill(src, 52), fontsize=6, va="bottom",
            transform=ax.transAxes, color="#444444")


def draw_module(c, out: Path) -> Path:
    fig, (top, side, tab) = plt.subplots(
        1, 3, figsize=(11, 5), dpi=150, gridspec_kw={"width_ratios": [3, 2, 2.2]})
    hd = c.header
    # ---- top view
    top.add_patch(FancyBboxPatch((-c.w / 2 + c.corner_r, -c.l / 2 + c.corner_r),
                                 c.w - 2 * c.corner_r, c.l - 2 * c.corner_r,
                                 boxstyle=f"round,pad={c.corner_r}", fc=PCB, ec="black", lw=0.8))
    blocks = list(c.blocks())
    if hasattr(c, "active_area"):
        blocks.append(c.active_area())
    for b in blocks:
        active = b.name == "active_area"
        top.add_patch(Rectangle((b.x0, b.y0), b.sx, b.sy, fc="#101010" if active else PART,
                                ec="black", lw=0.6, alpha=0.9))
        if b.sx * b.sy > 12:
            ty = b.y0 + 1.2 if b.name == "lcd_panel" else b.cy
            top.text(b.cx, ty, f"{b.name} {b.sx:g} x {b.sy:g}", fontsize=5.5, ha="center",
                     va="center", color="white" if active else "black")
    for h in c.holes():
        top.add_patch(Circle((h.cx, h.cy), h.d / 2, fc="white", ec="black", lw=0.6))
    for x, y in c.pins():
        top.add_patch(Rectangle((x - hd.pcb_hole_d / 2, y - hd.pcb_hole_d / 2), hd.pcb_hole_d,
                                hd.pcb_hole_d, fc=PIN, ec="black", lw=0.3))
    pad = 0.28 * max(c.w, c.l) + 3
    _dim(top, -c.w / 2, c.w / 2, -c.l / 2 - pad * 0.45, f"w {c.w:g}")
    _dim(top, -c.l / 2, c.l / 2, -c.w / 2 - pad * 0.35, f"l {c.l:g}", vertical=True)
    pins = c.pins()
    xs, ys = sorted({round(x, 3) for x, _ in pins}), sorted({round(y, 3) for _, y in pins})
    if len(xs) > 1:
        _dim(top, xs[0], xs[-1], c.l / 2 + pad * 0.15, f"pins {xs[-1] - xs[0]:.2f}")
        top.text(-c.w / 2, c.l / 2 + pad * 0.55, f"first pin {xs[0] + c.w / 2:.2f} from left edge",
                 color=DIM, fontsize=6.5)
    if len(ys) > 1:
        _dim(top, ys[0], ys[-1], c.w / 2 + pad * 0.45, f"pins {ys[-1] - ys[0]:.2f}",
             vertical=True)
    top.text(-c.w / 2, c.l / 2 + pad * 0.8, f"top pin row {c.l / 2 - ys[-1]:.2f} from top edge",
             color=DIM, fontsize=6.5)
    hs = c.holes()
    if len(hs) == 4:
        hx = sorted({h.cx for h in hs})
        _dim(top, hx[0], hx[-1], -c.l / 2 - pad * 0.1, f"holes {hx[-1] - hx[0]:g}")
    top.set_xlim(-c.w / 2 - pad, c.w / 2 + pad)
    top.set_ylim(-c.l / 2 - pad, c.l / 2 + pad)
    top.set_aspect("equal")
    top.set_title("top view (parts side), +Y up", fontsize=8)
    top.grid(True, lw=0.3, alpha=0.4)
    top.tick_params(labelsize=6)
    # ---- side view: Y horizontal, Z vertical
    side.add_patch(Rectangle((-c.l / 2, 0), c.l, c.t, fc=PCB, ec="black", lw=0.6))
    for b in c.blocks():
        side.add_patch(Rectangle((b.y0, b.z0), b.sy, b.h, fc=PART, ec="black", lw=0.6))
    for y in ys:
        side.add_patch(Rectangle((y - hd.spacer_w / 2, -hd.spacer_h), hd.spacer_w, hd.spacer_h,
                                 fc="#222222", ec="black", lw=0.4))
        side.add_patch(Rectangle((y - hd.pin_w / 2, -hd.spacer_h - hd.pin_len), hd.pin_w,
                                 hd.pin_len + hd.spacer_h + c.t + hd.pin_up, fc=PIN, lw=0))
    zmax = max([c.top_h, c.t + hd.pin_up])
    _dim(side, 0, c.top_h, c.l / 2 + 3, f"{c.top_h:.2f}", vertical=True)
    _dim(side, -hd.spacer_h, 0, -c.l / 2 - 1, f"{hd.spacer_h:g}", vertical=True)
    side.set_xlim(-c.l / 2 - 6, c.l / 2 + 6)
    side.set_ylim(-hd.spacer_h - hd.pin_len - 2, zmax + 4)
    side.set_aspect("equal")
    side.set_title("side view (Y -> right, Z up), header as soldered", fontsize=8)
    side.grid(True, lw=0.3, alpha=0.4)
    side.tick_params(labelsize=6)
    _table(tab, c)
    fig.suptitle(f"{c.name}  -  {c.__doc__.splitlines()[0]}", fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def draw_battery(c, out: Path) -> Path:
    fig, (top, side, tab) = plt.subplots(
        1, 3, figsize=(11, 5), dpi=150, gridspec_kw={"width_ratios": [3, 2, 2.2]})
    y0 = -c.l_total / 2
    top.add_patch(Rectangle((-c.w / 2, y0), c.w, c.l, fc="#c9c9c9", ec="black", lw=0.8))
    top.add_patch(Rectangle((-c.w / 2 + c.pcm_inset, y0 + c.l), c.w - 2 * c.pcm_inset,
                            c.pcm_l, fc="#d0a020",
                            ec="black", lw=0.6))
    top.add_patch(Rectangle((-c.w_max / 2, -c.l_max / 2), c.w_max, c.l_max, fill=False,
                            ec=DIM, ls="--", lw=0.8))
    top.text(0, 0, "cell", ha="center", fontsize=7)
    top.text(0, y0 + c.l + c.pcm_l / 2, "protection PCB, leads", ha="center", va="center",
             fontsize=5.5)
    _dim(top, -c.w / 2, c.w / 2, y0 - 6, f"w {c.w:g} (max {c.w_max:g})")
    _dim(top, y0, y0 + c.l_total, -c.w / 2 - 4,
         f"l {c.l:g} + pcm {c.pcm_l:g} (max {c.l_max:g})", vertical=True)
    top.set_xlim(-c.w / 2 - 12, c.w / 2 + 8)
    top.set_ylim(y0 - 12, -y0 + 6)
    top.set_aspect("equal")
    top.set_title("top view; dashed = worst-case envelope", fontsize=8)
    top.grid(True, lw=0.3, alpha=0.4)
    top.tick_params(labelsize=6)
    side.add_patch(Rectangle((y0, 0), c.l, c.t, fc="#c9c9c9", ec="black", lw=0.8))
    _dim(side, 0, c.t, -y0 + 3, f"t {c.t:g} (max {c.t_max:g} + swell {c.swell:g})",
         vertical=True)
    side.set_xlim(y0 - 4, -y0 + 8)
    side.set_ylim(-10, c.t + 10)
    side.set_aspect("equal")
    side.set_title("side view", fontsize=8)
    side.grid(True, lw=0.3, alpha=0.4)
    side.tick_params(labelsize=6)
    _table(tab, c)
    fig.suptitle(f"{c.name}  -  {c.__doc__.splitlines()[0]}", fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def draw_perfboard(c, out: Path) -> Path:
    fig, (top, tab) = plt.subplots(1, 2, figsize=(9, 6), dpi=150,
                                   gridspec_kw={"width_ratios": [3, 1.6]})
    top.add_patch(Rectangle((-c.w / 2, -c.l / 2), c.w, c.l, fc=PCB, ec="black", lw=0.8))
    # the same layout functions as the 3D board, so the drawing cannot drift from it
    for loc in c.grid_holes():
        top.add_patch(Circle((loc.position.X, loc.position.Y), c.hole_d / 2, fc="white",
                             ec=PIN, lw=0.8))
    for loc in c.mount_holes():
        top.add_patch(Circle((loc.position.X, loc.position.Y), c.mount_d / 2, fc="white",
                             ec="black", lw=0.6))
    x0, y0 = c.hole_xy(0, 0)
    x1, y1 = c.hole_xy(c.cols - 1, c.rows - 1)
    _dim(top, -c.w / 2, c.w / 2, -c.l / 2 - 7, f"w {c.w:g}")
    _dim(top, x0, x1, -c.l / 2 - 3, f"{c.cols} holes, {x1 - x0:.2f}")
    _dim(top, -c.l / 2, c.l / 2, -c.w / 2 - 7, f"l {c.l:g}", vertical=True)
    _dim(top, y1, y0, -c.w / 2 - 3, f"{c.rows} holes, {y0 - y1:.2f}", vertical=True)
    _dim(top, -c.w / 2, x0, c.l / 2 + 2, f"{c.margin_x:.2f}")
    _dim(top, y0, c.l / 2, c.w / 2 + 4, f"{c.margin_y:.2f}", vertical=True)
    top.set_xlim(-c.w / 2 - 12, c.w / 2 + 8)
    top.set_ylim(-c.l / 2 - 12, c.l / 2 + 8)
    top.set_aspect("equal")
    top.set_title("top view; row 0 at +Y, col 0 at -X", fontsize=8)
    top.tick_params(labelsize=6)
    _table(tab, c)
    fig.suptitle(f"{c.name}  -  {c.__doc__.splitlines()[0]}", fontsize=10)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def main() -> None:
    p = M.Params()
    DOCS.mkdir(exist_ok=True)
    for c in (p.xiao, p.radar, p.display, p.bme):
        print(draw_module(c, DOCS / f"{c.name}.png"))
    print(draw_battery(p.battery, DOCS / f"{p.battery.name}.png"))
    print(draw_perfboard(p.board, DOCS / f"{p.board.name}.png"))


if __name__ == "__main__":
    main()
