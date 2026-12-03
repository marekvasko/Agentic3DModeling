"""Reference models of off-the-shelf electronics modules (not printed).

Enclosure models import these (``load_model("electronic_components")``) so that every
pocket, window and pin position is derived from one description of the bought part.

Nothing here is printable: ``build()`` returns ``{}``. ``assembly()`` lays the modules
out side by side as ``ref_*`` geometry for the render, and ``sketches()`` exports each
module's board outline (with mounting and pin holes) as DXF/SVG/PNG.
``drawings.py`` renders the dimensioned drawings in ``docs/``.

Module frame (all components): origin = centre of the PCB outline, X = PCB width,
Y = PCB length, Z = 0 on the PCB *bottom* face. Parts are on +Z; a soldered pin header
(plastic spacer + pins) hangs on -Z. Units: mm.

Every dimension is a dataclass field. ``SOURCES`` says where each module's numbers come
from and how far they can be trusted - see REQUIREMENTS.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from build123d import (
    Align,
    Box,
    Circle,
    Cylinder,
    GridLocations,
    Locations,
    Part,
    Pos,
    Rectangle,
    RectangleRounded,
    Sketch,
    extrude,
)

XY = tuple[float, float]


# ------------------------------------------------------------------ building blocks
@dataclass(frozen=True)
class Block:
    """An axis-aligned box feature of a module (connector, shield can, LCD glass...)."""

    name: str
    cx: float      # centre X in the module frame, mm
    cy: float      # centre Y, mm
    sx: float      # size X, mm
    sy: float      # size Y, mm
    z0: float      # bottom Z (PCB bottom = 0), mm
    h: float       # height, mm

    @property
    def x0(self) -> float:
        return self.cx - self.sx / 2

    @property
    def x1(self) -> float:
        return self.cx + self.sx / 2

    @property
    def y0(self) -> float:
        return self.cy - self.sy / 2

    @property
    def y1(self) -> float:
        return self.cy + self.sy / 2

    @property
    def z1(self) -> float:
        return self.z0 + self.h


@dataclass(frozen=True)
class Hole:
    name: str
    cx: float
    cy: float
    d: float       # diameter, mm


@dataclass(frozen=True)
class PinHeader:
    """Standard 2.54 mm male pin header as soldered under a module."""

    pitch: float = 2.54        # pin pitch
    spacer_h: float = 2.54     # plastic spacer height (stand-off of the module)
    spacer_w: float = 2.54     # plastic spacer width
    pin_w: float = 0.64        # square pin
    pin_len: float = 6.0       # pin length below the spacer (before trimming)
    pin_up: float = 1.4        # pin stub + solder joint above the module PCB
    pcb_hole_d: float = 1.0    # plated hole a pin is soldered into (module outline sketch)


HEADER = PinHeader()


def _grid_xy(x_pitch: float, y_pitch: float, nx: int, ny: int,
             cx: float = 0.0, cy: float = 0.0) -> list[XY]:
    """The (x, y) of an ``nx`` x ``ny`` ``GridLocations`` centred on (cx, cy).

    This is what ``pins()`` / ``holes()`` hand to tests and enclosures. Order: column by
    column from -X, each from -Y upwards (callers rely on it). A count below 1 gives no
    points (``GridLocations`` itself refuses it), so a pin-less module still builds.
    """
    if nx < 1 or ny < 1:
        return []
    return [(loc.position.X, loc.position.Y)
            for loc in Pos(cx, cy) * GridLocations(x_pitch, y_pitch, nx, ny)]


# ------------------------------------------------------------------------- modules
@dataclass(frozen=True)
class XiaoEsp32C3:
    """Seeed Studio XIAO ESP32-C3. USB-C end points to +Y."""

    name: str = "xiao_esp32c3"
    w: float = 17.78           # PCB width (X)
    l: float = 20.955          # PCB length (Y)
    t: float = 1.2             # PCB thickness (measured by others; KiCad says 1.6)
    corner_r: float = 1.905    # PCB corner radius
    pins_per_side: int = 7
    row_spacing: float = 15.24   # between the two pad rows, centre to centre
    first_pin_from_usb_edge: float = 2.86  # centre of pad 1 from the USB-end edge
    usb_w: float = 9.0         # USB-C shell width
    usb_h: float = 3.26        # USB-C shell height above the PCB
    usb_l: float = 7.35        # USB-C shell length
    usb_overhang: float = 1.51 # shell beyond the PCB edge
    can_w: float = 12.6        # RF shield can, X
    can_l: float = 10.6        # RF shield can, Y
    can_h: float = 2.0         # RF shield can height above the PCB
    can_from_ant_edge: float = 3.9   # can edge from the antenna-end PCB edge
    ufl_d: float = 2.6         # U.FL connector body
    ufl_h: float = 1.3
    ufl_from_ant_edge: float = 1.4   # U.FL centre from the antenna-end edge
    button_w: float = 2.6      # BOOT / RESET tact switches either side of the U.FL
    button_l: float = 3.0
    button_h: float = 1.0
    button_x: float = 4.445    # +-X of the button centres
    button_from_ant_edge: float = 1.52
    header: PinHeader = HEADER

    def pins(self) -> list[XY]:
        cy = self.l / 2 - self.first_pin_from_usb_edge \
            - (self.pins_per_side - 1) / 2 * self.header.pitch
        return _grid_xy(self.row_spacing, self.header.pitch, 2, self.pins_per_side, 0, cy)

    def blocks(self) -> list[Block]:
        ant = -self.l / 2
        return [
            Block("usb_c", 0, self.l / 2 + self.usb_overhang - self.usb_l / 2,
                  self.usb_w, self.usb_l, self.t, self.usb_h),
            Block("shield_can", 0, ant + self.can_from_ant_edge + self.can_l / 2,
                  self.can_w, self.can_l, self.t, self.can_h),
            Block("u_fl", 0, ant + self.ufl_from_ant_edge, self.ufl_d, self.ufl_d,
                  self.t, self.ufl_h),
            Block("button_boot", -self.button_x, ant + self.button_from_ant_edge,
                  self.button_w, self.button_l, self.t, self.button_h),
            Block("button_reset", self.button_x, ant + self.button_from_ant_edge,
                  self.button_w, self.button_l, self.t, self.button_h),
        ]

    def holes(self) -> list[Hole]:
        return []

    @property
    def top_h(self) -> float:
        """Tallest part above the PCB bottom."""
        return max(b.z1 for b in self.blocks())


@dataclass(frozen=True)
class Ld2410s:
    """Hi-Link HLK-LD2410S 24 GHz presence radar. Antenna side = +Z, pin row at +Y."""

    name: str = "ld2410s"
    w: float = 20.0            # PCB (X)
    l: float = 20.0            # PCB (Y)
    t: float = 1.2             # PCB thickness
    corner_r: float = 1.0
    n_pins: int = 5            # 3V3 GND OT1 RX OT2 (left to right seen from the back)
    pin_row_from_edge: float = 1.3     # pin row centre from the +Y edge (scaled, +-0.3)
    first_pin_from_edge: float = 1.62  # OT2 pin centre from the -X edge (antenna side up)
    chip_w: float = 5.0        # radar SoC (QFN) on the antenna side
    chip_h: float = 0.9
    chip_cx: float = 0.5       # radar SoC centre in the module frame (estimate)
    chip_cy: float = 1.5
    passives_w: float = 6.0    # square area taken by the small parts (estimate)
    passives_h: float = 0.6    # small parts on the antenna side
    passives_cx: float = 4.5   # centre of that area in the module frame (estimate)
    passives_cy: float = -5.0
    radome_gap_ideal: float = 6.2  # Hi-Link radome guide: air gap = n x 6.2 mm (+-1.2)
    radome_wall_max: float = 1.0   # ... and plastic <= lambda/8 (about 1 mm) or about 3.7 mm
    header: PinHeader = HEADER

    def pins(self) -> list[XY]:
        cx = -self.w / 2 + self.first_pin_from_edge + (self.n_pins - 1) / 2 * self.header.pitch
        return _grid_xy(self.header.pitch, 0, self.n_pins, 1,
                        cx, self.l / 2 - self.pin_row_from_edge)

    def blocks(self) -> list[Block]:
        return [
            Block("radar_soc", self.chip_cx, self.chip_cy, self.chip_w, self.chip_w,
                  self.t, self.chip_h),
            Block("passives", self.passives_cx, self.passives_cy, self.passives_w,
                  self.passives_w, self.t, self.passives_h),
        ]

    def holes(self) -> list[Hole]:
        return []

    @property
    def top_h(self) -> float:
        return max(b.z1 for b in self.blocks())


@dataclass(frozen=True)
class Gmt130:
    """GMT130-V1.0 1.3" IPS 240x240 (ST7789) SPI display, 7 pins. Pin row at +Y."""

    name: str = "gmt130"
    w: float = 27.78           # PCB (X)
    l: float = 39.22           # PCB (Y)
    t: float = 1.6             # PCB thickness
    corner_r: float = 1.0
    n_pins: int = 7            # GND VCC SCK SDA RES DC BLK
    pin_row_from_edge: float = 2.0     # pin row centre from the +Y edge
    hole_d: float = 2.0        # 4 mounting holes
    hole_dx: float = 22.78     # hole spacing X
    hole_dy: float = 34.22     # hole spacing Y
    glass_w: float = 26.16     # LCD panel incl. metal frame (X)
    glass_l: float = 29.22     # LCD panel incl. flex tail fold (Y)
    glass_h: float = 1.5       # LCD panel thickness above the PCB
    glass_cy: float = 0.0      # panel centre Y in the module frame
    active_w: float = 23.4     # active area (X)
    active_l: float = 23.4     # active area (Y)
    active_cy: float = 1.58    # active-area centre Y in the module frame
    back_h: float = 1.2        # tallest part on the PCB back (regulator), near the pins
    header: PinHeader = HEADER

    def pins(self) -> list[XY]:
        return _grid_xy(self.header.pitch, 0, self.n_pins, 1,
                        0, self.l / 2 - self.pin_row_from_edge)

    def blocks(self) -> list[Block]:
        return [
            Block("lcd_panel", 0, self.glass_cy, self.glass_w, self.glass_l, self.t,
                  self.glass_h),
        ]

    def active_area(self) -> Block:
        """Visible pixels (zero-height marker on the panel top)."""
        return Block("active_area", 0, self.active_cy, self.active_w, self.active_l,
                     self.t + self.glass_h, 0.0)

    def holes(self) -> list[Hole]:
        return [Hole("mount", x, y, self.hole_d)
                for x, y in _grid_xy(self.hole_dx, self.hole_dy, 2, 2)]

    @property
    def top_h(self) -> float:
        return self.t + self.glass_h


@dataclass(frozen=True)
class GyBme280:
    """GY-BME280 3.3 V breakout (purple, 4 pins VIN GND SCL SDA). Pin row at +Y."""

    name: str = "gy_bme280"
    w: float = 10.5            # PCB (X), along the pin row  (photo 09, +-0.3)
    l: float = 13.0            # PCB (Y)                     (photo 09, +-0.3)
    t: float = 1.6             # PCB thickness
    corner_r: float = 0.5
    n_pins: int = 4
    pin_row_from_edge: float = 1.3     # pin row centre from the +Y edge
    hole_d: float = 3.0        # single mounting hole
    hole_cx: float = 2.4       # hole centre in the module frame
    hole_cy: float = -3.8
    sensor_w: float = 2.5      # BME280 metal can
    sensor_h: float = 0.93
    sensor_cx: float = -2.4    # sensor centre in the module frame
    sensor_cy: float = -3.8
    header: PinHeader = HEADER

    def pins(self) -> list[XY]:
        return _grid_xy(self.header.pitch, 0, self.n_pins, 1,
                        0, self.l / 2 - self.pin_row_from_edge)

    def blocks(self) -> list[Block]:
        return [Block("bme280", self.sensor_cx, self.sensor_cy, self.sensor_w, self.sensor_w,
                      self.t, self.sensor_h)]

    def holes(self) -> list[Hole]:
        return [Hole("mount", self.hole_cx, self.hole_cy, self.hole_d)]

    @property
    def top_h(self) -> float:
        return self.t + self.sensor_h


@dataclass(frozen=True)
class Lipo104050:
    """LiPo pouch cell 104050, 2500 mAh; protection PCB and leads at the +Y end."""

    name: str = "lipo_104050"
    w: float = 40.0            # cell width (X), nominal
    l: float = 50.0            # cell body length (Y), nominal
    t: float = 10.0            # thickness, nominal
    pcm_l: float = 2.0         # protection PCB + tape beyond the cell body (Y)
    pcm_inset: float = 2.0     # protection PCB narrower than the cell, per side (X, estimate)
    pcm_t_frac: float = 0.5    # protection PCB height as a fraction of t, centred (estimate)
    w_max: float = 40.5        # worst case incl. tolerance and tape
    l_max: float = 52.5        # worst case overall length incl. protection PCB
    t_max: float = 10.0        # worst case thickness when new
    swell: float = 0.8         # growth over cycle life (datasheet: <= 10.8)
    corner_r: float = 1.5
    lead_d: float = 1.5        # lead outer diameter

    @property
    def l_total(self) -> float:
        return self.l + self.pcm_l


@dataclass(frozen=True)
class Perfboard:
    """Double-sided FR4 prototype board, 2.54 mm grid ("4 x 6 cm")."""

    name: str = "perfboard_40x60"
    w: float = 40.0            # X
    l: float = 60.0            # Y
    t: float = 1.6
    cols: int = 14             # holes along X
    rows: int = 20             # holes along Y
    pitch: float = 2.54
    hole_d: float = 1.0        # plated through-hole
    pad_d: float = 1.9         # pad diameter
    mount_d: float = 2.0       # 4 corner mounting holes
    mount_inset: float = 2.4   # mounting hole centre from both edges
    corner_r: float = 1.0
    cut_overshoot: float = 1.0 # the snap band sticks out of the board edges by this

    @property
    def margin_x(self) -> float:
        """Board edge to the first hole column."""
        return (self.w - (self.cols - 1) * self.pitch) / 2

    @property
    def margin_y(self) -> float:
        return (self.l - (self.rows - 1) * self.pitch) / 2

    def hole_xy(self, col: float, row: float) -> XY:
        """Hole centre in the *uncut* board frame (origin = board centre); row 0 at +Y."""
        return (-self.w / 2 + self.margin_x + col * self.pitch,
                self.l / 2 - self.margin_y - row * self.pitch)

    def grid_holes(self) -> GridLocations:
        """Every hole of the solder grid.

        No offset: ``margin_x`` / ``margin_y`` are derived from w, l and the hole counts,
        so the grid is centred on the board for every board (``hole_xy`` of the middle
        column / row is always (0, 0)).
        """
        return GridLocations(self.pitch, self.pitch, self.cols, self.rows)

    def mount_holes(self) -> GridLocations:
        """The four corner mounting holes."""
        return GridLocations(self.w - 2 * self.mount_inset, self.l - 2 * self.mount_inset, 2, 2)


@dataclass(frozen=True)
class FpcAntenna:
    """Seeed 2.4 GHz FPC antenna "V1.2" with U.FL pigtail (supplied with the XIAO).

    Flat in XY, long axis = Y, adhesive side = Z 0. The coax is soldered at the feed, a
    blob on the +Z face a little off-centre; it leaves towards -Y.
    """

    name: str = "fpc_antenna"
    w: float = 20.0            # X  (photo 08 against a ruler, +-1)
    l: float = 42.0            # Y  (photo 08 against a ruler, +-1)
    t: float = 0.3             # FPC + adhesive
    corner_r: float = 0.5
    feed_cx: float = 2.8       # feed centre in the antenna frame
    feed_cy: float = 4.0
    feed_w: float = 3.0        # solder blobs + coax end (X)
    feed_l: float = 5.5        # ... (Y)
    feed_h: float = 2.0        # ... above the FPC
    cable_d: float = 1.13      # coax diameter
    cable_l: float = 70.0      # pigtail length, solder joint to U.FL plug (user measured)


@dataclass(frozen=True)
class JstPhSide2:
    """JST PH 2-pin side-entry board header (S2B-PH-K-S), the mate of the LiPo's plug.

    Header frame: origin = midpoint of the two pins on the board's top face (Z = 0), pin
    row along X, mouth (where the plug goes in) towards +Y.
    """

    name: str = "jst_ph_s2b"
    n_pins: int = 2
    pitch: float = 2.0         # pin pitch: NOT the 2.54 perfboard grid, pins are splayed
    w: float = 5.9             # body along the pin row (X), JST dimension B
    l: float = 7.6             # body depth (Y), pins to mouth
    h: float = 4.8             # height above the board (mounting height, side entry)
    pin_from_back: float = 1.6     # pin row from the rear face (estimate)
    pin_w: float = 0.5
    pin_len: float = 3.4       # pin below the body (before trimming)
    pin_embed: float = 0.5     # pin length modelled inside the body (keeps one solid)
    plug_w: float = 5.8        # mated PHR-2 plug outside the mouth (X) - estimate
    plug_h: float = 4.0        # ... (Z) - estimate
    plug_out: float = 3.0      # ... length sticking out of the mouth - estimate
    plug_travel: float = 7.0   # free length in front of the mouth needed to insert it

    def pins(self) -> list[XY]:
        return _grid_xy(self.pitch, 0, self.n_pins, 1)


@dataclass(frozen=True)
class RaspberryPi5:
    """Raspberry Pi 5 board. USB / Ethernet at +X, micro-HDMI and USB-C on the -Y edge,
    GPIO header along +Y, microSD under the -X edge. Positions below are measured from
    the PCB's -X / -Y corner as on the drawing (the drawing's bottom-left corner)."""

    name: str = "raspberry_pi_5"
    w: float = 85.0            # PCB along X
    l: float = 56.0            # PCB along Y
    t: float = 1.6             # PCB thickness (estimate, not on the drawing)
    corner_r: float = 3.0      # PCB corner radius (estimate)
    hole_d: float = 2.7        # 4 mounting holes
    pad_d: float = 5.8         # bare pad round each, both sides (ring on the drawing,
                               # measured at 1200 dpi): only this may touch a standoff
    hole_inset: float = 3.5    # hole centre from the -X edge and from both Y edges
    hole_pitch_x: float = 58.0
    hole_pitch_y: float = 49.0
    cooler_hole_d: float = 3.0     # 2 extra holes for the Active Cooler's push pins ...
    cooler_hole_dy: float = 6.0    # ... 6 mm inwards (Y) of two diagonal mounting holes
    port_overhang: float = 3.0     # USB / Ethernet beyond the +X edge
    port_len: float = 17.3     # USB stack along X, incl. overhang
    eth_len: float = 21.3      # Ethernet jack along X, incl. overhang
    eth_y0: float = 2.06       # Ethernet jack Y extent
    eth_y1: float = 18.25
    eth_h: float = 13.5        # height above the PCB (estimate)
    usb_lo_y0: float = 22.0    # lower USB stack (centre 29.1 on the drawing; extent scaled)
    usb_lo_y1: float = 36.2
    usb_hi_y0: float = 40.0    # upper USB stack (centre 47 on the drawing; extent scaled)
    usb_hi_y1: float = 54.0
    usb_h: float = 16.0        # USB stack height above the PCB (estimate)
    usbc_x: float = 11.2       # USB-C centre from the -X edge
    usbc_w: float = 8.94
    usbc_l: float = 7.0        # (estimate; the cooler overhangs the connector ends)
    usbc_h: float = 3.2
    edge_overhang: float = 0.45    # USB-C / micro-HDMI beyond the -Y edge
    hdmi0_x: float = 25.8      # micro-HDMI centres from the -X edge
    hdmi1_x: float = 39.2
    hdmi_w: float = 7.0        # (estimate)
    hdmi_l: float = 7.0        # (estimate)
    hdmi_h: float = 3.4
    gpio_x0: float = 7.1       # 2 x 20 header body along X
    gpio_x1: float = 58.0
    gpio_w: float = 5.1        # header body across the rows
    gpio_h: float = 8.5        # header + pins above the PCB
    cam0_x: float = 48.6       # the two 22-pin CAM/DISP connectors (centres from -X)
    cam1_x: float = 54.95
    cam_y0: float = 0.8        # their Y extent; the cable enters from above (+Z)
    cam_y1: float = 16.3
    cam_w: float = 2.9
    cam_h: float = 5.0         # with the latch (estimate)
    pcie_x1: float = 4.4       # PCIe FFC connector at the -X edge
    pcie_y0: float = 24.8
    pcie_y1: float = 35.4
    pcie_h: float = 2.0        # (estimate)
    poe_x0: float = 58.9       # 2 x 2 PoE header (scaled from the drawing) ...
    poe_x1: float = 64.0
    poe_y0: float = 6.8
    poe_y1: float = 11.9
    poe_h: float = 8.5         # ... with pins (estimate)
    button_y0: float = 17.0    # power button on the -X edge (centre 18.4 on the drawing)
    button_y1: float = 19.8
    button_x1: float = 2.4     # ... reaches this far in from the edge (estimate)
    button_out: float = 0.6    # ... and sticks out of the edge (estimate)
    button_h: float = 2.0      # (estimate; under the cooler edge)
    sd_out: float = 2.5        # microSD card beyond the -X edge (underside; estimate)
    sd_x1: float = 14.0        # socket inner end from the -X edge (estimate)
    sd_y: float = 28.0         # card centre from the -Y edge (estimate)
    sd_w: float = 12.0         # socket width (estimate)
    card_w: float = 11.0       # microSD card (SD Association spec 11 x 15 x 1.0) ...
    card_t: float = 1.0        # ... centred in the socket's height (estimate)
    under_h: float = 1.5       # tallest underside part = socket height (estimate)
    fuse_in: float = 0.5       # modelling aid: the card block reaches into the socket

    def _x(self, x: float) -> float:
        return x - self.w / 2

    def _y(self, y: float) -> float:
        return y - self.l / 2

    def mount_holes(self) -> list[XY]:
        cx = self._x(self.hole_inset + self.hole_pitch_x / 2)
        return _grid_xy(self.hole_pitch_x, self.hole_pitch_y, 2, 2, cx, 0.0)

    def holes(self) -> list[Hole]:
        (x0, y0), _, _, (x1, y1) = self.mount_holes()
        return ([Hole("mount", x, y, self.hole_d) for x, y in self.mount_holes()]
                + [Hole("cooler", x0, y0 + self.cooler_hole_dy, self.cooler_hole_d),
                   Hole("cooler", x1, y1 - self.cooler_hole_dy, self.cooler_hole_d)])

    def pins(self) -> list[XY]:
        return []

    def blocks(self) -> list[Block]:
        t, xe = self.t, self.w / 2 + self.port_overhang

        def span(name, x0, x1, y0, y1, z0, h):
            return Block(name, (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, z0, h)

        ye = -self.l / 2 - self.edge_overhang
        bs = [
            span("ethernet", xe - self.eth_len, xe, self._y(self.eth_y0), self._y(self.eth_y1),
                 t, self.eth_h),
            span("usb_lower", xe - self.port_len, xe, self._y(self.usb_lo_y0),
                 self._y(self.usb_lo_y1), t, self.usb_h),
            span("usb_upper", xe - self.port_len, xe, self._y(self.usb_hi_y0),
                 self._y(self.usb_hi_y1), t, self.usb_h),
            span("usb_c", self._x(self.usbc_x) - self.usbc_w / 2,
                 self._x(self.usbc_x) + self.usbc_w / 2, ye, ye + self.usbc_l, t, self.usbc_h),
            span("gpio", self._x(self.gpio_x0), self._x(self.gpio_x1),
                 self.mount_holes()[1][1] - self.gpio_w / 2,
                 self.mount_holes()[1][1] + self.gpio_w / 2, t, self.gpio_h),
            span("pcie_ffc", -self.w / 2, self._x(self.pcie_x1), self._y(self.pcie_y0),
                 self._y(self.pcie_y1), t, self.pcie_h),
            span("poe", self._x(self.poe_x0), self._x(self.poe_x1), self._y(self.poe_y0),
                 self._y(self.poe_y1), t, self.poe_h),
            span("power_button", -self.w / 2 - self.button_out, self._x(self.button_x1),
                 self._y(self.button_y0), self._y(self.button_y1), t, self.button_h),
            span("micro_sd", -self.w / 2, self._x(self.sd_x1),
                 self._y(self.sd_y) - self.sd_w / 2, self._y(self.sd_y) + self.sd_w / 2,
                 -self.under_h, self.under_h),
            span("sd_card", -self.w / 2 - self.sd_out, -self.w / 2 + self.fuse_in,
                 self._y(self.sd_y) - self.card_w / 2, self._y(self.sd_y) + self.card_w / 2,
                 -(self.under_h + self.card_t) / 2, self.card_t),
        ]
        # a loop, not a pattern: the HDMI / CAM pairs are at irregular pitches from the
        # drawing; these are data records, nothing is combined here
        bs += [Block(f"hdmi{i}", self._x(x), ye + self.hdmi_l / 2, self.hdmi_w, self.hdmi_l,
                     t, self.hdmi_h) for i, x in enumerate((self.hdmi0_x, self.hdmi1_x))]
        bs += [span(f"cam{i}", self._x(x) - self.cam_w / 2, self._x(x) + self.cam_w / 2,
                    self._y(self.cam_y0), self._y(self.cam_y1), t, self.cam_h)
               for i, x in enumerate((self.cam0_x, self.cam1_x))]
        return bs

    def block(self, name: str) -> Block:
        return next(b for b in self.blocks() if b.name == name)

    @property
    def top_h(self) -> float:
        return max(b.z1 for b in self.blocks())


@dataclass(frozen=True)
class ActiveCooler:
    """Raspberry Pi Active Cooler, given in the Pi 5 module frame (it only fits there).

    Centred on the Pi's mounting-hole pattern: its two push pins sit in the Pi's cooler
    holes, (29, 18.5) either side of that centre, which also centres 63.5 x 42.5 on it.
    The blower (30 x 30) sits towards +X/+Y; under it, towards -Y, the outline is cut
    back (that is where the CAM/DISP connectors are)."""

    name: str = "pi5_active_cooler"
    w: float = 63.5            # X
    l: float = 42.5            # Y
    stand: float = 2.3         # heatsink base above the PCB top (SoC + pad; estimate)
    h: float = 10.2            # base to fan top: drawing 13.70 less the pin tips (estimate)
    fan: float = 30.0          # blower square, intake on top (+Z)
    fan_dx: float = 10.0       # fan centre from the cooler centre
    fan_dy: float = 5.75
    notch_dx: float = 12.8     # no heatsink for x > this ...
    notch_dy: float = -9.75    # ... and y < this (from the cooler centre)

    def centre(self, pi: RaspberryPi5) -> XY:
        (x0, y0), _, _, (x1, y1) = pi.mount_holes()
        return ((x0 + x1) / 2, (y0 + y1) / 2)

    def z0(self, pi: RaspberryPi5) -> float:
        return pi.t + self.stand

    def top(self, pi: RaspberryPi5) -> float:
        return self.z0(pi) + self.h

    def fan_xy(self, pi: RaspberryPi5) -> XY:
        cx, cy = self.centre(pi)
        return (cx + self.fan_dx, cy + self.fan_dy)


@dataclass(frozen=True)
class AiCamera:
    """Raspberry Pi AI Camera (IMX500). Module frame: origin = PCB centre, Z = 0 on the
    PCB *back*, lens towards +Z, top edge (two holes 2 mm from it) at +Y, ribbon
    connector on the back at the -Y edge, cable leaving towards -Y."""

    name: str = "rpi_ai_camera"
    w: float = 25.0
    l: float = 23.862
    t: float = 1.0
    corner_r: float = 1.0      # (estimate)
    hole_d: float = 2.2
    pad_d: float = 4.75        # pad round each hole (brief: "ø4.75")
    hole_pitch_x: float = 21.0
    hole_pitch_y: float = 12.5
    hole_top_inset: float = 2.0
    lens_from_top: float = 14.4
    housing_w: float = 12.8    # square sensor housing ...
    housing_h: float = 2.75    # ... height in front of the PCB
    ring_d: float = 9.0        # focus ring (estimate) ...
    ring_h: float = 3.875      # ... front in front of the PCB
    lens_d: float = 5.75
    lens_h: float = 6.98       # lens tip in front of the PCB
    fpc_w: float = 19.61       # ribbon connector on the back ...
    fpc_l: float = 5.71        # ... from the -Y edge
    back_h: float = 3.92       # 11.9 overall - 6.98 - PCB
    hfov: float = 66.3         # degrees, +- fov_tol
    vfov: float = 52.3
    fov_tol: float = 3.0
    focal: float = 4.74        # mm
    f_number: float = 1.79
    fpc_cable_w: float = 16.0  # 15-pin 1 mm ribbon width at the camera

    def lens_xy(self) -> XY:
        return (0.0, self.l / 2 - self.lens_from_top)

    def holes(self) -> list[Hole]:
        cy = self.l / 2 - self.hole_top_inset - self.hole_pitch_y / 2
        return [Hole("mount", x, y, self.hole_d)
                for x, y in _grid_xy(self.hole_pitch_x, self.hole_pitch_y, 2, 2, 0.0, cy)]

    @property
    def aperture_d(self) -> float:
        return self.focal / self.f_number


@dataclass(frozen=True)
class BaslerDartCs:
    """Basler dart daA2448-70uc, CS-mount housing. Frame: origin on the optical axis on
    the housing front face, +Z = viewing direction (the CS collar), housing behind it.
    USB 3.0 Micro-B on the -X side of the back board, plugged in along +X."""

    name: str = "basler_dart_cs"
    w: float = 29.0            # housing X
    l: float = 29.0            # housing Y
    body_len: float = 8.9      # housing behind the front face (14.4 - 5.5)
    collar_d: float = 28.3     # CS mount collar ...
    collar_len: float = 5.5    # ... in front of the housing face
    hole_pitch: float = 22.4   # 4 x M2 in the front face, square
    hole_d: float = 2.2
    hole_depth: float = 3.2    # max. thread depth
    back_w: float = 28.3       # board + parts behind the housing (bare board 28.3 x 27)
    back_l: float = 27.0
    back_len: float = 3.0      # 17.4 - 14.4: PCB + parts on its back
    pcb_t: float = 1.0         # back PCB, right behind the housing (estimate)
    back_hole_d: float = 2.08  # 4 screw holes through the back PCB into the housing, on
                               # the same 22.4 square as the front holes (drawing)
    back_pad_d: float = 4.2    # bare pad round each (scaled from the drawing): no parts
    io_w: float = 6.0          # 6-pin I/O socket on the back, at the top (estimate) ...
    io_l: float = 4.0
    io_len: float = 2.0        # ... sticks out to 19.4
    io_cy: float = 9.0
    usb_w: float = 12.25       # Micro-B receptacle along the edge (Y)
    usb_d: float = 7.5         # into the board (X)
    usb_t: float = 2.5         # (Z)
    usb_out: float = 0.7       # beyond the housing side
    plug_w: float = 22.0       # USB 3 Micro-B plug overmold (typical; estimate) ...
    plug_t: float = 10.5
    plug_len: float = 25.0     # ... from the receptacle face
    plug_gap: float = 1.0      # overmold face to the receptacle face when mated
    sensor_w: float = 6.77     # IMX548 active area (2472 x 2.74 um) ...
    sensor_h: float = 5.66     # ... (2064 x 2.74 um)

    @property
    def back_end(self) -> float:
        """Rearmost Z (the I/O socket)."""
        return -(self.body_len + self.back_len + self.io_len)

    @property
    def usb_z(self) -> float:
        return -(self.body_len + self.back_len / 2)

    def front_holes(self) -> GridLocations:
        return GridLocations(self.hole_pitch, self.hole_pitch, 2, 2)


@dataclass(frozen=True)
class Params:
    xiao: XiaoEsp32C3 = field(default_factory=XiaoEsp32C3)
    radar: Ld2410s = field(default_factory=Ld2410s)
    display: Gmt130 = field(default_factory=Gmt130)
    bme: GyBme280 = field(default_factory=GyBme280)
    battery: Lipo104050 = field(default_factory=Lipo104050)
    board: Perfboard = field(default_factory=Perfboard)
    antenna: FpcAntenna = field(default_factory=FpcAntenna)
    battery_header: JstPhSide2 = field(default_factory=JstPhSide2)
    pi5: RaspberryPi5 = field(default_factory=RaspberryPi5)
    cooler: ActiveCooler = field(default_factory=ActiveCooler)
    ai_camera: AiCamera = field(default_factory=AiCamera)
    dart: BaslerDartCs = field(default_factory=BaslerDartCs)
    layout_gap: float = 8.0    # spacing of the modules in the catalogue render
    layout_row_w: float = 140.0  # catalogue row width before wrapping


# Where the numbers come from. "datasheet" = manufacturer drawing; "seller" = seller /
# community drawing; "photo" = estimated from the user's photos. See REQUIREMENTS.md.
SOURCES: dict[str, str] = {
    "xiao_esp32c3": "Seeed KiCad v1.3 + dimension DXF v1.2 (outline, pads, USB, U.FL, "
                    "buttons); Seeed shield drawing; PCB thickness, USB height and shield "
                    "position are measured/estimated.",
    "ld2410s": "Hi-Link HLK-LD2410S user manual V1.2 fig. 7-1 (outline, pins); pin row "
               "inset and part heights estimated.",
    "gmt130": "LCDwiki 1.3in IPS 7-pin module drawing + TFT1301 panel spec (outline, "
              "holes, glass, active area); pin row inset, PCB and back heights estimated.",
    "gy_bme280": "No drawing exists. Scaled from the user's close-up (photo 09) against "
                 "the 2.54 mm breadboard pitch, +-0.3 mm. Sensor can: Bosch datasheet.",
    "lipo_104050": "GEB 104050 datasheet (maxima incl. protection PCB, swelling).",
    "perfboard_40x60": "Adafruit 4785 (grid 14x20, holes); grid assumed centred; 1.6 mm.",
    "fpc_antenna": "Scaled from the user's photo with a ruler (photo 08), +-1 mm.",
    "jst_ph_s2b": "JST PH series datasheet (5.9 x 7.6 x 4.8 mm side entry, 2.0 mm pitch); "
                  "pin position and the mated plug's outline are estimates.",
    "raspberry_pi_5": "Raspberry Pi 5 mechanical drawing RP-008347 (outline, holes, port and "
                      "connector positions); PCB thickness, part heights, microSD position: "
                      "estimated.",
    "pi5_active_cooler": "Raspberry Pi Active Cooler drawing RP-008187 (63.5 x 42.5, fan "
                         "30 x 30, 13.70 overall); stand-off on the SoC and the fan position "
                         "scaled from the drawing: estimated.",
    "rpi_ai_camera": "Raspberry Pi AI Camera product brief RP-008147, physical spec page "
                     "(outline, holes, lens position and heights, FoV); ring diameter "
                     "estimated.",
    "basler_dart_cs": "Basler docs daA2448-70uc, CS-mount dimension and connector drawings "
                      "(housing, collar, M2 holes, depths); I/O socket position, USB "
                      "receptacle and plug sizes: estimated.",
}


# -------------------------------------------------------------------- 2D outlines
def _board(c) -> Sketch:
    """PCB outline of a module minus its mounting holes (shared by the 2D and 3D views)."""
    sk = Sketch() + RectangleRounded(c.w, c.l, c.corner_r)
    # a loop, not a pattern: every Hole carries its own diameter (instances differ in
    # shape); the circles are collected and cut in one boolean
    holes = [Pos(h.cx, h.cy) * Circle(h.d / 2) for h in c.holes()]
    return sk - holes if holes else sk


def outline(c) -> Sketch:
    """Top view of a module: PCB outline minus mounting holes and header pin holes."""
    return _board(c) - Locations(*c.pins()) * Circle(c.header.pcb_hole_d / 2)


def perfboard_outline(c: Perfboard | None = None,
                      snap_rows: tuple[int, int] | None = None) -> Sketch:
    """Top view of the prototype board (see ``perfboard``): outline minus every hole."""
    c = c or Perfboard()
    sk = Sketch() + RectangleRounded(c.w, c.l, c.corner_r)
    sk -= c.grid_holes() * Circle(c.hole_d / 2) + c.mount_holes() * Circle(c.mount_d / 2)
    if snap_rows is not None:
        y_top = c.hole_xy(0, snap_rows[0])[1]
        y_bot = c.hole_xy(0, snap_rows[1])[1]
        sk &= Pos(0, (y_top + y_bot) / 2) * Rectangle(c.w + 2 * c.cut_overshoot, y_top - y_bot)
    return sk


# ----------------------------------------------------------------------- 3D bodies
def _header(c) -> list[Part]:
    """Plastic spacers and pins below the PCB (pin stubs above it), one of each per pin.

    Returns the shapes unfused: ``module()`` joins them with the PCB in one boolean.
    """
    hd: PinHeader = c.header
    below = (Align.CENTER, Align.CENTER, Align.MIN)
    spacer = Box(hd.spacer_w, hd.spacer_w, hd.spacer_h, align=below)
    pin = Box(hd.pin_w, hd.pin_w, hd.spacer_h + hd.pin_len + c.t + hd.pin_up, align=below)
    at_pins = Locations(*c.pins())
    return (Pos(0, 0, -hd.spacer_h) * at_pins * spacer
            + Pos(0, 0, -hd.spacer_h - hd.pin_len) * at_pins * pin)


def module(c, header: bool = True) -> Part:
    """3D reference body of a PCB module in its module frame."""
    # a loop, not a pattern: the blocks differ in size (shape), not only in position;
    # they are collected and fused with the PCB (and the header) in one boolean
    parts = [Pos(b.cx, b.cy, b.z0) * Box(b.sx, b.sy, b.h,
                                         align=(Align.CENTER, Align.CENTER, Align.MIN))
             for b in c.blocks()]
    if header:
        parts += _header(c)
    return extrude(_board(c), c.t) + parts


def battery(c: Lipo104050 | None = None) -> Part:
    """Pouch cell lying flat: Z = 0 on its back, protection PCB at +Y."""
    c = c or Lipo104050()
    cell = extrude(Pos(0, -c.pcm_l / 2) * RectangleRounded(c.w, c.l, c.corner_r), c.t)
    pcm = Pos(0, c.l_total / 2 - c.pcm_l / 2, c.t / 2) * Box(
        c.w - 2 * c.pcm_inset, c.pcm_l, c.t * c.pcm_t_frac)
    return cell + pcm


def perfboard(c: Perfboard | None = None, snap_rows: tuple[int, int] | None = None) -> Part:
    """Prototype board in the uncut board frame, Z = 0 on the solder side.

    ``snap_rows=(a, b)``: the board is scored and snapped *through* hole rows ``a`` and
    ``b``; rows ``a+1 .. b-1`` remain (the usual way to shorten a perfboard).
    """
    c = c or Perfboard()
    return extrude(perfboard_outline(c, snap_rows), c.t)


def jst_header(c: JstPhSide2 | None = None, plug: bool = False, pin_len: float | None = None) -> Part:
    """Side-entry header in its header frame; ``plug=True`` adds the mated plug."""
    c = c or JstPhSide2()
    body = Pos(0, -c.pin_from_back, 0) * Box(c.w, c.l, c.h, align=(Align.CENTER, Align.MIN, Align.MIN))
    n = c.pin_len if pin_len is None else pin_len
    pin = Box(c.pin_w, c.pin_w, n + c.pin_embed, align=(Align.CENTER, Align.CENTER, Align.MIN))
    parts = Pos(0, 0, -n) * Locations(*c.pins()) * pin
    if plug:
        parts.append(Pos(0, c.l - c.pin_from_back, (c.h - c.plug_h) / 2) * Box(
            c.plug_w, c.plug_out, c.plug_h, align=(Align.CENTER, Align.MIN, Align.MIN)))
    return body + parts


def antenna(c: FpcAntenna | None = None) -> Part:
    c = c or FpcAntenna()
    feed = Pos(c.feed_cx, c.feed_cy, c.t) * Box(
        c.feed_w, c.feed_l, c.feed_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return extrude(RectangleRounded(c.w, c.l, c.corner_r), c.t) + feed


def cooler(c: ActiveCooler | None = None, pi: RaspberryPi5 | None = None) -> Part:
    """Active Cooler envelope in the Pi 5 module frame (heatsink + blower, no push pins)."""
    c, pi = c or ActiveCooler(), pi or RaspberryPi5()
    cx, cy = c.centre(pi)
    up = (Align.CENTER, Align.CENTER, Align.MIN)
    body = Box(c.w, c.l, c.h, align=up)
    notch = Box(c.w, c.l, c.h, align=(Align.MIN, Align.MAX, Align.MIN))
    return Pos(cx, cy, c.z0(pi)) * (body - Pos(c.notch_dx, c.notch_dy) * notch)


def ai_camera(c: AiCamera | None = None) -> Part:
    """AI Camera: PCB, sensor housing, focus ring, lens; ribbon connector on the back."""
    c = c or AiCamera()
    up = (Align.CENTER, Align.CENTER, Align.MIN)
    lx, ly = c.lens_xy()
    front = [Pos(lx, ly, c.t) * Box(c.housing_w, c.housing_w, c.housing_h, align=up),
             Pos(lx, ly, c.t) * Cylinder(c.ring_d / 2, c.ring_h, align=up),
             Pos(lx, ly, c.t) * Cylinder(c.lens_d / 2, c.lens_h, align=up)]
    fpc = Pos(0, -c.l / 2, -c.back_h) * Box(c.fpc_w, c.fpc_l, c.back_h,
                                            align=(Align.CENTER, Align.MIN, Align.MIN))
    return extrude(_board(c), c.t) + front + [fpc]


def dart(c: BaslerDartCs | None = None, plug: bool = False) -> Part:
    """Basler dart CS: housing, collar, back board, I/O socket, USB receptacle.

    ``plug=True`` adds the mated USB 3 Micro-B plug's overmold (clearance envelope)."""
    c = c or BaslerDartCs()
    up = (Align.CENTER, Align.CENTER, Align.MIN)
    down = (Align.CENTER, Align.CENTER, Align.MAX)
    housing = Box(c.w, c.l, c.body_len, align=down)
    housing -= Pos(0, 0, -c.hole_depth) * c.front_holes() * Cylinder(
        c.hole_d / 2, c.hole_depth, align=up)
    pcb = Pos(0, 0, -c.body_len) * Box(c.back_w, c.back_l, c.pcb_t, align=down)
    parts_h = c.back_len - c.pcb_t
    parts = Pos(0, 0, -c.body_len - c.pcb_t) * (
        Box(c.back_w, c.back_l, parts_h, align=down)
        - c.front_holes() * Cylinder(c.back_pad_d / 2, parts_h, align=down))
    back = (pcb - c.front_holes() * (Pos(0, 0, -c.body_len) * Cylinder(
        c.back_hole_d / 2, c.pcb_t, align=down))) + parts
    io = Pos(0, c.io_cy, -c.body_len - c.back_len) * Box(c.io_w, c.io_l, c.io_len, align=down)
    usb = Pos(-c.w / 2 - c.usb_out, 0, c.usb_z) * Box(
        c.usb_d, c.usb_w, c.usb_t, align=(Align.MIN, Align.CENTER, Align.CENTER))
    parts = [Cylinder(c.collar_d / 2, c.collar_len, align=up), back, io, usb]
    if plug:
        parts.append(Pos(-c.w / 2 - c.usb_out - c.plug_gap, 0, c.usb_z) * Box(
            c.plug_len, c.plug_w, c.plug_t, align=(Align.MAX, Align.CENTER, Align.CENTER)))
    return housing + parts


# ---------------------------------------------------------------- repo entry points
def build(p: Params | None = None) -> dict[str, Part]:
    """Nothing is printed: these are bought parts."""
    return {}


def catalogue(p: Params | None = None) -> dict[str, Part]:
    """Every component in its own frame (no layout)."""
    p = p or Params()
    return {
        "xiao_esp32c3": module(p.xiao),
        "ld2410s": module(p.radar),
        "gmt130": module(p.display),
        "gy_bme280": module(p.bme),
        "lipo_104050": battery(p.battery),
        "perfboard_40x60": perfboard(p.board),
        "fpc_antenna": antenna(p.antenna),
        "jst_ph_s2b": jst_header(p.battery_header, plug=True),
        "raspberry_pi_5": module(p.pi5, header=False),
        "pi5_active_cooler": cooler(p.cooler, p.pi5),
        "rpi_ai_camera": ai_camera(p.ai_camera),
        "basler_dart_cs": dart(p.dart),
    }


def assembly(p: Params | None = None) -> dict[str, Part]:
    """Catalogue render: modules side by side, front edges aligned, as ``ref_*``."""
    p = p or Params()
    out: dict[str, Part] = {}
    x = y = row_h = 0.0
    # a loop, not a pattern: every part is different and its place depends on the sizes
    # of the ones before it (row packing); nothing is combined, so there is no boolean
    for name, part in catalogue(p).items():
        bb = part.bounding_box()
        if x + bb.size.X > p.layout_row_w:      # wrap to the next row
            x, y, row_h = 0.0, y - row_h - p.layout_gap, 0.0
        out[f"ref_{name}"] = Pos(x - bb.min.X, y - bb.max.Y, -bb.min.Z) * part
        x += bb.size.X + p.layout_gap
        row_h = max(row_h, bb.size.Y)
    return out


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    p = p or Params()
    out = {c.name: outline(c) for c in (p.xiao, p.radar, p.display, p.bme)}
    b = p.battery
    out[b.name] = Sketch() + RectangleRounded(b.w, b.l_total, b.corner_r)
    out[p.board.name] = perfboard_outline(p.board)
    return out
