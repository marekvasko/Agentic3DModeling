"""Hand capture camera: compact case for a Raspberry Pi 5 + Active Cooler, a Raspberry Pi
AI Camera and a Basler dart daA2448-70uc (CS-mount), on a 1/4"-20 tripod thread.

The AI Camera watches for hands near a door handle and triggers the dart. Both cameras sit
in the front wall and look along -Y, their lenses at the same height, ``baseline`` apart.
The bought parts come from ``models/electronic_components``.

Stack, front (Y = 0) to back:
    front wall - camera bay (dart on its rear mount, AI Camera on standoffs, tripod
    boss) -
    Pi 5 standing upright, underside towards the cameras, held on 4 standoffs -
    Active Cooler - intake gap - back lid with the intake grille.
Four M2.5 x 30 screws run from the lid through lid standoffs, the Pi's mounting holes and
into the front standoffs: they hold the lid and clamp the Pi.

Pi orientation: USB / Ethernet towards -X (left seen from the front, where the dart's USB
socket also is), USB-C and micro-HDMI edge down (power from below), GPIO edge up.

Printed parts
    ``body``  front wall, walls, standoffs, inserts' bosses, tripod boss. Prints front
              face down:
              camera holes and standoffs are perpendicular to the bed, every side opening
              is open towards the back rim (no bridges).
    ``lid``   back plate with the intake grille, standoffs, lip. Prints outer face down.
    ``dart_mount``  plate behind the dart with 4 M2 heat-set inserts pressed in from its
              back: 4 x M2 x 16 go from the dart's front face through its corner holes
              (not threaded) into them. The mount screws onto 4 standoffs on the inside
              of the front wall (M2.5 into heat-set inserts). The dart + mount go in
              from the open back; the dart's square housing sits in a square cutout of the
              front wall, its front face flush with the case's. Prints flat.

Frame (assembly): X = width (centred), Y = depth (front face at 0, +Y backwards),
Z = up (bottom face at 0). ``build()`` turns each part onto the bed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache

from build123d import (
    Align,
    Axis,
    Box,
    Circle,
    Cylinder,
    GridLocations,
    Location,
    Locations,
    Part,
    Plane,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    SlotOverall,
    chamfer,
    extrude,
    fillet,
    loft,
    mirror,
)

from tools.registry import load_model

C = load_model("electronic_components")

UP = (Align.CENTER, Align.CENTER, Align.MIN)
XYZ = tuple[float, float, float]


@dataclass(frozen=True)
class Params:
    parts: object = field(default_factory=C.Params)   # bought parts (dataclasses, mm)

    # --- shell
    wall: float = 2.5            # side, top and bottom walls
    front_t: float = 3.0         # front wall
    lid_t: float = 2.5           # back lid plate
    corner_r: float = 4.0        # outer radius of the four edges along Y
    edge_chamfer: float = 0.5    # front / back outline: on the bed face ...
    edge_chamfer_up: float = 0.8 # ... and up the walls (32 deg from vertical: no support)

    # --- Pi 5 placement (see the module docstring for the orientation)
    port_gap: float = 0.5        # Pi edge (USB / Ethernet side) to the -X inner wall
    sd_gap: float = 1.0          # Pi edge (microSD side) to the +X inner wall
    pi_bottom_gap: float = 4.0   # floor to the Pi's USB-C edge: the AI cam ribbon passes
    pi_top_gap: float = 1.0      # GPIO edge to the ceiling
    bay_gap: float = 1.5         # dart's rearmost part to the Pi's underside parts (Y)
    intake_gap: float = 4.0      # cooler top to the lid: fan intake

    # --- cameras
    baseline: float = 48.0       # optical axis of the dart to that of the AI Camera (X):
                                 # keeps the dart's lens out of the AI Camera's view
    lens_dz: float = 0.0         # lens line above the middle of the inner height
    dart_fit: float = 0.2        # play round the dart's housing in the front-wall cutout
    usb_side_clear: float = 0.3  # dart's USB socket to the -X inner wall (it slides in)
    # --- dart mount: behind the dart's back PCB, on its 4 screw pads
    mount_t: float = 4.0         # plate: holds the M2 inserts (3 long + 1), flat back
    mount_gap: float = 0.3       # plate to the parts on the dart's back PCB
    post_d: float = 4.0          # posts on the PCB pads (pads are 4.2)
    dart_screw_d: float = 2.4    # clearance for the dart screws in the posts
    dart_insert_d: float = 3.2   # CNC Kitchen M2 x 3 insert in the mount (from its back):
    dart_insert_l: float = 3.0   # hole 3.2, blind >= L + 1 = the plate, wall >= 1.3
    dart_insert_wall: float = 1.3
    dart_screw_len: float = 16.0 # M2 x 16 from the dart's front face into the inserts
    io_clear: float = 0.5        # window round the dart's I/O socket
    mount_dz: float = 19.5       # mount screws above / below the dart's axis ...
    mount_dx: float = 19.5       # ... and beside it (+X side), at +-mount_side_dz; their
                                 # standoffs keep 1.2 mm of front wall to the cutout
    mount_side_dz: float = 12.0
    mount_arm: float = 7.0       # width of the arms from the plate to the screw pads
    mount_screw_d: float = 2.9   # M2.5 clearance ...
    mount_screw_len: float = 8.0 # ... mount screws M2.5 x 8: 4 mm into the case's insert
    mount_insert_d: float = 4.0  # CNC Kitchen M2.5 x 4 heat-set insert: hole ...
    mount_insert_l: float = 4.0  # ... insert length (blind hole >= L + 1)
    mount_insert_wall: float = 1.6
    ai_recess: float = 1.0       # AI Camera lens tip behind the front face
    ai_window_d: float = 11.0    # hole in front of the AI Camera lens (focus tool fits)
    # AI Camera: M2 x 5 screws into CNC Kitchen M2 x 3 heat-set inserts (poster: hole 3.2,
    # wall >= 1.3, blind >= L + 1) at the tops of its 4 standoffs
    ai_insert_d: float = 3.2
    ai_insert_l: float = 3.0
    ai_insert_wall: float = 1.3  # -> standoff 5.8, with a collar inside the PCB's 4.75 pad
                                 # (pad_step high); the sensor housing is 1.2 mm away
    ai_insert_depth: float = 4.5 # blind hole: >= L + 1, and the M2 x 5 (4 past the PCB)
                                 # does not bottom out
    ai_screw_len: float = 5.0

    # --- Pi screws: M2.5 x screw_len, lid -> lid standoff -> Pi -> CNC Kitchen M2.5 x 4
    #     insert at the top of a front standoff (holds the Pi and the lid)
    pi_standoff_d: float = 6.4   # front standoffs: insert wall 1.2 (poster 1.6) ...
    pad_margin: float = 0.1      # ... their top collar is the PCB's pad less this per side
    pad_step: float = 1.0        # collar height: room for the parts round the pad
    pi_insert_d: float = 4.0     # hole for the M2.5 x 4 insert ...
    pi_insert_l: float = 4.0
    pi_insert_depth: float = 5.0 # ... blind hole >= L + 1
    lid_standoff_d: float = 5.2  # lid standoffs (Pi component side; GPIO header 1.0 away)
    screw_clear_d: float = 2.7   # M2.5 clearance in the lid (wall 1.25)
    screw_len: float = 25.0      # M2.5 screw length under the head (head on the lid:
                                 # a counterbore would face the bed and need support)
    min_engage: float = 3.0      # thread the screw must have in the 4 mm insert

    # --- tripod: CNC Kitchen 1/4"-20 heat-set insert (poster: hole 8.1, wall >= 3.3)
    tripod_x: float = -10.0      # between the cameras, nearer the (heavier) dart side
    insert_hole_d: float = 8.1
    insert_len: float = 12.7     # long version; the short one (6.4) fits the same hole
    insert_extra: float = 1.0    # blind hole at least insert length + 1
    insert_wall: float = 3.3
    boss_cap: float = 1.5        # material above the blind hole

    # --- openings
    port_margin: float = 0.5     # round the USB / Ethernet ports in the -X wall
    plug_clear: float = 0.5      # round a cable plug's overmold
    usbc_plug_w: float = 12.5    # USB-C plug overmold (typical)
    usbc_plug_t: float = 7.0
    usbc_plug_len: float = 25.0  # ... length below the receptacle mouth (reference)
    card_clear: float = 0.5      # microSD slot in the +X wall: play round the card

    # --- vents
    vent_w: float = 2.0          # slot width (bridged when printed: keep small)
    vent_pitch: float = 4.0
    bay_vent_y0: float = 5.0     # top / bottom slots over the camera bay (Y range)
    bay_vent_y1: float = 17.0
    top_vent_n: int = 6
    top_vent_x: float = 2.0      # centre of the top row (between the strap tunnels)
    bottom_vent_n: int = 9
    bottom_vent_x: float = 21.0  # centre of the bottom row (clear of the tripod boss)
    side_vent_y0: float = 23.0   # +X wall exhaust slots, Y range
    side_vent_y1: float = 36.0
    side_vent_gap: float = 2.0   # exhaust slots keep this far from the microSD window
    lid_vent_w: float = 2.5      # lid intake grille over the Active Cooler
    lid_vent_pitch: float = 5.0
    lid_vent_n: int = 12
    lid_vent_l: float = 41.0     # ends level with the top of the fan

    # --- power bank straps (zip ties <= strap_w wide) on the top face
    strap_cx: float = 4.0        # centre of the two tunnels (X)
    strap_pitch: float = 40.0
    strap_w: float = 6.0         # tunnel width (zip tie up to 5 mm)
    strap_h: float = 2.5         # tunnel height
    strap_roof: float = 2.0
    strap_side: float = 2.0
    strap_back_inset: float = 2.0    # tunnel block ends this far before the back rim; it
                                     # starts at the front face (on the bed when printed)

    # --- lid lip (locates the lid in the opening; none on the port side)
    lip_t: float = 1.2
    lip_h: float = 2.0
    lip_clear: float = 0.25

    # --- snap fit: arms on the lid's top and bottom edges with a diamond tab, clicking
    #     into diamond grooves inside the top and bottom walls (the screws stay too)
    snap_cx: float = 12.5        # centre of the 2 arms per edge (X) ...
    snap_pitch: float = 25.0     # ... and their pitch: clear of the lid's screw posts,
                                 # the Pi's USB stack and GPIO header
    snap_w: float = 12.0         # arm width (X)
    snap_len: float = 7.0        # arm length into the case (Y)
    snap_t: float = 1.6          # arm thickness: bends snap_depth - lip_clear (~2.2 %)
    snap_depth: float = 0.7      # diamond tab height above the arm (45 deg flanks)
    snap_from_tip: float = 1.8   # tab centre from the arm's tip
    snap_slot: float = 1.0       # gap in the lid's lip beside each arm (it flexes freely)
    groove_clear: float = 0.2    # groove deeper than the tab ...
    groove_side: float = 0.5     # ... and longer, per side

    # --- modelling aids (must not change the solids)
    cut_overshoot: float = 1.0
    fuse_overlap: float = 0.01

    # --- reference geometry only (assembly render, clearance tests)
    lens_d: float = 30.5         # Tamron M117FM08-RG (user): 8 mm F2.4, 1/1.7"
    lens_len: float = 30.0       # (estimate: no data sheet found)
    lens_spacer: float = 5.0     # C-mount lens on the CS camera needs a 5 mm spacer ring
    lens_focal: float = 8.0      # Tamron M117FM08-RG focal length (user) ...
    lens_f_number: float = 2.4   # ... and aperture
    view_dist: float = 500.0     # target surface (door handle) in front of the front face:
                                 # the view cones end on it (assumption, set yours)
    view_frame: float = 4.0      # outline width of the footprints in the view sketch
    insert_d: float = 8.7        # CNC Kitchen 1/4"-20 insert outer diameter
    bank_l: float = 100.0        # power bank (example size) ...
    bank_w: float = 68.0
    bank_t: float = 22.0


# ---------------------------------------------------------------------------- layout
@dataclass(frozen=True)
class Layout:
    W: float          # outer width (X)
    H: float          # outer height (Z)
    D: float          # body depth = lid inner face (Y)
    x0: float         # inner -X face
    x1: float         # inner +X face
    z0: float         # inner floor
    z1: float         # inner ceiling
    pi_x: float       # Pi module origin (PCB centre) in the case
    pi_y: float       # Pi PCB underside (Y)
    pi_z: float
    lens_z: float     # both optical axes
    dart_x: float
    ai_x: float
    ai_back_y: float  # AI Camera PCB back face (Y)
    dart_y: float     # dart housing front face (Y)
    mount_y: float    # dart mount plate front face (Y)


def layout(p: Params = Params()) -> Layout:
    pi, cool, dart = p.parts.pi5, p.parts.cooler, p.parts.dart
    inner_w = pi.w + p.port_gap + p.sd_gap
    inner_h = p.pi_bottom_gap + pi.l + p.pi_top_gap
    x0 = -inner_w / 2
    z0 = p.wall
    dart_y = 0.0                     # housing front face flush with the case's front face
    mount_y = dart_y + dart.body_len + dart.back_len + p.mount_gap
    pi_y = max(mount_y + p.mount_t + p.bay_gap + pi.under_h,
               p.front_t + 2 * boss_r(p) + p.bay_gap)           # Pi clear of the tripod boss
    behind = max(pi.usb_h, cool.top(pi) - pi.t + p.intake_gap)
    D = pi_y + pi.t + behind
    lens_z = z0 + inner_h / 2 + p.lens_dz
    dart_x = x0 + p.usb_side_clear + dart.usb_out + dart.w / 2
    ai = p.parts.ai_camera
    return Layout(
        W=inner_w + 2 * p.wall, H=inner_h + 2 * p.wall, D=D,
        x0=x0, x1=-x0, z0=z0, z1=z0 + inner_h,
        pi_x=x0 + p.port_gap + pi.w / 2, pi_y=pi_y, pi_z=z0 + p.pi_bottom_gap + pi.l / 2,
        lens_z=lens_z, dart_x=dart_x, ai_x=dart_x + p.baseline,
        ai_back_y=p.ai_recess + ai.lens_h + ai.t, dart_y=dart_y, mount_y=mount_y)


# Placements of the bought parts (module frame -> case). Camera modules: +Z (lens) -> -Y,
# +Y -> +Z. Pi: +X (ports) -> -X, +Y (GPIO) -> +Z, +Z (components) -> +Y.
CAM_ROT = Rot(90, 0, 0)
PI_ROT = Rot(-90, 0, 180)


def pi_loc(p: Params, L: Layout) -> Location:
    return Pos(L.pi_x, L.pi_y, L.pi_z) * PI_ROT


def pi_pt(L: Layout, x: float, y: float, z: float = 0.0) -> XYZ:
    """A point of the Pi module frame in the case."""
    return (L.pi_x - x, L.pi_y + z, L.pi_z + y)



def dart_loc(p: Params, L: Layout) -> Location:
    return Pos(L.dart_x, L.dart_y, L.lens_z) * CAM_ROT


def ai_loc(p: Params, L: Layout) -> Location:
    ly = p.parts.ai_camera.lens_xy()[1]
    return Pos(L.ai_x, L.ai_back_y, L.lens_z - ly) * CAM_ROT


def pi_holes(p: Params, L: Layout) -> list[XYZ]:
    """Pi mounting holes in the case (X, Y = PCB underside, Z)."""
    return [pi_pt(L, x, y) for x, y in p.parts.pi5.mount_holes()]


def ai_holes(p: Params, L: Layout) -> list[XYZ]:
    """AI Camera mounting holes on its PCB front face."""
    ai = p.parts.ai_camera
    ly = ai.lens_xy()[1]
    return [(L.ai_x + h.cx, L.ai_back_y - ai.t, L.lens_z - ly + h.cy) for h in ai.holes()]


def tripod_axis(p: Params) -> tuple[float, float]:
    """(X, Y) of the tripod thread axis (vertical)."""
    return (p.tripod_x, p.front_t + boss_r(p))


def mount_screws(p: Params, L: Layout) -> list[tuple[float, float]]:
    """(X, Z) of the 4 screws holding the dart mount: above and below the dart, and two
    on its +X side (its -X side is the case wall)."""
    pts = (list(Locations((0, p.mount_dz), (0, -p.mount_dz)))
           + Pos(p.mount_dx, 0) * GridLocations(0, 2 * p.mount_side_dz, 1, 2))
    return [(L.dart_x + loc.position.X, L.lens_z + loc.position.Y) for loc in pts]


def dart_screws(p: Params, L: Layout) -> list[tuple[float, float]]:
    """(X, Z) of the dart's 4 back-PCB screws (same square as its front holes)."""
    return [(L.dart_x + loc.position.X, L.lens_z + loc.position.Y)
            for loc in p.parts.dart.front_holes()]


def boss_r(p: Params) -> float:
    return p.insert_hole_d / 2 + p.insert_wall


PORTS = ("ethernet", "usb_lower", "usb_upper")


def port_windows(p: Params, L: Layout) -> list[tuple[float, float, float, float]]:
    """(y0, y1, z0, z1) of the -X wall opening for each of the Pi's USB / Ethernet ports.

    The ports stick 3 mm into the wall (their faces are flush with it), so each slot runs
    to the lid: the ports pass through it when the Pi is put in, and the USB stacks reach
    to 0.5 mm below the lid anyway."""
    pi = p.parts.pi5
    y0 = L.pi_y + pi.t - p.port_margin
    return [(y0, L.D, L.pi_z + b.y0 - p.port_margin, L.pi_z + b.y1 + p.port_margin)
            for b in (pi.block(n) for n in PORTS)]


def dart_usb_window(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """(y0, y1, z0, z1) of the closed -X wall window for the dart's USB plug (plugged in
    after assembly; its top is bridged when printed)."""
    d = p.parts.dart
    y = L.dart_y - d.usb_z
    w, t = d.plug_w + 2 * p.plug_clear, d.plug_t + 2 * p.plug_clear
    half = _around(w, t) / 2                   # rounded ends clear the plug's corners
    return (y - t / 2, y + t / 2, L.lens_z - half, L.lens_z + half)


def usbc_window(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """(x0, x1, y0, y1) of the floor hole for the USB-C plug (plugged in after assembly;
    the receptacle stays above the floor, so the Pi goes in past it). Its top is bridged
    when printed."""
    pi = p.parts.pi5
    b = pi.block("usb_c")
    x, y, _ = pi_pt(L, b.cx, 0, b.z0 + b.h / 2)
    w, t = p.usbc_plug_w + 2 * p.plug_clear, p.usbc_plug_t + 2 * p.plug_clear
    return (x - _around(w, t) / 2, x + _around(w, t) / 2, y - t / 2, y + t / 2)


def card_slot(p: Params, L: Layout) -> tuple[float, float, float, float]:
    """(y0, y1, z0, z1) of the microSD slot through the +X wall, in line with the socket.
    The Pi goes in without the card; the card is pushed in through the slot afterwards and
    ends recessed in the wall (sd_out - sd_gap inside the inner face)."""
    c = p.parts.pi5.block("sd_card")
    w, t = c.sy + 2 * p.card_clear, c.h + 2 * p.card_clear
    return (L.pi_y + c.z0 - p.card_clear, L.pi_y + c.z1 + p.card_clear,
            L.pi_z + c.cy - _around(w, t) / 2, L.pi_z + c.cy + _around(w, t) / 2)


def side_vent_zs(p: Params, L: Layout) -> list[float]:
    """Z of the +X wall exhaust slots: beside the cooler, clear of the microSD slot."""
    cool = p.parts.cooler
    cz = L.pi_z + cool.centre(p.parts.pi5)[1]
    lo, hi = cz - cool.l / 2 + p.vent_w / 2, cz + cool.l / 2 - p.vent_w / 2
    _, _, s0, s1 = card_slot(p, L)
    n = math.floor((hi - lo) / p.vent_pitch) + 1
    mid = lo + (n - 1) * p.vent_pitch / 2      # a row of n at the pitch (its Y = our Z)
    zs = [mid + loc.position.Y for loc in GridLocations(0, p.vent_pitch, 1, n)]
    return [z for z in zs if z + p.vent_w / 2 < s0 - p.side_vent_gap
            or z - p.vent_w / 2 > s1 + p.side_vent_gap]


def cooler_xz(p: Params, L: Layout) -> tuple[float, float]:
    """Cooler centre in the case (X, Z)."""
    x, _, z = pi_pt(L, *p.parts.cooler.centre(p.parts.pi5))
    return (x, z)


def fan_xz(p: Params, L: Layout) -> tuple[float, float]:
    """Blower centre in the case (X, Z)."""
    x, _, z = pi_pt(L, *p.parts.cooler.fan_xy(p.parts.pi5))
    return (x, z)


def grille_xz(p: Params, L: Layout) -> tuple[float, float]:
    """Lid grille centre: over the cooler in X, its top end level with the fan's top."""
    cx, _ = cooler_xz(p, L)
    _, fz = fan_xz(p, L)
    return (cx, fz + p.parts.cooler.fan / 2 - p.lid_vent_l / 2)


def snap_locs(p: Params) -> GridLocations:
    """The 2 arms of one edge (X), centred on snap_cx."""
    return Pos(p.snap_cx, 0) * GridLocations(p.snap_pitch, 0, 2, 1)


def snap_tab_y(p: Params, L: Layout) -> float:
    """Y of the tabs and the grooves."""
    return L.D - p.snap_len + p.snap_from_tip


def _diamond(length: float, half_diag: float) -> Part:
    """Prism along X with a square section turned 45 deg (half-diagonal ``half_diag``)."""
    side = half_diag * math.sqrt(2)
    return Rot(45, 0, 0) * Box(length, side, side)


def strap_locs(p: Params, L: Layout) -> list[Location]:
    return Pos(p.strap_cx, L.D / 2, L.H) * GridLocations(p.strap_pitch, 0, 2, 1)


# ------------------------------------------------------------------------ helpers
def _standoff(d: float, length: float, pad_d: float, p: Params) -> Part:
    """Standoff along +Y from Y = 0, ``length`` long: diameter ``d``, its last
    ``pad_step`` a collar that fits the PCB's bare pad (pad_d - 2 pad_margin)."""
    along_y = Rot(-90, 0, 0)
    body = along_y * Cylinder(d / 2, length - p.pad_step, align=UP)
    collar = Pos(0, length - p.pad_step - p.fuse_overlap, 0) * along_y * Cylinder(
        min(d, pad_d - 2 * p.pad_margin) / 2, p.pad_step + p.fuse_overlap, align=UP)
    return body + collar


def _box(x0, x1, y0, y1, z0, z1) -> Part:
    """Axis-aligned box between layout coordinates (one-off openings only)."""
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)


def _rounded_slab(p: Params, L: Layout, y0: float, t: float) -> Part:
    """Outer outline (rounded along Y) between y0 and y0 + t."""
    slab = Pos(0, y0 + t / 2, L.H / 2) * Box(L.W, t, L.H)
    return fillet(slab.edges().filter_by(Axis.Y), p.corner_r)



def _around(w: float, t: float) -> float:
    """Overall length of a rounded slot t wide that contains a w x t rectangle."""
    return w + t


# rounded slot built as SlotOverall (length along X, width along Y, through Z), turned
# so its length / width / through directions become these case axes
_SLOT_ROT = {("x", "y", "z"): Rot(0, 0, 0), ("y", "x", "z"): Rot(0, 0, 90),
             ("z", "y", "x"): Rot(0, 90, 0), ("y", "z", "x"): Rot(0, 90, 90),
             ("z", "x", "y"): Rot(90, 0, 90)}


def _slot(length: float, width: float, t: float, axes: tuple[str, str, str]) -> Part:
    """Rounded slot (stadium) centred at the origin: ``length`` along axes[0], ``width``
    along axes[1], through ``t`` along axes[2]."""
    return _SLOT_ROT[axes] * (Pos(0, 0, -t / 2) * extrude(SlotOverall(length, width), t))


def _slot_in(x0, x1, y0, y1, z0, z1, through: str) -> Part:
    """Rounded slot filling a box between layout coordinates (one-off openings), its
    length along the longer of the two in-wall directions."""
    size = {"x": x1 - x0, "y": y1 - y0, "z": z1 - z0}
    a, b = sorted((k for k in size if k != through), key=lambda k: -size[k])
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * _slot(
        size[a], size[b], size[through], (a, b, through))


# --------------------------------------------------------------------------- parts
@lru_cache(maxsize=8)
def body(p: Params | None = None) -> Part:
    p = p or Params()
    L = layout(p)
    ai = p.parts.ai_camera
    os, fo = p.cut_overshoot, p.fuse_overlap

    # zip-tie tunnels are part of the outline, so the front chamfer runs round them too
    tunnel_block = Pos(0, -L.D / 2, -fo) * Box(
        p.strap_w + 2 * p.strap_side, L.D - p.strap_back_inset, p.strap_h + p.strap_roof + fo,
        align=(Align.CENTER, Align.MIN, Align.MIN))
    tunnel = Pos(0, 0, -fo - os) * Box(p.strap_w, L.D + 2 * os, p.strap_h + fo + os, align=UP)
    bridge = tunnel_block - tunnel
    outer = _rounded_slab(p, L, 0.0, L.D) + strap_locs(p, L) * bridge
    front = outer.faces().sort_by(Axis.Y)[0]
    outer = chamfer(front.outer_wire().edges(), p.edge_chamfer, p.edge_chamfer_up,
                    reference=front)
    shell = outer - _box(L.x0, L.x1, p.front_t, L.D + os, L.z0, L.z1)

    # --- added features (one fuse)
    mount_posts = Pos(0, p.front_t - fo, 0) * Locations(
        *[(x, 0, z) for x, z in mount_screws(p, L)]) * (Rot(-90, 0, 0) * Cylinder(
            p.mount_insert_d / 2 + p.mount_insert_wall, L.mount_y - p.front_t + fo, align=UP))
    ai_len = L.ai_back_y - ai.t - p.front_t
    ai_posts = Pos(0, p.front_t - fo, 0) * Locations(*[(x, 0, z) for x, _, z in ai_holes(p, L)]) \
        * _standoff(p.ai_insert_d + 2 * p.ai_insert_wall, ai_len + fo, ai.pad_d, p)
    pi_len = L.pi_y - p.front_t
    pi_posts = Pos(0, p.front_t - fo, 0) * Locations(*[(x, 0, z) for x, _, z in pi_holes(p, L)]) \
        * _standoff(p.pi_standoff_d, pi_len + fo, p.parts.pi5.pad_d, p)
    tx, ty = tripod_axis(p)
    r = boss_r(p)
    boss_h = p.insert_len + p.insert_extra + p.boss_cap
    boss = [Pos(tx, ty, L.z0 - fo) * Cylinder(r, boss_h - L.z0 + fo, align=UP),
            _box(tx - r, tx + r, p.front_t - fo, ty, L.z0 - fo, boss_h)]
    part = shell + [*mount_posts, *ai_posts, *pi_posts, *boss]

    # --- cutters (one cut)
    along_y = Rot(-90, 0, 0)                  # Cylinder axis Z -> +Y
    hw = p.parts.dart.w / 2 + p.dart_fit
    hh = p.parts.dart.l / 2 + p.dart_fit
    cutout = _box(L.dart_x - hw, L.dart_x + hw, -os, p.front_t + os, L.lens_z - hh,
                  L.lens_z + hh)
    ins_depth = p.mount_insert_l + p.insert_extra            # blind, from the post's top
    mount_ins = Pos(0, L.mount_y - ins_depth, 0) * Locations(
        *[(x, 0, z) for x, z in mount_screws(p, L)]) * (along_y * Cylinder(
            p.mount_insert_d / 2, ins_depth + os, align=UP))
    window = Pos(L.ai_x, -os, L.lens_z) * along_y * Cylinder(
        p.ai_window_d / 2, p.front_t + 2 * os, align=UP)
    ai_top = L.ai_back_y - ai.t                    # standoff tops = AI Camera PCB front
    ai_ins = Pos(0, ai_top - p.ai_insert_depth, 0) * along_y * Cylinder(
        p.ai_insert_d / 2, p.ai_insert_depth + os, align=UP)
    pi_ins = Pos(0, L.pi_y - p.pi_insert_depth, 0) * along_y * Cylinder(
        p.pi_insert_d / 2, p.pi_insert_depth + os, align=UP)
    # round: it prints lying sideways, the insert is pressed in hot anyway (user)
    insert = Pos(tx, ty, -os) * Cylinder(
        p.insert_hole_d / 2, p.insert_len + p.insert_extra + os, align=UP)
    xw0, xw1 = L.x0 - p.wall - os, L.x0 + os
    dy0, dy1, dz0, dz1 = dart_usb_window(p, L)
    # plain slots: their 2 mm tops bridge when printed (supports off)
    bay_slot = _slot(p.bay_vent_y1 - p.bay_vent_y0, p.vent_w, p.wall + 2 * os, ("y", "x", "z"))
    bay_y = (p.bay_vent_y0 + p.bay_vent_y1) / 2
    top_vents = Pos(p.top_vent_x, bay_y, L.H - p.wall / 2) \
        * GridLocations(p.vent_pitch, 0, p.top_vent_n, 1) * bay_slot
    bottom_vents = Pos(p.bottom_vent_x, bay_y, p.wall / 2) \
        * GridLocations(p.vent_pitch, 0, p.bottom_vent_n, 1) * bay_slot
    side_slot = _slot(p.side_vent_y1 - p.side_vent_y0, p.vent_w, p.wall + 2 * os,
                      ("y", "z", "x"))
    side_vents = Pos(L.x1 + p.wall / 2, (p.side_vent_y0 + p.side_vent_y1) / 2, 0) \
        * Locations(*[(0, 0, z) for z in side_vent_zs(p, L)]) * side_slot
    cutters = [
        cutout, *mount_ins, window, insert,
        # a loop, not a pattern: the port slots differ in size
        *[_box(xw0, xw1, y0, y1 + os, z0, z1) for y0, y1, z0, z1 in port_windows(p, L)],
        _slot_in(xw0, xw1, dy0, dy1, dz0, dz1, "x"),
        _slot_in(*usbc_window(p, L), -os, L.z0 + os, "z"),
        _slot_in(L.x1 - os, L.x1 + p.wall + os, *card_slot(p, L), "x"),
        *(Locations(*[(x, 0, z) for x, _, z in ai_holes(p, L)]) * ai_ins),
        *(Locations(*[(x, 0, z) for x, _, z in pi_holes(p, L)]) * pi_ins),
        *top_vents, *bottom_vents, *side_vents,
        *snap_grooves(p, L),
    ]
    return part - cutters


def snap_grooves(p: Params, L: Layout) -> list[Part]:
    """Diamond grooves in the inner faces of the top and bottom walls."""
    groove = _diamond(p.snap_w + 2 * p.groove_side, p.snap_depth + p.groove_clear)
    y = snap_tab_y(p, L)
    return (Pos(0, y, L.z1) * snap_locs(p) * groove
            + Pos(0, y, L.z0) * snap_locs(p) * groove)


def snap_arm(p: Params, L: Layout) -> Part:
    """One arm with its tab, for the top edge, at the origin: outer face at Z = 0 (it
    lies lip_clear inside the wall), root at Y = 0 (the lid's inner face), tip at
    -snap_len."""
    arm = Box(p.snap_w, p.snap_len + p.fuse_overlap, p.snap_t,
              align=(Align.CENTER, Align.MAX, Align.MAX))
    tab = Pos(0, -p.snap_len + p.snap_from_tip, 0) * _diamond(p.snap_w, p.snap_depth)
    return Pos(0, p.fuse_overlap, 0) * arm + tab


@lru_cache(maxsize=8)
def dart_mount(p: Params | None = None) -> Part:
    """Plate behind the dart (Y from mount_y to mount_y + mount_t) with posts onto the
    dart's 4 back-PCB pads, a window for its I/O socket, and arms to the 4 mount screws."""
    p = p or Params()
    L = layout(p)
    d = p.parts.dart
    os, fo = p.cut_overshoot, p.fuse_overlap
    along_y = Rot(-90, 0, 0)
    pts = mount_screws(p, L)
    centre = Pos(L.dart_x, L.lens_z)
    # a loop, not a pattern: each arm has its own length and direction
    arms = [Pos((L.dart_x + x) / 2, (L.lens_z + z) / 2) * Rectangle(
        abs(x - L.dart_x) or p.mount_arm, abs(z - L.lens_z) or p.mount_arm) for x, z in pts]
    pads = Locations(*pts) * Circle(p.mount_arm / 2 + 0.5)
    ins_pads = Locations(*dart_screws(p, L)) * Circle(p.dart_insert_d / 2 + p.dart_insert_wall)
    outline = Sketch() + [centre * Rectangle(d.back_w, d.back_l), *arms, *pads, *ins_pads]
    plate = Pos(0, L.mount_y, 0) * Rot(90, 0, 0) * extrude(outline, -p.mount_t)
    pcb_back = L.dart_y + d.body_len + d.pcb_t
    posts = Pos(0, pcb_back, 0) * Locations(*[(x, 0, z) for x, z in dart_screws(p, L)]) \
        * (along_y * Cylinder(p.post_d / 2, L.mount_y - pcb_back + fo, align=UP))
    t = L.mount_y + p.mount_t - pcb_back + 2 * os
    through = Pos(0, pcb_back - os, 0) * along_y
    back = L.mount_y + p.mount_t
    ins = Pos(0, back + os, 0) * Rot(90, 0, 0) * Cylinder(
        p.dart_insert_d / 2, p.dart_insert_l + p.insert_extra + os, align=UP)
    io = Pos(L.dart_x, L.mount_y + p.mount_t / 2, L.lens_z + d.io_cy) * Box(
        d.io_w + 2 * p.io_clear, p.mount_t + 2 * os, d.io_l + 2 * p.io_clear)
    return plate + posts - [
        io,
        *(Locations(*[(x, 0, z) for x, z in dart_screws(p, L)])
          * (through * Cylinder(p.dart_screw_d / 2, t, align=UP))),
        *(Locations(*[(x, 0, z) for x, z in dart_screws(p, L)]) * ins),
        *(Locations(*[(x, 0, z) for x, z in pts])
          * (through * Cylinder(p.mount_screw_d / 2, t, align=UP))),
    ]


def screw_reach(p: Params, L: Layout) -> float:
    """How far the M2.5 screw reaches past the Pi underside into the front standoff's
    insert."""
    head_seat = L.D + p.lid_t
    return p.screw_len - (head_seat - L.pi_y)


@lru_cache(maxsize=8)
def lid(p: Params | None = None) -> Part:
    p = p or Params()
    L = layout(p)
    pi = p.parts.pi5
    os, fo = p.cut_overshoot, p.fuse_overlap
    plate = _rounded_slab(p, L, L.D, p.lid_t)
    back = plate.faces().sort_by(Axis.Y)[-1]
    plate = chamfer(back.outer_wire().edges(), p.edge_chamfer, p.edge_chamfer_up,
                    reference=back)
    c = p.lip_clear
    ly0 = L.D - p.lip_h
    lips = [
        _box(L.x0 + c, L.x1 - c, ly0, L.D + fo, L.z1 - c - p.lip_t, L.z1 - c),       # top
        _box(L.x0 + c, L.x1 - c, ly0, L.D + fo, L.z0 + c, L.z0 + c + p.lip_t),       # bottom
        _box(L.x1 - c - p.lip_t, L.x1 - c, ly0, L.D + fo, L.z0 + c, L.z1 - c),       # +X
    ]
    post_len = L.D - (L.pi_y + pi.t)
    posts = Pos(0, L.pi_y + pi.t, 0) * Locations(*[(x, 0, z) for x, _, z in pi_holes(p, L)]) \
        * (Rot(-90, 0, 0) * Cylinder(p.lid_standoff_d / 2, post_len + fo, align=UP))
    arm = snap_arm(p, L)
    arms = (Pos(0, L.D, L.z1 - c) * snap_locs(p) * arm
            + Pos(0, L.D, L.z0 + c) * snap_locs(p) * mirror(arm, Plane.XY))
    gap = Box(p.snap_w + 2 * p.snap_slot, p.lip_h + 2 * os, p.lip_t + 2 * os)
    lip_slots = (Pos(0, L.D - p.lip_h / 2, L.z1 - c - p.lip_t / 2) * snap_locs(p) * gap
                 + Pos(0, L.D - p.lip_h / 2, L.z0 + c + p.lip_t / 2) * snap_locs(p) * gap)
    lips = [lip - lip_slots for lip in lips]           # three different bars: one each
    part = plate + [*lips, *posts, *arms]
    hole = Pos(0, 0, os) * Cylinder(p.screw_clear_d / 2, p.lid_t + post_len + 2 * os,
                                    align=(Align.CENTER, Align.CENTER, Align.MAX))
    holes = Pos(0, L.D + p.lid_t, 0) * Locations(*[(x, 0, z) for x, _, z in pi_holes(p, L)]) \
        * (Rot(-90, 0, 0) * hole)
    cx, cz = grille_xz(p, L)
    slot = _slot(p.lid_vent_l, p.lid_vent_w, p.lid_t + 2 * os, ("z", "x", "y"))
    grille = Pos(cx, L.D + p.lid_t / 2, cz) * GridLocations(p.lid_vent_pitch, 0, p.lid_vent_n, 1)
    return part - [*holes, *(grille * slot)]


def lid_vent_area(p: Params) -> float:
    return p.lid_vent_n * p.lid_vent_w * p.lid_vent_l


# ---------------------------------------------------------------- bought parts placed
def components(p: Params | None = None, plug: bool = True) -> dict[str, Part]:
    """Bought parts as assembled (case frame)."""
    p = p or Params()
    L = layout(p)
    cp = p.parts
    d = cp.dart
    lens_y = L.dart_y - d.collar_len - p.lens_spacer - p.lens_len
    tx, ty = tripod_axis(p)
    return {
        "pi5": pi_loc(p, L) * C.module(cp.pi5, header=False),
        "cooler": pi_loc(p, L) * C.cooler(cp.cooler, cp.pi5),
        "ai_camera": ai_loc(p, L) * C.ai_camera(cp.ai_camera),
        "dart": dart_loc(p, L) * C.dart(d, plug=plug),
        "lens": Pos(L.dart_x, lens_y, L.lens_z) * Rot(-90, 0, 0) * Cylinder(
            p.lens_d / 2, p.lens_len + p.lens_spacer, align=UP),
        "tripod_insert": Pos(tx, ty, 0) * Cylinder(p.insert_d / 2, p.insert_len, align=UP),
        "usbc_plug": usbc_plug(p, L),
    }


def usbc_plug(p: Params, L: Layout) -> Part:
    """Overmold of a mated straight USB-C plug, from the receptacle mouth down past the
    bottom face (clearance envelope)."""
    b = p.parts.pi5.block("usb_c")
    x, y, z = pi_pt(L, b.cx, -p.parts.pi5.l / 2 - p.parts.pi5.edge_overhang, b.z0 + b.h / 2)
    return Pos(x, y, z) * Box(p.usbc_plug_w, p.usbc_plug_t, p.usbc_plug_len,
                              align=(Align.CENTER, Align.CENTER, Align.MAX))


# ------------------------------------------------------------------- fields of view
@dataclass(frozen=True)
class View:
    """A camera's field of view: a rectangular pyramid along -Y from ``apex``."""

    apex: XYZ         # on the optical axis: lens front (entrance pupil, approximately)
    h_deg: float      # full horizontal angle (X)
    v_deg: float      # full vertical angle (Z)
    aperture: float   # side of the cone at the apex (lens aperture)


def dart_fov(p: Params) -> tuple[float, float]:
    """Full horizontal / vertical angle of the dart with the user's lens (degrees)."""
    d = p.parts.dart
    return tuple(2 * math.degrees(math.atan(s / 2 / p.lens_focal))
                 for s in (d.sensor_w, d.sensor_h))


def views(p: Params, L: Layout) -> dict[str, View]:
    ai, d = p.parts.ai_camera, p.parts.dart
    lens_front = L.dart_y - d.collar_len - p.lens_spacer - p.lens_len
    return {
        "ai_camera": View((L.ai_x, p.ai_recess, L.lens_z), ai.hfov, ai.vfov, ai.aperture_d),
        "dart": View((L.dart_x, lens_front, L.lens_z), *dart_fov(p),
                     p.lens_focal / p.lens_f_number),
    }


def footprint(v: View, dist: float) -> tuple[float, float, float, float]:
    """(x0, x1, z0, z1) a view covers on the plane ``dist`` in front of the front face."""
    length = v.apex[1] + dist
    hw = v.aperture / 2 + length * math.tan(math.radians(v.h_deg / 2))
    hh = v.aperture / 2 + length * math.tan(math.radians(v.v_deg / 2))
    x, _, z = v.apex
    return (x - hw, x + hw, z - hh, z + hh)


def view_cone(v: View, dist: float) -> Part:
    """The view as a solid, from the lens to the plane ``dist`` in front of the case."""
    length = v.apex[1] + dist
    x0, x1, z0, z1 = footprint(v, dist)
    # a loft, not extrude(taper=): the horizontal and vertical angles differ
    cone = loft([Rectangle(v.aperture, v.aperture),
                 Pos(0, 0, length) * Rectangle(x1 - x0, z1 - z0)])
    return Pos(*v.apex) * CAM_ROT * cone


def covered(inner, outer) -> bool:
    return (outer[0] <= inner[0] and inner[1] <= outer[1]
            and outer[2] <= inner[2] and inner[3] <= outer[3])


def full_overlap_dist(p: Params, L: Layout, tol: float = 0.1) -> float:
    """Nearest distance from the front face at which the AI Camera sees everything the
    dart sees (the dart's footprint inside the AI Camera's). Bisection: both edges grow
    linearly, the AI Camera's faster."""
    vs = views(p, L)
    lo, hi = -vs["dart"].apex[1], 10_000.0
    while hi - lo > tol:
        mid = (lo + hi) / 2
        if covered(footprint(vs["dart"], mid), footprint(vs["ai_camera"], mid)):
            hi = mid
        else:
            lo = mid
    return hi


def power_bank(p: Params, L: Layout) -> Part:
    z = L.H + p.strap_h + p.strap_roof
    return Pos(p.strap_cx, L.D / 2, z) * Box(p.bank_l, p.bank_w, p.bank_t, align=UP)


# ------------------------------------------------------------------ repo entry points
def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    L = layout(p)
    # body: front face (Y = 0) onto the bed; lid: outer face (Y = D + lid_t) onto the bed
    return {
        "body": Rot(90, 0, 0) * body(p),
        "lid": Pos(0, 0, L.D + p.lid_t) * Rot(-90, 0, 0) * lid(p),
        # dart mount: back face onto the bed, posts up
        "dart_mount": Pos(0, 0, L.mount_y + p.mount_t) * Rot(-90, 0, 0) * dart_mount(p),
    }


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    L = layout(p)
    out = {"body": body(p), "lid": lid(p), "dart_mount": dart_mount(p)}
    out.update({f"ref_{k}": v for k, v in components(p).items()})
    out["ref_power_bank"] = power_bank(p, L)
    out.update({f"ref_view_{k}": view_cone(v, p.view_dist) for k, v in views(p, L).items()})
    return out


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """Front elevation (optical axes = hole centres) and the bottom (tripod axis)."""
    p = p or Params()
    L = layout(p)
    d = p.parts.dart
    front = Sketch() + RectangleRounded(L.W, L.H, p.corner_r)
    front = Pos(0, L.H / 2) * front
    front -= [Pos(L.dart_x, L.lens_z) * Rectangle(d.w + 2 * p.dart_fit, d.l + 2 * p.dart_fit),
              Pos(L.ai_x, L.lens_z) * Circle(p.ai_window_d / 2)]
    tx, ty = tripod_axis(p)
    bottom = Sketch() + Pos(0, L.D / 2) * Rectangle(L.W, L.D)
    bottom -= Pos(tx, ty) * Circle(p.insert_hole_d / 2)
    return {"front_elevation": front, "bottom_tripod": bottom,
            "view_footprints": view_footprints(p, L)}


def view_footprints(p: Params, L: Layout) -> Sketch:
    """What each camera sees on the target plane (``view_dist`` in front of the case), as
    outlines in the front-view frame (X, Z), with a dot on each optical axis."""
    frames = []
    for v in views(p, L).values():                 # two different rectangles: one each
        x0, x1, z0, z1 = footprint(v, p.view_dist)
        w = p.view_frame
        frames += [Pos((x0 + x1) / 2, (z0 + z1) / 2) * (
            Rectangle(x1 - x0, z1 - z0) - Rectangle(x1 - x0 - 2 * w, z1 - z0 - 2 * w)),
            Pos(v.apex[0], v.apex[2]) * Circle(w)]
    return Sketch() + frames
