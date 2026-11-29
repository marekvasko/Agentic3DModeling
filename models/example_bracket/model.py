"""Example model: simple L-bracket with screw holes.

Reference implementation of the repository conventions (see AGENTS.md):
parameters dataclass -> build() returning named printable parts.
"""
from __future__ import annotations

from dataclasses import dataclass

from build123d import Align, Axis, Box, Circle, Cylinder, Part, Pos, Rectangle, Rot, Sketch, fillet


@dataclass(frozen=True)
class Params:
    width: float = 30.0       # X
    leg: float = 40.0         # length of each leg
    thickness: float = 4.0    # wall thickness (>= 3 perimeters @ 0.4 nozzle)
    hole_d: float = 4.5       # M4 clearance
    fillet_r: float = 3.0


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    base = Box(p.width, p.leg, p.thickness, align=(Align.CENTER, Align.MIN, Align.MIN))
    wall = Box(p.width, p.thickness, p.leg, align=(Align.CENTER, Align.MIN, Align.MIN))
    part = base + wall
    inner = part.edges().filter_by(Axis.X).sort_by(Axis.Y)
    inner = [e for e in inner if abs(e.center().Y - p.thickness) < 1e-6
             and abs(e.center().Z - p.thickness) < 1e-6]
    part = fillet(inner, p.fillet_r)
    part -= Pos(0, p.leg * 0.65, 0) * Cylinder(p.hole_d / 2, p.thickness * 3)
    part -= Pos(0, 0, p.leg * 0.65) * Rot(90, 0, 0) * Cylinder(p.hole_d / 2, p.thickness * 3)
    return {"bracket": part}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """2D deliverables: a 1:1 drill template for marking the mounting hole."""
    p = p or Params()
    tpl = Sketch() + Rectangle(p.width, p.leg, align=(Align.CENTER, Align.MIN))
    tpl -= Pos(0, p.leg * 0.65) * Circle(p.hole_d / 2)
    return {"drill_template": tpl}
