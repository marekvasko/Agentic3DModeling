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
    ``cartridge``  perforated silica gel cylinder that lies loose in the spool's hub.
    ``cartridge_lid``  push-in lid of the cartridge (pour the gel in, press the lid on).

Tub frame = print frame of ``tub``: X = width, Y = up in use (spool axis at the origin),
Z = depth (Z = 0 is the outer back face, on the bed). ``assembly()`` turns it into the
repo convention (Z up, opening towards the viewer at -Y).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from build123d import (
    Axis,
    Box,
    Circle,
    Cylinder,
    Part,
    Plane,
    Polygon,
    Pos,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    extrude,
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
    catch_window: float = 10.0   # opening for the clip jaw (hook face is a bridge)
    hook_rise: float = 0.4       # undercut: hook face rises this much towards the wall (detent)
    clip_span: float = 22.0      # outer edge of the hook face to the cover's outer face
    clip_preload: float = 0.3    # clip jaws closer than clip_span: squeezes the seal
    clip_t: float = 4.0          # clip spine thickness
    clip_jaw_t: float = 3.5      # clip jaw thickness
    clip_w: float = 9.0          # clip width (print height)
    clip_reach: float = 6.0      # upper jaw reaches this far onto the cover
    clip_play: float = 0.4       # clip to catch / wall
    clip_lead: float = 1.0       # 45 deg lead-in on the upper jaw tip
    clip_tab: float = 6.0        # spine runs on below the lower jaw: pull tab to release

    # --- silica gel cartridge (sits in the spool hub)
    cart_play: float = 2.5       # cartridge to bore, per side (it lies loose in the hub)
    cart_end_play: float = 1.5   # cartridge shorter than the spool, per end
    cart_wall: float = 1.2       # wall / floor / lid thickness
    cart_slot_w: float = 1.6     # vent slot width (silica beads are 2-5 mm)
    cart_slots: int = 24         # slots round the circumference
    cart_slot_margin: float = 4.0  # solid band at both ends and between the two tiers
    lid_plug_h: float = 4.0      # lid plug depth
    lid_fit: float = 0.1         # lid plug smaller than the body bore (diameter): press fit
    lid_slots: int = 8           # radial vent slots in the lid
    lid_slot_r0: float = 4.0     # lid slots start at this radius ...
    lid_slot_inset: float = 6.0  # ... and stop this far inside the plug ring
    silica_density: float = 0.7  # g/cm3 bulk, for the capacity estimate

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
    def clip_force(self) -> float:      # N per clip at the preload (spine bending)
        arm = self.catch_proud + self.clip_play + self.clip_t / 2
        inertia = self.clip_w * self.clip_t**3 / 12
        return self.clip_preload * self.petg_modulus * inertia / (arm**2 * self.clip_span)

    @property
    def cart_od(self) -> float:
        return self.spool_bore - 2 * self.cart_play

    @property
    def cart_len(self) -> float:        # overall, lid included
        return self.spool_w - 2 * self.cart_end_play

    @property
    def cart_body_len(self) -> float:
        return self.cart_len - self.cart_wall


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


def latch_sites(p: Params) -> list[tuple[float, float, float]]:
    """(x, y, outward normal angle in deg) on the tub's outer wall."""
    ro = p.r_in + p.wall
    sites = [(ro * math.cos(math.radians(a)), ro * math.sin(math.radians(a)), a)
             for a in p.latch_top_angles]
    if p.latch_corners:
        c, rc = p.r_in - p.corner_r, p.corner_r + p.wall
        for sx, a in ((1, -45.0), (-1, -135.0)):
            sites.append((sx * c + rc * math.cos(math.radians(a)),
                          -c + rc * math.sin(math.radians(a)), a))
    return sites


def _prism(pts: list[tuple[float, float]], width: float) -> Part:
    """Polygon in local (X, Z), extruded ``width`` along Y, centred."""
    return extrude(Plane.XZ * Polygon(*pts, align=None), amount=width / 2, both=True)


def _on_wall(site: tuple[float, float, float], shape: Part) -> Part:
    x, y, a = site
    return Pos(x, y, 0) * Rot(0, 0, a) * shape


# ------------------------------------------------------------------ tub details
def axle(p: Params) -> Part:
    """Shoulder + axle for one roller; Z = 0 is the inside of the back face."""
    r, c = (p.bearing_id - p.pin_play) / 2, p.axle_chamfer
    h = p.z_axle_tip - p.back_t
    pts = [(0, 0), (p.pin_shoulder_d / 2, 0), (p.pin_shoulder_d / 2, p.roller_back_gap),
           (r, p.roller_back_gap), (r, h - c), (r - c, h), (0, h)]
    return revolve(Plane.XZ * Polygon(*pts, align=None), Axis.Z)


def catch_profile(p: Params) -> list[tuple[float, float]]:
    """Catch in the wall frame (n = out of the wall, z = tub Z), incl. its 45 deg gusset."""
    z0, z1, pr = p.z_hook, p.z_hook + p.catch_t, p.catch_proud
    emb = p.wall / 2
    return [(-emb, z1), (pr, z1), (pr, z0), (-emb, z0 - pr - emb)]


def hook_z(p: Params, n: float) -> float:
    """Height of the undercut hook face at distance ``n`` from the wall."""
    return p.z_hook + p.hook_rise * (1 - n / p.catch_proud)


def catch(p: Params) -> Part:
    """Latch catch in the wall frame (X = out of the wall, Z = tub Z): a ledge on two
    gussets; between them the hook face is a bridge that rises towards the wall."""
    pr, over = p.catch_proud, 0.1
    body = _prism(catch_profile(p), p.catch_w)
    z_lo = p.z_hook - 2 * pr
    window = _prism([(0, hook_z(p, 0)), (pr + over, hook_z(p, pr + over)), (pr + over, z_lo),
                     (0, z_lo)], p.catch_window)
    return body - window


def port_boss(p: Params) -> Part:
    """Square boss with a 45 deg underside, along +X, before cutting cavity and holes."""
    h, zp = p.boss_h, p.z_port
    x0, x1 = p.port_x_start, p.port_x_end
    boss = Pos(0, p.port_r, 0) * _prism(
        [(x0, zp + h), (x1, zp + h), (x1, zp - h), (x0, zp - h - (x1 - x0))], 2 * h)
    big = 4 * p.r_in
    return boss & Pos(0, 0, big / 2) * Box(big, big, big)    # narrow boxes: gusset ends on the bed


def _x_cyl(d: float, x0: float, x1: float, y: float, z: float) -> Part:
    return Pos((x0 + x1) / 2, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0)


# ------------------------------------------------------------------ printed parts
def tub(p: Params) -> Part:
    cavity = Pos(0, 0, p.back_t) * extrude(profile(p), p.z_cover + 10)
    shell = extrude(profile(p, p.wall), p.z_rim)
    for site in latch_sites(p):
        shell += _on_wall(site, catch(p))
    shell += port_boss(p)
    shell -= cavity
    for sx in (1, -1):
        shell += Pos(sx * (p.r_in - p.corner_r - p.foot_inset), -(p.r_in + p.wall + p.foot_h / 2 - p.wall / 4),
                     p.foot_len / 2) * Box(p.foot_w, p.foot_h + p.wall / 2, p.foot_len)
    # filament port
    shell -= _x_cyl(p.insert_hole_d, p.port_hole_x0, p.port_x_end + 1, p.port_r, p.z_port)
    shell -= _x_cyl(p.passage_d, p.port_x_start - 5, p.port_x_end, p.port_r, p.z_port)
    # roller axles
    bx, by = p.bearing_xy
    for sx in (1, -1):
        shell += Pos(sx * bx, by, p.back_t) * axle(p)
    return shell


def cover(p: Params) -> Part:
    """Print frame: outer face on the bed, ribs up."""
    plate = extrude(profile(p, p.cover_off), p.cover_t)
    ribs = ring(p, p.cover_off, p.wall + p.groove_play) + ring(
        p, -p.groove_play, -p.groove_play - p.rib_t)
    out = plate + Pos(0, 0, p.cover_t) * extrude(ribs, p.groove_depth)
    bx, by = p.bearing_xy
    r_in = (p.bearing_id - p.pin_play + p.socket_play) / 2
    socket = Cylinder(p.pin_shoulder_d / 2, p.socket_h) - Cylinder(r_in, p.socket_h)
    for sx in (1, -1):
        out += Pos(sx * bx, by, p.cover_t + p.socket_h / 2) * socket
    return out


def roller(p: Params) -> Part:
    """Print frame: back end on the bed. A bearing presses into each end up to a stop."""
    ro, rs = p.roller_od / 2, (p.bearing_od + p.bearing_fit) / 2
    st, land, length = p.roller_stop, p.roller_stop_land, p.roller_len
    zb = p.bearing_w                              # back bearing: z 0 .. zb
    zf = length - p.front_recess - p.bearing_w    # front bearing: z zf .. zf + bearing_w
    assert zf - land - st >= zb + st + land, "spool too narrow for two bearings per roller"
    pts = [(ro, 0), (ro, length), (rs, length), (rs, zf), (rs - st, zf), (rs - st, zf - land),
           (rs, zf - land - st), (rs, zb + st + land), (rs - st, zb + st + land),
           (rs - st, zb + st), (rs, zb), (rs, 0)]
    return revolve(Plane.XZ * Polygon(*pts, align=None), Axis.Z)


def clip_profile(p: Params) -> list[tuple[float, float]]:
    """Clip in the wall frame (n, z), as fitted but unstressed: the lower jaw lies in the
    undercut of the catch, the upper jaw sits ``clip_preload`` into the cover."""
    z0, pr = p.z_hook, p.catch_proud
    g = p.clip_span - p.clip_preload
    ns = pr + p.clip_play                       # inner face of the spine
    tip = p.cover_off - p.wall - p.clip_reach   # upper jaw tip (negative = over the tub)
    j, lead, t = p.clip_jaw_t, p.clip_lead, p.clip_t
    return [(p.clip_play, hook_z(p, p.clip_play)), (pr, z0), (ns, z0), (ns, z0 + g),
            (tip, z0 + g), (tip - lead, z0 + g + lead), (tip - lead, z0 + g + j),
            (ns + t, z0 + g + j), (ns + t, z0 - j - p.clip_tab), (ns, z0 - j - p.clip_tab),
            (ns, z0 - j), (p.clip_play, z0 - j)]


def clip(p: Params) -> Part:
    return _prism(clip_profile(p), p.clip_w)


def cartridge(p: Params) -> Part:
    r, t, h = p.cart_od / 2, p.cart_wall, p.cart_body_len
    body = Pos(0, 0, h / 2) * Cylinder(r, h)
    body -= Pos(0, 0, t + h / 2) * Cylinder(r - t, h)
    m = p.cart_slot_margin
    tier_h = (h - p.lid_plug_h - 3 * m) / 2
    slot = Pos(r - t / 2, 0, 0) * Box(3 * t, p.cart_slot_w, tier_h)
    for k in range(p.cart_slots):
        a = 360.0 * k / p.cart_slots
        for z in (m + tier_h / 2, 2 * m + 1.5 * tier_h):
            body -= Rot(0, 0, a) * Pos(0, 0, z) * slot
    return body


def cartridge_lid(p: Params) -> Part:
    r, t = p.cart_od / 2, p.cart_wall
    rp = r - t - p.lid_fit / 2
    lid = Pos(0, 0, t / 2) * Cylinder(r, t)
    lid += Pos(0, 0, t + p.lid_plug_h / 2) * (Cylinder(rp, p.lid_plug_h) - Cylinder(rp - t, p.lid_plug_h))
    slot_len = rp - t - p.lid_slot_inset - p.lid_slot_r0
    for k in range(p.lid_slots):
        lid -= Rot(0, 0, 360.0 * k / p.lid_slots) * Pos(p.lid_slot_r0 + slot_len / 2, 0, t / 2) * Box(slot_len, p.cart_slot_w, 3 * t)
    return lid


def silica_capacity_g(p: Params) -> float:
    r = p.cart_od / 2 - p.cart_wall
    h = p.cart_body_len - p.cart_wall - p.lid_plug_h
    return math.pi * r * r * h / 1000 * p.silica_density


def quantities(p: Params) -> dict[str, int]:
    """How many of each printed part one box needs."""
    return {"tub": 1, "cover": 1, "roller": 2, "clip": len(latch_sites(p)),
            "cartridge": 1, "cartridge_lid": 1}


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    flat = Rot(90, 0, 0) * clip(p)            # profile on the bed
    bb = flat.bounding_box()
    return {
        "tub": tub(p),
        "cover": cover(p),
        "roller": roller(p),
        "clip": Pos(-bb.min.X, -bb.min.Y, -bb.min.Z) * flat,
        "cartridge": cartridge(p),
        "cartridge_lid": cartridge_lid(p),
    }


# ------------------------------------------------------------------ assembly
def reference(p: Params) -> dict[str, Part]:
    """Bought parts in the tub frame: the spool and the four bearings."""
    z0 = p.back_t + p.pad_ax
    disc = Cylinder(p.spool_d / 2, p.flange_t) - Cylinder(p.spool_bore / 2, p.flange_t)
    core = Cylinder(p.spool_core_d / 2, p.spool_w) - Cylinder(p.spool_bore / 2, p.spool_w)
    spool = (Pos(0, 0, z0 + p.flange_t / 2) * disc + Pos(0, 0, z0 + p.spool_w - p.flange_t / 2) * disc
             + Pos(0, 0, z0 + p.spool_w / 2) * core)
    b = Cylinder(p.bearing_od / 2, p.bearing_w) - Cylinder(p.bearing_id / 2, p.bearing_w)
    bx, by = p.bearing_xy
    out = {"ref_spool": spool}
    for sx, side in ((1, "r"), (-1, "l")):
        for z, name in ((p.z_bearing_back, "back"), (p.z_bearing_front, "front")):
            out[f"ref_bearing_{name}_{side}"] = Pos(sx * bx, by, z + p.bearing_w / 2) * b
    return out


def placed(p: Params) -> dict[str, Part]:
    """Printed parts as assembled, in the tub frame."""
    out = {"tub": tub(p),
           "cover": Pos(0, 0, p.z_cover + p.cover_t) * Rot(0, 180, 0) * cover(p)}
    for i, site in enumerate(latch_sites(p)):
        out[f"clip_{i}"] = _on_wall(site, clip(p))
    bx, by = p.bearing_xy
    for sx, side in ((1, "r"), (-1, "l")):
        out[f"roller_{side}"] = Pos(sx * bx, by, p.z_roller0) * roller(p)
    zc = p.back_t + p.pad_ax + (p.spool_w - p.cart_len) / 2
    # the cartridge lies on the bottom of the hub bore
    drop = -(p.spool_bore - p.cart_od) / 2
    out["cartridge"] = Pos(0, drop, zc) * cartridge(p)
    out["cartridge_lid"] = Pos(0, drop, zc + p.cart_len) * Rot(0, 180, 0) * cartridge_lid(p)
    return out


def _to_world(p: Params, parts: dict[str, Part], pull: dict[str, float] | None = None) -> dict[str, Part]:
    """Tub frame -> repo convention: Z up, flat bottom on Z = 0, opening at -Y."""
    up = p.r_in + p.wall + p.foot_h
    pull = pull or {}
    return {k: Pos(0, -next((d for pre, d in pull.items() if k.startswith(pre)), 0.0), up)
            * Rot(90, 0, 0) * v for k, v in parts.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return _to_world(p, {**placed(p), **reference(p)})


def exploded(p: Params | None = None) -> dict[str, Part]:
    """Cover, clips and spool pulled towards the viewer (documentation renders)."""
    p = p or Params()
    return _to_world(p, {**placed(p), **reference(p)},
                     {"cover": 190.0, "clip": 190.0, "ref_spool": 95.0, "cartridge": 95.0,
                      "roller": 40.0, "ref_bearing": 40.0})


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """Front elevation: wall, spool flange, rollers, hub cartridge (cover removed)."""
    p = p or Params()
    bx, by = p.bearing_xy
    s = ring(p, p.wall, 0)
    s += Circle(p.spool_d / 2) - Circle(p.spool_d / 2 - p.flange_t)
    s += Circle(p.spool_bore / 2 + p.flange_t) - Circle(p.spool_bore / 2)
    for sx in (1, -1):
        s += Pos(sx * bx, by) * (Circle(p.roller_od / 2) - Circle(p.bearing_id / 2))
    drop = -(p.spool_bore - p.cart_od) / 2
    s += Pos(0, drop) * (Circle(p.cart_od / 2) - Circle(p.cart_od / 2 - p.cart_wall))
    return {"front_elevation": s}
