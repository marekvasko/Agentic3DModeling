"""Room sensor: compact tape-mounted case for a battery T/H/P + radar presence node.

Holds (see ``models/electronic_components``): Seeed XIAO ESP32-C3, HLK-LD2410S radar,
GMT130 1.3" display, BME280 breakout, LiPo 104050 and a 40 mm wide perfboard that the
modules are soldered to by their existing pin headers.

Stack, back to front (case frame Z): tape face - back wall - battery - carrier plate -
solder joints - perfboard - modules - front cover. All modules sit on the front of the
board, the battery behind it. The BME280 lives in its own ventilated bay at the bottom,
behind a partition, as far as possible from the XIAO at the top.

Printed parts
    ``base``     back tray: battery pocket, steps for the carrier, walls, USB slot,
                 sensor bay with vents.   Prints back (tape face) down.
    ``carrier``  plate between battery and board: keeps solder joints off the pouch,
                 seats the board, supports the free edge of the display. Prints flat.
    ``cover``    front: display window, radar window (thin wall), vents, snap lips.
                 Prints front face down.

Case frame = print frame of ``base``: X = width, Y = up the wall (USB at +Y, sensor bay
at -Y... i.e. at Y = 0), Z = out of the wall (Z = 0 is the tape face). ``assembly()``
turns it into the repo convention (Z up, front towards the viewer at -Y).

Every position is derived from ``Params`` and the component dataclasses: the module
pins land on perfboard holes chosen by ``*_col`` / ``*_row``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from functools import lru_cache

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Part,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    chamfer,
    extrude,
    loft,
)

from tools.registry import load_model

C = load_model("electronic_components")


@dataclass(frozen=True)
class Params:
    parts: object = field(default_factory=C.Params)   # bought parts (dataclasses, mm)

    # --- shell
    wall: float = 1.6            # side walls
    back_t: float = 1.2          # back wall (tape face)
    front_t: float = 1.2         # front cover plate
    partition_t: float = 1.2     # wall between main cavity and sensor bay
    corner_r: float = 2.5        # outer corner radius (vertical edges)
    front_chamfer: float = 0.5   # chamfer round the front face

    # --- fits
    fit: float = 0.5             # clearance modules / board to cavity walls
    usb_gap: float = 0.3         # XIAO USB-end PCB edge to the top inner wall
    part_gap: float = 0.5        # tallest part (USB shell) to the cover inside
    slide: float = 0.15          # clearance of printed part to printed part

    # --- perfboard layout (hole indices of the stock board; col 0 = left, row 0 = top)
    xiao_col: int = 0            # column of the XIAO's left pin row (right row = +6)
    xiao_row: int = 1            # row of the XIAO's pins nearest the USB end
    radar_col: int = 8           # column of the radar's OT2 pin (leftmost from the front)
    radar_row: int = 1           # row of the radar's 5 pins
    display_col: int = 0         # column of the display's 7 pins (display lies landscape)
    display_row: int = 11        # row of the display's top pin
    snap_top_row: int = 0        # board is snapped through this row ...
    snap_bottom_row: int = 18    # ... and this one (rows between remain)

    # --- battery pocket
    pocket_fit: float = 0.5      # total play of the battery in X and in Y
    pocket_z_play: float = 0.2   # on top of datasheet thickness + swelling
    step_w: float = 1.0          # ledge each side of the pocket that carries the carrier

    # --- carrier
    carrier_t: float = 1.0       # plate between battery and solder joints
    solder_clear: float = 2.2    # plate to board: room for trimmed pins / wiring
    pin_stub: float = 1.5        # header pins trimmed to this below the board
    rail_w: float = 2.0          # board seat rails under the board's long edges
    lead_slot_w: float = 4.0     # battery-lead windows in the partition (X) ...
    lead_slot_inset: float = 0.5 # ... from the pocket's right-hand wall
    lead_low_h: float = 5.5      # lower window: out of the battery pocket (Z height)
    lead_low_z: float = 1.5      # ... starting this far above the pocket floor
    lead_high_h: float = 2.8     # upper window: back in above the carrier plate
    rest_from_centre: float = -2.0   # display rest wall: start X rel. to display centre
    rest_edge_inset: float = 7.0     # ... and stop this far before the display's end
                                     # (leaves the battery leads a way under the board)

    # --- sensor bay (BME280)
    bay_h: float = 6.5           # inside height of the bay (Y)
    bme_x: float = -9.0          # X of the BME280 breakout centre
    bme_pin_z: float = 2.5       # header pin row above the carrier plate top (Z)
    bme_fit: float = 0.25        # clearance round the BME280 PCB in its rails
    bme_rail_t: float = 1.2      # guide web thickness (no lips: the antenna goes under)
    bme_guide_gap: float = 0.5   # guides end this far behind the cover hooks
    heel_w: float = 3.0          # stop on the back wall behind the PCB's rear edge (X)
    heel_dx: float = 2.0         # ... offset from the PCB centre, away from the sensor can
    heel_t: float = 1.2          # ... (Y)
    heel_lap: float = 1.0        # ... overlap with the PCB (Z)
    hook_l: float = 2.0          # cover hooks: foot length along Z, behind the header
    hook_w: float = 0.8          # ... foot reach under the PCB edge
    hook_t: float = 1.0          # ... foot thickness
    hook_pad_clear: float = 0.4  # ... foot stays this far behind the header solder pads
    pad_r: float = 0.9           # solder pad radius of a header pin
    pin_slot_play: float = 0.45  # play round the header pins in the partition slot
    vent_w: float = 1.6          # vent slot width (bridged, <= 10 mm)
    vent_pitch: float = 4.0      # vent slot pitch
    vent_margin: float = 2.5     # solid wall kept at slot ends
    antenna_fit: float = 0.5     # play round the FPC antenna on the bay's end wall
    side_vent_h: float = 4.5     # side vent slot height (Y) from the end wall (bridged)
    back_vent_l: float = 5.0     # vent slots in the back wall under the bay (Y)
    back_vent_bar: float = 1.2   # bar between two back vent slots
    back_vent_clear: float = 0.6 # back vents keep this far from guides and heel
    coax_notch_w: float = 1.6    # notch in the partition rim for the antenna coax
    coax_notch_h: float = 2.0

    # --- cover
    lip_t: float = 1.2           # snap lip thickness
    lip_h: float = 2.0           # snap lip depth into the tray
    lip_end_inset: float = 6.0   # lips stop this far from the cavity ends
    bead: float = 0.5            # snap bead height (45 deg flanks); engages bead - slide
    groove_play: float = 0.05    # groove deeper than the bead
    groove_over: float = 0.3     # groove longer than the bead, per end
    tab_t: float = 1.2           # locating tabs (no bead) at top wall and partition
    tab_top_w: float = 4.5       # top tab width, between XIAO USB and radar zone
    tab_bottom_w: float = 15.0   # bottom tab width, centred
    tongue_extra: float = 0.5    # pin-slot tongue thicker than the partition by this
    bead_z: float = 1.0          # bead centre below the tray rim
    window_margin: float = 0.5   # window larger than the active area, per side
    window_flare: float = 45.0   # window widens towards the front at this angle (deg)
    ring_t: float = 1.0          # light-block ring round the window, wall thickness
    ring_gap: float = 0.4        # ring to LCD glass
    radar_wall: float = 1.0      # cover thickness in front of the radar (<= lambda/8)
    radar_margin: float = 1.0    # thin zone larger than the radar PCB, per side
    hold_w: float = 1.8          # board hold-down rib width (left margin of the board)
    hold_gap: float = 0.3        # rib to board top
    hold_clear: float = 1.0      # rib starts this far above the display's upper edge
    stop_w: float = 4.0          # BME280 retaining finger width
    stop_t: float = 2.4          # ... and thickness (Y), centred on the PCB
    front_vent_inset: float = 0.8    # front vents shorter than the bay height, per end
    coax_inset: float = 1.0      # coax notch from the right lip
    pry_w: float = 8.0           # pry notch under the cover
    pry_h: float = 0.8

    # --- USB opening
    usb_play: float = 0.4        # opening larger than the USB-C shell, per side


@dataclass(frozen=True)
class Placed:
    """A module in the case frame: PCB centre, PCB bottom Z, rotation about Z (deg)."""

    c: object
    x: float
    y: float
    z: float
    rot: float = 0.0

    @property
    def size(self) -> tuple[float, float]:
        return (self.c.l, self.c.w) if self.rot % 180 else (self.c.w, self.c.l)

    @property
    def x0(self) -> float:
        return self.x - self.size[0] / 2

    @property
    def x1(self) -> float:
        return self.x + self.size[0] / 2

    @property
    def y0(self) -> float:
        return self.y - self.size[1] / 2

    @property
    def y1(self) -> float:
        return self.y + self.size[1] / 2

    def to_case(self, mx: float, my: float) -> tuple[float, float]:
        """Module-frame XY -> case XY."""
        r = self.rot % 360
        dx, dy = {0: (mx, my), 90: (-my, mx), 180: (-mx, -my), 270: (my, -mx)}[r]
        return self.x + dx, self.y + dy

    def pins(self) -> list[tuple[float, float]]:
        return [self.to_case(x, y) for x, y in self.c.pins()]


@dataclass(frozen=True)
class Layout:
    """Everything derived from Params (case frame, mm)."""

    # Z levels
    z_pocket: float      # pocket ceiling = carrier underside = step level
    z_car: float         # carrier plate top
    z_b0: float          # board solder side
    z_b1: float          # board top
    z_mod: float         # module PCB undersides
    z_fi: float          # cover inside = tray rim
    depth: float         # overall depth
    # XY
    x_lo: float
    x_hi: float          # main cavity
    ym0: float
    ym1: float           # main cavity (partition top .. top wall inside)
    y_bay0: float
    y_bay1: float        # sensor bay inside
    height: float
    px0: float
    px1: float
    py0: float
    py1: float           # battery pocket
    board_x: float
    board_y: float       # centre of the *stock* board
    by0: float
    by1: float           # snapped board edges (Y)
    xiao: Placed
    radar: Placed
    display: Placed
    bme_z: float         # BME280 PCB centre Z (it lies in an XZ plane)
    bme_y: float         # BME280 PCB header-side face Y
    bme_pin_zc: float    # Z of the BME280 pin row

    @property
    def ox0(self) -> float:
        return self.x_lo - self._wall

    @property
    def ox1(self) -> float:
        return self.x_hi + self._wall

    _wall: float = 0.0

    @property
    def width(self) -> float:
        return self.ox1 - self.ox0

    @property
    def xc(self) -> float:
        return (self.ox0 + self.ox1) / 2


@lru_cache(maxsize=8)
def layout(p: Params = Params()) -> Layout:
    cp = p.parts
    xi, ra, di, bm, bat, pb = cp.xiao, cp.radar, cp.display, cp.bme, cp.battery, cp.board
    hd = xi.header
    # ---- Z stack
    z_pocket = p.back_t + bat.t_max + bat.swell + p.pocket_z_play
    z_car = z_pocket + p.carrier_t
    z_b0 = z_car + p.solder_clear
    z_b1 = z_b0 + pb.t
    z_mod = z_b1 + hd.spacer_h
    z_fi = z_mod + max(xi.top_h, ra.top_h, di.top_h) + p.part_gap
    depth = z_fi + p.front_t
    # ---- XY, relative to the stock board centre first (board frame)
    hx = lambda col: pb.hole_xy(col, 0)[0]
    hy = lambda row: pb.hole_xy(0, row)[1]
    xiao_c = (hx(p.xiao_col) + xi.row_spacing / 2,
              hy(p.xiao_row) + xi.first_pin_from_usb_edge - xi.l / 2)
    rpx, rpy = ra.pins()[0]                          # OT2 in the radar frame
    radar_c = (hx(p.radar_col) - rpx, hy(p.radar_row) - rpy)
    dpx, dpy = di.pins()[0]                          # display rotated 90: (x,y)->(-y,x)
    disp_c = (hx(p.display_col) + dpy, hy(p.display_row) - (di.n_pins - 1) * hd.pitch - dpx)
    by1 = hy(p.snap_top_row)
    by0 = hy(p.snap_bottom_row)
    xs_min = min(-pb.w / 2, xiao_c[0] - xi.w / 2, radar_c[0] - ra.w / 2, disp_c[0] - di.l / 2)
    xs_max = max(pb.w / 2, xiao_c[0] + xi.w / 2, radar_c[0] + ra.w / 2, disp_c[0] + di.l / 2)
    pocket_w = bat.w_max + p.pocket_fit
    pocket_l = bat.l_max + p.pocket_fit
    cav_w = max(xs_max - xs_min + 2 * p.fit, pocket_w + 2 * p.step_w)
    top = max(xiao_c[1] + xi.l / 2 + p.usb_gap, radar_c[1] + ra.l / 2 + p.fit, by1 + p.fit)
    bottom = min(disp_c[1] - di.w / 2 - p.fit, by0 - p.fit, radar_c[1] - ra.l / 2 - p.fit)
    cav_l = max(top - bottom, pocket_l)
    # ---- shift to the case frame: X centred on the cavity, Y = 0 at the outer bottom
    y_bay0 = p.wall
    y_bay1 = y_bay0 + p.bay_h
    ym0 = y_bay1 + p.partition_t
    ym1 = ym0 + cav_l
    sx = -(xs_min + xs_max) / 2
    sy = ym1 - top
    x_lo, x_hi = -cav_w / 2, cav_w / 2
    pcy = (ym0 + ym1) / 2
    bme_pin_zc = z_car + p.bme_pin_z
    return Layout(
        z_pocket=z_pocket, z_car=z_car, z_b0=z_b0, z_b1=z_b1, z_mod=z_mod, z_fi=z_fi,
        depth=depth, x_lo=x_lo, x_hi=x_hi, ym0=ym0, ym1=ym1, y_bay0=y_bay0, y_bay1=y_bay1,
        height=ym1 + p.wall,
        px0=-pocket_w / 2, px1=pocket_w / 2, py0=pcy - pocket_l / 2, py1=pcy + pocket_l / 2,
        board_x=sx, board_y=sy, by0=by0 + sy, by1=by1 + sy,
        xiao=Placed(xi, xiao_c[0] + sx, xiao_c[1] + sy, z_mod),
        radar=Placed(ra, radar_c[0] + sx, radar_c[1] + sy, z_mod),
        display=Placed(di, disp_c[0] + sx, disp_c[1] + sy, z_mod, 90.0),
        bme_z=bme_pin_zc - (bm.l / 2 - bm.pin_row_from_edge),
        bme_y=y_bay1 - bm.header.spacer_h,
        bme_pin_zc=bme_pin_zc,
        _wall=p.wall,
    )


# ------------------------------------------------------------------------ helpers
def _box(x0, x1, y0, y1, z0, z1) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=Align.MIN)


def _outer(p: Params, L: Layout, z0: float, z1: float) -> Part:
    sk = Pos(L.xc, L.height / 2) * RectangleRounded(L.width, L.height, p.corner_r)
    return Pos(0, 0, z0) * extrude(sk, z1 - z0)


def _diamond_y(x: float, z: float, y0: float, y1: float, b: float) -> Part:
    """Prism along Y with a square-on-its-corner section (half-diagonal ``b``)."""
    s = b * 2 ** 0.5
    return Pos(x, (y0 + y1) / 2, z) * Rot(0, 45, 0) * Box(s, y1 - y0, s)


def _vent_xs(p: Params, L: Layout) -> list[float]:
    span = (L.x_hi - L.x_lo) - 2 * p.vent_margin
    n = int(span // p.vent_pitch) + 1
    return [(i - (n - 1) / 2) * p.vent_pitch for i in range(n)]


def window(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Display window (x0, x1, y0, y1) = active area + margin."""
    a = L.display.c.active_area()
    cx, cy = L.display.to_case(a.cx, a.cy)
    hw, hh = a.sy / 2 + p.window_margin, a.sx / 2 + p.window_margin   # rotated 90
    return cx - hw, cx + hw, cy - hh, cy + hh


def antenna_zone(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Inside face of the bay's end wall, kept closed for the FPC antenna (x0, x1, z0,
    z1): the only all-plastic face big enough, at the edge of the case and away from
    battery and display. The antenna sits against the cover end."""
    a = p.parts.antenna
    hw = a.l / 2 + p.antenna_fit
    return -hw, hw, L.z_fi - a.w - 2 * p.antenna_fit, L.z_fi


def side_vent_z(p: Params, L: Layout) -> tuple[float, float]:
    return p.back_t + p.vent_margin, L.z_fi - 2 * p.vent_margin


def lead_windows(p: Params, L: Layout) -> tuple[float, float, list[tuple[float, float]]]:
    """Battery-lead windows in the partition: (x0, x1, [(z0, z1) lower, upper]).

    The leads leave the pocket through the lower window into the edge of the sensor bay,
    rise there, and come back through the upper window above the carrier plate. They are
    at the end of the partition opposite the BME280."""
    side = 1 if p.bme_x < 0 else -1
    edge = (L.px1 if side > 0 else L.px0) - side * p.lead_slot_inset
    x0, x1 = sorted((edge, edge - side * p.lead_slot_w))
    z_low = p.back_t + p.lead_low_z
    return x0, x1, [(z_low, z_low + p.lead_low_h), (L.z_car + 0.2, L.z_car + 0.2 + p.lead_high_h)]


def bme_hook_z(p: Params, L: Layout) -> tuple[float, float]:
    """Z range where the cover hooks reach under the BME280 PCB: just behind the header."""
    z1 = L.bme_pin_zc - p.pad_r - p.hook_pad_clear
    return z1 - p.hook_l, z1


def bme_heel_x(p: Params) -> tuple[float, float]:
    """Heel X range: on the mounting-hole half of the PCB, clear of the sensor can."""
    bm = p.parts.bme
    c = p.bme_x + (p.heel_dx if bm.sensor_cx < 0 else -p.heel_dx)
    return c - p.heel_w / 2, c + p.heel_w / 2


def back_vent_xs(p: Params, L: Layout) -> list[float]:
    """Back-wall vent slot centres under the bay: as many as fit between the guides,
    the heel and the walls, so that slots end up right under the sensor can too."""
    bm = p.parts.bme
    blocked = [bme_heel_x(p)]
    for s in (-1, 1):
        xe = p.bme_x + s * (bm.w / 2 + p.bme_fit)
        blocked.append(tuple(sorted((xe, xe + s * p.bme_rail_t))))
    edges = [L.x_lo + p.vent_margin - p.back_vent_clear]
    for a, b in sorted(blocked):
        edges += [a, b]
    edges.append(L.x_hi - p.vent_margin + p.back_vent_clear)
    pitch = p.vent_w + p.back_vent_bar
    out: list[float] = []
    for a, b in zip(edges[::2], edges[1::2]):
        a, b = a + p.back_vent_clear, b - p.back_vent_clear
        n = int((b - a - p.vent_w) // pitch) + 1 if b - a >= p.vent_w else 0
        out += [(a + b) / 2 + (i - (n - 1) / 2) * pitch for i in range(n)]
    return out


def back_vent_y(p: Params, L: Layout) -> tuple[float, float]:
    """Back vents start at the end wall, so they open into the gap in front of the sensor."""
    return L.y_bay0, L.y_bay0 + p.back_vent_l


def pin_slot(p: Params, L: Layout) -> tuple[float, float, float]:
    """Slot in the partition for the BME280 header pins (x0, x1, z0); open to the rim."""
    bm = p.parts.bme
    half = (bm.n_pins - 1) / 2 * bm.header.pitch + bm.header.pin_w / 2 + p.pin_slot_play
    return p.bme_x - half, p.bme_x + half, L.bme_pin_zc - bm.header.pin_w / 2 - p.pin_slot_play


def coax_notch(p: Params, L: Layout) -> tuple[float, float, float]:
    """Notch in the partition rim for the antenna coax (x0, x1, z0), right-hand side:
    the coax leaves the feed to the right, runs up the channel between the display PCB
    and the right wall, under the radar and up between radar and XIAO to the U.FL."""
    x1 = L.x_hi - p.slide - p.lip_t - p.coax_inset
    return x1 - p.coax_notch_w, x1, L.z_fi - p.coax_notch_h


def locating_tabs(p: Params, L: Layout) -> list[tuple[float, float, float, float]]:
    """Plain lips of the cover that fix it along Y (x0, x1, y0, y1): one inside the top
    wall between the USB shell and the radar zone, one against the partition."""
    top_x1 = L.radar.x0 - p.radar_margin
    return [(top_x1 - p.tab_top_w, top_x1, L.ym1 - p.slide - p.tab_t, L.ym1 - p.slide),
            (-p.tab_bottom_w / 2, p.tab_bottom_w / 2, L.ym0 + p.slide,
             L.ym0 + p.slide + p.tab_t)]


def usb_opening(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """USB-C opening in the top wall (x0, x1, z0, z1)."""
    xi = L.xiao.c
    return (L.xiao.x - xi.usb_w / 2 - p.usb_play, L.xiao.x + xi.usb_w / 2 + p.usb_play,
            L.z_mod + xi.t - p.usb_play, L.z_fi)


def lips(p: Params, L: Layout) -> list[tuple[float, float, float, float, int]]:
    """Snap lips of the cover: (x0, x1, y0, y1, outward sign)."""
    y0, y1 = L.ym0 + p.lip_end_inset, L.ym1 - p.lip_end_inset
    out = []
    for x0, x1, s in ((L.x_lo + p.slide, L.x_lo + p.slide + p.lip_t, -1),
                      (L.x_hi - p.slide - p.lip_t, L.x_hi - p.slide, 1)):
        top = y1
        if L.radar.x0 - p.radar_margin < x1 and L.radar.x1 + p.radar_margin > x0:
            top = min(y1, L.radar.y0 - p.radar_margin)   # nothing in front of the radar
        out.append((x0, x1, y0, top, s))
    return out


def rest_wall(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Display rest on the carrier (x0, x1, y0, y1): under the display's lower edge."""
    d = L.display
    return (d.x + p.rest_from_centre, d.x1 - p.rest_edge_inset, d.y0, L.by0 - p.fit)


# ----------------------------------------------------------------------- the parts
def base(p: Params | None = None) -> Part:
    p = p or Params()
    L = layout(p)
    bm = p.parts.bme
    part = _outer(p, L, 0, L.z_fi)
    part -= _box(L.x_lo, L.x_hi, L.ym0, L.ym1, L.z_pocket, L.z_fi + 1)        # main cavity
    part -= _box(L.px0, L.px1, L.py0, L.py1, p.back_t, L.z_pocket + 1)        # battery
    part -= _box(L.x_lo, L.x_hi, L.y_bay0, L.y_bay1, p.back_t, L.z_fi + 1)    # sensor bay
    # USB-C slot, open to the rim so the board drops in from the front
    ux0, ux1, uz0, uz1 = usb_opening(p, L)
    part -= _box(ux0, ux1, L.ym1 - 0.1, L.height + 0.1, uz0, uz1 + 1)
    # snap grooves
    for x0, x1, y0, y1, s in lips(p, L):
        xw = L.x_lo if s < 0 else L.x_hi
        part -= _diamond_y(xw, L.z_fi - p.bead_z, y0 - p.groove_over, y1 + p.groove_over,
                           p.bead + p.groove_play)
    # sensor bay vents through both side walls (bridged slots); the end wall stays
    # closed behind the antenna, the cover has the outlet vents
    vz0, vz1 = side_vent_z(p, L)
    part -= _box(L.ox0 - 0.1, L.ox1 + 0.1, L.y_bay0, L.y_bay0 + p.side_vent_h, vz0, vz1)
    # partition: slot for the BME280 header pins and notch for the coax (open to the rim)
    sx0, sx1, sz0 = pin_slot(p, L)
    part -= _box(sx0, sx1, L.y_bay1 - 0.1, L.ym0 + 0.1, sz0, L.z_fi + 1)
    cx0, cx1, cz0 = coax_notch(p, L)
    part -= _box(cx0, cx1, L.y_bay1 - 0.1, L.ym0 + 0.1, cz0, L.z_fi + 1)
    # back-wall vents under the bay (first layers on the bed: plain holes)
    by0, by1 = back_vent_y(p, L)
    for x in back_vent_xs(p, L):
        part -= _box(x - p.vent_w / 2, x + p.vent_w / 2, by0, by1, -0.1, p.back_t + 0.1)
    # battery-lead windows in the partition
    lx0, lx1, zs = lead_windows(p, L)
    for z0, z1 in zs:
        part -= _box(lx0, lx1, L.y_bay1 - 0.1, L.ym0 + 0.1, z0, z1)
    # BME280 guides: two plain webs either side of the PCB (it slides in from the front)
    # and a heel behind its rear edge. Nothing reaches under the PCB, so the antenna can
    # be pressed onto the end wall first; the cover's hooks hold the front end.
    y_face = L.bme_y - bm.t                     # sensor-side face of the PCB
    z_guide = bme_hook_z(p, L)[0] - p.bme_guide_gap
    for s in (-1, 1):
        xe = p.bme_x + s * (bm.w / 2 + p.bme_fit)
        web = sorted((xe, xe + s * p.bme_rail_t))
        part += _box(web[0], web[1], y_face, L.y_bay1 + 0.01, p.back_t - 0.01, z_guide)
    z_rear = L.bme_z - bm.l / 2                 # rear edge of the PCB
    hx0, hx1 = bme_heel_x(p)
    part += _box(hx0, hx1, y_face - p.bme_fit - p.heel_t, y_face - p.bme_fit,
                 p.back_t - 0.01, z_rear + p.heel_lap)
    # pry notch under the cover, bottom wall
    part -= _box(-p.pry_w / 2, p.pry_w / 2, -0.1, p.wall / 2, L.z_fi - p.pry_h, L.z_fi + 1)
    return part


def carrier(p: Params | None = None) -> Part:
    """In the case frame (as assembled). ``build()`` drops it onto the bed."""
    p = p or Params()
    L = layout(p)
    pb = p.parts.board
    s = p.slide
    part = _box(L.x_lo + s, L.x_hi - s, L.ym0 + s, L.ym1 - s, L.z_pocket, L.z_car)
    bx0, bx1 = L.board_x - pb.w / 2, L.board_x + pb.w / 2
    # seat rails under the board's long margins
    part += _box(L.x_lo + s, bx0 + p.rail_w, L.by0, L.by1, L.z_car - 0.01, L.z_b0)
    part += _box(bx1 - p.rail_w, L.x_hi - s, L.by0, L.by1, L.z_car - 0.01, L.z_b0)
    # fence on the right of the board (the tray wall is the fence on the left)
    part += _box(bx1 + p.fit, L.x_hi - s, L.by0, L.by1, L.z_car - 0.01, L.z_b1)
    # display rest = lower end stop of the board
    rx0, rx1, ry0, ry1 = rest_wall(p, L)
    part += _box(rx0, rx1, ry0, ry1, L.z_car - 0.01, L.z_mod - p.slide)
    return part


def cover(p: Params | None = None) -> Part:
    """In the case frame (as assembled). ``build()`` flips it front face down."""
    p = p or Params()
    L = layout(p)
    bm, di = p.parts.bme, L.display.c
    plate = _outer(p, L, L.z_fi, L.depth)
    part = chamfer(plate.edges().group_by(Axis.Z)[-1], p.front_chamfer)
    # snap lips with beads
    zb = L.z_fi - p.bead_z
    for x0, x1, y0, y1, s in lips(p, L):
        part += _box(x0, x1, y0, y1, L.z_fi - p.lip_h, L.z_fi + 0.01)
        xf = x0 if s < 0 else x1
        part += _diamond_y(xf, zb, y0, y1, p.bead) & _box(
            min(xf, xf + s * p.bead), max(xf, xf + s * p.bead), y0, y1, zb - p.bead,
            zb + p.bead)
    # board hold-down rib on the board's free left margin, beside the XIAO
    x0 = L.x_lo + p.slide
    part += _box(x0, x0 + p.hold_w, L.display.y1 + p.hold_clear, L.ym1 - p.lip_end_inset,
                 L.z_b1 + p.hold_gap, L.z_fi + 0.01)
    for tx0, tx1, ty0, ty1 in locating_tabs(p, L):
        part += _box(tx0, tx1, ty0, ty1, L.z_fi - p.lip_h, L.z_fi + 0.01)
    # light-block ring down to the LCD glass (also keeps the display from lifting)
    wx0, wx1, wy0, wy1 = window(p, L)
    z_glass = L.z_mod + di.top_h
    part += _box(wx0 - p.ring_t, wx1 + p.ring_t, wy0 - p.ring_t, wy1 + p.ring_t,
                 z_glass + p.ring_gap, L.z_fi + 0.01)
    part -= _box(wx0, wx1, wy0, wy1, L.z_mod, L.depth + 1)
    grow = (p.front_t + 0.02) * math.tan(math.radians(p.window_flare))
    wc = Pos((wx0 + wx1) / 2, (wy0 + wy1) / 2)
    part -= loft([
        Pos(0, 0, L.z_fi - 0.01) * wc * Rectangle(wx1 - wx0, wy1 - wy0),
        Pos(0, 0, L.depth + 0.01) * wc * Rectangle(wx1 - wx0 + 2 * grow, wy1 - wy0 + 2 * grow),
    ])
    # thin wall in front of the radar
    r = L.radar
    part -= _box(r.x0 - p.radar_margin, min(r.x1 + p.radar_margin, L.x_hi - p.slide),
                 r.y0 - p.radar_margin, min(r.y1 + p.radar_margin, L.ym1 - p.slide),
                 L.z_fi - 0.01, L.depth - p.radar_wall)
    # BME280 retaining finger: stops the breakout sliding forward
    y_mid = L.bme_y - bm.t / 2
    part += _box(p.bme_x - p.stop_w / 2, p.bme_x + p.stop_w / 2, y_mid - p.stop_t / 2, y_mid + p.stop_t / 2,
                 L.bme_z + bm.l / 2 + p.fit, L.z_fi + 0.01)
    # hooks either side of the BME280: a post beside the PCB edge with a foot under its
    # sensor face, just behind the header. They take the place of the old rail lips.
    y_face = L.bme_y - bm.t
    hz0, hz1 = bme_hook_z(p, L)
    for s in (-1, 1):
        xe = p.bme_x + s * (bm.w / 2 + p.bme_fit)
        post = sorted((xe, xe + s * p.bme_rail_t))
        foot = sorted((xe + s * p.bme_rail_t, xe - s * (p.bme_fit + p.hook_w)))
        y_foot = y_face - p.bme_fit - p.hook_t
        part += _box(post[0], post[1], y_foot, L.bme_y, hz0, L.z_fi + 0.01)
        part += _box(foot[0], foot[1], y_foot, y_face - p.bme_fit, hz0, hz1)
    # tongue closing the pin slot above the pins (keeps warm air out of the bay)
    sx0, sx1, _ = pin_slot(p, L)
    z_pins = L.bme_pin_zc + bm.header.pin_w / 2 + p.pin_slot_play
    part += _box(sx0 + p.slide, sx1 - p.slide, L.y_bay1 + 2 * p.slide, L.ym0 + p.tongue_extra,
                 z_pins, L.z_fi + 0.01)
    # vents in front of the sensor bay
    for x in _vent_xs(p, L):
        if abs(x - p.bme_x) < p.stop_w / 2 + p.vent_w:
            continue
        part -= _box(x - p.vent_w / 2, x + p.vent_w / 2, L.y_bay0 + p.front_vent_inset, L.y_bay1 - p.front_vent_inset,
                     L.z_fi - 1, L.depth + 1)
    return part


# ----------------------------------------------------------- reference components
def components(p: Params | None = None) -> dict[str, Part]:
    """Bought parts positioned in the case frame."""
    p = p or Params()
    L = layout(p)
    cp = p.parts
    out = {}
    # header pins are flush-cut after soldering (they would otherwise reach the battery)
    hd = replace(cp.xiao.header, pin_len=cp.board.t + p.pin_stub)
    for name, m in (("xiao", L.xiao), ("radar", L.radar), ("display", L.display)):
        out[name] = Pos(m.x, m.y, m.z) * Rot(0, 0, m.rot) * C.module(replace(m.c, header=hd))
    out["board"] = Pos(L.board_x, L.board_y, L.z_b0) * C.perfboard(
        cp.board, snap_rows=(p.snap_top_row, p.snap_bottom_row))
    out["bme280"] = Pos(p.bme_x, L.bme_y, L.bme_z) * Rot(90, 0, 0) * C.module(cp.bme)
    bat = cp.battery
    ax0, ax1, az0, az1 = antenna_zone(p, L)
    # stuck to the end wall, feed towards the bay, feed end away from the BME280
    out["antenna"] = Pos((ax0 + ax1) / 2, L.y_bay0, (az0 + az1) / 2) \
        * Rot(-90, 0, 0) * Rot(0, 0, -90 if p.bme_x < 0 else 90) * C.antenna(cp.antenna)
    # protection PCB and leads at the sensor-bay end, next to the lead windows
    out["battery"] = Pos((L.px0 + L.px1) / 2, (L.py0 + L.py1) / 2, p.back_t) \
        * Rot(0, 0, 180) * C.battery(bat)
    return out


# ---------------------------------------------------------------- repo entry points
def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    L = layout(p)
    return {
        "base": base(p),
        "carrier": Pos(0, 0, -L.z_pocket) * carrier(p),
        "cover": Pos(0, 0, L.depth) * Rot(0, 180, 0) * cover(p),
    }


def _to_wall(part: Part) -> Part:
    """Case frame -> repo assembly frame (Z up, front at -Y)."""
    return Rot(90, 0, 0) * part


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    out = {"base": _to_wall(base(p)), "carrier": _to_wall(carrier(p)),
           "cover": _to_wall(cover(p))}
    out.update({f"ref_{k}": _to_wall(v) for k, v in components(p).items()})
    return out


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """``board_layout``: the snapped perfboard with only the holes the modules use -
    a 1:1 soldering map (front view, top of the device up)."""
    p = p or Params()
    L = layout(p)
    pb = p.parts.board
    sk = Sketch() + Pos(L.board_x, (L.by0 + L.by1) / 2) * Rectangle(pb.w, L.by1 - L.by0)
    for m in (L.xiao, L.radar, L.display):
        for x, y in m.pins():
            sk -= Pos(x, y) * Circle(pb.hole_d / 2)
    return {"board_layout": sk}
