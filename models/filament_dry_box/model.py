"""Filament dry box for one Prusament spool, designed for minimum plastic.

The shell follows the spool: a half-round top, a flat bottom with big corner radii and
one constant wall all round, only ``pad_r`` larger than the spool. The spool stands on
four 608 bearings snapped on printed pins in the two lower corners (two per flange).

Printed parts
    ``tub``        back face + side wall in one piece ("bath"), bearing pins, filament
                   port boss (M6 heat-set insert for a PC4-M6 push-fit), latch catches.
                   Prints back face down, no supports.
    ``cover``      plain plate with two low ribs forming the seal groove. The 3 mm
                   silicone cord lies in the groove and the tub's rim presses into it
                   (tongue and groove): pressing the cover on locates and seals it.
                   Prints outer face down.
    ``clip``       spring clip (print ``latch count`` x): hooks under a catch on the tub
                   and over the cover edge, squeezing the seal. Prints on its side.
    ``cartridge``  perforated silica gel cylinder that drops into the spool's hub.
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

    # --- bearings: 608 (8 x 22 x 7), two per flange
    bearing_od: float = 22.0
    bearing_id: float = 8.0
    bearing_w: float = 7.0
    bearing_angle: float = 40.0  # bearing centre from straight-down, seen from the hub (deg)
    bearing_gap: float = 1.5     # back bearings: bearing face to the back face
    pin_play: float = 0.1        # pin smaller than the bearing bore (diameter)
    pin_shoulder_d: float = 11.0  # touches the inner race only (608 inner race ~12 mm)
    front_shoulder_h: float = 1.0  # shoulder under the front bearings, on the bracket
    snap_bead: float = 0.25      # snap head larger than the pin, per side
    snap_head_h: float = 1.2     # head above the bearing: 45 deg flare + lead-in
    snap_lead: float = 0.5       # head tip smaller than the pin, per side
    snap_slot_w: float = 2.4     # slot that lets the two pin halves spring
    snap_flat_w: float = 5.0     # bead kept only on this width along the slot (so it can pass)
    cover_clear: float = 0.5     # front snap head to the cover
    bracket_embed: float = 0.8   # front bearing bracket sunk into the wall
    bracket_web: float = 2.0     # bracket thickness at its tip, under the shoulder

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
    catch_proud: float = 3.2     # catch stands out of the wall
    catch_t: float = 2.5         # catch thickness (Z) above its hook face
    catch_w: float = 15.0        # catch width along the wall
    catch_window: float = 9.0    # opening for the clip jaw (hook face is a bridge)
    clip_span: float = 16.0      # hook face of the catch to the cover's outer face
    clip_preload: float = 0.3    # clip jaws closer than clip_span: squeezes the seal
    clip_t: float = 3.0          # clip spine thickness
    clip_jaw_t: float = 2.5      # clip jaw thickness
    clip_w: float = 8.0          # clip width (print height)
    clip_reach: float = 5.0      # upper jaw reaches this far onto the cover
    clip_play: float = 0.4       # clip to catch / wall
    clip_lead: float = 1.0       # 45 deg lead-in on the upper jaw tip

    # --- silica gel cartridge (sits in the spool hub)
    cart_play: float = 1.0       # cartridge to bore, per side
    cart_len: float = 64.0       # overall length incl. lid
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
    def bearing_xy(self) -> tuple[float, float]:   # right-hand bearing centre
        r = (self.spool_d + self.bearing_od) / 2
        a = math.radians(self.bearing_angle)
        return r * math.sin(a), -r * math.cos(a)

    @property
    def z_bearing_back(self) -> float:
        return self.back_t + self.bearing_gap

    @property
    def z_bearing_front(self) -> float:
        return self.z_cover - self.cover_clear - self.snap_head_h - self.bearing_w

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
def snap_pin(p: Params, shoulder_h: float) -> Part:
    """Shoulder + split pin + snap head for one bearing; Z = 0 is the shoulder base."""
    r, b = (p.bearing_id - p.pin_play) / 2, p.snap_bead
    z1 = shoulder_h + p.bearing_w            # top of the bearing
    zt = z1 + p.snap_head_h
    pts = [(0, 0), (p.pin_shoulder_d / 2, 0), (p.pin_shoulder_d / 2, shoulder_h),
           (r, shoulder_h), (r, z1), (r + b, z1 + b), (r + b, z1 + 2 * b),
           (r - p.snap_lead, zt), (0, zt)]
    pin = revolve(Plane.XZ * Polygon(*pts, align=None), Axis.Z)
    # bead only on the flanks: closing the slot cannot shrink it along the slot
    hh = p.snap_head_h
    ring_ = Cylinder(r + 2 * b, hh) - Cylinder(r, hh) - Box(p.snap_flat_w, p.bearing_id * 2, hh)
    pin -= Pos(0, 0, z1 + hh / 2) * ring_
    slot_h = p.bearing_w + p.snap_head_h
    return pin - Pos(0, 0, zt - slot_h / 2) * Box(p.bearing_id * 2, p.snap_slot_w, slot_h)


def _bracket_frame(p: Params) -> tuple[float, float]:
    """Front bearing bracket: direction (deg) from the bearing to the corner wall, and
    the distance from the bearing centre to that wall."""
    bx, by = p.bearing_xy
    c = p.r_in - p.corner_r
    dx, dy = bx - c, by + c
    assert dx > 0 and dy < 0, "bearing must sit in the bottom corner region"
    d = math.hypot(dx, dy)
    return math.degrees(math.atan2(dy, dx)), p.corner_r - d


def bearing_bracket(p: Params) -> Part:
    """45 deg corbel out of the corner wall carrying the right-hand front pin."""
    ang, dist = _bracket_frame(p)
    bx, by = p.bearing_xy
    z_top = p.z_bearing_front - p.front_shoulder_h
    tip, root = -p.pin_shoulder_d / 2, dist + p.bracket_embed
    web = p.bracket_web
    arm = _prism([(root, z_top), (tip, z_top), (tip, z_top - web),
                  (root, z_top - web - (root - tip))], p.pin_shoulder_d)
    pin = Pos(0, 0, z_top) * Rot(0, 0, 90) * snap_pin(p, p.front_shoulder_h)
    return Pos(bx, by, 0) * Rot(0, 0, ang) * (arm + pin)


def catch(p: Params) -> Part:
    """Latch catch in the wall frame (X = out of the wall, Z = tub Z)."""
    z0, z1, pr = p.z_hook, p.z_hook + p.catch_t, p.catch_proud
    emb = p.wall / 2
    body = _prism([(-emb, z1), (pr, z1), (pr, z0), (-emb, z0 - pr - emb)], p.catch_w)
    window = Pos(pr / 2 + 0.01, 0, z0 - pr) * Box(pr, p.catch_window, 2 * pr)
    return body - window


def port_boss(p: Params) -> Part:
    """Square boss with a 45 deg underside, along +X, before cutting cavity and holes."""
    h, zp = p.boss_h, p.z_port
    x0, x1 = p.port_x_start, p.port_x_end
    return Pos(0, p.port_r, 0) * _prism(
        [(x0, zp + h), (x1, zp + h), (x1, zp - h), (x0, zp - h - (x1 - x0))], 2 * h)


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
    # bearings
    bx, by = p.bearing_xy
    slot_dir = math.degrees(math.atan2(by, bx))   # slot in line with the spool load
    back = Pos(bx, by, p.back_t) * Rot(0, 0, slot_dir) * snap_pin(p, p.bearing_gap)
    front = bearing_bracket(p)
    for part in (back, front):
        shell += part
        shell += part.mirror(Plane.YZ)
    return shell


def cover(p: Params) -> Part:
    """Print frame: outer face on the bed, ribs up."""
    plate = extrude(profile(p, p.cover_off), p.cover_t)
    ribs = ring(p, p.cover_off, p.wall + p.groove_play) + ring(
        p, -p.groove_play, -p.groove_play - p.rib_t)
    return plate + Pos(0, 0, p.cover_t) * extrude(ribs, p.groove_depth)


def clip(p: Params) -> Part:
    """Wall frame (X = out of the tub wall, Z = tub Z), as fitted but unstressed: the
    lower jaw touches the hook face, the upper jaw sits ``clip_preload`` into the cover."""
    z0 = p.z_hook
    g = p.clip_span - p.clip_preload
    ns = p.catch_proud + p.clip_play            # inner face of the spine
    tip = p.cover_off - p.wall - p.clip_reach   # upper jaw tip (negative = over the tub)
    j, lead = p.clip_jaw_t, p.clip_lead
    pts = [(p.clip_play, z0), (ns, z0), (ns, z0 + g), (tip, z0 + g), (tip - lead, z0 + g + lead),
           (tip - lead, z0 + g + j), (ns + p.clip_t, z0 + g + j), (ns + p.clip_t, z0 - j),
           (p.clip_play, z0 - j)]
    return _prism(pts, p.clip_w)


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


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    flat = Rot(90, 0, 0) * clip(p)            # profile on the bed
    bb = flat.bounding_box()
    return {
        "tub": tub(p),
        "cover": cover(p),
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
                     {"cover": 190.0, "clip": 190.0, "ref_spool": 95.0, "cartridge": 95.0})


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """Front elevation: wall, spool flange, bearings, hub cartridge (cover removed)."""
    p = p or Params()
    bx, by = p.bearing_xy
    s = ring(p, p.wall, 0)
    s += Circle(p.spool_d / 2) - Circle(p.spool_d / 2 - p.flange_t)
    s += Circle(p.spool_bore / 2 + p.flange_t) - Circle(p.spool_bore / 2)
    for sx in (1, -1):
        s += Pos(sx * bx, by) * (Circle(p.bearing_od / 2) - Circle(p.bearing_id / 2))
    drop = -(p.spool_bore - p.cart_od) / 2
    s += Pos(0, drop) * (Circle(p.cart_od / 2) - Circle(p.cart_od / 2 - p.cart_wall))
    return {"front_elevation": s}
