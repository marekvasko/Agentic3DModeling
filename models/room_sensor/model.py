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

Case frame = print frame of ``base``: X = width, centred on the cavity; Y = up the wall,
from Y = 0 at the outer bottom face (sensor bay end) to the USB end at the top; Z = out
of the wall (Z = 0 is the tape face). ``assembly()`` turns it into the repo convention
(Z up, front towards the viewer at -Y).

Every position is derived from ``Params`` and the component dataclasses: the module
pins land on perfboard holes chosen by ``*_col`` / ``*_row``.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import lru_cache

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    GridLocations,
    Location,
    LocationList,
    Locations,
    Part,
    Plane,
    Pos,
    Rectangle,
    RectangleRounded,
    RegularPolygon,
    Rot,
    Sketch,
    chamfer,
    extrude,
    mirror,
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
    xiao_row: int = 0            # row of the XIAO's pins nearest the USB end
    radar_col: int = 8           # column of the radar's OT2 pin (leftmost from the front)
    radar_row: int = 0           # row of the radar's 5 pins
    display_col: int = 0         # column of the display's 7 pins (display lies landscape)
    display_row: int = 13        # row of the display's top pin (rows 8-12: connector strip)
    snap_top_row: int = -1       # board is cut one pitch above the first hole row (0) ...
    snap_bottom_row: int = 20    # ... and one pitch below the last hole row (19): two saw
                                 # cuts through the stock board's end margins, all 20 rows used
    jst_col: int = 0             # column of the battery header's pins
    jst_row: int = 8             # its two pins go in this row and the next (splayed)

    # --- battery pocket
    pocket_fit: float = 0.5      # total play of the battery in X and in Y
    pocket_z_play: float = 0.2   # on top of datasheet thickness + swelling
    step_w: float = 1.0          # ledge each side of the pocket that carries the carrier

    # --- carrier
    carrier_t: float = 1.0       # plate between battery and solder joints
    solder_clear: float = 2.2    # plate to board: room for trimmed pins / wiring
    pin_stub: float = 1.5        # header pins trimmed to this below the board
    rail_w: float = 2.0          # board seat rails under the board's long edges
    lead_notch_w: float = 3.5    # notch for the battery leads (X) ...
    lead_notch_l: float = 6.0    # ... (Y), in the carrier's top right corner
    stop_block_w: float = 16.0   # block behind the battery's lead end: stops the battery
                                 # sliding into the lead space and carries the carrier
    rest_from_centre: float = -2.0   # display rest wall: start X rel. to display centre
    rest_edge_inset: float = 1.0     # ... and stop this far before the display's end

    # --- sensor bay (BME280)
    bay_h: float = 6.5           # inside height of the bay (Y)
    bme_x: float = -9.0          # X of the BME280 breakout centre
    bme_pin_z: float = 1.0       # header pin row above the carrier plate top (Z): the pin
                                 # tips end up under the board's lower edge
    bme_fit: float = 0.25        # clearance round the BME280 PCB in its rails
    bme_rail_t: float = 1.2      # rail web thickness
    bme_lip_w: float = 0.8       # rail lip under the PCB edge
    bme_lip_t: float = 1.0       # rail lip thickness
    lip_pin_clear: float = 0.5   # rail lips stop this far behind the header spacer
    back_rib_w: float = 3.0      # rib on the partition behind the PCB's rear half (X)
    back_rib_l: float = 5.0      # ... reaches this far up the PCB from its rear edge (Z)
    pad_r: float = 0.9           # solder pad radius of a header pin
    pin_slot_play: float = 0.45  # play round the header pins in the partition slot
    vent_w: float = 1.6          # vent slot width (bridged, <= 10 mm)
    vent_pitch: float = 4.0      # vent slot pitch
    vent_margin: float = 2.5     # solid wall kept at slot ends
    end_vent_front: float = 5.0  # end-wall vents stop this far below the rim
    side_vent_h: float = 4.5     # side vent slot height (Y) from the end wall (bridged)
    back_vent_l: float = 4.0     # vent slots in the back wall under the bay (Y)
    back_vent_bar: float = 1.2   # bar between two back vent slots
    back_vent_clear: float = 0.6 # back vents keep this far from the rails

    # --- antenna (inside of the right-hand side wall, next to the XIAO end)
    antenna_fit: float = 0.5     # play of the FPC antenna along the wall (Y), per end
    antenna_gap: float = 0.1     # cavity widened by antenna thickness + this
    antenna_lead_gap: float = 0.5    # antenna ends this far below the battery-lead notch
    antenna_ledge_top: float = 3.0   # ... and leaves this much ledge beside the battery's end
    antenna_under_lip: float = 0.3   # antenna's front edge below the cover's snap lip
    antenna_carrier_clear: float = 0.4   # carrier edge to the antenna film
    feed_clear: float = 0.6      # clearance round the antenna's solder blob
    coax_run: float = 10.0       # carrier rail cut back this far along the coax (Y)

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
    tab_bottom_t: float = 0.8    # ... thinner: the display's lower edge is right there
    tongue_extra: float = 0.3    # pin-slot tongue thicker than the partition by this
    bead_z: float = 1.0          # bead centre below the tray rim
    window_margin: float = 0.5   # window larger than the active area, per side
    window_flare: float = 45.0   # window widens towards the front at this angle (deg),
                                 # starting at the cover's inside face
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
    pry_w: float = 8.0           # pry notch under the cover
    pry_h: float = 0.8

    # --- USB opening
    usb_play: float = 0.4        # opening larger than the USB-C shell, per side

    # --- modelling (neither changes the solid)
    cut_overshoot: float = 1.0   # mm, cutters stick out of the faces they cut by this
    fuse_overlap: float = 0.01   # mm, added features sink into the body they join by this
                                 # (keep it well below the thinnest wall they sink into)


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
    jst_x: float         # battery header: X of its pins ...
    jst_y: float         # ... and Y of their midpoint (midway between its two hole rows)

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
    xs_max += cp.antenna.t + p.antenna_gap        # antenna film on the right-hand wall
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
    bme_pin_zc = z_car + p.bme_pin_z
    return Layout(
        z_pocket=z_pocket, z_car=z_car, z_b0=z_b0, z_b1=z_b1, z_mod=z_mod, z_fi=z_fi,
        depth=depth, x_lo=x_lo, x_hi=x_hi, ym0=ym0, ym1=ym1, y_bay0=y_bay0, y_bay1=y_bay1,
        height=ym1 + p.wall,
        px0=-pocket_w / 2, px1=pocket_w / 2, py0=ym0, py1=ym0 + pocket_l,
        board_x=sx, board_y=sy, by0=by0 + sy, by1=by1 + sy,
        xiao=Placed(xi, xiao_c[0] + sx, xiao_c[1] + sy, z_mod),
        radar=Placed(ra, radar_c[0] + sx, radar_c[1] + sy, z_mod),
        display=Placed(di, disp_c[0] + sx, disp_c[1] + sy, z_mod, 90.0),
        bme_z=bme_pin_zc - (bm.l / 2 - bm.pin_row_from_edge),
        bme_y=y_bay1 - bm.header.spacer_h,
        bme_pin_zc=bme_pin_zc,
        jst_x=hx(p.jst_col) + sx,
        jst_y=(hy(p.jst_row) + hy(p.jst_row + 1)) / 2 + sy,
        _wall=p.wall,
    )


# ------------------------------------------------------------------------ helpers
def _box(x0, x1, y0, y1, z0, z1) -> Part:
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=Align.MIN)


def _outer(p: Params, L: Layout, z0: float, z1: float) -> Part:
    sk = Pos(L.xc, L.height / 2) * RectangleRounded(L.width, L.height, p.corner_r)
    return Pos(0, 0, z0) * extrude(sk, z1 - z0)


def _ridge(length: float, b: float) -> Part:
    """Prism along Y, centred on the origin, with a square-on-its-corner section
    (half-diagonal ``b``): the snap bead / its groove."""
    return extrude(Plane.XZ * RegularPolygon(b, 4), length / 2, both=True)


def vent_row(p: Params, L: Layout) -> LocationList:
    """Vent slot centres across the sensor bay: a row along X, centred on the cavity
    (to be placed with ``Pos(L.xc, y, z) * vent_row(p, L)``). Empty when the margins
    leave no room for a slot."""
    span = (L.x_hi - L.x_lo) - 2 * p.vent_margin
    n = int(span // p.vent_pitch) + 1
    return GridLocations(p.vent_pitch, 0, n, 1) if n > 0 else Locations()


def _vent_xs(p: Params, L: Layout) -> list[float]:
    """X of the end-wall vent slots (for the tests)."""
    return [L.xc + loc.position.X for loc in vent_row(p, L)]


def front_vent_xs(p: Params, L: Layout) -> list[float]:
    """X of the cover's vent slots: the row of the end wall without the slots that
    would land on the BME280 retaining finger."""
    return [x for x in _vent_xs(p, L) if abs(x - p.bme_x) >= p.stop_w / 2 + p.vent_w]


def window(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Display window (x0, x1, y0, y1) = active area + margin."""
    a = L.display.c.active_area()
    cx, cy = L.display.to_case(a.cx, a.cy)
    hw, hh = a.sy / 2 + p.window_margin, a.sx / 2 + p.window_margin   # rotated 90
    return cx - hw, cx + hw, cy - hh, cy + hh


def antenna_zone(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """FPC antenna on the inside of the right-hand side wall: (y0, y1, z0, z1).

    User decision (#17): the bay's end wall is needed for vents and the coax is too
    short to reach from the bay, so the antenna moves next to the XIAO end. It lies flat
    on the wall from just above the pocket floor to just under the cover's snap lip, as
    far towards the USB end as the carrier ledge there allows. The carrier ledge on this
    wall is cut back to a post at each end to make the wall flat."""
    a = p.parts.antenna
    y1 = min(L.ym1 - p.lead_notch_l - p.antenna_lead_gap,  # clear of the battery leads
             L.py1 - p.antenna_ledge_top)                 # leaves a ledge post at the USB end
    z1 = L.z_fi - p.lip_h - p.antenna_under_lip
    return y1 - a.l - 2 * p.antenna_fit, y1, z1 - a.w - p.antenna_fit, z1


def antenna_feed(p: Params, L: Layout) -> tuple[float, float]:
    """(y, z) of the antenna's solder blob. Blob side faces into the case; with the
    feed on the upper half (above the battery) the coax leaves towards the sensor bay."""
    a = p.parts.antenna
    y0, y1, z0, z1 = antenna_zone(p, L)
    return (y0 + y1) / 2 + a.feed_cy, (z0 + z1) / 2 + a.feed_cx


def feed_notch(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Cut in the carrier's right rail for the solder blob and the first run of coax
    (x0, y0, y1, z0): everything of the carrier beyond x0 above z0 is removed there."""
    a = p.parts.antenna
    fy, _ = antenna_feed(p, L)
    return (L.x_hi - a.t - a.feed_h - p.feed_clear, fy - a.feed_l / 2 - p.coax_run,
            fy + a.feed_l / 2 + p.feed_clear, L.z_car)


def end_vent_z(p: Params, L: Layout) -> tuple[float, float]:
    """Vent slots in the bay's end wall, right in front of the sensor can."""
    return p.back_t + p.vent_margin, L.z_fi - p.end_vent_front


def side_vent_z(p: Params, L: Layout) -> tuple[float, float]:
    return p.back_t + p.vent_margin, L.z_fi - 2 * p.vent_margin


def lead_space(p: Params, L: Layout) -> tuple[float, float]:
    """Y range between the battery's lead end and the top wall, at battery level."""
    return L.py1, L.ym1


def lead_notch(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """Notch in the carrier's top right corner for the battery leads (x0, x1, y0, y1)."""
    return (L.x_hi - p.slide - p.lead_notch_w, L.x_hi, L.ym1 - p.slide - p.lead_notch_l, L.ym1)


def jst_holes(p: Params, L: Layout) -> list[tuple[float, float]]:
    """The two perfboard holes the battery header's (splayed) pins go into."""
    pb = p.parts.board
    return [(pb.hole_xy(p.jst_col, r)[0] + L.board_x, pb.hole_xy(p.jst_col, r)[1] + L.board_y)
            for r in (p.jst_row, p.jst_row + 1)]


def jst_pins(p: Params, L: Layout) -> list[tuple[float, float]]:
    """Where the header's pins actually are (2.0 mm apart, centred on its two holes)."""
    j = p.parts.battery_header
    return [(L.jst_x, L.jst_y - x) for x, _ in j.pins()]


def connector_strip(p: Params, L: Layout) -> tuple[float, float]:
    """Y range of the board strip left open between the display and the XIAO."""
    return L.display.y1, L.xiao.y0


def bme_rail_span(p: Params) -> tuple[float, float]:
    """One BME280 rail including its lip, as distances from the PCB centre line
    (inner edge of the lip, outer face of the web). The other rail is its mirror image."""
    bm = p.parts.bme
    return bm.w / 2 - p.bme_lip_w, bm.w / 2 + p.bme_fit + p.bme_rail_t


def bme_rail_x(p: Params) -> list[tuple[float, float]]:
    """X ranges of the two BME280 rails including their lips."""
    inner, outer = bme_rail_span(p)
    return [(p.bme_x - outer, p.bme_x - inner), (p.bme_x + inner, p.bme_x + outer)]


def back_vents(p: Params, L: Layout) -> list[Location]:
    """Back-wall vent slot centres under the bay (X only): one centred row in each gap
    between the walls and the rails, as many slots as fit, so that slots end up right
    under the sensor can too."""
    edges = [L.x_lo + p.vent_margin - p.back_vent_clear]
    for a, b in bme_rail_x(p):
        edges += [a, b]
    edges.append(L.x_hi - p.vent_margin + p.back_vent_clear)
    pitch = p.vent_w + p.back_vent_bar
    out: list[Location] = []
    for a, b in zip(edges[::2], edges[1::2]):      # the gaps: each has its own count
        a, b = a + p.back_vent_clear, b - p.back_vent_clear
        n = int((b - a - p.vent_w) // pitch) + 1 if b - a >= p.vent_w else 0
        if n:
            out += Pos((a + b) / 2) * GridLocations(pitch, 0, n, 1)
    return out


def back_vent_xs(p: Params, L: Layout) -> list[float]:
    """X of the back-wall vent slots (see ``back_vents``)."""
    return [loc.position.X for loc in back_vents(p, L)]


def back_vent_y(p: Params, L: Layout) -> tuple[float, float]:
    """Back vents start at the end wall, so they open into the gap in front of the sensor."""
    return L.y_bay0, L.y_bay0 + p.back_vent_l


def pin_slot(p: Params, L: Layout) -> tuple[float, float, float]:
    """Slot in the partition for the BME280 header pins (x0, x1, z0); open to the rim."""
    bm = p.parts.bme
    half = (bm.n_pins - 1) / 2 * bm.header.pitch + bm.header.pin_w / 2 + p.pin_slot_play
    return p.bme_x - half, p.bme_x + half, L.bme_pin_zc - bm.header.pin_w / 2 - p.pin_slot_play


def locating_tabs(p: Params, L: Layout) -> list[tuple[float, float, float, float]]:
    """Plain lips of the cover that fix it along Y (x0, x1, y0, y1): one inside the top
    wall between the USB shell and the radar zone, one against the partition."""
    top_x1 = L.radar.x0 - p.radar_margin
    return [(top_x1 - p.tab_top_w, top_x1, L.ym1 - p.slide - p.tab_t, L.ym1 - p.slide),
            (-p.tab_bottom_w / 2, p.tab_bottom_w / 2, L.ym0 + p.slide,
             L.ym0 + p.slide + p.tab_bottom_t)]


def usb_opening(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """USB-C opening in the top wall (x0, x1, z0, z1)."""
    xi = L.xiao.c
    return (L.xiao.x - xi.usb_w / 2 - p.usb_play, L.xiao.x + xi.usb_w / 2 + p.usb_play,
            L.z_mod + xi.t - p.usb_play, L.z_fi)


def board_pins(p: Params, L: Layout) -> list[tuple[float, float]]:
    """Every perfboard hole that gets a pin soldered in: the three modules' headers and
    the battery header."""
    return [xy for m in (L.xiao, L.radar, L.display) for xy in m.pins()] + jst_holes(p, L)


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


# -------------------------------------------------------------- feature shapes
def _bme_rails(p: Params, L: Layout) -> Part:
    """The two rails the BME280 PCB slides into from the front, sensor facing the
    end-wall vents. Built about the origin = PCB centre line (X), partition face (Y),
    back wall inside (Z): one L-section rail and its mirror image."""
    bm = p.parts.bme
    lap = p.fuse_overlap
    inner, outer = bme_rail_span(p)
    depth = bm.header.spacer_h + bm.t + p.bme_fit + p.bme_lip_t   # partition to lip face (Y)
    z_end = L.bme_z + bm.l / 2 - p.back_t                         # front edge of the PCB
    z_lip = L.bme_pin_zc - bm.header.spacer_w / 2 - p.lip_pin_clear - p.back_t  # clear of joints
    web = Pos(outer, lap, -lap) * Box(
        p.bme_rail_t, depth + lap, z_end + lap, align=(Align.MAX, Align.MAX, Align.MIN))
    lip = Pos(outer, -depth, -lap) * Box(
        outer - inner, p.bme_lip_t, z_lip + lap, align=(Align.MAX, Align.MIN, Align.MIN))
    rail = web + lip
    return Pos(p.bme_x, L.y_bay1, p.back_t) * (rail + mirror(rail, Plane.YZ))


def _snap_lip(p: Params, length: float, side: int) -> Part:
    """One snap lip of the cover with its bead, at the origin: outer face on X = 0 with
    the bead pointing outwards (+X for ``side`` = 1, mirrored for -1), centred along Y,
    root on Z = 0 (the cover's inside face), hanging down."""
    lap = p.fuse_overlap
    lip = Pos(0, 0, lap) * Box(p.lip_t, length, p.lip_h + lap,
                               align=(Align.MAX, Align.CENTER, Align.MAX))
    outer_half = Box(p.bead, length, 2 * p.bead, align=(Align.MIN, Align.CENTER, Align.CENTER))
    out = lip + Pos(0, 0, -p.bead_z) * (_ridge(length, p.bead) & outer_half)
    return out if side > 0 else mirror(out, Plane.YZ)


# ----------------------------------------------------------------------- the parts
# One-off features are boxes between layout coordinates (``_box``); everything that
# repeats is one shape at the origin on a location pattern. Each part is put together
# with one boolean per kind of operand: shell - cutters + added features (or the other
# way round), so the order inside a list does not matter.
def base(p: Params | None = None) -> Part:
    p = p or Params()
    L = layout(p)
    bm = p.parts.bme
    ov, lap = p.cut_overshoot, p.fuse_overlap
    # ---- cut out of the shell
    cutters = [
        _box(L.x_lo, L.x_hi, L.ym0, L.ym1, L.z_pocket, L.z_fi + ov),       # main cavity
        _box(L.px0, L.px1, L.py0, L.ym1, p.back_t, L.z_pocket + ov),       # battery + leads
        _box(L.x_lo, L.x_hi, L.y_bay0, L.y_bay1, p.back_t, L.z_fi + ov),   # sensor bay
    ]
    # flat wall for the antenna: the right-hand carrier ledge is cut back to two end posts
    ay0, ay1, _, _ = antenna_zone(p, L)
    cutters.append(_box(L.px1 - ov, L.x_hi, ay0, ay1, p.back_t, L.z_pocket + ov))
    # USB-C slot, open to the rim so the board drops in from the front
    ux0, ux1, uz0, uz1 = usb_opening(p, L)
    cutters.append(_box(ux0, ux1, L.ym1 - ov, L.height + ov, uz0, uz1 + ov))
    # snap grooves. A comprehension, not a pattern: the two grooves differ in length
    # when the radar zone cuts one lip short.
    cutters += [
        Pos(L.x_lo if s < 0 else L.x_hi, (y0 + y1) / 2, L.z_fi - p.bead_z)
        * _ridge(y1 - y0 + 2 * p.groove_over, p.bead + p.groove_play)
        for _, _, y0, y1, s in lips(p, L)]
    # sensor bay vents (bridged slots): both side walls and the end wall the sensor faces
    vz0, vz1 = side_vent_z(p, L)
    cutters.append(_box(L.ox0 - ov, L.ox1 + ov, L.y_bay0, L.y_bay0 + p.side_vent_h, vz0, vz1))
    ez0, ez1 = end_vent_z(p, L)
    end_slot = Box(p.vent_w, p.wall + 2 * ov, ez1 - ez0)
    cutters += Pos(L.xc, p.wall / 2, (ez0 + ez1) / 2) * vent_row(p, L) * end_slot
    # partition: slot for the BME280 header pins (open to the rim)
    sx0, sx1, sz0 = pin_slot(p, L)
    cutters.append(_box(sx0, sx1, L.y_bay1 - ov, L.ym0 + ov, sz0, L.z_fi + ov))
    # back-wall vents under the bay (first layers on the bed: plain holes)
    by0, by1 = back_vent_y(p, L)
    back_slot = Box(p.vent_w, by1 - by0, p.back_t + 2 * ov)
    cutters += Pos(0, (by0 + by1) / 2, p.back_t / 2) * Locations(*back_vents(p, L)) * back_slot
    # pry notch under the cover, bottom wall
    cutters.append(
        _box(-p.pry_w / 2, p.pry_w / 2, -ov, p.wall / 2, L.z_fi - p.pry_h, L.z_fi + ov))
    # ---- added inside the cavities (after the cuts: the rails stand in the side vents' path)
    # BME280 rails: the PCB slides in from the front, sensor facing the end-wall vents
    added = [_bme_rails(p, L)]
    # rib on the partition behind the PCB's rear half: stops it tilting off the lips
    z_rear = L.bme_z - bm.l / 2
    added.append(_box(p.bme_x - p.back_rib_w / 2, p.bme_x + p.back_rib_w / 2,
                      L.bme_y + p.bme_fit, L.y_bay1 + lap, p.back_t - lap,
                      z_rear + p.back_rib_l))
    # lead space above the battery: a block behind the battery's end
    ly0, ly1 = lead_space(p, L)
    if ly1 - ly0 >= p.carrier_t:
        added.append(_box(-p.stop_block_w / 2, p.stop_block_w / 2, ly0, ly1 + lap,
                          p.back_t - lap, L.z_pocket))
    return _outer(p, L, 0, L.z_fi) - cutters + added


def carrier(p: Params | None = None) -> Part:
    """In the case frame (as assembled). ``build()`` drops it onto the bed."""
    p = p or Params()
    L = layout(p)
    pb = p.parts.board
    s = p.slide
    ov, lap = p.cut_overshoot, p.fuse_overlap
    plate = _box(L.x_lo + s, L.x_hi - s, L.ym0 + s, L.ym1 - s, L.z_pocket, L.z_car)
    bx0, bx1 = L.board_x - pb.w / 2, L.board_x + pb.w / 2
    rx0, rx1, ry0, ry1 = rest_wall(p, L)
    added = [
        # seat rails under the board's long margins (not twins: the board is off centre)
        _box(L.x_lo + s, bx0 + p.rail_w, L.by0, L.by1, L.z_car - lap, L.z_b0),
        _box(bx1 - p.rail_w, L.x_hi - s, L.by0, L.by1, L.z_car - lap, L.z_b0),
        # fence on the right of the board (the tray wall is the fence on the left)
        _box(bx1 + p.fit, L.x_hi - s, L.by0, L.by1, L.z_car - lap, L.z_b1),
        # display rest = lower end stop of the board
        _box(rx0, rx1, ry0, ry1, L.z_car - lap, L.z_mod - p.slide),
    ]
    # antenna on the right-hand wall: the carrier edge steps back from the film, and the
    # rail / fence open up for the solder blob and the first run of the coax
    a = p.parts.antenna
    ay0, ay1, _, _ = antenna_zone(p, L)
    nx0, ny0, ny1, nz0 = feed_notch(p, L)
    lx0, lx1, ly0, ly1 = lead_notch(p, L)
    cutters = [
        _box(L.x_hi - a.t - p.antenna_carrier_clear, L.x_hi + ov, ay0 - s, ay1 + s,
             L.z_pocket - ov, L.z_mod),
        _box(nx0, L.x_hi + ov, ny0, ny1, nz0, L.z_mod),
        # battery lead notch, top right (open to the edge: the leads slip in sideways)
        _box(lx0, lx1 + ov, ly0, ly1 + ov, L.z_pocket - ov, L.z_mod),
    ]
    return plate + added - cutters


def cover(p: Params | None = None) -> Part:
    """In the case frame (as assembled). ``build()`` flips it front face down."""
    p = p or Params()
    L = layout(p)
    bm, di = p.parts.bme, L.display.c
    ov, lap = p.cut_overshoot, p.fuse_overlap
    # front plate; its outline is chamfered before anything is cut into it
    plate = _outer(p, L, L.z_fi, L.depth)
    plate = chamfer(plate.edges().group_by(Axis.Z)[-1], p.front_chamfer)
    # ---- cut into the bare plate. These cutters overshoot towards the inside, where the
    # features below are added, so they come first: an overshoot can then never eat one.
    # thin wall in front of the radar
    r = L.radar
    plate_cutters = [
        _box(r.x0 - p.radar_margin, min(r.x1 + p.radar_margin, L.x_hi - p.slide),
             r.y0 - p.radar_margin, min(r.y1 + p.radar_margin, L.ym1 - p.slide),
             L.z_fi - ov, L.depth - p.radar_wall)]
    # vents in front of the sensor bay
    front_slot = Box(p.vent_w, p.bay_h - 2 * p.front_vent_inset, p.front_t + 2 * ov)
    plate_cutters += Pos(0, (L.y_bay0 + L.y_bay1) / 2, (L.z_fi + L.depth) / 2) * Locations(
        *((x, 0) for x in front_vent_xs(p, L))) * front_slot
    plate -= plate_cutters
    # ---- added behind the plate
    # snap lips with beads. A comprehension, not a pattern: the two lips differ in length
    # when the radar zone cuts one short.
    added = [Pos(x0 if s < 0 else x1, (y0 + y1) / 2, L.z_fi) * _snap_lip(p, y1 - y0, s)
             for x0, x1, y0, y1, s in lips(p, L)]
    # board hold-down rib on the board's free left margin, beside the XIAO
    x0 = L.x_lo + p.slide
    added.append(_box(x0, x0 + p.hold_w, L.display.y1 + p.hold_clear, L.ym1 - p.lip_end_inset,
                      L.z_b1 + p.hold_gap, L.z_fi + lap))
    # locating tabs: two one-off boxes of different size
    added += [_box(tx0, tx1, ty0, ty1, L.z_fi - p.lip_h, L.z_fi + lap)
              for tx0, tx1, ty0, ty1 in locating_tabs(p, L)]
    # light-block ring down to the LCD glass (also keeps the display from lifting);
    # the window below is cut through it
    wx0, wx1, wy0, wy1 = window(p, L)
    z_glass = L.z_mod + di.top_h
    added.append(_box(wx0 - p.ring_t, wx1 + p.ring_t, wy0 - p.ring_t, wy1 + p.ring_t,
                      z_glass + p.ring_gap, L.z_fi + lap))
    # BME280 retaining finger: stops the breakout sliding forward
    y_mid = L.bme_y - bm.t / 2
    added.append(_box(p.bme_x - p.stop_w / 2, p.bme_x + p.stop_w / 2, y_mid - p.stop_t / 2,
                      y_mid + p.stop_t / 2, L.bme_z + bm.l / 2 + p.fit, L.z_fi + lap))
    # tongue closing the pin slot above the pins (keeps warm air out of the bay)
    sx0, sx1, _ = pin_slot(p, L)
    z_pins = L.bme_pin_zc + bm.header.pin_w / 2 + p.pin_slot_play
    added.append(_box(sx0 + p.slide, sx1 - p.slide, L.y_bay1 + 2 * p.slide,
                      L.ym0 + p.tongue_extra, z_pins, L.z_fi + lap))
    # ---- cut through plate and added features: the display window (it must go through
    # the ring; its only overshoot points out of the front), flared towards the front -
    # the outline extruded with a negative taper
    flare = Pos((wx0 + wx1) / 2, (wy0 + wy1) / 2, L.z_fi) * extrude(
        Rectangle(wx1 - wx0, wy1 - wy0), p.front_t + ov, taper=-p.window_flare)
    return plate + added - [_box(wx0, wx1, wy0, wy1, L.z_mod, L.depth + ov), flare]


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
    ay0, ay1, az0, az1 = antenna_zone(p, L)
    # flat on the right-hand wall, solder blob facing into the case, feed on the upper half
    out["antenna"] = Pos(L.x_hi, (ay0 + ay1) / 2, (az0 + az1) / 2) \
        * Rot(0, -90, 0) * C.antenna(cp.antenna)
    # protection PCB and leads at the USB end, under the carrier's lead notch
    out["battery"] = Pos((L.px0 + L.px1) / 2, (L.py0 + L.py1) / 2, p.back_t) * C.battery(bat)
    # battery header in the connector strip: pins splayed into two rows, mouth to the right
    out["battery_header"] = Pos(L.jst_x, L.jst_y, L.z_b1) * Rot(0, 0, -90) * C.jst_header(
        cp.battery_header, plug=True, pin_len=cp.board.t + p.pin_stub)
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
    """Case frame -> repo assembly frame (Z up, front at -Y).

    Deviation from AGENTS.md section 3a rule 8, accepted by the user (issue #25): all
    parts are modelled as assembled, in one common frame - but that frame is the case
    frame (Z out of the wall, see the module docstring), in which the Z stack and the
    print orientation of ``base`` are natural, not the repo's Z-up assembly frame. So
    ``assembly()`` applies this one rigid turn to everything instead of returning the
    parts untouched; ``build()`` only lays ``carrier`` and ``cover`` on the bed."""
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
    outline = Pos(L.board_x, (L.by0 + L.by1) / 2) * Rectangle(pb.w, L.by1 - L.by0)
    holes = Locations(*board_pins(p, L)) * Circle(pb.hole_d / 2)
    return {"board_layout": Sketch() + outline - holes}
