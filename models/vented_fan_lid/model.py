"""Vented fan lid: flat lid for an electronics box, 40 mm fan on the left half, vent
slots on the right half, locating ribs and alignment pegs underneath.

Frame of the *design* (``lid_as_used``, ``assembly``): plate centred on the origin in
XY, underside on Z=0, top face on Z=thickness, ribs and pegs hang below (-Z).
``build()`` returns the lid turned over, top face on the bed (see REQUIREMENTS.md,
"Print orientation").

The plate is defined by one 2D view: ``drill_template()`` (outline minus every through
opening). The 3D plate is extruded from that same sketch, and every feature takes its
positions from the location functions below, so template and part cannot drift apart.
"""
from __future__ import annotations

from dataclasses import dataclass

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    CounterSinkHole,
    Cylinder,
    GridLocations,
    Location,
    Part,
    PolarLocations,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    SlotOverall,
    chamfer,
    extrude,
)


@dataclass(frozen=True)
class Params:
    # plate
    length: float = 100.0           # mm, X
    width: float = 70.0             # mm, Y
    thickness: float = 3.0          # mm, Z
    corner_r: float = 4.0           # mm, outer corner radius (plan view)
    top_chamfer: float = 0.6        # mm, chamfer of the top outer edge, all round
    # fan (40 mm frame)
    fan_offset_x: float = -25.0     # mm, fan centre from the plate centre (left half)
    fan_opening_d: float = 37.0     # mm, round air opening
    fan_hole_d: float = 3.4         # mm, M3 clearance
    fan_hole_pitch: float = 32.0    # mm, square mounting pattern of a 40 mm fan
    # indicator dimples around the fan opening
    dimple_d: float = 2.0           # mm
    dimple_depth: float = 1.0       # mm, blind, from the top face
    dimple_circle_d: float = 44.0   # mm, pitch circle, concentric with the fan
    dimple_count: int = 8
    dimple_start_deg: float = 22.5  # deg, first dimple, from +X, counter-clockwise
    # vent slot field
    vent_offset_x: float = 25.0     # mm, zone centre from the plate centre (right half)
    vent_zone_w: float = 36.0       # mm, zone width along X the slots must stay inside
    vent_slot_w: float = 2.4        # mm, slot width (X)
    vent_slot_l: float = 30.0       # mm, slot overall length (Y)
    vent_pitch: float = 5.0         # mm, slot to slot along X
    vent_round_ends: bool = True    # assumption A2: semicircular slot ends (else square)
    # lid screws, M3 countersunk
    screw_hole_d: float = 3.4       # mm, through
    screw_csk_d: float = 6.5        # mm, countersink diameter at the top face
    screw_csk_angle: float = 90.0   # deg, included angle (ISO 10642 / DIN 7991 heads)
    screw_inset: float = 5.0        # mm, hole centre from the plate edges, X and Y
    # locating ribs under the plate, one along each long side
    rib_length: float = 60.0        # mm, X, centred on the plate (assumption A4)
    rib_thickness: float = 2.0      # mm, Y
    rib_height: float = 4.0         # mm, below the plate
    rib_edge_inset: float = 3.0     # mm, long plate edge to the rib's outer face
    rib_lead_in: float = 0.5        # mm, chamfer of the rib's free edge (assumption A5)
    # alignment pegs under the plate, row along Y at the right-hand short side
    peg_d: float = 3.0              # mm
    peg_height: float = 4.0         # mm, below the plate
    peg_count: int = 3
    peg_pitch: float = 15.0         # mm, along Y, row centred on the plate
    peg_edge_inset: float = 3.0     # mm, right plate edge to the pegs' outer side (A6)
    # modelling
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this


# --- layout: where things are, in plan view (shared by the 3D part, the template and
# --- the tests). Each returns locations on the XY plane of the design frame.
def fan_centre(p: Params) -> Location:
    return Pos(p.fan_offset_x, 0)


def fan_holes(p: Params) -> list[Location]:
    return fan_centre(p) * GridLocations(p.fan_hole_pitch, p.fan_hole_pitch, 2, 2)


def dimples(p: Params) -> list[Location]:
    return fan_centre(p) * PolarLocations(
        p.dimple_circle_d / 2, p.dimple_count, p.dimple_start_deg)


def vent_count(p: Params) -> int:
    """As many slots as fit side by side in the zone at the given pitch."""
    return int((p.vent_zone_w - p.vent_slot_w) // p.vent_pitch) + 1


def vents(p: Params) -> list[Location]:
    return Pos(p.vent_offset_x, 0) * GridLocations(p.vent_pitch, 0, vent_count(p), 1)


def lid_screws(p: Params) -> list[Location]:
    return list(GridLocations(
        p.length - 2 * p.screw_inset, p.width - 2 * p.screw_inset, 2, 2))


def ribs(p: Params) -> list[Location]:
    between = p.width - 2 * p.rib_edge_inset - p.rib_thickness  # centre to centre, Y
    return list(GridLocations(0, between, 1, 2))


def pegs(p: Params) -> list[Location]:
    row_x = p.length / 2 - p.peg_edge_inset - p.peg_d / 2
    return Pos(row_x, 0) * GridLocations(0, p.peg_pitch, 1, p.peg_count)


# --- 2D ------------------------------------------------------------------------------
def vent_slot(p: Params) -> Sketch:
    """One vent slot at the origin, long side along Y."""
    if p.vent_round_ends:
        return SlotOverall(p.vent_slot_l, p.vent_slot_w, rotation=90)
    return Rectangle(p.vent_slot_w, p.vent_slot_l)


def drill_template(p: Params) -> Sketch:
    """Plate outline minus every through opening, 1:1, seen from the top face."""
    outline = RectangleRounded(p.length, p.width, p.corner_r)
    openings = (
        [fan_centre(p) * Circle(p.fan_opening_d / 2)]
        + fan_holes(p) * Circle(p.fan_hole_d / 2)
        + lid_screws(p) * Circle(p.screw_hole_d / 2)
        + vents(p) * vent_slot(p)
    )
    return Sketch() + outline - openings


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """2D deliverable: 1:1 drilling/cutting template of the plate."""
    p = p or Params()
    return {"drill_template": drill_template(p)}


# --- 3D ------------------------------------------------------------------------------
def plate(p: Params) -> Part:
    """The plate in the design frame: underside on Z=0, top face on Z=thickness."""
    body = extrude(drill_template(p), p.thickness)
    top_outline = body.faces().sort_by(Axis.Z)[-1].outer_wire().edges()
    body = chamfer(top_outline, p.top_chamfer)
    on_top = Pos(0, 0, p.thickness)
    # CounterSinkHole has its mouth on Z=0, runs down -Z and overshoots upwards itself
    countersink = on_top * CounterSinkHole(
        p.screw_hole_d / 2, p.screw_csk_d / 2, p.thickness + p.cut_overshoot,
        p.screw_csk_angle)
    dimple = on_top * Pos(0, 0, p.cut_overshoot) * Cylinder(
        p.dimple_d / 2, p.dimple_depth + p.cut_overshoot,
        align=(Align.CENTER, Align.CENTER, Align.MAX))
    return body - (lid_screws(p) * countersink + dimples(p) * dimple)


def rib(p: Params) -> Part:
    """One locating rib at the origin, hanging below Z=0, free edges chamfered."""
    body = Box(p.rib_length, p.rib_thickness, p.rib_height,
               align=(Align.CENTER, Align.CENTER, Align.MAX))
    return chamfer(body.edges().group_by(Axis.Z)[0], p.rib_lead_in)


def peg(p: Params) -> Part:
    """One alignment peg at the origin, hanging below Z=0."""
    return Cylinder(p.peg_d / 2, p.peg_height,
                    align=(Align.CENTER, Align.CENTER, Align.MAX))


def lid_as_used(p: Params) -> Part:
    """The lid in the design frame (top face up, ribs and pegs below the plate)."""
    return plate(p) + (ribs(p) * rib(p) + pegs(p) * peg(p))


def build(p: Params | None = None) -> dict[str, Part]:
    """The lid as printed: turned over, top face on the bed, ribs and pegs upwards."""
    p = p or Params()
    return {"lid": Pos(0, 0, p.thickness) * Rot(180, 0, 0) * lid_as_used(p)}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """The lid as it sits on the box: top face up."""
    p = p or Params()
    return {"lid": lid_as_used(p)}
