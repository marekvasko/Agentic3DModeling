"""Filament dry box for one Prusament spool, designed for minimum plastic.

The shell follows the spool: a half-round top, a flat bottom with big corner radii and
one constant wall all round, only ``pad_r`` larger than the spool. The spool stands on
two printed rollers in the lower corners; each roller turns on two 608 bearings on a
printed axle. Because the rollers span the whole depth, the box works for any spool
width: set ``Params.spool_w`` and everything else follows.

Printed parts
    ``tub``        back face + side wall in one piece ("bath"), the two roller axles,
                   filament port boss (M6 heat-set insert for a PC4-M6 push-fit), latch
                   catches, two skids. Prints back face down, no supports.
    ``cover``      plate with two low ribs forming the seal groove and two small
                   sockets that steady the axle tips. The 3 mm silicone sponge cord lies
                   in the groove and the tub's rim presses into it (tongue and groove).
                   Prints outer face down.
    ``roller``     tube with a bearing seat in each end (print 2 x, upright).
    ``clip``       spring clip (print one per latch): hooks under an undercut catch on
                   the tub and over the cover edge, squeezing the seal. Prints on its side.
    ``cartridge``  perforated silica gel cylinder. It spin-locks onto a ring on the back
                   face, centred in the spool's hub (the spool turns round it).
    ``cartridge_lid``  spin-lock lid of the cartridge (pour the gel in, turn the lid on).

Box frame: X = width, Y = up in use, Z = the spool axis (Z = 0 is the outer back face,
which is also the tub's bed face). Every part is modelled as assembled in this frame;
``build()`` turns each one onto the bed and ``assembly()`` turns the whole box into the
repo convention (Z up, opening towards the viewer at -Y). Repeated features (latches,
rollers, lugs, vents) are placed with the layout functions below (AGENTS §3a).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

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
    PolarLocations,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    extrude,
    fillet,
    revolve,
)


@dataclass(frozen=True)
class Params:
    # --- Prusament spool (prusament.com: 200 mm dia, 67 mm wide, 52 mm hole)
    spool_d: float = 200.0       # flange outer diameter
    spool_w: float = 67.0        # overall width
    spool_bore: float = 52.0     # centre hole
    flange_t: float = 4.0        # flange thickness at the rim (assumption, A1)
    spool_core_d: float = 100.0  # winding core, reference geometry only

    # --- shell
    pad_r: float = 3.5           # radial air gap spool -> wall
    pad_ax: float = 1.5          # axial air gap spool -> back face / cover, per side
    wall: float = 1.6            # side wall, constant all round (4 perimeters)
    back_t: float = 1.2          # back face of the tub
    cover_t: float = 1.2         # cover plate
    corner_r: float = 40.0       # inner radius of the two bottom corners
    foot_h: float = 3.0          # two skids under the flat bottom: lift the cover edge off the table
    foot_w: float = 6.0          # skid width
    foot_inset: float = 8.0      # skid centre from the end of the flat bottom

    # --- seal: silicone cord in a groove of the cover, tub rim is the tongue
    cord_d: float = 3.0          # silicone SPONGE (foam) cord diameter; solid cord is too stiff
    cord_force: float = 0.15     # N per mm of cord at the design squeeze (sponge, ~50 kPa; A7)
    cord_squeeze: float = 0.6    # compression of the cord when closed (20 %)
    groove_depth: float = 4.0    # height of the two cover ribs
    groove_play: float = 0.9     # tub rim to each rib (groove = wall + 2 x play)
    rib_t: float = 1.2           # cover rib thickness

    # --- rollers: printed tube on two 608 bearings (8 x 22 x 7), on a printed axle
    bearing_od: float = 22.0
    bearing_id: float = 8.0
    bearing_w: float = 7.0
    bearing_angle: float = 42.0  # roller axis from straight-down, seen from the hub (deg)
    bearing_fit: float = 0.1     # bearing seat larger than the bearing (diameter): press fit
    roller_wall: float = 1.2     # tube wall round the bearings
    roller_stop: float = 1.0     # stop ring behind each seat (radial; touches the outer race)
    roller_stop_land: float = 1.0  # flat length of the stop ring
    roller_back_gap: float = 1.5   # roller end to the back face (= axle shoulder height)
    roller_front_gap: float = 0.8  # roller end to the cover
    front_recess: float = 3.5    # front bearing sits this deep in the roller (room for the socket)
    pin_play: float = 0.1        # axle smaller than the bearing bore (diameter)
    pin_shoulder_d: float = 11.0  # touches the inner race only (608 inner race ~12 mm)
    axle_tip_gap: float = 0.4    # axle tip to the cover
    axle_chamfer: float = 0.8    # lead-in on the axle tip
    socket_play: float = 0.5     # cover socket bore larger than the axle (diameter)
    socket_gap: float = 0.5      # socket end to the front bearing
    spool_mass: float = 1.3      # kg, full spool, for the axle stress estimate

    # --- filament port: M6 heat-set insert + PC4-M6 push-fit (4 mm PTFE)
    port_r: float = 85.0         # port axis is tangent to this radius, at the top
    insert_hole_d: float = 8.0   # hole for an M6 heat-set insert (ruthex / CNC Kitchen)
    insert_len: float = 9.5      # insert length
    insert_extra: float = 1.0    # hole deeper than the insert
    insert_floor: float = 1.5    # plastic kept between the insert hole and the cavity (radial)
    boss_overlap: float = 1.0    # boss starts this far inside the cavity outline (cut away)
    passage_d: float = 4.3       # through hole: 4 mm PTFE tube or bare filament
    boss_wall: float = 2.0       # plastic round the insert hole

    # --- latches: catch on the tub + spring clip over the cover edge
    latch_top_angles: tuple = (20.0, 65.0, 115.0, 160.0)  # on the round top (deg from +X)
    latch_corners: bool = True   # one more in the middle of each bottom corner
    catch_proud: float = 4.0     # catch stands out of the wall
    catch_t: float = 3.5         # catch thickness (Z) above its hook face
    catch_w: float = 17.0        # catch width along the wall
    catch_rib_h: float = 6.0     # wedge on top of the ledge, up the wall: stiffens it against the clip's pull
    catch_window: float = 10.0   # opening for the clip jaw (hook face is a bridge)
    hook_rise: float = 0.4       # undercut: hook face rises this much towards the wall (detent)
    clip_span: float = 28.0      # outer edge of the hook face to the cover's outer face
    clip_preload: float = 0.2    # clip jaws closer than clip_span: squeezes the seal
    clip_t: float = 4.5          # spine thickness at the lower jaw ...
    clip_t_top: float = 6.5      # ... growing to this at the top corner (wedge)
    clip_jaw_t: float = 3.5      # upper jaw thickness at its tip ...
    clip_jaw_root: float = 6.0   # ... growing to this at the top corner (wedge)
    clip_jaw_low: float = 4.5    # lower jaw thickness
    clip_corner_r: float = 4.0   # rounded outer top corner
    clip_inner_r: float = 1.5    # fillet in the inner top corner (where the stress peaks)
    clip_low_r: float = 2.5      # fillet under the lower jaw, into the pull tab (jaw root)
    clip_w: float = 9.0          # clip width (print height)
    clip_play: float = 0.4       # clip to catch / wall
    clip_lead: float = 1.0       # 45 deg lead-in on the upper jaw tip
    clip_tip: float = 1.0        # flat of the upper jaw between nub and lead-in
    clip_tab: float = 6.0        # spine runs on below the lower jaw: pull tab to release
    notch_d: float = 0.6         # V-notch in the cover's outer face, all round, over the inner rib
    nub_h: float = 0.4           # nub under the upper jaw that clicks into the notch
    nub_top: float = 0.2         # flat on the nub's tip (45 deg flanks)

    # --- silica gel cartridge: spin-locks onto the back face, centred in the spool hub
    cart_play: float = 4.5       # air gap cartridge -> hub bore, all round
    cart_end_play: float = 2.0   # cartridge lid to the cover
    mount_fit: float = 0.3       # mount ring bore larger than the cartridge (diameter)
    mount_roof: float = 1.3      # mount ring height above its slot roof (outer edge)
    cart_wall: float = 1.2       # wall / floor / lid thickness
    bead_min: float = 2.0        # smallest desiccant bead (mm): THE knob for the vent size
    bead_margin: float = 0.4     # every vent slot (body and lid) is this much narrower than a bead
    cart_slots: int = 24         # slots round the circumference
    cart_slot_margin: float = 4.0  # solid band at both ends and between the two tiers
    lid_plug_h: float = 6.5      # lid plug depth
    lid_fit: float = 0.3         # lid plug smaller than the body bore (diameter): turns freely
    lid_ring_t: float = 3.0      # lid plug ring thickness; the J-slots are blind grooves in it
    mount_ring_t: float = 2.5    # mount ring thickness (blind grooves on its inside)
    # bayonet (spin lock), used twice: lid on the body (lugs inside the body's rim, J-slots
    # in the lid's plug ring) and body on the tub (lugs outside the body's foot, J-slots in
    # the mount ring on the back face). Both lock clockwise, seen from the open side.
    lugs: int = 3                # lugs / slots round the circumference
    lug_r: float = 1.0           # lug stands this far out of the body's inner wall
    lug_w: float = 6.0           # lug width along the wall
    lug_h: float = 1.5           # lug height (axial); 45 deg chamfer below it
    lug_top: float = 1.0         # lug top below the body's rim
    slot_play: float = 0.15      # J-slot larger than the lug, each side (axial and along the wall)
    detent_h: float = 0.4        # bump on the slot floor the lug clicks over
    detent_w: float = 1.6        # bump length along the wall
    # lid vents: concentric ring slots (cart_slot_w wide) between solid rings held by tabs
    lid_vent_r0: float = 4.0     # inner radius of the innermost ring slot (solid centre)
    lid_bar_w: float = 2.0       # solid ring between two ring slots
    lid_vent_inset: float = 0.7  # outermost slot stays this far inside the plug ring
    lid_tabs: int = 6            # tabs that hold each solid ring (staggered ring to ring)
    lid_tab_w: float = 2.0       # tab width
    silica_density: float = 0.7  # g/cm3 bulk, for the capacity estimate

    cut_overshoot: float = 1.0   # cutters stick out of the faces they cut by this

    petg_density: float = 1.27   # g/cm3, for the mass estimate
    petg_modulus: float = 2000.0  # MPa, for the clip force estimate

    # ---------------------------------------------------------------- derived
    @property
    def r_in(self) -> float:            # cavity radius = half width
        return self.spool_d / 2 + self.pad_r

    @property
    def depth(self) -> float:           # cavity depth, back face to cover
        return self.spool_w + 2 * self.pad_ax

    @property
    def z_cover(self) -> float:         # inner face of the cover, tub frame
        return self.back_t + self.depth

    @property
    def z_rim(self) -> float:           # top of the tub wall
        return self.z_cover - (self.cord_d - self.cord_squeeze)

    @property
    def cover_off(self) -> float:       # cover edge beyond the cavity outline
        return self.wall + self.groove_play + self.rib_t

    @property
    def roller_od(self) -> float:
        return self.bearing_od + 2 * self.roller_wall

    @property
    def bearing_xy(self) -> tuple[float, float]:   # right-hand roller axis
        r = (self.spool_d + self.roller_od) / 2
        a = math.radians(self.bearing_angle)
        return r * math.sin(a), -r * math.cos(a)

    @property
    def z_roller0(self) -> float:       # back end of the rollers
        return self.back_t + self.roller_back_gap

    @property
    def z_roller1(self) -> float:       # front end of the rollers
        return self.z_cover - self.roller_front_gap

    @property
    def roller_len(self) -> float:
        return self.z_roller1 - self.z_roller0

    @property
    def z_bearing_back(self) -> float:
        return self.z_roller0

    @property
    def z_bearing_front(self) -> float:
        return self.z_roller1 - self.front_recess - self.bearing_w

    @property
    def z_axle_tip(self) -> float:
        return self.z_cover - self.axle_tip_gap

    @property
    def socket_h(self) -> float:        # cover socket height above the cover's inner face
        return self.roller_front_gap + self.front_recess - self.socket_gap

    @property
    def roller_wall_gap(self) -> float:  # roller surface to the nearest wall
        bx, by = self.bearing_xy
        c = self.r_in - self.corner_r
        corner = self.corner_r - math.hypot(bx - c, by + c) if bx > c and by < -c else math.inf
        return min(corner, self.r_in + by, self.r_in - bx) - self.roller_od / 2

    @property
    def axle_stress(self) -> float:     # MPa at the axle root with the cover off (cantilever)
        normal = self.spool_mass * 9.81 / (2 * math.cos(math.radians(self.bearing_angle)))
        d = self.bearing_id - self.pin_play
        return 32 * (normal / 2) * self.depth / (math.pi * d**3)   # half the load per flange

    @property
    def z_port(self) -> float:
        return self.back_t + self.depth / 2

    @property
    def boss_h(self) -> float:          # half size of the square port boss
        return self.insert_hole_d / 2 + self.boss_wall

    @property
    def port_x_end(self) -> float:      # outer end of the boss
        return self.port_hole_x0 + self.insert_extra + self.insert_len

    @property
    def port_hole_x0(self) -> float:    # bottom of the insert hole
        y = self.port_r - self.insert_hole_d / 2   # hole edge nearest the cavity
        return math.sqrt((self.r_in + self.insert_floor) ** 2 - y**2)

    @property
    def port_x_start(self) -> float:
        return math.sqrt(self.r_in**2 - (self.port_r + self.boss_h) ** 2) - self.boss_overlap

    @property
    def z_hook(self) -> float:          # hook face (underside) of the catches
        return self.z_cover + self.cover_t - self.clip_span

    @property
    def foot_len(self) -> float:        # skids stop below the cover's outer rib
        return self.z_cover - self.groove_depth - 1.0

    @property
    def notch_off(self) -> float:       # notch centre line, offset from the cavity outline
        return -self.groove_play - self.rib_t / 2

    @property
    def clip_arm(self) -> float:        # jaw load to the spine's mid line
        return self.catch_proud + self.clip_play + (self.clip_t + self.clip_t_top) / 4

    @property
    def clip_inertia(self) -> float:    # mm4, effective for the tapered spine (mean of 1/I)
        t0, t1 = self.clip_t, self.clip_t_top
        inv = 12 / self.clip_w * (t0**-2 - t1**-2) / (2 * (t1 - t0)) if t1 > t0 else 12 / (self.clip_w * t0**3)
        return 1 / inv

    def clip_force_at(self, opening: float) -> float:
        """N on the jaws when they are sprung ``opening`` mm apart (spine bending only)."""
        return opening * self.petg_modulus * self.clip_inertia / (self.clip_arm**2 * self.clip_span)

    @property
    def clip_force(self) -> float:      # N per clip when fitted
        return self.clip_force_at(self.clip_preload)

    @property
    def clip_fit_opening(self) -> float:  # jaws open this far while the nub rides over the cover
        return self.clip_preload + self.nub_h

    @property
    def cart_slot_w(self) -> float:     # vent slot width, body slots and lid ring slots
        return self.bead_min - self.bead_margin

    @property
    def cart_od(self) -> float:
        return self.spool_bore - 2 * self.cart_play

    @property
    def cart_len(self) -> float:        # overall, lid included; stands on the back face
        return self.depth - self.cart_end_play

    @property
    def cart_body_len(self) -> float:
        return self.cart_len - self.cart_wall

    @property
    def mount_h(self) -> float:         # height of the mount ring on the back face
        return self.lug_h + self.slot_play + self.lug_r + self.mount_roof

    @property
    def lid_r(self) -> float:           # outer radius of the lid's plug ring
        return self.cart_od / 2 - self.cart_wall - self.lid_fit / 2

    def _deg(self, arc: float) -> float:  # length along the body's inner wall -> degrees
        return math.degrees(arc / (self.cart_od / 2 - self.cart_wall))

    @property
    def lock_angle(self) -> float:      # lid turn from "drop in" to "locked" (deg)
        return self._deg(self.lug_w + 3 * self.slot_play + self.detent_w)


# ------------------------------------------------------------------ 2D outline
def profile(p: Params, off: float = 0.0) -> Sketch:
    """Cavity outline grown by ``off``: half-round top, flat bottom, round corners."""
    r = p.r_in + off
    lower = RectangleRounded(2 * r, 2 * r, p.corner_r + off) & Pos(0, -r) * Rectangle(4 * r, 2 * r)
    return Sketch() + Circle(r) + lower


def ring(p: Params, off_out: float, off_in: float) -> Sketch:
    return profile(p, off_out) - profile(p, off_in)


def cord_length(p: Params) -> float:
    """Length of silicone cord needed (centre line of the tub rim)."""
    return profile(p, p.wall / 2).faces()[0].outer_wire().length


# ------------------------------------------------------------------ layout
# Where the repeated features are, in the box frame. Each function returns locations;
# the 3D parts, the assembly, the 2D sketch and the tests all place things with them.
def latch_sites(p: Params) -> list[Location]:
    """Latches on the tub's outer wall. Local X points out of the wall, local Z = box Z."""
    on_top = Pos(p.r_in + p.wall, 0, 0)
    sites = [Rot(0, 0, a) * on_top for a in p.latch_top_angles]      # irregular angles
    if p.latch_corners:
        c = p.r_in - p.corner_r                                      # corner arc centres
        on_arc = Pos(p.corner_r + p.wall, 0, 0)
        sites += [Pos(c, -c) * Rot(0, 0, -45) * on_arc, Pos(-c, -c) * Rot(0, 0, -135) * on_arc]
    return sites


def roller_sites(p: Params) -> list[Location]:
    """The two roller axes (left, right), on the XY plane."""
    bx, by = p.bearing_xy
    return Pos(0, by) * GridLocations(2 * bx, 0, 2, 1)


def skid_sites(p: Params) -> list[Location]:
    """The two skids, at the tub's outer bottom face."""
    return Pos(0, -(p.r_in + p.wall)) * GridLocations(2 * (p.r_in - p.corner_r - p.foot_inset), 0, 2, 1)


def lug_sites(p: Params) -> list[Location]:
    """Bayonet lugs round the cartridge axis (rotations only). The set is symmetric about
    the X axis, so the lid's grooves are the mount ring's, turned over."""
    return list(PolarLocations(0, p.lugs))


def lug_angles(p: Params) -> list[float]:
    return [loc.orientation.Z for loc in lug_sites(p)]


def lid_vent_radii(p: Params) -> list[float]:
    """Inner radii of the lid's concentric ring slots."""
    r_max = p.lid_r - p.lid_ring_t - p.lid_vent_inset
    pitch = p.cart_slot_w + p.lid_bar_w
    n = int((r_max - p.lid_vent_r0 - p.cart_slot_w) / pitch + 1e-9) + 1
    return [p.lid_vent_r0 + i * pitch for i in range(n)]


def groove_layout(p: Params) -> dict[str, float]:
    """One J-groove, for a lug locked at angle 0 that comes in at ``+lock_angle`` and is
    turned clockwise (seen from the open side) to lock. Angles in deg; ``z_*`` are the
    lid groove's depths below the body's rim (the mount ring's floor is the back face)."""
    half = p._deg(p.lug_w) / 2
    pl = p._deg(p.slot_play)
    det_lo = half + pl                         # detent right in front of the locked lug
    det_hi = det_lo + p._deg(p.detent_w)
    return {"leg_lo": -half - pl, "det_lo": det_lo, "det_hi": det_hi,
            "entry_lo": p.lock_angle - half - pl, "entry_hi": p.lock_angle + half + pl,
            "z_floor": p.lug_top - p.slot_play, "z_roof": p.lug_top + p.lug_h + p.slot_play}


# ------------------------------------------------------------------ helpers
def _prism(pts: list[tuple[float, float]], width: float) -> Part:
    """Polygon in local (X, Z), extruded ``width`` along Y, centred."""
    return extrude(Plane.XZ * Polygon(*pts, align=None), amount=width / 2, both=True)


def _on_wall(site: Location, shape: Part) -> Part:
    return site * shape


def _turned(pts: list[tuple[float, float]], arc: float = 360.0, start: float = 0.0) -> Part:
    """Polygon in (radius, Z) swept ``arc`` deg round the Z axis, beginning at ``start``."""
    return Rot(0, 0, start) * revolve(Plane.XZ * Polygon(*pts, align=None), Axis.Z, revolution_arc=arc)


def _arc_block(r0: float, r1: float, z0: float, z1: float, a0: float, a1: float) -> Part:
    """Ring segment r0..r1, z0..z1, from angle a0 to a1 (deg)."""
    return _turned([(r0, z0), (r1, z0), (r1, z1), (r0, z1)], a1 - a0, a0)


def _x_cyl(d: float, x0: float, x1: float, y: float, z: float) -> Part:
    """Cylinder along X from x0 to x1 (the port's holes; also used by the tests)."""
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def j_groove(p: Params, leg: list[tuple[float, float]], r0: float, r1: float,
             z_floor: float, z_top: float) -> Part:
    """Cutter for one J-groove (see ``groove_layout``), floor at ``z_floor``, open towards
    +Z: entry groove + run under the roof ``leg`` (radius, Z) - the detent bump, which is
    left standing on the floor."""
    lay, o = groove_layout(p), p.cut_overshoot
    entry = _arc_block(r0, r1, z_floor, z_top, lay["entry_lo"], lay["entry_hi"])
    run = _turned(leg, lay["entry_hi"] - lay["leg_lo"], lay["leg_lo"])
    bump = _arc_block(r0 - o, r1 + o, z_floor - o, z_floor + p.detent_h, lay["det_lo"], lay["det_hi"])
    return entry + run - bump


# ------------------------------------------------------------------ tub details
def axle(p: Params) -> Part:
    """Shoulder + axle for one roller; Z = 0 is the inside of the back face."""
    r, c = (p.bearing_id - p.pin_play) / 2, p.axle_chamfer
    h = p.z_axle_tip - p.back_t
    return _turned([(0, 0), (p.pin_shoulder_d / 2, 0), (p.pin_shoulder_d / 2, p.roller_back_gap),
                    (r, p.roller_back_gap), (r, h - c), (r - c, h), (0, h)])


def catch_profile(p: Params) -> list[tuple[float, float]]:
    """Catch in the wall frame (n = out of the wall, z = tub Z): ledge, the 45 deg gussets
    below it (they carry it while printing; the clip's jaw goes between them) and the
    stiffening wedge above it."""
    z0, z1, pr = p.z_hook, p.z_hook + p.catch_t, p.catch_proud
    emb = p.wall / 2
    top = z1 + p.catch_rib_h * (1 + emb / pr)      # wedge above the ledge (full width)
    return [(-emb, top), (pr, z1), (pr, z0), (-emb, z0 - pr - emb)]


def hook_z(p: Params, n: float) -> float:
    """Height of the undercut hook face at distance ``n`` from the wall."""
    return p.z_hook + p.hook_rise * (1 - n / p.catch_proud)


def catch(p: Params) -> Part:
    """Latch catch in the wall frame (X = out of the wall, Z = tub Z): a ledge on two
    gussets; between them the hook face is a bridge that rises towards the wall."""
    out = p.catch_proud + p.cut_overshoot
    z_lo = p.z_hook - 2 * p.catch_proud
    window = _prism([(0, hook_z(p, 0)), (out, hook_z(p, out)), (out, z_lo), (0, z_lo)], p.catch_window)
    return _prism(catch_profile(p), p.catch_w) - window


def port_boss(p: Params) -> Part:
    """Square boss with a 45 deg underside, along +X, before cutting cavity and holes."""
    h, zp = p.boss_h, p.z_port
    x0, x1 = p.port_x_start, p.port_x_end
    boss = Pos(0, p.port_r, 0) * _prism(
        [(x0, zp + h), (x1, zp + h), (x1, zp - h), (x0, zp - h - (x1 - x0))], 2 * h)
    big = 4 * p.r_in
    above_bed = Box(big, big, big, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return boss & above_bed                    # narrow boxes: the gusset ends on the bed


def mount_ring(p: Params) -> Part:
    """Ring on the inside of the back face (Z = 0) that the cartridge spin-locks into:
    lower the cartridge with its foot lugs in the entry grooves, turn clockwise by
    ``lock_angle``. The groove floor is the back face itself; the grooves are blind, the
    ring stays a closed band outside them."""
    r = p.cart_od / 2
    ra = r + p.mount_fit / 2                   # ring bore
    rt = r + p.lug_r                           # tip radius of the foot lugs
    r0, r1 = ra - p.cut_overshoot, rt + p.slot_play
    zr = p.lug_h + p.slot_play
    roof = [(r0, 0), (r1, 0), (r1, zr), (rt, zr), (r0, zr + (rt - r0))]    # 45 deg, as the lug
    band = extrude(Circle(ra + p.mount_ring_t) - Circle(ra), p.mount_h)
    return band - lug_sites(p) * j_groove(p, roof, r0, r1, 0, p.mount_h + p.cut_overshoot)


# ------------------------------------------------------------------ parts, as used
# Box frame: X = width, Y = up in use, Z = the spool axis (Z = 0 is the outer back face).
# Rule 8 deviation (AGENTS §3a): the parts are modelled as assembled in this frame, not
# in the repo's Z-up frame, because every part is an extrusion or a body of revolution
# along the spool axis. ``assembly()`` applies the one fixed change of frame (BOX_UP);
# ``build()`` only turns each part onto the bed.
def tub(p: Params) -> Part:
    o = p.cut_overshoot
    inside = Pos(0, 0, p.back_t)
    shell = extrude(profile(p, p.wall), p.z_rim)
    skid = Box(p.foot_w, p.foot_h + p.wall / 2, p.foot_len, align=(Align.CENTER, Align.MAX, Align.MIN))
    outside = latch_sites(p) * catch(p) + Pos(0, p.wall / 2) * skid_sites(p) * skid + [port_boss(p)]
    cuts = [
        inside * extrude(profile(p), p.z_rim - p.back_t + o),                             # cavity
        _x_cyl(p.insert_hole_d, p.port_hole_x0, p.port_x_end + o, p.port_r, p.z_port),    # insert
        _x_cyl(p.passage_d, p.port_x_start - o, p.port_x_end, p.port_r, p.z_port),        # passage
    ]
    fittings = inside * roller_sites(p) * axle(p) + [inside * mount_ring(p)]
    return shell + outside - cuts + fittings


def cover_notch(p: Params) -> Part:
    """V-groove (45 deg flanks) for the clips' nubs, mouth on Z = 0, running into +Z."""
    d = p.notch_d
    return (extrude(profile(p, p.notch_off + d), d, taper=45)
            - extrude(profile(p, p.notch_off - d), d, taper=-45))


def cover(p: Params) -> Part:
    """As fitted: inner face at ``z_cover``, ribs and axle sockets towards the tub, the
    clip notch in the outer face."""
    inner = Pos(0, 0, p.z_cover)
    plate = inner * extrude(profile(p, p.cover_off), p.cover_t)
    ribs = ring(p, p.cover_off, p.wall + p.groove_play) + ring(p, -p.groove_play, -p.groove_play - p.rib_t)
    hanging = (Align.CENTER, Align.CENTER, Align.MAX)
    socket = (Cylinder(p.pin_shoulder_d / 2, p.socket_h, align=hanging)
              - Cylinder((p.bearing_id - p.pin_play + p.socket_play) / 2, p.socket_h, align=hanging))
    below = [inner * extrude(ribs, -p.groove_depth)] + inner * roller_sites(p) * socket
    # the outline is symmetric in X, so turning the notch over about Y puts it in the outer face
    notch = Pos(0, 0, p.z_cover + p.cover_t) * Rot(0, 180, 0) * cover_notch(p)
    return plate + below - notch


def roller(p: Params) -> Part:
    """At the origin, back end on Z = 0 (also its print orientation). A bearing presses
    into each end up to a stop."""
    ro, rs = p.roller_od / 2, (p.bearing_od + p.bearing_fit) / 2
    st, land, length = p.roller_stop, p.roller_stop_land, p.roller_len
    zb = p.bearing_w                              # back bearing: z 0 .. zb
    zf = length - p.front_recess - p.bearing_w    # front bearing: z zf .. zf + bearing_w
    assert zf - land - st >= zb + st + land, "spool too narrow for two bearings per roller"
    return _turned([(ro, 0), (ro, length), (rs, length), (rs, zf), (rs - st, zf), (rs - st, zf - land),
                    (rs, zf - land - st), (rs, zb + st + land), (rs - st, zb + st + land),
                    (rs - st, zb + st), (rs, zb), (rs, 0)])


def clip_profile(p: Params) -> list[tuple[float, float]]:
    """Clip in the wall frame (n, z), as fitted but unstressed: the lower jaw lies in the
    undercut of the catch, the upper jaw sits ``clip_preload`` into the cover and its nub
    in the cover's notch. Sharp corners; ``clip()`` rounds the two top corners and fills
    the corner under the lower jaw.

    Upper jaw and spine both thicken towards the top outer corner (two wedges)."""
    z0, pr = p.z_hook, p.catch_proud
    zt = z0 + p.clip_span - p.clip_preload      # underside of the upper jaw
    ns = pr + p.clip_play                       # inner face of the spine
    nc = -p.wall + p.notch_off                  # notch / nub centre
    b = p.nub_top / 2 + p.nub_h                 # nub half width at its base
    tip = nc - b - p.clip_tip
    lead = p.clip_lead
    z_low = z0 - p.clip_jaw_low
    return [(p.clip_play, hook_z(p, p.clip_play)), (pr, z0), (ns, z0), (ns, zt),
            (nc + b, zt), (nc + p.nub_top / 2, zt - p.nub_h), (nc - p.nub_top / 2, zt - p.nub_h),
            (nc - b, zt), (tip, zt), (tip - lead, zt + lead), (tip - lead, zt + p.clip_jaw_t),
            (ns + p.clip_t_top, zt + p.clip_jaw_root), (ns + p.clip_t, z0),
            (ns + p.clip_t, z_low - p.clip_tab), (ns, z_low - p.clip_tab), (ns, z_low),
            (p.clip_play, z_low)]


def clip(p: Params) -> Part:
    """In the wall frame of a latch site, as fitted."""
    pts = clip_profile(p)
    sk = Sketch() + Polygon(*pts, align=None)
    # three corners, three different radii: each is one fillet on the vertex picked by position
    for corner, r in ((pts[3], p.clip_inner_r), (pts[11], p.clip_corner_r), (pts[15], p.clip_low_r)):
        sk = fillet(sk.vertices().sort_by_distance(corner)[0], r)
    return extrude(Plane.XZ * sk, amount=p.clip_w / 2, both=True)


def cartridge(p: Params) -> Part:
    """At the origin, floor on Z = 0, open end up (also its print orientation). Bayonet
    lugs inside the rim (for the lid) and outside the foot (for the mount ring)."""
    r, t, h = p.cart_od / 2, p.cart_wall, p.cart_body_len
    ri = r - t
    cup = extrude(Circle(r), h) - Pos(0, 0, t) * extrude(Circle(ri), h - t + p.cut_overshoot)
    # vent slots: one slot -> a star of them round the axis -> the star on both tiers.
    # Half a pitch off, so the lugs sit on solid bars.
    m = p.cart_slot_margin
    tier_h = (h - p.lid_plug_h - 3 * m) / 2
    slot = Box(t + 2 * p.cut_overshoot, p.cart_slot_w, tier_h)
    star = Part() + PolarLocations(r - t / 2, p.cart_slots, start_angle=180.0 / p.cart_slots) * slot
    slots = Locations((0, 0, m + tier_h / 2), (0, 0, 2 * m + 1.5 * tier_h)) * star
    # lugs, each centred on angle 0: flat face towards the nearer end, 45 deg cone on the
    # other side (prints without support; the cone is also the face the groove roof bears on)
    arc = p._deg(p.lug_w)
    z1 = h - p.lug_top
    z0 = z1 - p.lug_h
    rim_lug = _turned([(ri + t / 2, z0 - p.lug_r - t / 2), (ri - p.lug_r, z0), (ri - p.lug_r, z1),
                       (ri + t / 2, z1)], arc, -arc / 2)
    foot_lug = _turned([(r - t / 2, 0), (r + p.lug_r, 0), (r + p.lug_r, p.lug_h),
                        (r - t / 2, p.lug_h + p.lug_r + t / 2)], arc, -arc / 2)
    return cup - slots + (lug_sites(p) * rim_lug + lug_sites(p) * foot_lug)


def cartridge_lid(p: Params) -> Part:
    """As fitted, with the body's rim plane on Z = 0: disc above, plug ring below. Drop
    the lid in with the lugs in the entry grooves and turn it clockwise by ``lock_angle``:
    the lugs click over the detents and sit under the roof of the J-grooves. The grooves
    are blind: behind them the plug ring is a closed band over its full height."""
    r, t, rp, o = p.cart_od / 2, p.cart_wall, p.lid_r, p.cut_overshoot
    disc = extrude(Circle(r), t)
    plug = extrude(Circle(rp) - Circle(rp - p.lid_ring_t), -p.lid_plug_h)
    # vents: concentric ring slots. The rings differ in radius, i.e. in shape, so this is
    # a loop over shapes; within a ring, one arc between two tabs x a polar pattern.
    step = 360.0 / p.lid_tabs
    vents: list[Part] = []
    for i, ra in enumerate(lid_vent_radii(p)):
        tab = math.degrees(p.lid_tab_w / (ra + p.cart_slot_w / 2))      # tab width in deg
        arc = _arc_block(ra, ra + p.cart_slot_w, -o, t + o, tab / 2, step - tab / 2)
        vents += PolarLocations(0, p.lid_tabs, start_angle=(i % 2) * step / 2) * arc   # staggered
    # J-grooves: the mount ring's cutter (floor towards the disc, 45 deg roof matching the
    # lugs), turned over about X so that it opens downwards. lug_sites is symmetric about
    # X, so turning the cutter over before patterning it gives the same set of grooves.
    lay = groove_layout(p)
    rl = r - t - p.lug_r                       # tip radius of the lugs
    r0, r1 = rl - p.slot_play, rp + o
    zf, zr = lay["z_floor"], lay["z_roof"]
    roof = [(r0, zf), (r1, zf), (r1, zr + (r1 - rl)), (rl, zr), (r0, zr)]
    groove = Rot(180, 0, 0) * j_groove(p, roof, r0, r1, zf, p.lid_plug_h + o)
    return disc + plug - (vents + lug_sites(p) * groove)


def silica_capacity_g(p: Params) -> float:
    r = p.cart_od / 2 - p.cart_wall
    h = p.cart_body_len - p.cart_wall - p.lid_plug_h      # filled up to the lid's plug
    return math.pi * r * r * h / 1000 * p.silica_density


# ------------------------------------------------------------------ placement
def cartridge_on(p: Params, unlocked: bool = False, lift: float = 0.0, turn: float | None = None) -> Part:
    """The cartridge body on its mount ring. ``turn``: deg anticlockwise from locked
    (``unlocked`` = turned back to the drop-in position); ``lift``: pulled off axially."""
    turn = (p.lock_angle if unlocked else 0.0) if turn is None else turn
    return Pos(0, 0, p.back_t + lift) * Rot(0, 0, turn) * cartridge(p)


def lid_on(p: Params, unlocked: bool = False, lift: float = 0.0, turn: float | None = None) -> Part:
    """The lid on the cartridge, in the cartridge's frame (same arguments as above)."""
    turn = (p.lock_angle if unlocked else 0.0) if turn is None else turn
    return Pos(0, 0, p.cart_body_len + lift) * Rot(0, 0, turn) * cartridge_lid(p)


def quantities(p: Params) -> dict[str, int]:
    """How many of each printed part one box needs."""
    return {"tub": 1, "cover": 1, "roller": 2, "clip": len(latch_sites(p)),
            "cartridge": 1, "cartridge_lid": 1}


def build(p: Params | None = None) -> dict[str, Part]:
    """Every part turned onto the bed: tub, roller and cartridge already stand on Z = 0;
    cover and lid are turned over (outer face down), the clip is laid on its side."""
    p = p or Params()
    flat = Rot(90, 0, 0) * clip(p)            # profile on the bed
    bb = flat.bounding_box()
    return {
        "tub": tub(p),
        "cover": Pos(0, 0, p.z_cover + p.cover_t) * Rot(0, 180, 0) * cover(p),
        "roller": roller(p),
        "clip": Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * flat,
        "cartridge": cartridge(p),
        "cartridge_lid": Pos(0, 0, p.cart_wall) * Rot(0, 180, 0) * cartridge_lid(p),
    }


# ------------------------------------------------------------------ assembly
def reference(p: Params) -> dict[str, Part]:
    """Bought parts in the box frame: the spool and the four bearings."""
    z0 = p.back_t + p.pad_ax
    disc = Cylinder(p.spool_d / 2, p.flange_t) - Cylinder(p.spool_bore / 2, p.flange_t)
    core = Cylinder(p.spool_core_d / 2, p.spool_w) - Cylinder(p.spool_bore / 2, p.spool_w)
    flanges = Locations((0, 0, z0 + p.flange_t / 2), (0, 0, z0 + p.spool_w - p.flange_t / 2)) * disc
    out = {"ref_spool": Pos(0, 0, z0 + p.spool_w / 2) * core + flanges}
    bearing = Cylinder(p.bearing_od / 2, p.bearing_w) - Cylinder(p.bearing_id / 2, p.bearing_w)
    for end, z in (("back", p.z_bearing_back), ("front", p.z_bearing_front)):
        pair = Pos(0, 0, z + p.bearing_w / 2) * roller_sites(p) * bearing
        out.update(zip((f"ref_bearing_{end}_l", f"ref_bearing_{end}_r"), pair))
    return out


def placed(p: Params) -> dict[str, Part]:
    """Printed parts as assembled, in the box frame."""
    out = {"tub": tub(p), "cover": cover(p)}
    out.update((f"clip_{i}", c) for i, c in enumerate(latch_sites(p) * clip(p)))
    out.update(zip(("roller_l", "roller_r"), Pos(0, 0, p.z_roller0) * roller_sites(p) * roller(p)))
    out["cartridge"] = cartridge_on(p)
    out["cartridge_lid"] = Pos(0, 0, p.back_t) * lid_on(p)
    return out


def _to_world(p: Params, parts: dict[str, Part], pull: dict[str, float] | None = None) -> dict[str, Part]:
    """Box frame -> repo convention: Z up, skids on Z = 0, opening at -Y."""
    box_up = Pos(0, 0, p.r_in + p.wall + p.foot_h) * Rot(90, 0, 0)
    pull = pull or {}
    return {k: Pos(0, -next((d for pre, d in pull.items() if k.startswith(pre)), 0.0), 0) * box_up * v
            for k, v in parts.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return _to_world(p, {**placed(p), **reference(p)})


def exploded(p: Params | None = None) -> dict[str, Part]:
    """Cover, clips and spool pulled towards the viewer (documentation renders)."""
    p = p or Params()
    return _to_world(p, {**placed(p), **reference(p)},
                     {"cover": 190.0, "clip": 190.0, "ref_spool": 95.0, "cartridge": 30.0,
                      "roller": 40.0, "ref_bearing": 40.0})


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """Front elevation: wall, spool flange, rollers, hub cartridge (cover removed)."""
    p = p or Params()
    rings = [
        ring(p, p.wall, 0),
        Circle(p.spool_d / 2) - Circle(p.spool_d / 2 - p.flange_t),
        Circle(p.spool_bore / 2 + p.flange_t) - Circle(p.spool_bore / 2),
        Circle(p.cart_od / 2) - Circle(p.cart_od / 2 - p.cart_wall),
    ]
    rollers = roller_sites(p) * (Circle(p.roller_od / 2) - Circle(p.bearing_id / 2))
    return {"front_elevation": Sketch() + (rings + rollers)}
