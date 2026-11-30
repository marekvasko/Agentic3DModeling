"""Fan duct for the Ender 3 S1 print head: a Noctua NF-A4x10 in place of the heatsink blower.

The duct sits on the **right** side of the head, where the end of the heatsink is open,
and the fan **pulls** air through the fins (in at the left where the stock blower was,
out to the right). One printed part:

* a rectangular neck that reaches under the carriage bracket's side plate to the
  heatsink end,
* a funnel from that neck to the 40 mm fan,
* a fan plate with four screw bosses,
* a flange that goes under the two upper screws of the bracket plate, on a solid 45 deg
  wedge. Below the flange the body stands off the plate, clear of the other screw heads.

All coordinates are in the print head frame of ``sprite_printhead`` (origin = nozzle
tip, X right, Y back, Z up, mm). ``build()`` returns the part lying on its fan plate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from build123d import (
    Align,
    Box,
    Cylinder,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    extrude,
    loft,
)

from tools.registry import load_model

HEAD = load_model("sprite_printhead")
MIN = (Align.MIN, Align.MIN, Align.MIN)


@dataclass(frozen=True)
class Params:
    head: object = field(default_factory=HEAD.Params)   # sprite_printhead.Params

    # --- fan: Noctua NF-A4x10 24V PWM ------------------------------------------------
    fan_size: float = 40.0        # frame, mm
    fan_t: float = 10.0           # frame thickness, mm
    fan_hole_pitch: float = 32.0  # mounting holes, square pattern, mm
    fan_bore: float = 37.5        # air opening at the fan, mm
    fan_cy: float = -8.0          # fan axis Y: forward of the heatsink centre, away from the gantry
    fan_cz: float = 28.0          # fan axis Z above the nozzle tip
    fan_pilot_d: float = 2.7      # pilot for an M3 screw cutting its own thread, mm
    fan_boss_d: float = 7.0       # boss around each pilot, mm
    fan_boss_len: float = 7.0     # boss length behind the fan plate, mm
    fan_plate_t: float = 3.0      # fan plate thickness, mm

    # --- duct ------------------------------------------------------------------------
    wall: float = 1.6             # duct wall, mm
    back_wall: float = 1.2        # neck wall towards the housing's back wall, mm
    top_wall: float = 1.0         # neck wall under the bracket plate and the screw heads, mm
    top_gap: float = 0.2          # air between that wall and the plate above, mm
    face_gap: float = 0.2         # between the neck end and the heatsink end, mm
    plate_gap: float = 0.05       # between flange and bracket plate, mm (they are screwed together)
    head_gap: float = 0.7         # clearance around / beyond the screw heads left in place, mm
    funnel_len: float = 14.5      # neck -> fan: keeps every funnel wall at <= 45 deg, mm
    corner_r: float = 3.0         # outer corner radius of the fan plate, mm

    # --- mount -----------------------------------------------------------------------
    flange_t: float = 2.5         # under the two upper screw heads, mm
    flange_y0: float = -16.0      # flange / wedge extent in Y, mm
    flange_y1: float = 5.0
    flange_below: float = 4.0     # flange edge below the screw axis, mm
    screw_clear_d: float = 3.6    # M3 clearance, mm
    screw_bore_d: float = 6.5     # bore for the screw head and the hex key, mm
    mid_pocket_d: float = 9.0     # relief for the middle screw head (position +-1.5), mm

    min_wall: float = 1.0         # smallest wall anywhere (the neck's top wall), mm
    max_overhang: float = 45.0    # deg from vertical, in print orientation

    # ------------------------------------------------------------------ derived, X
    @property
    def x_hs(self) -> float:      # neck end, just clear of the heatsink end
        return self.head.heatsink.x1 + self.face_gap

    @property
    def x_face(self) -> float:    # flange face on the bracket plate
        return self.head.right_plate.x1 + self.plate_gap

    @property
    def x_standoff(self) -> float:   # body starts here below the flange: clear of the screw heads
        return self.head.right_plate.x1 + self.head.screw_head_h + self.head_gap

    @property
    def x_fan(self) -> float:     # funnel end / inner face of the fan plate
        return self.x_standoff + self.funnel_len

    @property
    def x_seat(self) -> float:    # face the fan sits on
        return self.x_fan + self.fan_plate_t

    @property
    def right_extent(self) -> float:   # rightmost X with the fan mounted
        return self.x_seat + self.fan_t

    # ------------------------------------------------------------------ derived, YZ
    @property
    def port(self) -> tuple[float, float, float, float]:
        """Air opening of the neck (y0, y1, z0, z1): the heatsink end less the top wall."""
        h = self.head.heatsink
        return h.y0, h.y1, h.z0, h.z1 - self.top_gap - self.top_wall

    @property
    def neck_outer(self) -> tuple[float, float, float, float]:
        y0, y1, z0, z1 = self.port
        return y0 - self.wall, y1 + self.back_wall, z0 - self.wall, z1 + self.top_wall

    @property
    def flange_z(self) -> tuple[float, float]:
        zs = self.head.right_top_screws[0][1]
        return zs - self.flange_below, self.head.right_plate.z1

    def fan_holes(self) -> list[tuple[float, float]]:
        h = self.fan_hole_pitch / 2
        return [(self.fan_cy + sy * h, self.fan_cz + sz * h) for sy in (-1, 1) for sz in (-1, 1)]


# -------------------------------------------------------------------------- geometry
def _yz(x: float) -> Plane:
    """Sketch plane at X = x: local x = Y, local y = Z, normal +X."""
    return Plane.YZ.offset(x)


def _rect(x: float, r: tuple[float, float, float, float]):
    y0, y1, z0, z1 = r
    return _yz(x) * Pos((y0 + y1) / 2, (z0 + z1) / 2) * Rectangle(y1 - y0, z1 - z0)


def _x_cyl(d: float, x0: float, x1: float, y: float, z: float) -> Part:
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _x_box(x0: float, x1: float, r: tuple[float, float, float, float]) -> Part:
    y0, y1, z0, z1 = r
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def duct(p: Params | None = None) -> Part:
    """The duct as mounted on the head (print head frame)."""
    p = p or Params()
    hd = p.head
    c = Pos(p.fan_cy, p.fan_cz)

    # outer body: neck, funnel, fan plate, bosses
    seat = RectangleRounded(p.fan_size, p.fan_size, p.corner_r)
    body = _x_box(p.x_hs, p.x_standoff, p.neck_outer)
    body += loft([_rect(p.x_standoff, p.neck_outer), _yz(p.x_fan) * c * seat])
    body += extrude(_yz(p.x_fan) * c * seat, p.fan_plate_t)
    for y, z in p.fan_holes():
        body += _x_cyl(p.fan_boss_d, p.x_fan - p.fan_boss_len, p.x_fan, y, z)

    # flange on the bracket plate + solid 45 deg wedge down to the fan plate
    fz0, fz1 = p.flange_z
    xw = p.x_face + p.flange_t
    top = p.neck_outer[3]
    profile = [(p.x_face, fz0), (p.x_face, fz1), (xw, fz1), (p.x_seat, fz1 - (p.x_seat - xw)),
               (p.x_seat, top), (p.x_standoff, top), (p.x_standoff, fz0)]
    # Plane.XZ: local (x, y) = (X, Z), origin moved to Y = flange_y0; extruded towards +Y
    wedge = extrude(Plane.XZ.offset(-p.flange_y0) * Polygon(*profile, align=None),
                    p.flange_y1 - p.flange_y0, dir=(0, 1, 0))
    body += wedge

    # air path
    bore = RectangleRounded(p.fan_bore, p.fan_bore, p.fan_bore / 2 - 0.75)
    body -= _x_box(p.x_hs - 1, p.x_standoff, p.port)
    body -= loft([_rect(p.x_standoff, p.port), _yz(p.x_fan) * c * bore])
    body -= extrude(_yz(p.x_fan) * c * bore, p.fan_plate_t)

    # fan screws
    for y, z in p.fan_holes():
        body -= _x_cyl(p.fan_pilot_d, p.x_fan - p.fan_boss_len, p.x_seat, y, z)
    # the two upper screws of the bracket plate go through the flange
    for y, z in hd.right_top_screws:
        body -= _x_cyl(p.screw_clear_d, p.x_face - 1, xw + 1, y, z)
        body -= _x_cyl(p.screw_bore_d, xw, p.right_extent, y, z)
    # relief for the middle screw head, which stays in place
    my, mz = hd.right_mid_screw
    body -= _x_cyl(p.mid_pocket_d, p.x_face - 1, p.x_standoff, my, mz)
    return body


def to_print(part: Part, p: Params | None = None) -> Part:
    """Fan plate down on the bed, centred in X/Y."""
    p = p or Params()
    return Pos(0, 0, p.x_seat) * Rot(0, 90, 0) * Pos(0, -p.fan_cy, -p.fan_cz) * part


def fan(p: Params | None = None) -> Part:
    """Reference body of the fan, as mounted."""
    p = p or Params()
    body = Pos(p.x_seat, p.fan_cy, p.fan_cz) * Box(p.fan_t, p.fan_size, p.fan_size,
                                                  align=(Align.MIN, Align.CENTER, Align.CENTER))
    return body - _x_cyl(p.fan_bore, p.x_seat - 1, p.right_extent + 1, p.fan_cy, p.fan_cz)


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return {"duct": to_print(duct(p), p)}


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    out = {"duct": duct(p), "ref_fan": fan(p)}
    step = HEAD.step_parts(p.head)
    if step is None:   # simplified head; the left-side stock blower is removed
        gone = ("stock_blower", "stock_blower_duct", "stock_blower_plate")
        out |= {f"ref_{k}": v for k, v in HEAD.bodies(p.head).items() if k not in gone}
    else:
        out |= {f"ref_{k}": v for k, v in step.items() if k != "30mm_fan_ASM"}
    return out
