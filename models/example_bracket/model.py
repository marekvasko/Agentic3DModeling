"""Example model: simple L-bracket with a row of screw holes in each leg.

Reference implementation of the repository conventions (see AGENTS.md):
parameters dataclass -> build() returning named printable parts, repeated features as
one shape x one location pattern x one boolean (AGENTS.md section 3a).
"""
from __future__ import annotations

from dataclasses import dataclass

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Cylinder,
    GridLocations,
    Part,
    Pos,
    Rectangle,
    Rot,
    Sketch,
    fillet,
)


@dataclass(frozen=True)
class Params:
    width: float = 30.0             # mm, X
    leg: float = 40.0               # mm, length of each leg
    thickness: float = 4.0          # mm, wall thickness (>= 3 perimeters @ 0.4 nozzle)
    hole_d: float = 4.5             # mm, M4 clearance
    hole_count: int = 2             # holes per leg, in a row along X
    hole_pitch: float = 16.0        # mm, between neighbouring holes of a row
    hole_from_corner: float = 26.0  # mm, hole row from the outer corner, along the leg
    fillet_r: float = 3.0           # mm, inner corner
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this


def hole_row(p: Params) -> GridLocations:
    """The holes of one leg: a row along X, centred on the leg."""
    return GridLocations(p.hole_pitch, 0, p.hole_count, 1)


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    base = Box(p.width, p.leg, p.thickness, align=(Align.CENTER, Align.MIN, Align.MIN))
    wall = Box(p.width, p.thickness, p.leg, align=(Align.CENTER, Align.MIN, Align.MIN))
    part = base + wall
    inner = part.edges().filter_by(Axis.X).sort_by(Axis.Y)
    inner = [e for e in inner if abs(e.center().Y - p.thickness) < 1e-6
             and abs(e.center().Z - p.thickness) < 1e-6]
    part = fillet(inner, p.fillet_r)
    # screw holes: one drill built at the origin, placed by the row, cut in one boolean
    drill = Cylinder(p.hole_d / 2, p.thickness + 2 * p.cut_overshoot)
    in_base = Pos(0, p.hole_from_corner, p.thickness / 2)
    in_wall = Pos(0, p.thickness / 2, p.hole_from_corner) * Rot(90, 0, 0)
    part -= in_base * hole_row(p) * drill + in_wall * hole_row(p) * drill
    return {"bracket": part}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """2D deliverables: a 1:1 drill template for marking the holes of one leg."""
    p = p or Params()
    tpl = Sketch() + Rectangle(p.width, p.leg, align=(Align.CENTER, Align.MIN))
    tpl -= Pos(0, p.hole_from_corner) * hole_row(p) * Circle(p.hole_d / 2)
    return {"drill_template": tpl}
