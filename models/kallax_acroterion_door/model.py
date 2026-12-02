"""KALLAX acroterion door: the Parthenon floral acroterion as openwork in a plain frame.

A cover for one empty IKEA KALLAX cell (33.6 x 33.6 cm). The front is the silhouette of
the floral central akroterion of the Parthenon (Pheidias' workshop, 437-432 BC), from
the 1990 cast reconstruction in the Acropolis Museum. It sits in a plain square frame
and is glazed from behind.

The silhouette is taken from the photo, not redrawn. The user asked for that.
``references/trace_outline.py`` masks the plaster out of
``references/acroterion_photo.jpg``, scales it and writes
``references/acroterion_outline.dxf``. That DXF is the reference drawing this model
imports (AGENTS.md 5a). The motif keeps the photo's proportions (about 0.59 : 1). It
is scaled uniformly to ``motif_h``, by default the height of the field, so the apex
touches the top rail and the acanthus stands on the bottom rail.

Phase 1 (sketch-first): only the 2D ``front_elevation`` exists, for approval.
``build()`` returns no parts yet.

Coordinates: front view, X right, Y up, origin = door centre, millimetres.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from build123d import Part, Pos, Rectangle, Sketch, scale

from tools.sketch import import_reference

OUTLINE = Path(__file__).resolve().parent / "references" / "acroterion_outline.dxf"
OUTLINE_H = 300.0   # mm, motif height the traced outline is written for (foot at -150)


@dataclass(frozen=True)
class Params:
    # --- KALLAX cell (IKEA customer service: compartments are 33.6 x 33.6 cm) ---
    cell_w: float = 336.0          # mm, inner width of the cell opening
    cell_h: float = 336.0          # mm, inner height of the cell opening
    gap_side: float = 2.0          # mm, door edge <-> cell side walls (as kallax_gothic_door)
    gap_tb: float = 2.0            # mm, door edge <-> cell top / bottom boards
    # --- plain frame ---
    frame_w: float = 16.0          # mm, frame (stile / rail) width in the front view
    # --- motif ---
    motif_h: float | None = None   # mm, motif height; None = field height (inner_h)
    min_light_area: float = 4.0    # mm2, smaller openings are filled solid

    # ---- derived ----
    @property
    def door_w(self) -> float:
        return self.cell_w - 2 * self.gap_side

    @property
    def door_h(self) -> float:
        return self.cell_h - 2 * self.gap_tb

    @property
    def inner_w(self) -> float:
        return self.door_w - 2 * self.frame_w

    @property
    def inner_h(self) -> float:
        return self.door_h - 2 * self.frame_w


@lru_cache(maxsize=1)
def outline() -> Sketch:
    """The traced silhouette, OUTLINE_H tall, foot at y = -OUTLINE_H / 2, axis x = 0."""
    return import_reference(OUTLINE)


@lru_cache(maxsize=4)
def motif(p: Params | None = None) -> Sketch:
    """The acroterion material, scaled to motif_h, standing on the bottom rail and
    clipped to the field inside the frame."""
    p = p or Params()
    k = (p.motif_h or p.inner_h) / OUTLINE_H
    placed = Pos(0, -p.inner_h / 2 + k * OUTLINE_H / 2) * scale(outline(), k)
    return placed & Rectangle(p.inner_w, p.inner_h)


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE layout for approval: front view of the door material (plain frame + motif).
    Its holes are the openings, glazed from behind."""
    p = p or Params()
    open_ = Rectangle(p.inner_w, p.inner_h) - motif(p)
    lights = [g for g in open_.faces() if g.area >= p.min_light_area]
    return Sketch() + Rectangle(p.door_w, p.door_h) - lights


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    p = p or Params()
    return {"front_elevation": front_elevation(p)}


def build(p: Params | None = None) -> dict[str, Part]:
    """No printed parts yet: the front elevation awaits approval (sketch-first)."""
    return {}
