"""Printed housing for the Ender 3 S1 print head (Sprite): Noctua heatsink fan + CR-Touch.

Replaces the stock black housing, the 3010 heatsink blower and its elbow duct. Three
printed parts, all in the print head frame of ``sprite_printhead`` (origin = nozzle tip,
X right, Y back towards the gantry, Z up, mm):

* ``back_plate`` - the stock housing's back plate: the 2.8 mm spacer between the
  gearbox and the breakout board that covers the board's front, carries the board on two
  screws and has the stock tab under the side-plate screw. It stays on the head; a post
  on its front face takes the fan module.
* ``fan_duct`` - the fan module: a Noctua NF-A4x10 on the left side of the head, its
  intake face flush with the CR-Touch (no extra width), **pushing** air through the
  heatsink fins in the stock direction through a short straight converging duct sealed
  to the heatsink inlet. Above the duct an open box takes the cables and the probe mount.
  Two screws from the left hold it on the back plate's post.
* ``probe_mount`` - the CR-Touch platform in the stock position, screwed to the front of
  the fan module (two screws from the front).

``build()`` lays each part on its print face; ``assembly()`` shows them on the head.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from build123d import (
    Align,
    Box,
    Circle,
    Compound,
    Cylinder,
    Locations,
    Part,
    Plane,
    Polygon,
    Pos,
    RectangleRounded,
    Rot,
    extrude,
    loft,
)

from tools.registry import load_model

HEAD = load_model("sprite_printhead")
MIN = (Align.MIN, Align.MIN, Align.MIN)
BASE = (Align.CENTER, Align.CENTER, Align.MIN)
X_AXIS, Y_AXIS = (1, 0, 0), (0, 1, 0)
#: the head-frame direction that points up when each part lies on the bed (see PRINT_ROT)
PRINT_UP = {"back_plate": (0, -1, 0), "fan_duct": (1, 0, 0), "probe_mount": (0, 0, 1)}


# ------------------------------------------------------------------------ parameters
@dataclass(frozen=True)
class Params:
    head: object = field(default_factory=HEAD.Params)   # sprite_printhead.Params

    # --- general ----------------------------------------------------------------------
    cut_overshoot: float = 1.0    # cutters stick out of the faces they cut, mm
    fuse_overlap: float = 0.01    # added features sink this far into their parent, mm
    part_gap: float = 0.2         # air between a part and a neighbour it is not screwed to, mm
    mate_gap: float = 0.05        # between faces a screw pulls together, mm
    min_wall: float = 1.2         # AGENTS.md §6
    max_overhang: float = 45.0    # deg from vertical, in print orientation
    roof: float = 55.0            # deg from horizontal: roofs of horizontal holes and slots
                                  # (OrcaSlicer still supports an exact 45 deg)

    # --- fan: Noctua NF-A4x10 24V PWM ---------------------------------------------------
    fan_size: float = 40.0        # frame, mm
    fan_t: float = 10.0           # frame thickness, mm (NF-A4x20: 20, then wider than the probe)
    fan_hole_pitch: float = 32.0  # square hole pattern, mm
    fan_bore: float = 38.0        # air opening of the frame, mm (reference body only)
    fan_cy: float = -7.6          # fan axis Y: front edge 0.7 mm behind the CR-Touch body
    fan_cz: float = 29.0          # fan axis Z = heatsink centre height: duct symmetric in Z
    #: fan holes used, as (sign Y, sign Z) of the hole pattern: front-bottom, front-top,
    #: rear-bottom. Rear-top (Y +8.4, Z 45) would need a boss inside the back plate.
    fan_screws: tuple[tuple[int, int], ...] = ((-1, -1), (-1, 1), (1, -1))
    fan_pilot_d: float = 2.7      # M3 cutting its own thread in PETG, mm
    fan_pilot_depth: float = 8.0  # M3 x 16 through the 10 mm frame: 6 mm of thread, mm
    fan_boss_d: float = 6.0       # boss around each pilot, mm

    # --- duct ---------------------------------------------------------------------------
    face_gap: float = 0.3         # duct mouth -> heatsink inlet face, mm
    back_cover: float = 0.2       # port stops this far in front of the heatsink's back, mm
    open_half: float = 18.0       # half size of the duct inlet at the fan, mm
    open_r: float = 14.0          # its corner radius: keeps the front pilots in material, mm
    wall_fan: float = 1.5         # duct wall at the fan end, mm
    wall: float = 1.2             # duct wall at the mouth, mm
    mouth_r: float = 0.5          # corner radius of the port, mm
    side_t: float = 2.0           # fan plate = left wall of the module, mm

    # --- module box above the duct (cables, probe mount) --------------------------------
    box_top: float = 66.0         # top of the module, below the extruder lever (Z 71.6), mm
    top_t: float = 2.0
    front_t: float = 2.0
    front_z0: float = 44.0        # bottom edge of the front wall, mm
    block_w: float = 6.0          # block behind the front wall for the probe-mount pilots (X), mm
    block_d: float = 6.0          # its depth (Y), mm
    block_z0: float = 46.0
    fan_cable_slot: tuple[float, float, float, float] = (-5.0, 1.0, 50.5, 53.0)   # Y0, Y1, Z0, Z1
    #: cable exit at the top-left corner (Y0, Y1, Z0, X1), open to the left and the top, with a
    #: pointed end at X1: the cables leave left of the extruder lever and run back outside
    #: the fan plate
    exit_slot: tuple[float, float, float, float] = (-6.0, 1.5, 62.0, -27.0)
    probe_cable_x0: float = -22.4  # notch in the front wall from here to the right edge, mm
    probe_cable_z1: float = 54.0

    # --- module <-> back plate ------------------------------------------------------------
    post_w: float = 7.0           # post on the back plate, X, mm
    post_y0: float = 2.0          # its front face, mm
    post_z: tuple[float, float] = (53.0, 63.8)
    post_screw_y: float = 5.1
    post_screw_zs: tuple[float, ...] = (56.0, 61.0)
    clear_d: float = 3.4          # M3 clearance, mm
    pilot_d: float = 2.7          # M3 self-tapping pilot, mm

    # --- back plate: the stock housing's back plate (STEP, solid 0 of the bracket ASM) ---
    plate_t: float = 2.8          # stock spacer between gearbox (Y 7.0) and board (Y 11.0), mm
    plate_x0: float = -30.6       # covers the board's left edge (X -30.28) by 0.3, mm
    plate_x1: float = 23.8        # stock
    plate_z: tuple[float, float] = (22.2, 72.7)   # stock
    pcb_screws: tuple[tuple[float, float], ...] = ((-27.4, 69.7), (20.6, 69.7))   # (X, Z), stock
    pcb_pilot_d: float = 2.2      # stock Ø2.25: the board's own (M2.5 self-tapping) screws, mm
    pcb_boss_d: float = 6.0       # bosses in front of the plate at those screws, mm
    pcb_boss_y0: float = 7.2      # their front face: 3.8 mm of thread (stock 4.3), clear of the gearbox, mm
    bracket_screws: tuple[tuple[float, float], ...] = ((-6.8, 49.5), (7.2, 49.5))  # (X, Z)
    #: clearance holes of the stock plate whose use is unknown: (X, Z, d)
    stock_holes: tuple[tuple[float, float, float], ...] = ((-12.3, 27.6, 3.75), (18.1, 27.7, 7.0))
    throat_notch: tuple[float, float, float] = (-5.4, 6.6, 30.2)   # X0, X1, top Z, stock
    plug_notch: tuple[float, float, float] = (17.2, 32.7, 36.8)    # X0, Z0, Z1: white plug, open right
    pin_w: float = 0.5            # square pins of the board's top connectors: 2 rows (pcb_pins)
    pin_clear: float = 0.2        # around them in the V-grooves of the back face, mm
    lip_y0: float = 7.2           # lip in front of the grooves (gearbox back face Y 7.0), mm
    lip_z: tuple[float, float] = (65.4, 71.0)
    tab_x1: float = 26.5          # stock tab in the notch of the bracket's side plate
    tab_z: tuple[float, float] = (53.5, 60.5)
    tab_screw: tuple[float, float] = (0.0, 57.0)   # (Y, Z): side-plate screw through the tab

    # --- probe mount: stock CR-Touch, stock position ------------------------------------
    probe_holes: tuple[tuple[float, float], ...] = ((-29.9, -50.8), (-29.9, -32.8))   # (X, Y), STEP
    probe_pilot_d: float = 2.7
    platform_t: float = 3.5       # stock
    platform_x: tuple[float, float] = (-35.9, -19.0)
    platform_y1: float = -28.0    # back edge of the platform: in front of the fan, mm
    probe_boss_d: float = 6.5
    probe_boss_h: float = 3.0     # 6.5 mm of thread with the platform
    probe_notch: tuple[float, float, float] = (-46.8, -36.8, -24.4)   # Y0, Y1, X1: connector, open left
    mount_t: float = 2.0          # upright plate on the module's front wall
    mount_x: tuple[float, float] = (-31.2, -22.5)   # stops short of the probe-cable notch
    mount_z1: float = 63.8
    mount_screw_x: float = -26.8   # heads clear the rear probe boss and the gusset
    mount_screw_zs: tuple[float, ...] = (51.0, 60.0)
    gusset_w: float = 1.2
    gusset_d: float = 6.4         # gusset depth (Y) in front of the upright, mm
    gusset_h: float = 7.5

    # --- keep-outs that the simplified head lacks (STEP, for CI) ------------------------
    pcb_pins: object = HEAD.Box(-14.8, 7.7, 9.6, 11.0, 66.96, 69.46)
    pcb_plug: object = HEAD.Box(17.66, 18.56, 9.19, 11.0, 33.18, 36.32)
    bracket_back: object = HEAD.Box(-29.3, 22.9, 16.5, 19.5, 8.5, 65.5)
    #: the bracket's side plate (sprite_printhead's right_plate starts at the gearbox, X 23.5)
    bracket_side: object = HEAD.Box(23.9, 26.92, -22.5, 15.5, 36.0, 60.5)
    bracket_notch: object = HEAD.Box(23.5, 26.92, -4.0, 11.5, 53.0, 60.5)   # cut from it: the tab's place
    lever: object = HEAD.Box(-28.0, -18.5, -9.4, 5.1, 71.6, 82.5)
    part_shroud: object = HEAD.Box(-19.3, 24.3, -61.9, -16.2, 2.0, 33.8)    # metal "Caution Hot"
    #: screw heads on the left face of the gearbox that the stock elbow had recesses for (Y, Z)
    left_heads: tuple[tuple[float, float], ...] = ((-12.0, 57.0), (0.0, 57.0), (-19.0, 55.5))
    left_head_d: float = 6.0
    left_head_h: float = 3.0

    # ------------------------------------------------------------------ derived, fan + duct
    @property
    def x_intake(self) -> float:   # fan intake face = leftmost point
        return self.head.probe.x0

    @property
    def x_seat(self) -> float:     # fan outlet face = module's left face
        return self.x_intake + self.fan_t

    @property
    def x_mouth(self) -> float:    # duct mouth, just clear of the heatsink inlet
        return self.head.heatsink.x0 - self.face_gap

    @property
    def y_front(self) -> float:    # module front face = fan front edge
        return self.fan_cy - self.fan_size / 2

    @property
    def port(self) -> tuple[float, float, float, float]:
        """Air opening of the mouth (Y0, Y1, Z0, Z1): the heatsink inlet face."""
        h = self.head.heatsink
        return h.y0, h.y1 - self.back_cover, h.z0, h.z1

    @property
    def inlet(self) -> tuple[float, float, float, float]:
        """Air opening at the fan (Y0, Y1, Z0, Z1); its back is level with the port's."""
        return (self.fan_cy - self.open_half, self.port[1],
                self.fan_cz - self.open_half, self.fan_cz + self.open_half)

    @property
    def duct_back(self) -> float:  # outer back face of the module
        return self.port[1] + self.wall

    @property
    def plate_y(self) -> tuple[float, float]:
        y1 = self.head.pcb.y0
        return y1 - self.plate_t, y1

    def fan_holes(self) -> list[tuple[float, float]]:
        """(Y, Z) of the fan screws used."""
        h = self.fan_hole_pitch / 2
        return [(self.fan_cy + sy * h, self.fan_cz + sz * h) for sy, sz in self.fan_screws]

    @property
    def length(self) -> float:     # fan to mouth, mm
        return self.x_mouth - self.x_seat

    @property
    def pin_rows(self) -> tuple[float, float]:
        """Z of the two pin rows of the board's top connectors."""
        b = self.pcb_pins
        return b.z0 + self.pin_w / 2, b.z1 - self.pin_w / 2

    @property
    def groove_h(self) -> float:
        """Depth of the V-grooves (from the back face) that clear the pins."""
        depth = self.plate_y[1] - self.pcb_pins.y0 + self.pin_clear
        return depth + (self.pin_w / 2 + self.pin_clear) * math.tan(math.radians(self.roof))

    @property
    def groove_x(self) -> tuple[float, float]:
        return self.pcb_pins.x0 - self.pin_clear, self.pcb_pins.x1 + self.pin_clear


# -------------------------------------------------------------------------- geometry
def _span(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float) -> Part:
    """Box between layout coordinates (one-off features bounded by the layout)."""
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=MIN)


def _rod_x(d: float, length: float) -> Part:
    """Cylinder from the origin along +X."""
    return Rot(0, 90, 0) * Cylinder(d / 2, length, align=BASE)


def _rod_y(d: float, length: float) -> Part:
    """Cylinder from the origin along +Y."""
    return Rot(-90, 0, 0) * Cylinder(d / 2, length, align=BASE)


def _rod_z(d: float, length: float) -> Part:
    return Cylinder(d / 2, length, align=BASE)


def _teardrop(d: float, length: float, axis: tuple, up: tuple, roof: float) -> Part:
    """Horizontal hole from the origin along `axis`, pointed towards `up` (the print
    orientation's +Z) so that its roof slopes at `roof` deg and prints without support."""
    r, b = d / 2, math.radians(roof)
    x_dir = (up[1] * axis[2] - up[2] * axis[1], up[2] * axis[0] - up[0] * axis[2],
             up[0] * axis[1] - up[1] * axis[0])               # up x axis: local y = up
    profile = Circle(r) + Polygon((r * math.sin(b), r * math.cos(b)), (0, r / math.cos(b)),
                                  (-r * math.sin(b), r * math.cos(b)), (0, 0), align=None)
    return extrude(Plane((0, 0, 0), x_dir=x_dir, z_dir=axis) * profile, length, dir=axis)


def _rr(x: float, r: tuple[float, float, float, float], radius: float):
    """Rounded rectangle (Y0, Y1, Z0, Z1) on the plane X = x (local x = Y, local y = Z)."""
    y0, y1, z0, z1 = r
    return Plane.YZ.offset(x) * Pos((y0 + y1) / 2, (z0 + z1) / 2) * RectangleRounded(y1 - y0, z1 - z0, radius)


def _grow(r: tuple[float, float, float, float], d: float, back: float) -> tuple[float, float, float, float]:
    """Outline r grown by d at the front, top and bottom, by `back` at the back."""
    y0, y1, z0, z1 = r
    return y0 - d, y1 + back, z0 - d, z1 + d


def air(p: Params) -> Part:
    """Air path: fan inlet -> straight converging loft -> heatsink port (with overshoot)."""
    o = p.cut_overshoot
    inlet = _rr(p.x_seat - o, p.inlet, p.open_r)
    port = _rr(p.x_mouth, p.port, p.mouth_r)
    return extrude(inlet, o) + [loft([_rr(p.x_seat, p.inlet, p.open_r), port]), extrude(port, o)]


def fan_duct(p: Params | None = None) -> Part:
    """The fan module as mounted on the head."""
    p = p or Params()
    o, fo = p.cut_overshoot, p.fuse_overlap
    xs, xm, yf, yb = p.x_seat, p.x_mouth, p.y_front, p.duct_back
    back = yb - p.port[1]

    shell = loft([_rr(xs, _grow(p.inlet, p.wall_fan, back), p.open_r + p.wall_fan),
                  _rr(xm, _grow(p.port, p.wall, back), p.mouth_r + p.wall)])
    fz0 = p.fan_cz - p.fan_size / 2
    side = _span(xs, xs + p.side_t, yf, yb, fz0, p.box_top)
    # the fan's rear-bottom corner reaches behind the module, below the back plate
    side_ext = _span(xs, xs + p.side_t, yb - fo, p.fan_cy + p.fan_size / 2, fz0,
                     p.plate_z[0] - p.part_gap)
    top = _span(xs, xm, yf, yb, p.box_top - p.top_t, p.box_top)
    front = _span(xs, xm, yf, yf + p.front_t, p.front_z0, p.box_top)
    block = _span(xs + p.side_t - fo, xs + p.side_t + p.block_w, yf + p.front_t - fo,
                  yf + p.front_t + p.block_d, p.block_z0, p.box_top - p.top_t + fo)
    bosses = Locations(*[(xs, y, z) for y, z in p.fan_holes()]) * _rod_x(p.fan_boss_d, p.fan_pilot_depth)
    body = shell + [side, side_ext, top, front, block] + bosses

    sy0, sy1, sz0, sz1 = p.fan_cable_slot
    ey0, ey1, ez0, ex1 = p.exit_slot
    apex = ex1 + (ey1 - ey0) / 2 * math.tan(math.radians(p.roof))
    exit_slot = extrude(Plane.XY.offset(ez0) * Polygon(
        (xs - o, ey0), (ex1, ey0), (apex, (ey0 + ey1) / 2), (ex1, ey1), (xs - o, ey1), align=None),
        p.box_top + o - ez0, dir=(0, 0, 1))
    cuts = [
        air(p),
        *(Locations(*[(xs - o, y, z) for y, z in p.fan_holes()]) * _rod_x(p.fan_pilot_d, p.fan_pilot_depth + o)),
        *(Locations(*[(xs - o, p.post_screw_y, z) for z in p.post_screw_zs])
          * _rod_x(p.clear_d, p.side_t + 2 * o)),
        *(Locations(*[(p.mount_screw_x, yf - o, z) for z in p.mount_screw_zs])
          * _teardrop(p.pilot_d, p.front_t + p.block_d + 2 * o, Y_AXIS, PRINT_UP["fan_duct"], p.roof)),
        _span(xs - o, xs + p.side_t + o, sy0, sy1, sz0, sz1),                     # fan cable in
        exit_slot,                                                                  # cables out
        _span(p.probe_cable_x0, xm + o, yf - o, yf + p.front_t + o,               # probe cable in
              p.front_z0 - o, p.probe_cable_z1),
    ]
    return body - cuts


def back_plate(p: Params | None = None) -> Part:
    """The back plate as mounted on the head."""
    p = p or Params()
    o, fo = p.cut_overshoot, p.fuse_overlap
    up = PRINT_UP["back_plate"]
    y0, y1 = p.plate_y
    z0, z1 = p.plate_z
    plate = _span(p.plate_x0, p.plate_x1, y0, y1, z0, z1)

    gx0, gx1 = p.groove_x
    lip = _span(gx0 - p.min_wall, gx1 + p.min_wall, p.lip_y0, y0 + fo, *p.lip_z)
    bosses = Locations(*[(x, p.pcb_boss_y0, z) for x, z in p.pcb_screws]) * _rod_y(
        p.pcb_boss_d, y0 - p.pcb_boss_y0 + fo)
    ty, tz = p.tab_screw
    tr = (p.tab_z[1] - p.tab_z[0]) / 2
    tab_len = p.tab_x1 - p.plate_x1 + fo
    tab = [_span(p.plate_x1 - fo, p.tab_x1, y0, y1, *p.tab_z),        # plate's right end, wider
           _span(p.plate_x1, p.tab_x1, ty, y0 + fo, *p.tab_z),           # fin forward to the screw
           Pos(p.plate_x1, ty, tz) * _rod_x(2 * tr, tab_len - fo)]       # round end
    post_x0 = p.x_seat + p.side_t + p.mate_gap
    post = _span(post_x0, post_x0 + p.post_w, p.post_y0, y0 + fo, *p.post_z)
    body = plate + [lip, post, *tab] + bosses

    tx0, tx1, tz1 = p.throat_notch
    nx0, nz0, nz1 = p.plug_notch
    # V-groove over each pin row, apex towards the front: its sides are the print's roof
    h, k = p.groove_h, 1 / math.tan(math.radians(p.roof))
    vee = extrude(Plane.YZ * Polygon((-h, 0), (o, (h + o) * k), (o, -(h + o) * k), align=None), gx1 - gx0,
                  dir=X_AXIS)
    grooves = Pos(gx0, y1, 0) * Locations(*[(0, 0, z) for z in p.pin_rows]) * vee
    cuts = [
        *(Locations(*[(x, p.pcb_boss_y0 - o, z) for x, z in p.pcb_screws])
          * _rod_y(p.pcb_pilot_d, y1 - p.pcb_boss_y0 + 2 * o)),
        *(Locations(*[(x, y0 - o, z) for x, z in p.bracket_screws]) * _rod_y(p.clear_d, p.plate_t + 2 * o)),
        # the stock clearance holes differ in diameter, so one rod each
        *[Pos(x, y0 - o, z) * _rod_y(d, p.plate_t + 2 * o) for x, z, d in p.stock_holes],
        _span(tx0, tx1, y0 - o, y1 + o, z0 - o, tz1),
        _span(nx0, p.plate_x1 + o, y0 - o, y1 + o, nz0, nz1),
        *grooves,
        Pos(p.plate_x1 - o, ty, tz) * _teardrop(p.clear_d, p.tab_x1 - p.plate_x1 + 2 * o, X_AXIS, up, p.roof),
        *(Locations(*[(post_x0 - o, p.post_screw_y, z) for z in p.post_screw_zs])
          * _teardrop(p.pilot_d, p.post_w + 2 * o, X_AXIS, up, p.roof)),
    ]
    return body - cuts


def probe_mount(p: Params | None = None) -> Part:
    """The CR-Touch platform as mounted on the head."""
    p = p or Params()
    o, fo = p.cut_overshoot, p.fuse_overlap
    zt = p.head.probe.z1 + p.mate_gap          # platform underside on the probe's top face
    zp = zt + p.platform_t
    y_up1 = p.y_front - p.mate_gap             # upright rests on the module's front wall
    y_up0 = y_up1 - p.mount_t
    platform = _span(*p.platform_x, p.head.probe.y0, p.platform_y1, zt, zp)
    under_upright = _span(*p.mount_x, p.platform_y1 - fo, y_up1, zt, zp)
    upright = _span(*p.mount_x, y_up0, y_up1, zp - fo, p.mount_z1)
    bosses = Locations(*[(x, y, zp - fo) for x, y in p.probe_holes]) * _rod_z(p.probe_boss_d, p.probe_boss_h + fo)
    # one gusset at the right edge of the upright; on the left the rear probe boss,
    # fused to the upright, does the same job (a gusset there would cover its pilot)
    gusset = Pos(p.mount_x[1] - p.gusset_w, y_up0 + fo, zp - fo) * Box(
        p.gusset_w, p.gusset_d + fo, p.gusset_h + fo, align=(Align.MIN, Align.MAX, Align.MIN))
    body = platform + [under_upright, upright, gusset] + bosses

    ny0, ny1, nx1 = p.probe_notch
    cuts = [
        *(Locations(*[(x, y, zt - o) for x, y in p.probe_holes])
          * _rod_z(p.probe_pilot_d, p.platform_t + p.probe_boss_h + 2 * o)),
        _span(p.platform_x[0] - o, nx1, ny0, ny1, zt - o, zp + o),
        *(Locations(*[(p.mount_screw_x, y_up0 - o, z) for z in p.mount_screw_zs])
          * _teardrop(p.clear_d, p.mount_t + 2 * o, Y_AXIS, PRINT_UP["probe_mount"], p.roof)),
    ]
    return body - cuts


def fan(p: Params | None = None) -> Part:
    """Reference body of the fan, as mounted."""
    p = p or Params()
    frame = _span(p.x_intake, p.x_seat, p.fan_cy - p.fan_size / 2, p.fan_cy + p.fan_size / 2,
                  p.fan_cz - p.fan_size / 2, p.fan_cz + p.fan_size / 2)
    return frame - Pos(p.x_intake - 1, p.fan_cy, p.fan_cz) * _rod_x(p.fan_bore, p.fan_t + 2)


def keepouts(p: Params | None = None) -> dict[str, Part]:
    """What the simplified head of ``sprite_printhead`` lacks, from the STEP file."""
    p = p or Params()
    heads = Locations(*[(p.head.heatsink.x0 - p.left_head_h, y, z) for y, z in p.left_heads]) * _rod_x(
        p.left_head_d, p.left_head_h)
    b = p.pcb_pins     # envelope of both rows; one box per row
    row = Box(b.x1 - b.x0, b.y1 - b.y0, p.pin_w, align=MIN)
    rows = Pos(b.x0, b.y0, -p.pin_w / 2) * Locations(*[(0, 0, z) for z in p.pin_rows]) * row
    names = ("pcb_plug", "bracket_back", "lever", "part_shroud")
    return {n: getattr(p, n).solid() for n in names} | {"left_heads": heads[0] + heads[1:],
                                                        "pcb_pins": rows[0] + rows[1:]}


def head_bodies(p: Params | None = None) -> dict[str, Part]:
    """Simplified head without the removed stock parts, plus the keep-outs."""
    p = p or Params()
    gone = ("stock_blower", "stock_blower_duct", "stock_blower_plate")
    out = {k: v for k, v in HEAD.bodies(p.head).items() if k not in gone}
    out["right_plate"] = p.bracket_side.solid() - p.bracket_notch.solid()
    return out | keepouts(p)


def step_head(p: Params | None = None) -> dict[str, Part] | None:
    """STEP head without the stock housing (largest solid of the bracket ASM) and the blower."""
    p = p or Params()
    step = HEAD.step_parts(p.head)
    if step is None:
        return None
    out = {k: v for k, v in step.items() if k not in ("30mm_fan_ASM", ASM_NAME)}
    rest = sorted(step[ASM_NAME].solids(), key=lambda s: -s.volume)[1:]
    out["bracket_pcb"] = Compound(rest)
    return out


ASM_NAME = "PCB_fan_shroud_print_head_gantry_bracket_ASM"


def stock_housing(p: Params | None = None):
    """The stock housing solid from the STEP file, or None."""
    p = p or Params()
    step = HEAD.step_parts(p.head)
    return None if step is None else max(step[ASM_NAME].solids(), key=lambda s: s.volume)


# --------------------------------------------------------------------- print / views
def _lay(part: Part, rot: Rot) -> Part:
    """Turn a part onto the bed (rot), lowest point on Z = 0, centred in X/Y."""
    turned = rot * part
    b = turned.bounding_box()
    return Pos(-(b.min.X + b.max.X) / 2, -(b.min.Y + b.max.Y) / 2, -b.min.Z) * turned


#: print orientation of each part: back plate on its back face, fan module on its fan
#: face, probe mount on the underside of its platform
PRINT_ROT = {"back_plate": Rot(-90, 0, 0), "fan_duct": Rot(0, -90, 0), "probe_mount": Rot(0, 0, 0)}
PARTS = {"back_plate": back_plate, "fan_duct": fan_duct, "probe_mount": probe_mount}

#: M3 screws (quantity, length mm, joint), all cutting their own thread in Ø2.7 pilots
SCREWS = ((3, 16, "fan"), (2, 8, "module"), (2, 10, "probe_mount"))


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return {name: _lay(make(p), PRINT_ROT[name]) for name, make in PARTS.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    out = {name: make(p) for name, make in PARTS.items()} | {"ref_fan": fan(p)}
    step = step_head(p)
    if step is None:
        head = head_bodies(p)
    else:   # the components around the housing; the rest only clutters the view
        head = {k: step[k] for k in REF_STEP}
    return out | {f"ref_{k}": v for k, v in head.items()}


#: STEP components shown in assembly()
REF_STEP = ("Extruer_gearbox_cover", "Extruer_gearbox_mainframe", "Extruder_throat_heatsink",
            "Nema_17_42-26_extruder", "Creality_Z_probe", "bracket_pcb", "Part_cooling_fan_shroud",
            "Extruder_heat_block_sleeve", "Nozzle")
