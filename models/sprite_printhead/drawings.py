"""Dimensioned elevations of the print head reference -> ``docs/interface.png``.

    uv run python -m models.sprite_printhead.drawings

Left view (looking in +X, the side the heatsink blower sits on) and front view, drawn
only from ``Params``, so a calliper check of the real head against the model is one glance.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Polygon, Rectangle

from tools.registry import load_model

M = load_model("sprite_printhead")
DOCS = Path(__file__).parent / "docs"

COLOURS = {
    "heatsink": "#c9a227", "gearbox": "#8a94a6", "motor": "#b9c0cc", "heater_sleeve": "#c0504d",
    "nozzle": "#8c6d1f", "probe": "#6b8fb5", "pcb": "#2f6f4f",
    "stock_blower": "#d98c5f", "stock_blower_duct": "#e6b89c", "stock_blower_plate": "#e6b89c",
    "stock_part_duct": "#b7a3c9",
}
STOCK = "#7b5ea7"
DIM = "#b03030"


def _dim(ax, a, b, at, vertical=False):
    kw = {"arrowprops": {"arrowstyle": "<->", "color": DIM, "lw": 0.8}}
    if vertical:
        ax.annotate("", (at, a), (at, b), **kw)
        ax.text(at, (a + b) / 2, f"{abs(b - a):.2f} ", color=DIM, fontsize=7, rotation=90,
                ha="right", va="center")
    else:
        ax.annotate("", (a, at), (b, at), **kw)
        ax.text((a + b) / 2, at, f"{abs(b - a):.2f}", color=DIM, fontsize=7, ha="center", va="bottom")


def _view(ax, p, h_axis: str, title: str):
    """h_axis "y": left view (front of the printer on the right). "x": front view."""
    lo, hi = (2, 3) if h_axis == "y" else (0, 1)
    sign = -1 if h_axis == "y" else 1     # left view: -Y (front) drawn to the right
    for name, b in p.boxes().items():
        v = (b.x0, b.x1, b.y0, b.y1, b.z0, b.z1)
        h0, h1 = sorted((sign * v[lo], sign * v[hi]))
        stock = name.startswith("stock_")
        ax.add_patch(Rectangle((h0, b.z0), h1 - h0, b.z1 - b.z0, fc=COLOURS[name], ec="k",
                               lw=0.6, alpha=0.45, ls="--" if stock else "-"))
        ax.text(h0 + 0.6, b.z1 - 0.6, name, fontsize=6, va="top")
    f = p.stock_part_fan
    corners = M.bodies(p)["stock_part_fan"].vertices()
    pts = sorted({(round(sign * (c.Y if h_axis == "y" else c.X), 2), round(c.Z, 2)) for c in corners})
    if h_axis == "y":   # tilted outline: order the four corners around the centre
        import math
        pts.sort(key=lambda q: math.atan2(q[1] - f.cz, q[0] - sign * f.cy))
    else:
        xs, zs = [q[0] for q in pts], [q[1] for q in pts]
        pts = [(min(xs), min(zs)), (max(xs), min(zs)), (max(xs), max(zs)), (min(xs), max(zs))]
    ax.add_patch(Polygon(pts, fc=STOCK, ec="k", lw=0.6, alpha=0.3, ls="--"))
    ax.text(pts[0][0], pts[0][1], " stock_part_fan", fontsize=6)
    for hole in p.holes():
        if hole.axis == ("x" if h_axis == "y" else "y"):
            ax.add_patch(Circle((sign * hole.u, hole.v), hole.d / 2, fc="w", ec=DIM, lw=0.9))
            ax.text(sign * hole.u, hole.v + hole.d / 2 + 0.6, f"({hole.u:g}, {hole.v:g}) Ø{hole.d:g}",
                    fontsize=5.5, color=DIM, ha="center")
    if h_axis == "y":
        for y, z in p.blower_holes:
            ax.plot(sign * y, z, "x", color=DIM, ms=5)
            ax.text(sign * y, z - 2.2, f"({y:g}, {z:g})", fontsize=5.5, color=DIM, ha="center")
    ax.axhline(0, color="k", lw=0.5, ls=":")
    ax.plot(0, 0, "k+", ms=10)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=9)
    ax.set_xlabel(f"{'-' if sign < 0 else ''}{h_axis.upper()} (mm)", fontsize=8)
    ax.set_ylabel("Z above the nozzle tip (mm)", fontsize=8)
    ax.tick_params(labelsize=7)
    ax.autoscale_view()
    ax.margins(0.08)


def main() -> None:
    p = M.Params()
    fig, (a, b) = plt.subplots(1, 2, figsize=(15, 8), dpi=140)
    _view(a, p, "y", "Left view (looking +X): heatsink inlet side. Front of the printer is on the right")
    h = p.heatsink
    _dim(a, -h.y1, -h.y0, h.z0 - 3.5)
    _dim(a, h.z0, h.z1, -h.y1 - 3, vertical=True)
    _view(b, p, "x", "Front view (looking +Y)")
    _dim(b, h.x0, h.x1, h.z0 - 3.5)
    _dim(b, p.left_extent, h.x0, 44)
    fig.suptitle(
        "sprite_printhead: envelopes from the community STEP file (dashed = stock fan parts a mod removes).\n"
        f"Heatsink inlet face at X = {p.inlet_x:g}; free area between fins {p.heatsink_free_area:g} mm² "
        f"of {(h.y1 - h.y0) * (h.z1 - h.z0):.1f}. × = stock 3010 blower holes. Origin + = nozzle tip.",
        fontsize=9)
    DOCS.mkdir(exist_ok=True)
    fig.savefig(DOCS / "interface.png", bbox_inches="tight")


if __name__ == "__main__":
    main()
