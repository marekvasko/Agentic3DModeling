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
is scaled uniformly to ``motif_h``, by default the height of the field plus
``apex_overlap``: the acanthus stands on the bottom rail and the apex runs into the top
rail.

3D: the front is a height field over ``front_elevation``, with its back flat on the bed.
- The motif is a flat-topped relief ``relief_h`` tall with vertical walls (see
  :func:`front_body` for why); the carved relief is the next step.
- The plain frame stands ``frame_h`` tall, chamfered down to the relief on its inside.
- The front is cut into four pinned pieces at x = 0 and y = ``split_y``.
- The door hangs on the gothic door's hidden-ledge holders, with the opal acrylic glued
  to its back. The grip is a finger hole: the acrylic is cut out behind the heart-shaped
  loop.

Coordinates: front view, X right, Y up, origin = door centre, millimetres.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    Compound,
    Ellipse,
    Face,
    Kind,
    Line,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    Sketch,
    Spline,
    Wire,
    chamfer,
    extrude,
    mirror,
    offset,
    scale,
    sweep,
)

from tools.checks import BED
from tools.registry import load_model
from tools.sketch import import_reference

#: kallax_gothic_door supplies the shared door hardware: the hidden-ledge mount (holders,
#: pockets, magnets, acrylic notches), frame pins, bed placement and the cell reference.
#: Its functions are called with :func:`gothic_params` (same cell, gap, frame, depth).
G = load_model("kallax_gothic_door")

OUTLINE = Path(__file__).resolve().parent / "references" / "acroterion_outline.dxf"
OUTLINE_H = 300.0   # mm, motif height the traced outline is written for (foot at -150)


@dataclass(frozen=True)
class CrownHole:
    """One crown hole (left half), measured in the photo by
    ``references/crown_layout.py`` (outline mm, angles about the fan centre from +X).

    The hole and the ridge below it lie on a *hole line* that bends with the bands
    (out of the calyx at a shallow angle, up, then in towards the apex). The line is
    measured as its angle at radii ``line_r0``, ``line_r0 + line_step``, ... up to
    the hole top; between them it is a smooth curve. Along the line, below the hole,
    is the ridge between two ribs; it ends in a point at ``r_tip``, where the hole
    begins. The hole is widest (``w``) at ``r_w``, and the rim covers it at ``r_top``."""
    angle: float    # deg, the hole's mean angle (the line passes it at mid radius)
    r_tip: float    # mm, ridge tip = lowest point of the hole
    r_top: float    # mm, the rim covers the hole here
    w: float        # mm, widest
    r_w: float      # mm, radius of the widest point
    line_r0: float  # mm, radius of the line's first measured angle
    line: tuple[float, ...]   # deg, the line's angles at line_r0 + i * line_step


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
    motif_h: float | None = None   # mm, motif height; None = field height + apex_overlap
    apex_overlap: float = 3.0      # mm, the apex runs into the top rail (clipped there), so
    # the crown is joined to the frame along ~21 mm, not at a point: the upper halves of
    # the front would otherwise float free of their frame pieces
    min_light_area: float = 4.0    # mm2, smaller openings are filled solid
    # --- 3D: heights above the back plane (print Z) ---
    frame_h: float = 14.0          # mm, frame height (as kallax_gothic_door)
    edge_chamfer: float = 3.0      # mm, 45 deg chamfer on the outer front edges
    frame_chamfer_angle: float = 45.0  # deg from vertical, frame inside down to the relief
    relief_h: float = 10.0         # mm, top of the motif outside the crown (flat for now)
    # --- crown: 7 ribs per half with 6 ridges between them, a hole above each ridge
    # (user), mirrored about the axis. The numbers are measured in the photo by
    # references/crown_layout.py (-> crown_layout.json, docs/crown_layout.png) and
    # rounded; test_r15 keeps them in step. Outline mm (300 mm motif, axis x = 0),
    # heights in mm above the back.
    crown_zone: tuple[tuple[float, float], ...] = (     # left half; below it stays flat
        (-100.0, 42.0), (-44.0, 47.0), (-42.0, 58.0), (-37.5, 65.0), (-33.0, 73.0),
        (-26.0, 79.0), (-20.0, 84.5), (-13.0, 93.0), (-9.0, 95.0), (0.0, 95.0),
        (0.0, 160.0), (-100.0, 160.0))
    fan_centre: tuple[float, float] = (-26.86, 51.11)  # left half; ribs radiate from it
    crown_holes: tuple[CrownHole, ...] = (               # from the axis outwards
        CrownHole(86.27, 68.62, 85.62, 6.12, 71.88, 40.62,
                  (78.78, 79.8, 80.74, 82.14, 84.0, 85.43, 86.18, 86.34, 85.88, 84.68)),
        CrownHole(99.11, 60.25, 80.38, 5.39, 69.0, 30.38,
                  (94.99, 97.24, 98.81, 99.8, 100.43, 100.88, 100.82, 100.13, 99.1, 97.63,
                   95.7)),
        CrownHole(114.68, 50.75, 66.75, 4.02, 56.62, 21.75,
                  (112.42, 114.19, 115.55, 116.5, 116.93, 116.75, 116.12, 115.18, 113.76,
                   111.87)),
        CrownHole(132.11, 39.75, 54.75, 5.28, 43.25, 19.75,
                  (137.13, 137.53, 137.72, 137.29, 135.89, 133.55, 130.63, 128.05)),
        CrownHole(156.09, 32.62, 44.5, 4.72, 39.38, 19.5,
                  (164.55, 161.89, 159.99, 157.95, 155.64, 153.03)),
        CrownHole(175.38, 34.0, 41.62, 4.97, 37.88, 16.62,
                  (196.66, 187.58, 183.15, 179.94, 176.4, 171.62)))
    line_step: float = 5.0         # mm of radius between a hole line's measured angles
    # the lancet (between the innermost ribs, at the axis) is see-through in the photo
    # and already an opening of the traced outline; it is kept from the trace
    rim_ellipse: tuple[float, float, float] = (70.49, 101.39, 43.98)  # a, b, centre y:
    # the inner edge of the raised rim, an axis-centred ellipse fitted through the hole
    # tops. The holes still end at their own measured tops: the traced outline wanders
    # +-3 mm about any ellipse, and ended by it some holes would break through the edge
    rim_min: float = 1.2           # mm, at least this much material between a hole and the
    # crown's edge (minimum wall): a hole ends earlier than its measured top where the
    # traced edge comes closer (the trace is not symmetric, so the two halves differ)
    crown_floor_h: float = 6.0     # mm, bottom of the grooves
    rib_h: float = 11.0            # mm, rib tops
    rim_h: float = 12.5            # mm, rim top (the bands' tips curl over the ribs)
    groove_w: float = 0.8          # mm, groove width at the bottom
    groove_angle: float = 25.0     # deg from vertical, groove flanks
    shoulder_h: float = 1.5        # mm, below the rib tops the flanks turn shallower ...
    shoulder_angle: float = 60.0   # deg from vertical, ... to this: rounded rib shoulders
    ridge_off: float = 1.5         # mm, the two grooves of a ridge lie this far either side
    # of its hole line; the ridge crest between them is lower than the ribs
    groove_r0: float = 15.0        # mm from the fan centre, where the grooves start
    groove_past_top: float = 10.0  # mm, grooves run this far past their hole's top (the hole
    # tops lie within ~3 mm of the rim ellipse, which ends the grooves)
    spiral_step: float = 5.0       # mm, point spacing of the hole-line splines (= line_step)
    sheet_t: float = 3.0           # mm, opal acrylic glued to the back
    # --- split into bed-sized pieces ---
    bed: tuple[float, float, float] = BED
    bed_margin: float = 5.0        # mm, every part must fit (bed - margin) in X and Y
    split_y: float = -12.0         # mm, horizontal seam: crosses only the two stems and
    # the two tendrils (pieces 166 x 178 and 166 x 154 mm)
    cut_overshoot: float = 1.0     # mm, cutters overshoot the faces they cut
    # --- grip: finger hole through the acrylic behind the heart loop ---
    grip_probe: tuple[float, float] = (0.0, 50.0)   # mm, a point inside the loop opening
    grip_inset: float = 1.0        # mm, acrylic cut-out inset from the loop's edges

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

    @property
    def door_depth(self) -> float:
        return self.frame_h + self.sheet_t


def gothic_params(p: Params):
    """kallax_gothic_door Params for the shared hardware: same cell, gaps, frame and
    depth, its 'quarters' split pins and 'ledge_holders' mount."""
    return G.Params(cell_w=p.cell_w, cell_h=p.cell_h, gap_side=p.gap_side,
                    gap_tb=p.gap_tb, frame_w=p.frame_w, frame_h=p.frame_h,
                    sheet_t=p.sheet_t, edge_chamfer=p.edge_chamfer, bed=p.bed,
                    bed_margin=p.bed_margin, split="quarters", split_y=p.split_y,
                    grip="none", mount="ledge_holders", cut_overshoot=p.cut_overshoot)


@lru_cache(maxsize=1)
def outline() -> Sketch:
    """The traced silhouette, OUTLINE_H tall, foot at y = -OUTLINE_H / 2, axis x = 0."""
    return import_reference(OUTLINE)


@lru_cache(maxsize=4)
def motif(p: Params | None = None) -> Sketch:
    """The acroterion material, scaled to motif_h, standing on the bottom rail and
    clipped to the field inside the frame."""
    p = p or Params()
    k = _k(p)
    placed = Pos(0, -p.inner_h / 2 + k * OUTLINE_H / 2) * scale(outline(), k)
    return placed & Rectangle(p.inner_w, p.inner_h)


def _up(faces) -> list[Face]:
    """Faces turned to face +Z: faces made from hole wires or by sections can come out
    facing -Z and would then extrude downwards."""
    return [f if f.normal_at().Z > 0 else -f for f in faces]


def _k(p: Params) -> float:
    """Scale of the outline in the door."""
    return (p.motif_h or p.inner_h + p.apex_overlap) / OUTLINE_H


def _place(p: Params, pts) -> list[tuple[float, float]]:
    """Outline coordinates -> door coordinates (the placement of :func:`motif`)."""
    k = _k(p)
    y0 = -p.inner_h / 2 + k * OUTLINE_H / 2
    return [(k * x, y0 + k * y) for x, y in pts]


# --------------------------------------------------------------------------------------
# Crown: ribs, ridges and holes laid out about the fan centre (outline coordinates,
# left half; mirrored and placed in door coordinates by _crown_placed)
# --------------------------------------------------------------------------------------
def crown_zone(p: Params) -> Sketch:
    """Where the crown replaces the flat motif (both halves, inside the field)."""
    left = Polygon(*_place(p, p.crown_zone), align=None)
    return (Sketch() + [left, mirror(left, Plane.YZ)]) & Rectangle(p.inner_w, p.inner_h)


def _line_angle(p: Params, h: CrownHole, r: float) -> tuple[float, float]:
    """Angle (rad) of h's hole line at radius r and its slope (rad per mm): a
    Catmull-Rom curve through the measured angles; past either end it runs straight on
    with the end slope (the grooves start inside the calyx and end past the rim)."""
    a, s_ = [math.radians(t) for t in h.line], p.line_step
    n, u = len(a), (r - h.line_r0) / s_
    if u <= 0 or u >= n - 1:
        k = 0 if u <= 0 else n - 1
        slope = (a[1] - a[0] if u <= 0 else a[-1] - a[-2]) / s_
        return a[k] + slope * (r - h.line_r0 - k * s_), slope
    i = int(u)
    t = u - i
    p0 = a[i - 1] if i > 0 else 2 * a[0] - a[1]
    p3 = a[i + 2] if i + 2 < n else 2 * a[-1] - a[-2]
    p1, p2 = a[i], a[i + 1]
    c1, c2, c3 = -p0 + p2, 2 * p0 - 5 * p1 + 4 * p2 - p3, -p0 + 3 * p1 - 3 * p2 + p3
    return (p1 + 0.5 * (c1 * t + c2 * t * t + c3 * t**3),
            0.5 * (c1 + 2 * c2 * t + 3 * c3 * t * t) / s_)


def hole_point(p: Params, h: CrownHole, r: float, side: float = 0.0) -> tuple[float, float]:
    """The point of h's hole line at radius r, moved `side` mm across it (positive
    towards larger angles). Outline coordinates, left half."""
    t, dt = _line_angle(p, h, r)
    c, s = math.cos(t), math.sin(t)
    dx, dy = c - r * dt * s, s + r * dt * c          # d/dr of the line
    n = math.hypot(dx, dy)
    cx, cy = p.fan_centre
    return (cx + r * c - side * dy / n, cy + r * s + side * dx / n)


def _hole_line(p: Params, h: CrownHole, r0: float, r1: float, side: float = 0.0) -> Spline:
    """h's hole line from r0 to r1 (offset `side`). It is a measured curve, which
    build123d has no primitive for: the spline runs through points spiral_step apart."""
    n = max(2, math.ceil((r1 - r0) / p.spiral_step)) + 1
    return Spline(*[hole_point(p, h, r0 + (r1 - r0) * i / (n - 1), side) for i in range(n)])


def _rim_inner_outline(p: Params) -> Sketch:
    """Inside of the rim, outline coordinates."""
    a, b, yc = p.rim_ellipse
    return Pos(0, yc) * Ellipse(a, b)


def _hole(p: Params, h: CrownHole, r_top: float | None = None) -> Face:
    """The hole: pointed at the ridge tip, straight sides out to its widest point
    (r_w), from there w wide along its hole line up to its top (default: the measured
    r_top, where the rim covers it). Outline coordinates, left half."""
    tip = hole_point(p, h, h.r_tip)
    r1 = h.r_top if r_top is None else r_top
    left, right = (_hole_line(p, h, h.r_w, r1, s * h.w / 2) for s in (1, -1))
    return Face(Wire([Line(tip, left @ 0), left, Line(left @ 1, right @ 1),
                      right.reversed(), Line(right @ 0, tip)]))


def _to_door(p: Params, shape, side: int):
    """Outline coordinates, left half -> door coordinates, on side -1 (left, as drawn)
    or +1 (mirrored to the right)."""
    k = _k(p)
    shape = shape if side < 0 else mirror(shape, Plane.YZ)
    return Pos(0, -p.inner_h / 2 + k * OUTLINE_H / 2) * scale(shape, k)


@lru_cache(maxsize=4)
def crown_base(p: Params) -> Sketch:
    """The traced outline inside the crown zone, with the trace's own slots filled
    (they were the photo's shadows; the rule-based holes replace them). The traced
    lancet stays: it reaches the zone's lower edge, so it is part of the outer
    outline, not a slot."""
    return Sketch() + _up(Face(f.outer_wire()) for f in (motif(p) & crown_zone(p)).faces())


def _hole_top(p: Params, h: CrownHole, side: int, edge, steps: int = 12) -> float:
    """h's top on `side`: the measured r_top, or lower where the crown's traced edge
    comes closer than rim_min (found by bisection; the traced edge cannot be offset,
    see A4)."""
    def clear(r: float) -> bool:
        return _to_door(p, _hole(p, h, r), side).distance(edge) >= p.rim_min

    if clear(h.r_top):
        return h.r_top
    lo, hi = (h.r_w + h.r_top) / 2, h.r_top
    assert clear(lo), f"hole at {h.angle} deg: more than half of it is too close to the edge"
    for _ in range(steps):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if clear(mid) else (lo, mid)
    return lo


@lru_cache(maxsize=4)
def crown_holes(p: Params) -> Sketch:
    """All crown holes, both halves (door coordinates). They differ in shape: built in
    a loop, then combined once (AGENTS 3a rule 1)."""
    edge = Compound([f.outer_wire() for f in crown_base(p).faces()])
    return Sketch() + [_to_door(p, _hole(p, h, _hole_top(p, h, side, edge)), side)
                       for h in p.crown_holes for side in (-1, 1)]


@lru_cache(maxsize=4)
def groove_lines(p: Params) -> tuple[Spline, ...]:
    """Centre lines of the grooves (door coordinates): two along each hole line,
    ridge_off either side of it, from groove_r0 to groove_past_top beyond the hole's top
    (the rim ellipse ends them).
    The ribs are what stands between the groove pairs, the ridges what stands inside
    a pair."""
    left = [_hole_line(p, h, p.groove_r0, h.r_top + p.groove_past_top, s * p.ridge_off)
            for h in p.crown_holes for s in (1, -1)]
    return tuple(_to_door(p, e, side) for side in (-1, 1) for e in left)


def _groove(p: Params, path: Spline) -> Part:
    """One groove cutter: groove_w wide at the floor, its flanks groove_angle from
    vertical up to shoulder_h below the rib tops, shoulder_angle above, swept along
    the groove line.
    (A tapered extrusion of the groove's outline would be the idiom, AGENTS 3a rule 5;
    OCCT's loft inside it fails on the offset spline edges of such a slot. The
    shoulders stand in for a fillet of the rib tops, which OCCT fails at any radius
    where the flanks end at the holes and the traced outline.)"""
    h1 = p.rib_h - p.shoulder_h - p.crown_floor_h
    h = p.rim_h - p.crown_floor_h + p.cut_overshoot
    x1 = p.groove_w / 2 + h1 * math.tan(math.radians(p.groove_angle))
    x2 = x1 + (h - h1) * math.tan(math.radians(p.shoulder_angle))
    o, d = path @ 0, path % 0
    pl = Plane(origin=(o.X, o.Y, p.crown_floor_h), x_dir=(-d.Y, d.X, 0), z_dir=(d.X, d.Y, 0))
    half = [(p.groove_w / 2, 0), (x1, h1), (x2, h)]
    section = pl * Polygon(*half, *[(-x, y) for x, y in reversed(half)], align=None)
    return sweep(section, path)      # the path is planar: the section stays upright


@lru_cache(maxsize=4)
def rim_inner(p: Params) -> Sketch:
    """Inside of the rim (door coordinates; the ellipse is symmetric)."""
    return _to_door(p, _rim_inner_outline(p), -1)


@lru_cache(maxsize=4)
def crown_material(p: Params) -> Sketch:
    """Front view of the crown: :func:`crown_base` minus the crown holes."""
    return Sketch() + _up((crown_base(p) - crown_holes(p)).faces())


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE layout for approval: front view of the door material (plain frame + motif,
    the crown as its bands). Its holes are the openings, glazed from behind."""
    p = p or Params()
    material = (motif(p) - crown_zone(p)) + crown_material(p)
    open_ = Rectangle(p.inner_w, p.inner_h) - material
    lights = [g for g in open_.faces() if g.area >= p.min_light_area]
    door = Sketch() + Rectangle(p.door_w, p.door_h) - lights
    # the clip of the overhanging rim band at the outline can leave zero-area slivers
    return Sketch() + [f for f in door.faces() if f.area >= p.min_light_area]


@lru_cache(maxsize=4)
def lights(p: Params) -> tuple[Face, ...]:
    """The openings = the holes of :func:`front_elevation`, all facing +Z."""
    (mat,) = front_elevation(p).faces()
    return tuple(_up(Face(w) for w in mat.inner_wires()))


def grip_hole(p: Params) -> Sketch:
    """The heart-loop opening, inset: cut out of the acrylic so a finger can hook the
    motif from behind to tilt the door out."""
    x, y = p.grip_probe
    (loop,) = [f for f in lights(p) if f.is_inside((x, y, 0))]
    return Sketch() + offset(loop, -p.grip_inset, kind=Kind.ARC)


def plexi_sheet(p: Params | None = None) -> Sketch:
    """Cutting outline of the opal acrylic: the door outline, the mount's notches and
    the finger hole behind the heart loop."""
    p = p or Params()
    sheet = Sketch() + Rectangle(p.door_w, p.door_h) - grip_hole(p)
    cut = G.mount(gothic_params(p)).sheet_cutouts
    return sheet if cut is None else sheet - cut


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    p = p or Params()
    return {"front_elevation": front_elevation(p), "plexi_sheet": plexi_sheet(p)}


# --------------------------------------------------------------------------------------
# 3D front (back on Z = 0)
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def front_body(p: Params) -> Part:
    """Frame + flat-topped relief + the crown (:func:`crown`), back on Z = 0.

    The motif walls are vertical for now. OCCT cannot offset the traced outline (its
    2D offset fails on the polyline's cusps), so neither a draft nor a rounded edge can
    be grown from it. The carved relief (fluted crown bands, channelled scrolls) is the
    next step and will be modelled as separate features on top of this body.
    """
    o = p.cut_overshoot
    env = Box(p.door_w, p.door_h, p.frame_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    env = chamfer(env.faces().sort_by(Axis.Z)[-1].edges(), p.edge_chamfer)
    openings = Pos(0, 0, -o) * extrude(Sketch() + list(lights(p)), p.frame_h + 2 * o)
    # above the relief the field is open up to the frame, whose inside is chamfered
    # outwards (no overhang when printed back down)
    above = Pos(0, 0, p.relief_h) * extrude(
        Rectangle(p.inner_w, p.inner_h), p.frame_h - p.relief_h + o,
        taper=-p.frame_chamfer_angle)
    zone = Pos(0, 0, -o) * extrude(crown_zone(p), p.frame_h + 2 * o)
    return env.cut(openings, above, zone).fuse(crown(p))


@lru_cache(maxsize=4)
def crown(p: Params) -> Part:
    """The crown: its material extruded to the rim top; inside the rim cut down to the
    rib tops (the cut flares outwards, so the rim's inside slopes); the grooves cut in
    with sloping flanks (they widen upwards, so they cannot pinch off)."""
    o = p.cut_overshoot
    block = extrude(crown_material(p), p.rim_h)
    t = p.rim_h - p.rib_h + o
    ribs = Pos(0, 0, p.rib_h) * extrude(rim_inner(p), t, taper=-p.groove_angle)
    # each groove differs in shape: swept one by one, fused once, ended by the rim
    cuts = [_groove(p, e) for e in groove_lines(p)]
    inside = Pos(0, 0, -o) * extrude(rim_inner(p), p.rim_h + 2 * o)
    return block.cut(ribs, (Part() + cuts) & inside)


def pins(p: Params) -> list:
    """(axis, centre, diameter, depth per side): Ø3 frame pins (rails along x, stiles
    along y) and 1.75 mm filament pins in the motif bars the horizontal seam cuts."""
    gp = gothic_params(p)
    return G._frame_pins(gp, p.split_y) + G._seam_pins(gp, front_elevation(p), p.split_y)


@lru_cache(maxsize=4)
def front(p: Params) -> Part:
    """The complete front with pin holes, ledge pockets and magnet pockets."""
    gp = gothic_params(p)
    holes = [G._cyl_along(a, c, d + gp.pin_hole_clear, 2 * (depth + gp.pin_end_clear))
             for a, c, d, depth in pins(p)]
    return front_body(p).cut(*holes, *G.mount(gp).door_cuts)


def split_regions(p: Params) -> dict[str, Sketch]:
    return G._quarter_regions(gothic_params(p))


@lru_cache(maxsize=4)
def front_segments(p: Params) -> dict[str, Part]:
    """The front cut into four glued pieces (door print coordinates)."""
    f = front(p)
    o = p.cut_overshoot
    zt = p.frame_h + 2 * o
    return {k: f & Pos(0, 0, -o) * extrude(r, zt) for k, r in split_regions(p).items()}


def build(p: Params | None = None) -> dict[str, Part]:
    """Printable parts on the bed: four front pieces (back face down) and the four
    ledge / magnet holders of the gothic door's mount."""
    p = p or Params()
    gp = gothic_params(p)
    parts = dict(front_segments(p))
    extra = G.mount(gp).parts
    assert not set(extra) & set(parts), "mount part names collide with front pieces"
    parts.update(extra)
    bed = G.usable_bed(gp)
    return {k: G._on_bed(v, bed) for k, v in parts.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """Door in the cell: front pieces, acrylic, holders, cell boards (ref_*)."""
    p = p or Params()
    gp = gothic_params(p)
    out = {k: G.to_assembly(gp, v) for k, v in front_segments(p).items()}
    sheet = Pos(0, 0, -p.sheet_t) * extrude(plexi_sheet(p), p.sheet_t)
    out["ref_plexi"] = G.to_assembly(gp, sheet)
    out.update(G.mount(gp).placed)
    out["ref_kallax_cell"] = G._ref_cell(gp)
    return out
