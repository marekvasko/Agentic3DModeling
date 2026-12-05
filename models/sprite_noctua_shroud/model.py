"""Fan duct for the Ender 3 S1 print head: a Noctua NF-A4x10 in place of the heatsink blower.

The duct sits on the **right** side of the head, where the end of the heatsink is open.
The fan **pushes** air into the duct; the duct contracts smoothly to the heatsink end so
the air speeds up before it enters the fins, and leaves on the left where the stock blower
and its elbow were.

One printed part:

* a rectangular neck that butts against the heatsink end, with a short floor reaching
  under the heatsink to close the bottom of the joint,
* a long contraction (cubic profile, zero slope at both ends) from the 40 mm fan to the
  neck,
* a straight round section and a thin flat plate for the fan, with countersunk free
  holes for Noctua's own self-tapping screws (in from the hot-end side, thread only in
  the fan),
* two tubes to the two **front** screws of the head (motor top front corner, front tab of
  the metal part-cooling shroud). Each tube ends in a 0.6 mm floor (3 layers) under the
  screw head, so the stock screws are long enough. The hex key reaches both screws
  through the tubes, past the fan.

Coordinates are in the print head frame of ``sprite_printhead`` (origin = nozzle tip,
X right, Y back, Z up, mm). ``build()`` returns the part lying on its fan plate.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from build123d import (
    Align,
    Box,
    Circle,
    CounterSinkHole,
    Cylinder,
    GridLocations,
    Part,
    Plane,
    Pos,
    RectangleRounded,
    Rot,
    SlotCenterToCenter,
    extrude,
    loft,
)

from tools.registry import load_model

HEAD = load_model("sprite_printhead")
MIN = (Align.MIN, Align.MIN, Align.MIN)
Rect4 = tuple[float, float, float, float]   # (y0, y1, z0, z1)
ALONG_X = Rot(0, 90, 0)   # turns a shape's +Z (a hole's mouth side) to +X
TOWARDS_HEAD = Rot(0, -90, 0)   # ... to -X (towards the head)
FLAT = 0.01               # mm: RectangleRounded needs a straight piece between its corners


@dataclass(frozen=True)
class Params:
    head: object = field(default_factory=HEAD.Params)   # sprite_printhead.Params

    # --- fan: Noctua NF-A4x10 24V PWM ------------------------------------------------
    fan_size: float = 40.0        # frame, mm
    fan_t: float = 10.0           # frame thickness, mm
    fan_hole_pitch: float = 32.0  # mounting holes, square pattern, mm
    fan_bore: float = 36.0        # air opening at the fan, mm (straight tube clears the screw heads)
    fan_cy: float = -7.5          # fan axis Y: back edge level with the breakout board
    fan_cz: float = 28.4          # fan axis Z: level with the middle of the heatsink end
    # Noctua's self-tapping fan screws go in from the hot-end side through a thin flat
    # plate and cut their thread in the fan only: free hole, countersunk for the head
    fan_frame_hole_d: float = 3.4    # hole in the fan frame the screw taps into (assumed), mm
    fan_screw_clear_d: float = 3.8   # passes the screw freely: frame hole + 0.4, mm
    fan_screw_head_d: float = 6.0    # countersunk head of the Noctua fan screw (assumed; measure), mm
    fan_screw_cs_d: float = 6.4      # countersink diameter at the plate surface, mm
    fan_screw_cs_angle: float = 90.0  # countersink included angle, deg
    fan_plate_t: float = 2.0      # thin flat plate between the screw heads and the fan, mm
    plenum_len: float = 8.0       # straight round section between fan and contraction, mm
    bore_flat: float = 0.1        # fan opening: corner radius = half the bore less this (~round), mm
    corner_r: float = 3.0         # outer corner radius of the fan plate, mm

    # --- air path --------------------------------------------------------------------
    port_clear: float = 0.15      # heatsink end -> inside of the neck walls, per side, mm
    wall: float = 1.6             # front and bottom walls of the neck, mm
    back_wall: float = 1.2        # neck wall towards the housing at the back, mm
    top_wall: float = 1.0         # neck wall under the bracket plate, mm
    top_gap: float = 0.2          # air between that wall and the plate above, mm
    face_gap: float = 0.2         # neck end -> heatsink end, mm
    cup_len: float = 2.0          # the neck floor reaches this far under the heatsink, mm
    funnel_len: float = 26.0      # contraction fan -> neck, mm (14.5 in the first version)
    funnel_wall: float = 1.2      # mm
    funnel_steps: int = 9         # loft sections along the contraction
    port_r: float = 0.5           # corner radius inside the neck, mm
    head_gap: float = 0.7         # clearance around screw heads that stay in place, mm

    # --- mount -----------------------------------------------------------------------
    mount_screws: tuple[str, ...] = ("motor_top_front", "sheet_front")   # sprite_printhead names
    # adjustable along Y (front -, back +), relative to the STEP position of each screw:
    # the user's top hole sits further back than in the STEP (about 3.5 mm, estimated
    # from the 5 mm the duct dropped when forced); the lower one fits and locates
    mount_slots: tuple[tuple[float, float], ...] = ((-1.0, 6.5), (0.0, 0.0))
    seat_gap: float = 0.05        # tube end -> the face the screw head sits on, mm
    membrane_t: float = 0.6       # floor under the screw head: 3 layers, mm
    layer_h: float = 0.2          # print layer height, mm
    screw_clear_d: float = 3.4    # M3 clearance through the floor, mm
    screw_bore_d: float = 6.5     # bore for the head (5.5) and the hex key, mm
    tube_wall: float = 1.6        # mm
    web_t: float = 2.0            # webs tying the tubes to the duct, mm
    web_z: float = 38.0           # Z of the web from the tubes to the duct: clear of tubes and fan screws

    cut_overshoot: float = 1.0    # cutters stick out of the faces they cut by this, mm
    fuse_overlap: float = 0.01    # joined pieces sink into each other by this, mm
    min_wall: float = 1.0         # smallest wall anywhere (the neck's top wall), mm
    max_overhang: float = 45.0    # deg from vertical, in print orientation

    # ------------------------------------------------------------------ derived, X
    @property
    def x_hs(self) -> float:      # neck end, just clear of the heatsink end
        return self.head.heatsink.x1 + self.face_gap

    @property
    def x_c0(self) -> float:      # contraction starts here: clear of the plate screws' heads
        return self.head.right_plate.x1 + self.head.screw_head_h + self.head_gap

    @property
    def x_fan(self) -> float:     # contraction end = start of the straight section
        return self.x_c0 + self.funnel_len

    @property
    def x_plate(self) -> float:   # fan-screw heads sit here (end of the straight section)
        return self.x_fan + self.plenum_len

    @property
    def x_seat(self) -> float:    # face the fan sits on (on the print bed)
        return self.x_plate + self.fan_plate_t

    @property
    def right_extent(self) -> float:   # rightmost X with the fan mounted
        return self.x_seat + self.fan_t

    # ------------------------------------------------------------------ derived, YZ
    @property
    def port(self) -> Rect4:
        """Air opening of the neck: heatsink end + clearance, less the top wall."""
        h, c = self.head.heatsink, self.port_clear
        return h.y0 - c, h.y1 + c, h.z0 - c, h.z1 - self.top_gap - self.top_wall

    @property
    def neck_outer(self) -> Rect4:
        y0, y1, z0, z1 = self.port
        return y0 - self.wall, y1 + self.back_wall, z0 - self.wall, z1 + self.top_wall

    @property
    def bore4(self) -> Rect4:
        b = self.fan_bore / 2
        return self.fan_cy - b, self.fan_cy + b, self.fan_cz - b, self.fan_cz + b

    @property
    def bore_r(self) -> float:    # nearly round
        return self.fan_bore / 2 - self.bore_flat

    @property
    def tube_od(self) -> float:
        return self.screw_bore_d + 2 * self.tube_wall

    def screws(self):
        return [self.head.screw(n) for n in self.mount_screws]

    def slot(self, i: int) -> tuple[float, float]:
        """(centre Y, centre-to-centre length) of mounting screw i's slot (length 0: round)."""
        s, (a, b) = self.screws()[i], self.mount_slots[i]
        return s.y + (a + b) / 2, b - a

    def fan_holes(self) -> list[tuple[float, float]]:
        h = self.fan_hole_pitch / 2
        return [(self.fan_cy + sy * h, self.fan_cz + sz * h) for sy in (-1, 1) for sz in (-1, 1)]

    # --------------------------------------------------------------- contraction
    @staticmethod
    def ease(t: float) -> float:
        """Cubic profile: zero slope at the fan and at the neck."""
        return 3 * t * t - 2 * t * t * t

    def section(self, t: float, outer: bool) -> tuple[float, Rect4, float]:
        """(x, rect, corner radius) of the contraction at t (0 = neck, 1 = fan)."""
        e = self.ease(t)
        w = self.funnel_wall
        a = self.neck_outer if outer else self.port
        b = self.bore4 if not outer else (self.bore4[0] - w, self.bore4[1] + w, self.bore4[2] - w, self.bore4[3] + w)
        ra = self.port_r + (self.wall if outer else 0.0)
        rb = self.bore_r + (w if outer else 0.0)
        rect = tuple(ai + e * (bi - ai) for ai, bi in zip(a, b))
        return self.x_c0 + t * self.funnel_len, rect, ra + e * (rb - ra)


# -------------------------------------------------------------------------- geometry
def _yz(x: float) -> Plane:
    """Sketch plane at X = x: local x = Y, local y = Z, normal +X."""
    return Plane.YZ.offset(x)


def _rr(x: float, r: Rect4, rad: float):
    y0, y1, z0, z1 = r
    rad = min(rad, (y1 - y0) / 2 - FLAT, (z1 - z0) / 2 - FLAT)
    return _yz(x) * Pos((y0 + y1) / 2, (z0 + z1) / 2) * RectangleRounded(y1 - y0, z1 - z0, rad)


def _x_cyl(d: float, x0: float, x1: float, y: float, z: float) -> Part:
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _x_box(x0: float, x1: float, r: Rect4) -> Part:
    y0, y1, z0, z1 = r
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def _contraction(p: Params, outer: bool) -> Part:
    n = p.funnel_steps
    return loft([_rr(*p.section(i / (n - 1), outer)) for i in range(n)])


def _fan_grid(p: Params, x: float, turn=ALONG_X):
    """The four fan screws: a 2 x 2 grid in the fan plane at X = x, turned by ``turn``."""
    return Pos(x, p.fan_cy, p.fan_cz) * turn * GridLocations(p.fan_hole_pitch, p.fan_hole_pitch, 2, 2)


def _slot(p: Params, x: float, i: int, width: float, length: float) -> Part:
    """Slot (or round hole) of mounting screw i, width ``width``, from X = x along +X."""
    s = p.screws()[i]
    yc, c2c = p.slot(i)
    shape = SlotCenterToCenter(c2c, width) if c2c > 0 else Circle(width / 2)
    return extrude(_yz(x) * Pos(yc, s.z) * shape, length)


def duct(p: Params | None = None) -> Part:
    """The duct as mounted on the head (print head frame)."""
    p = p or Params()
    c = Pos(p.fan_cy, p.fan_cz)
    sa, sb = p.screws()           # upper (motor) and lower (sheet tab) front screws
    assert sa.y == sb.y and sa.z > sb.z
    no, r = p.neck_outer, p.tube_od / 2
    seats = [s.seat_x + p.seat_gap for s in (sa, sb)]      # where each tube's floor starts

    # --- outer body: one fuse ---------------------------------------------------------
    # neck, floor and contraction meet face to face with identical outlines: they fuse
    # cleanly that way, while sinking one into the other (fuse_overlap) would leave
    # coincident side walls and a non-manifold sliver
    neck = extrude(_rr(p.x_hs, no, p.port_r + p.wall), p.x_c0 - p.x_hs)
    # floor under the heatsink: the neck's outline, below the port only
    cup = extrude(_rr(p.x_hs - p.cup_len, no, p.port_r + p.wall), p.cup_len) & _x_box(
        p.x_hs - p.cup_len, p.x_hs, (no[0], no[1], no[2], p.port[2]))
    # thin flat fan plate; the straight section is a round tube standing on it, so the
    # plate's corners stay open on the hot-end side for the screw heads
    plate = extrude(_yz(p.x_plate) * c * RectangleRounded(p.fan_size, p.fan_size, p.corner_r), p.fan_plate_t)
    w = p.funnel_wall
    b4 = p.bore4
    straight = extrude(_rr(p.x_fan, (b4[0] - w, b4[1] + w, b4[2] - w, b4[3] + w), p.bore_r + w),
                       p.x_plate - p.x_fan)
    # the two tubes differ (one is a slot), so they are two shapes
    tubes = [_slot(p, x0, i, p.tube_od, p.x_seat - x0) for i, x0 in enumerate(seats)]
    y_front = min(sa.y + p.mount_slots[0][0], sb.y + p.mount_slots[1][0]) - r
    webs = [
        _x_box(max(seats), p.x_seat, (sa.y - p.web_t / 2, sa.y + p.web_t / 2, sb.z, sa.z)),      # tube to tube
        _x_box(p.x_c0, p.x_seat, (sa.y, p.fan_cy, p.web_z - p.web_t / 2, p.web_z + p.web_t / 2)),  # to the duct
        # the fan plate carried forward under both tubes
        _x_box(p.x_plate, p.x_seat, (y_front, p.fan_cy - p.fan_size / 2 + 2 * p.corner_r, sb.z - r, sa.z + r)),
    ]
    body = neck + [cup, _contraction(p, outer=True), straight, plate, *tubes, *webs]

    # --- air path and screws: one cut, after the fuse so nothing is left inside -------
    air = [
        extrude(_rr(p.x_hs - p.cup_len - p.cut_overshoot, p.port, p.port_r),
                p.x_c0 - p.x_hs + p.cup_len + p.cut_overshoot),
        _contraction(p, outer=False),
        extrude(_rr(p.x_fan, p.bore4, p.bore_r), p.x_seat - p.x_fan + p.cut_overshoot),   # straight
    ]
    # fan screws from the hot-end side: countersunk free hole through the thin plate, so
    # the head's taper bears on the plate and the self-tapping thread only cuts the fan
    fan_screw = CounterSinkHole(p.fan_screw_clear_d / 2, p.fan_screw_cs_d / 2,
                                p.fan_plate_t + p.cut_overshoot, p.fan_screw_cs_angle)
    # mounting screws: from the tube's open end (the fan side) a bore for the head and the
    # hex key down to a 0.6 mm floor, a free hole through the floor; slot where adjustable
    ov = p.cut_overshoot
    mounts = [
        cut
        for i, x0 in enumerate(seats)
        for cut in (_slot(p, x0 - ov, i, p.screw_clear_d, p.membrane_t + 2 * ov),
                    _slot(p, x0 + p.membrane_t, i, p.screw_bore_d, p.x_seat - x0 - p.membrane_t + ov))
    ]
    return body - [*air, *(_fan_grid(p, p.x_plate, TOWARDS_HEAD) * fan_screw), *mounts]


def to_print(part: Part, p: Params | None = None) -> Part:
    """Fan plate down on the bed, fan axis at X = Y = 0."""
    p = p or Params()
    return Pos(0, 0, p.x_seat) * Rot(0, 90, 0) * Pos(0, -p.fan_cy, -p.fan_cz) * part


def fan(p: Params | None = None) -> Part:
    """Reference body of the fan, as mounted."""
    p = p or Params()
    body = Pos(p.x_seat, p.fan_cy, p.fan_cz) * Box(p.fan_t, p.fan_size, p.fan_size,
                                                  align=(Align.MIN, Align.CENTER, Align.CENTER))
    return body - _x_cyl(p.fan_bore, p.x_seat - p.cut_overshoot, p.right_extent + p.cut_overshoot, p.fan_cy, p.fan_cz)


def screw_heads(p: Params | None = None, clear: float = 0.0) -> dict[str, Part]:
    """Heads of the nine right-side screws as they sit on the head."""
    p = p or Params()
    hd = p.head
    return {s.name: s.head(hd.screw_head_d, hd.screw_head_h, clear) for s in hd.right_screws}


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return {"duct": to_print(duct(p), p)}


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    out = {"duct": duct(p), "ref_fan": fan(p)}
    out |= {f"ref_screw_{k}": v for k, v in screw_heads(p).items()}
    step = HEAD.step_parts(p.head)
    if step is None:   # simplified head; the left-side stock blower is removed
        gone = ("stock_blower", "stock_blower_duct", "stock_blower_plate")
        out |= {f"ref_{k}": v for k, v in HEAD.bodies(p.head).items() if k not in gone}
    else:
        out |= {f"ref_{k}": v for k, v in step.items() if k != "30mm_fan_ASM"}
    return out
