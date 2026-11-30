"""Requirement-traced tests for filament_dry_box (IDs refer to REQUIREMENTS.md)."""
import itertools
import math
from dataclasses import replace

import pytest
from build123d import Cylinder, Pos

from tools.checks import (
    assert_fits_bed,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
)
from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("filament_dry_box")
P = M.Params()
EPS = 0.05  # mm3, boolean noise


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


@pytest.fixture(scope="module")
def placed():
    return M.placed(P)


@pytest.fixture(scope="module")
def ref():
    return M.reference(P)


def _ivol(a, b) -> float:
    r = a & b
    return 0.0 if r is None else r.volume


# ------------------------------------------------------------------ R1 Prusament spool
def test_r1_spool_dimensions_are_prusament():
    assert (P.spool_d, P.spool_w, P.spool_bore) == (200.0, 67.0, 52.0)


def test_r1_spool_fits_with_the_stated_padding(placed, ref):
    for name in ("tub", "cover"):
        assert _ivol(placed[name], ref["ref_spool"]) < EPS, f"spool collides with {name}"
    # the spool grown by (almost) the padding still clears the wall and the seal rib
    r = P.spool_d / 2
    fat = Pos(0, 0, P.back_t + P.depth / 2) * Cylinder(r + P.pad_r - 0.05, P.spool_w)
    wall_only = M.extrude(M.ring(P, P.wall, 0), P.z_rim)
    assert _ivol(wall_only, fat) < EPS
    rib_gap = P.pad_r - P.groove_play - P.rib_t
    assert rib_gap >= 1.0, "cover rib too close to the flange"
    assert P.depth - P.spool_w == pytest.approx(2 * P.pad_ax)


def test_r1_spool_can_be_inserted_past_the_rollers(placed):
    # lifted off the rollers (within the padding) the whole spool slides in along Z
    lift = P.pad_r - P.groove_play - P.rib_t - 0.5     # stays 0.5 mm below the cover rib radius
    sweep = Pos(0, lift, P.back_t + P.depth) * (Cylinder(P.spool_d / 2, 2 * P.depth)
                                                 - Cylinder(P.spool_bore / 2, 2 * P.depth))
    for k in ("tub", "roller_r", "roller_l", "cartridge", "cartridge_lid"):   # hub passes over the cartridge
        assert _ivol(placed[k], sweep) < EPS, f"spool hits {k} on the way in"


# ------------------------------------------------------------------ R2 rollers
def test_r2_two_rollers_on_four_608_bearings(placed, ref):
    bs = {k: v for k, v in ref.items() if k.startswith("ref_bearing")}
    assert len(bs) == 4
    assert (P.bearing_id, P.bearing_od, P.bearing_w) == (8.0, 22.0, 7.0)
    for side in "rl":
        roller = placed[f"roller_{side}"]
        c = roller.center()
        # the roller touches the flange circle: spool rests on it
        assert math.hypot(c.X, c.Y) == pytest.approx((P.spool_d + P.roller_od) / 2, abs=1e-3)
        assert _ivol(roller, ref["ref_spool"]) < EPS
        for end in ("back", "front"):
            b = bs[f"ref_bearing_{end}_{side}"]
            bc = b.center()
            assert (bc.X, bc.Y) == pytest.approx((c.X, c.Y), abs=1e-3)      # coaxial
            assert _ivol(b, roller) < EPS and _ivol(b, placed["tub"]) < EPS
            bb, rb = b.bounding_box(), roller.bounding_box()
            assert rb.min.Z - 1e-6 <= bb.min.Z and bb.max.Z <= rb.max.Z + 1e-6   # inside the tube


def test_r2_bearing_seats_and_stops(parts):
    roller = parts["roller"]
    seat_r = (P.bearing_od + P.bearing_fit) / 2
    assert 0.0 <= P.bearing_fit <= 0.2
    zf = P.roller_len - P.front_recess - P.bearing_w
    for z0 in (0.0, zf):                       # both seats are clear for a bearing ...
        probe = Pos(0, 0, z0 + P.bearing_w / 2) * Cylinder(seat_r - 0.01, P.bearing_w - 0.02)
        assert _ivol(roller, probe) < EPS
    # ... and each has a stop ring behind it that touches the outer race only
    for z in (P.bearing_w + P.roller_stop + P.roller_stop_land / 2, zf - P.roller_stop_land / 2):
        ring = Pos(0, 0, z) * (Cylinder(seat_r - 0.05, 0.4) - Cylinder(seat_r - P.roller_stop + 0.05, 0.4))
        assert _ivol(roller, ring) == pytest.approx(ring.volume, rel=1e-3)
    assert seat_r - P.roller_stop > 9.6        # 608 outer race bore ~19 mm: shields stay free
    assert P.roller_wall >= 1.2


def test_r2_rollers_run_free(placed):
    for side in "rl":
        roller = placed[f"roller_{side}"]
        c = roller.center()
        for other in ("tub", "cover"):
            assert _ivol(roller, placed[other]) < EPS, f"roller rubs on {other}"
        # 0.5 mm running clearance all round and at both ends (axle region excluded)
        fat = Pos(c.X, c.Y, c.Z) * (Cylinder(P.roller_od / 2 + 0.5, P.roller_len + 1.0)
                                     - Cylinder(P.pin_shoulder_d / 2 + 0.2, P.roller_len + 2))
        for other in ("tub", "cover"):
            assert _ivol(fat, placed[other]) < EPS, f"roller < 0.5 mm from {other}"
    assert P.roller_wall_gap >= P.groove_play + P.rib_t + 1.0, "roller too close to wall / cover rib"


def test_r2_flanges_stay_on_the_rollers():
    back = (P.back_t + P.pad_ax, P.back_t + P.pad_ax + P.flange_t)
    front = (P.z_cover - P.pad_ax - P.flange_t, P.z_cover - P.pad_ax)
    for f0, f1 in (back, front):
        for shift in (-P.pad_ax, 0.0, P.pad_ax):     # spool anywhere in its axial play
            overlap = min(f1 + shift, P.z_roller1) - max(f0 + shift, P.z_roller0)
            assert overlap >= 2.0, "flange nearly off the roller"


def test_r2_axle_carries_the_spool_and_is_steadied_by_the_cover(placed):
    tub, cov = placed["tub"], placed["cover"]
    bx, by = P.bearing_xy
    d = P.bearing_id - P.pin_play
    assert 0.05 <= P.pin_play <= 0.2
    assert P.axle_stress < 10.0                 # MPa across the layers, cover off
    for sx in (1, -1):
        # axle runs through both bearings up to just under the cover
        rod = Pos(sx * bx, by, (P.back_t + P.z_axle_tip) / 2) * Cylinder(d / 2 - 0.9, P.z_axle_tip - P.back_t)
        assert _ivol(tub, rod) == pytest.approx(rod.volume, rel=1e-3)
        # the cover socket surrounds the tip without touching it
        sock = Pos(sx * bx, by, P.z_cover - P.socket_h / 2) * (
            Cylinder(P.pin_shoulder_d / 2 - 0.05, P.socket_h - 0.1) - Cylinder((d + P.socket_play) / 2 + 0.05, P.socket_h))
        assert _ivol(cov, sock) == pytest.approx(sock.volume, rel=1e-3)
    assert _ivol(tub, cov) < EPS
    assert P.socket_h - P.axle_tip_gap - P.axle_chamfer >= 2.0      # engagement
    assert 0.3 <= P.socket_play <= 0.8
    assert tub.bounding_box().max.Z == pytest.approx(P.z_axle_tip, abs=1e-6)


@pytest.mark.parametrize("width", [45.0, 90.0])
def test_r2_any_spool_width(width):
    """The box depth follows ``spool_w``; rollers, axles, port, latches, cartridge follow."""
    p = replace(P, spool_w=width)
    built, pl, rf = M.build(p), M.placed(p), M.reference(p)
    for name, part in built.items():
        assert_valid_solid(part)
        assert_single_body(part)
        assert_fits_bed(part)
        assert part.bounding_box().min.Z == pytest.approx(0.0, abs=1e-6), name
    assert bbox(built["roller"])[2] == pytest.approx(width + 2 * p.pad_ax - p.roller_back_gap - p.roller_front_gap)
    printed = {k: v for k, v in pl.items() if not k.startswith("clip")}
    for (an, a), (bn, b) in itertools.combinations(printed.items(), 2):
        assert _ivol(a, b) < EPS, f"{an} collides with {bn} at spool_w={width}"
    for (pn, pp), (rn, r) in itertools.product(printed.items(), rf.items()):
        assert _ivol(pp, r) < EPS, f"{pn} collides with {rn} at spool_w={width}"
    for k, v in pl.items():
        if k.startswith("clip"):
            assert _ivol(v, pl["tub"]) < EPS


# ------------------------------------------------------------------ R3 filament port
def test_r3_single_port_for_m6_insert_and_ptfe(parts):
    tub = parts["tub"]
    # filament path: a 4 mm rod along the port axis passes through freely
    rod = M._x_cyl(4.0, P.port_x_start - 10, P.port_x_end + 5, P.port_r, P.z_port)
    assert _ivol(tub, rod) < EPS
    # ... and plastic surrounds the insert hole for its full length
    x0 = P.port_x_end - P.insert_len
    sleeve = M._x_cyl(P.insert_hole_d + 2 * P.boss_wall - 0.1, x0, P.port_x_end, P.port_r, P.z_port) \
        - M._x_cyl(P.insert_hole_d, x0 - 1, P.port_x_end + 1, P.port_r, P.z_port)
    assert _ivol(tub, sleeve) == pytest.approx(sleeve.volume, rel=1e-3)
    assert P.insert_hole_d == 8.0 and P.insert_len + P.insert_extra >= 10.0
    assert P.passage_d >= 4.2
    # the insert hole does not break into the cavity (only the small passage does)
    hole = M._x_cyl(P.insert_hole_d, P.port_hole_x0, P.port_x_end, P.port_r, P.z_port)
    cavity = Pos(0, 0, P.back_t) * M.extrude(M.profile(P), P.depth)
    assert hole.distance(cavity) >= 1.2


def test_r3_no_other_opening(parts):
    # with the port plugged and a lid on the rim the cavity is closed: the solid that
    # fills the tub up to the rim has exactly the outline's volume (no holes in the shell)
    tub = parts["tub"]
    plug = M._x_cyl(P.insert_hole_d + 1, P.port_x_start - 5, P.port_x_end + 1, P.port_r, P.z_port)
    block = M.extrude(M.profile(P, P.wall), P.z_rim)
    shell = block - Pos(0, 0, P.back_t) * M.extrude(M.profile(P), P.z_rim)
    missing = shell - tub - plug
    assert missing is None or missing.volume < EPS


def test_r3_port_is_tangential_and_inside_the_footprint():
    assert P.spool_core_d / 2 < P.port_r < P.spool_d / 2
    assert P.port_x_end < P.r_in + P.wall, "port boss widens the tub"
    assert P.z_port - P.boss_h - (P.port_x_end - P.port_x_start) > 0, "boss gusset below the bed"


# ------------------------------------------------------------------ R4 silica cartridge
def test_r4_cartridge_is_centred_in_the_hub_with_clearance(placed, ref):
    c = placed["cartridge"]
    bb = c.bounding_box()
    assert (bb.center().X, bb.center().Y) == pytest.approx((0.0, 0.0), abs=P.lug_r)   # on the spool axis
    assert (P.spool_bore - P.cart_od) / 2 >= 3.5, "cartridge too close to the hub"
    for k in ("cartridge", "cartridge_lid"):
        assert _ivol(placed[k], ref["ref_spool"]) < EPS
        assert _ivol(placed[k], placed["cover"]) < EPS
    # a hub 2 mm off-centre in any direction (other spool sizes, play) still turns free
    # (the 4 mm high mount ring at the very back comes within 1.5 mm)
    for k, margin in (("cartridge", 2.0), ("cartridge_lid", 2.0), ("tub", 1.5)):
        fat = Pos(0, 0, P.back_t + P.depth / 2) * (Cylinder(P.spool_bore / 2 + 5, P.depth - 0.2)
                                                    - Cylinder(P.spool_bore / 2 - margin, P.depth))
        assert _ivol(placed[k], fat) < EPS, f"{k} within {margin} mm of the hub bore"
    top = (placed["cartridge"] + placed["cartridge_lid"]).bounding_box().max.Z
    assert top == pytest.approx(P.back_t + P.cart_len, abs=0.01)
    assert P.z_cover - top >= 1.5


def test_r4_cartridge_spin_locks_onto_the_back_face(placed):
    tub = placed["tub"]
    # entry position: lowers onto the back face and lifts off freely (spool can stay in)
    for lift in (0.0, 1.0, 2.5, P.mount_h + 1.0):
        assert _ivol(tub, M.cartridge_on(P, unlocked=True, lift=lift)) < EPS, f"jams at lift {lift}"
    # turned clockwise by lock_angle: seated on the back face, no interference ...
    locked = M.cartridge_on(P)
    assert _ivol(tub, locked) < EPS
    assert locked.bounding_box().min.Z == pytest.approx(P.back_t, abs=1e-6)
    # ... and held: every foot lug is under a slot roof
    assert _ivol(tub, M.cartridge_on(P, lift=0.6)) > P.lugs * 1.0
    assert _ivol(tub, M.cartridge_on(P, lift=P.slot_play - 0.05)) < EPS
    # the detent bump stands between "entry" and "locked"
    lay = M.lid_slot_layout(P)
    mid = -(lay["det_lo"] + lay["det_hi"]) / 2
    half_way = Pos(0, 0, P.back_t) * M.Rot(0, 0, mid) * M.cartridge(P)
    assert _ivol(tub, half_way) > 0.3 * P.lugs * P.detent_h * P.detent_w * P.lug_r
    # mount ring: on the spool axis, lower than the hub's end play would need, bridged roofs
    rb = P.cart_od / 2 + P.mount_fit / 2 + P.mount_ring_t
    groove = P.lug_r + P.mount_fit / 2 + P.slot_play
    # behind the blind grooves the ring is a closed band over its full height
    band = Pos(0, 0, P.back_t + P.mount_h / 2) * (Cylinder(rb - 0.02, P.mount_h - 0.04)
                                                 - Cylinder(rb - P.mount_ring_t + groove + 0.02, P.mount_h))
    assert _ivol(tub, band) == pytest.approx(band.volume, rel=1e-3)
    assert P.mount_ring_t - groove >= 1.2
    assert P.mount_roof >= 1.2
    assert 0.2 <= P.mount_fit <= 0.5


def test_r4_capacity_and_pour_opening(parts):
    assert M.silica_capacity_g(P) >= 50.0
    # the body is an open cup: full-bore opening to pour the gel in
    body = parts["cartridge"]
    top = body & Pos(0, 0, P.cart_body_len - 0.5) * Cylinder(P.cart_od / 2 - P.cart_wall - 0.05, 0.5)
    assert top is None or top.volume < EPS
    floor = body & Pos(0, 0, P.cart_wall / 2) * Cylinder(P.cart_od / 2, P.cart_wall)
    assert floor.volume == pytest.approx(math.pi * (P.cart_od / 2) ** 2 * P.cart_wall, rel=1e-3)


def test_r4_beads_stay_in():
    assert P.cart_slot_w <= P.bead_min - 0.2, "the smallest beads would fall out"
    assert P.cart_slot_w >= 0.8                  # printable slot
    pitch = math.pi * P.cart_od / P.cart_slots
    assert pitch - P.cart_slot_w >= 2.0, "bars between the vent slots too thin"
    assert 0.2 <= P.lid_fit <= 0.5               # lid turns freely, no gap a bead gets through


@pytest.mark.parametrize("bead", [1.2, 3.0, 4.0])
def test_r4_vent_size_follows_the_bead_size(bead):
    """One parameter, ``bead_min``, sets every vent in the body and in the lid."""
    p = replace(P, bead_min=bead)
    assert p.cart_slot_w == pytest.approx(bead - p.bead_margin)
    body, lid = M.cartridge(p), M.cartridge_lid(p)
    for part in (body, lid):
        assert_valid_solid(part)
        assert_single_body(part)
    assert math.pi * p.cart_od / p.cart_slots - p.cart_slot_w >= 1.6    # bars between body slots
    assert len(M.lid_vent_radii(p)) >= 2
    assert _ivol(body, M.lid_on(p)) < EPS                               # lid still locks on
    # a bead-sized ball does not pass a body slot: the slot is narrower than the bead
    r = p.cart_od / 2
    gap = Pos(r - p.cart_wall / 2, 0, p.cart_slot_margin + 2) * M.Rot(0, 0, 0) * M.Box(p.cart_wall / 2, bead, 1.0)
    turned = M.Rot(0, 0, 180.0 / p.cart_slots) * gap                    # centred on the first slot
    assert _ivol(body, turned) > 0


def test_r4_lid_vents_are_concentric_rings_on_tabs(parts):
    lid = parts["cartridge_lid"]
    radii = M.lid_vent_radii(P)
    assert len(radii) >= 3
    assert P.lid_tabs in (6, 8) and P.lid_tab_w >= 1.6 and P.lid_bar_w >= 1.6
    w, t = P.cart_slot_w, P.cart_wall
    disc = lid & Pos(0, 0, t / 2) * Cylinder(P.cart_od / 2, t)
    open_area = math.pi * (P.cart_od / 2) ** 2 - disc.volume / t
    expect = 0.0
    for ra in radii:
        # each ring slot is cart_slot_w wide (no wider: beads stay in) ...
        mid = Pos(0, 0, t / 2) * (Cylinder(ra + w - 0.05, t / 2) - Cylinder(ra + 0.05, t / 2))
        solid = _ivol(lid, mid)
        # ... and is interrupted only by the tabs
        tabs = P.lid_tabs * P.lid_tab_w * (w - 0.1) * t / 2
        assert solid == pytest.approx(tabs, rel=0.08), f"ring slot at r={ra}"
        expect += math.pi * ((ra + w) ** 2 - ra**2) - P.lid_tabs * P.lid_tab_w * w
        # solid ring outside it is whole
        bar = Pos(0, 0, t / 2) * (Cylinder(ra + w + P.lid_bar_w - 0.05, t / 2) - Cylinder(ra + w + 0.05, t / 2))
        if ra != radii[-1]:
            assert _ivol(lid, bar) == pytest.approx(bar.volume, rel=1e-3)
    assert open_area == pytest.approx(expect, rel=0.05)
    assert radii[-1] + w <= P.lid_r - P.lid_ring_t - 0.5      # clear of the plug ring
    assert open_area >= 150.0                                 # mm2 of vent in the lid


def test_r4_lid_is_a_spin_lock(parts):
    body = parts["cartridge"]
    # dropped in at the entry position, the lid goes on and comes off freely
    for lift in (0.0, 1.0, 3.0, P.lid_plug_h + 1.0):
        assert _ivol(body, M.lid_on(P, unlocked=True, lift=lift)) < EPS, f"lid jams at lift {lift}"
    # turned by lock_angle it sits without interference ...
    assert _ivol(body, M.lid_on(P)) < EPS
    # ... and cannot be pulled off: every lug catches the slot roof
    blocked = _ivol(body, M.lid_on(P, lift=0.6))
    assert blocked > P.lugs * 1.0
    assert 15.0 <= P.lock_angle <= 45.0
    # axial play of the locked lid
    assert _ivol(body, M.lid_on(P, lift=P.slot_play - 0.05)) < EPS


def test_r4_lid_clicks_over_a_detent(parts):
    body = parts["cartridge"]
    lay = M.lid_slot_layout(P)
    # halfway through the turn each lug stands on its detent bump: a small interference
    mid = (lay["det_lo"] + lay["det_hi"]) / 2
    lid = Pos(0, 0, P.cart_len) * M.Rot(0, 180, 0) * M.Rot(0, 0, mid) * parts["cartridge_lid"]
    inter = _ivol(body, lid)
    over = P.detent_h - P.slot_play                       # bump higher than the play under the lug
    assert over > 0.1
    assert 0.3 * P.lugs * over * P.detent_w * P.lug_r < inter < 1.5 * P.lugs * over * P.detent_w * P.lug_r
    assert over - P.slot_play <= 0.15                     # what the slot roof has to give (mm)


def test_r4_bayonet_geometry(parts):
    # three lugs inside the rim, below the rim, standing lug_r out of the wall
    body = parts["cartridge"]
    ri = P.cart_od / 2 - P.cart_wall
    z1 = P.cart_body_len - P.lug_top
    band = Pos(0, 0, z1 - P.lug_h / 2) * (Cylinder(ri - 0.05, P.lug_h - 0.1) - Cylinder(ri - P.lug_r + 0.05, P.lug_h))
    lugs = body & band
    assert len(lugs.solids()) == P.lugs
    arc = math.radians(P._deg(P.lug_w)) * (ri - P.lug_r / 2)
    assert lugs.volume == pytest.approx(P.lugs * arc * (P.lug_r - 0.1) * (P.lug_h - 0.1), rel=0.03)


def test_r4_lid_ring_is_a_closed_band_behind_blind_grooves(parts):
    """No thin tabs: the J-slots are grooves in the outside of a thick plug ring, which
    stays whole behind them over the full plug height (also behind the entry grooves)."""
    lid = parts["cartridge_lid"]
    groove = P.lug_r + P.lid_fit / 2 + P.slot_play
    backing = P.lid_ring_t - groove
    assert backing >= 1.6
    band = Pos(0, 0, P.cart_wall + P.lid_plug_h / 2) * (
        Cylinder(P.lid_r - groove - 0.02, P.lid_plug_h - 0.04) - Cylinder(P.lid_r - P.lid_ring_t + 0.02, P.lid_plug_h))
    assert _ivol(lid, band) == pytest.approx(band.volume, rel=1e-3)
    # the grooves are there (not filled) and the roof over each lug is full ring thickness
    lay = M.lid_slot_layout(P)
    assert P.lid_plug_h - lay["z_roof"] - groove >= 1.5, "roof too thin at the ring's outer face"
    solid = math.pi * (P.lid_r**2 - (P.lid_r - P.lid_ring_t) ** 2) * P.lid_plug_h
    ring_only = lid & Pos(0, 0, P.cart_wall + P.lid_plug_h / 2) * Cylinder(P.lid_r + 1, P.lid_plug_h)
    assert 0.80 * solid < ring_only.volume < 0.97 * solid


# ------------------------------------------------------------------ R5 two-part box
def test_r5_tub_is_one_face_plus_sides_and_cover_is_plain(parts):
    cov = parts["cover"]
    assert bbox(cov)[2] == pytest.approx(P.cover_t + P.groove_depth)
    # cover = plate + the two seal ribs + two small axle sockets, nothing else
    ribs = 2 * P.rib_t * P.groove_depth * M.cord_length(P)
    plate = M.profile(P, P.cover_off).area * P.cover_t
    sockets = 2 * math.pi / 4 * (P.pin_shoulder_d**2 - (P.bearing_id - P.pin_play + P.socket_play) ** 2) * P.socket_h
    notch = P.notch_d**2 * M.cord_length(P)
    assert cov.volume == pytest.approx(plate + ribs + sockets - notch, rel=0.02)
    assert sockets / cov.volume < 0.01
    assert P.socket_h <= P.groove_depth        # nothing stands higher than the ribs


# ------------------------------------------------------------------ R6 seal
def test_r6_groove_for_3mm_silicone_cord(placed):
    assert P.cord_d == 3.0
    groove_w = P.wall + 2 * P.groove_play
    assert P.cord_d <= groove_w <= P.cord_d + 0.5            # cord stays put, not pinched
    fill = math.pi * P.cord_d**2 / 4 / (groove_w * (P.cord_d - P.cord_squeeze))
    assert fill <= 0.90, "closed gland over-filled: the cord has nowhere to go"
    assert P.groove_depth >= P.cord_d + 0.5                  # cord fully inside the ribs
    assert 0.15 <= P.cord_squeeze / P.cord_d <= 0.30         # usual static seal squeeze
    assert P.z_cover - P.z_rim == pytest.approx(P.cord_d - P.cord_squeeze)
    # the groove runs all round: a cord-sized ring fits between rim and cover everywhere
    h = P.cord_d - P.cord_squeeze
    cord = Pos(0, 0, P.z_rim) * M.extrude(M.ring(P, P.wall, 0), h)
    assert _ivol(placed["tub"], cord) < EPS and _ivol(placed["cover"], cord) < EPS
    assert M.cord_length(P) == pytest.approx(710, abs=5)     # BOM: buy 0.75 m


# ------------------------------------------------------------------ R7 press-on cover
def test_r7_cover_presses_over_the_rim(placed):
    assert _ivol(placed["tub"], placed["cover"]) < EPS
    engage = P.groove_depth - (P.cord_d - P.cord_squeeze)
    assert engage >= 1.5, "rim barely enters the groove"
    assert 0.3 <= P.groove_play <= 1.0                        # sliding fit, see AGENTS §6
    # the ribs straddle the rim: a probe just inside / outside the wall hits them
    z = P.z_rim - engage / 2
    for off0, off1 in ((P.wall + P.groove_play, P.cover_off), (-P.groove_play - P.rib_t, -P.groove_play)):
        probe = Pos(0, 0, z - 0.25) * M.extrude(M.ring(P, off1, off0), 0.5)
        assert _ivol(placed["cover"], probe) == pytest.approx(probe.volume, rel=1e-3)


# ------------------------------------------------------------------ R8 latches
def test_r8_latches_squeeze_the_seal(placed):
    sites = M.latch_sites(P)
    clips = [v for k, v in placed.items() if k.startswith("clip")]
    assert len(clips) == len(sites) >= 4
    for c in clips:
        assert _ivol(c, placed["tub"]) < EPS, "clip collides with the tub"
        # the only interference is the preload on the cover's outer face
        inter = _ivol(c, placed["cover"])
        on_cover = (P.cover_off - P.wall) - M.clip_profile(P)[8][0]     # jaw length on the cover
        assert 0.5 * P.clip_preload * P.clip_w * on_cover < inter < 1.5 * P.clip_preload * P.clip_w * on_cover
    assert 0.15 <= P.clip_preload <= P.cord_squeeze
    # the clips together can actually compress the cord to the design squeeze
    assert len(clips) * P.clip_force >= P.cord_force * M.cord_length(P)


def test_r8_upper_jaw_clicks_into_a_notch_in_the_cover(parts, placed):
    cov = parts["cover"]
    # notch: continuous V-groove in the outer (bed) face, over the inner rib
    d = P.notch_d
    core = M.extrude(M.ring(P, P.notch_off + 0.05, P.notch_off - 0.05), d - 0.1)
    assert _ivol(cov, core) < EPS, "notch missing somewhere round the cover"
    assert d <= P.rib_t / 2 + 0.01                    # no wider than the rib below it ...
    below = Pos(0, 0, d + 0.05) * M.extrude(M.ring(P, P.notch_off + 0.4, P.notch_off - 0.4), P.cover_t + 1.0)
    assert _ivol(cov, below) == pytest.approx(below.volume, rel=1e-3)   # ... which backs it
    assert P.cover_t - d >= 0.6
    # nub: under the upper jaw, on the notch centre line, smaller than the notch
    assert 0.3 <= P.nub_h <= d - 0.1
    assert P.nub_top / 2 + P.nub_h <= d
    for i, site in enumerate(M.latch_sites(P)):
        nub = M._on_wall(site, Pos(-P.wall + P.notch_off, 0, P.z_cover + P.cover_t - P.clip_preload - P.nub_h / 2)
                         * M.Box(P.nub_top, P.clip_w - 0.2, P.nub_h - 0.05))
        assert _ivol(placed[f"clip_{i}"], nub) == pytest.approx(nub.volume, rel=1e-3), f"clip {i}"


def test_r8_clip_hooks_under_the_catch(placed):
    # a probe right above the lower jaw (on the hook face) is inside the catch
    for i, site in enumerate(M.latch_sites(P)):
        probe = M._on_wall(site, Pos(P.catch_proud / 2 + 0.5, 0, P.z_hook + P.hook_rise + 0.3)
                           * M.Box(P.catch_proud - 1.5, P.clip_w, 0.4))
        assert _ivol(placed["tub"], probe) == pytest.approx(probe.volume, rel=1e-3), f"latch {i}"
    assert P.catch_window >= P.clip_w + 0.8
    assert P.catch_window <= 10.0                             # bridge limit
    assert (P.catch_w - P.catch_window) / 2 >= 2.0            # gussets carrying the bridge
    # undercut: the jaw has to be sprung open by hook_rise to come off (positive retention)
    assert P.hook_rise >= 0.3
    assert M.hook_z(P, 0) - M.hook_z(P, P.catch_proud) == pytest.approx(P.hook_rise)
    pts = M.clip_profile(P)
    assert pts[0][1] - pts[1][1] == pytest.approx(P.hook_rise * (1 - P.clip_play / P.catch_proud))


def test_r8_catch_is_supported_below_and_braced_above(parts):
    tub = parts["tub"]
    pr, z0, z1 = P.catch_proud, P.z_hook, P.z_hook + P.catch_t
    side = (P.catch_w + P.catch_window) / 4            # middle of a gusset, along the wall
    gw = (P.catch_w - P.catch_window) / 2
    for i, site in enumerate(M.latch_sites(P)):
        for sgn in (1, -1):
            # below the ledge, each side of the jaw window: a 45 deg ramp out of the wall,
            # so every layer of the ledge and the bridge between the ramps has support
            for frac in (0.25, 0.5, 0.75):
                n = pr * frac
                probe = M._on_wall(site, Pos(n, sgn * side, z0 - (pr - n) / 2) * M.Box(0.3, gw - 0.6, (pr - n) - 0.3))
                assert _ivol(tub, probe) == pytest.approx(probe.volume, rel=1e-3), f"latch {i}: gusset missing"
            below = M._on_wall(site, Pos(pr - 0.3, sgn * side, z0 - pr - 1.0) * M.Box(0.4, gw - 0.6, 1.0))
            assert _ivol(tub, below) < EPS, f"latch {i}: gusset is not a 45 deg ramp"
        # above the ledge: a wedge up the wall over the full width (takes the clip's pull)
        for frac in (0.25, 0.5, 0.75):
            n = pr * frac
            h = P.catch_rib_h * (1 - frac)
            probe = M._on_wall(site, Pos(n, 0, z1 + h / 2) * M.Box(0.3, P.catch_w - 0.6, h - 0.8))
            assert _ivol(tub, probe) == pytest.approx(probe.volume, rel=1e-3), f"latch {i}: wedge missing"
    assert P.catch_rib_h >= P.catch_proud                 # at least 45 deg
    assert P.z_hook + P.catch_t + P.catch_rib_h < P.z_cover - P.groove_depth - 1.0   # below the cover rib
    assert gw >= 3.0 and P.catch_window <= 10.0


def test_r8_clips_are_sturdy(parts):
    assert P.clip_t >= 4.5 and P.clip_jaw_low >= 4.0 and P.clip_w >= 8.0
    assert P.catch_t >= 3.0 and P.catch_proud >= 4.0
    assert P.clip_tab >= 5.0                                  # something to pull on
    # wedges: jaw and spine both thicken towards the top outer corner, which is rounded
    assert P.clip_jaw_root >= P.clip_jaw_t + 2.0 and P.clip_t_top >= P.clip_t + 2.0
    assert P.clip_corner_r >= 3.0 and P.clip_inner_r >= 1.0
    assert P.clip_inner_r <= P.catch_proud + P.clip_play - (P.cover_off - P.wall)   # clears the cover edge
    # the diagonal through the top corner is the thickest section of the clip
    pts = M.clip_profile(P)
    inner, outer = pts[3], pts[11]
    assert math.hypot(outer[0] - inner[0], outer[1] - inner[1]) >= 1.8 * P.clip_t
    sharp = (P.clip_w * abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2)
    assert parts["clip"].volume == pytest.approx(sharp, rel=0.03)   # only the corner radii differ
    # fillet under the lower jaw (its root, next to the pull tab): material in the corner
    assert 2.0 <= P.clip_low_r <= min(P.clip_tab, P.catch_proud) - 0.5
    cx, cz = pts[15]
    d = P.clip_low_r * 0.2                                  # a point inside the fillet
    probe = Pos(cx - d, 0, cz - d) * M.Box(0.2, P.clip_w - 0.5, 0.2)
    assert _ivol(M.clip(P), probe) == pytest.approx(probe.volume, rel=1e-3)


def test_r8_clip_is_a_spring_not_a_brick():
    # fitting opens the jaws by preload + nub; removing by preload + undercut
    opening = max(P.clip_fit_opening, P.clip_preload + P.hook_rise)
    moment = P.clip_force_at(opening) * P.clip_arm
    i_thin = P.clip_w * P.clip_t**3 / 12
    assert moment / (P.petg_modulus * i_thin) * P.clip_t / 2 < 0.02     # strain at the thin end
    assert 15.0 <= P.clip_force <= 60.0                       # N when fitted
    assert P.clip_force_at(opening) <= 120.0                  # N peak while fitting (stiff, by request)


# ------------------------------------------------------------------ R9 minimum plastic
def test_r9_plastic_budget(parts):
    q = M.quantities(P)
    vol = sum(v.volume * q[k] for k, v in parts.items()) / 1000
    assert vol <= 240.0, f"{vol:.0f} cm3 of plastic"
    box = parts["tub"].volume + parts["cover"].volume
    skin = (2 * M.profile(P).area * P.back_t + M.cord_length(P) * P.depth * P.wall)
    assert box <= 1.25 * skin, "more than 25 % of the box is not skin"


def test_r9_constant_wall_and_tight_padding():
    assert P.pad_r <= 4.0 and P.pad_ax <= 2.0
    assert P.wall >= 1.2 and P.back_t >= 1.2 and P.cover_t >= 1.2 and P.rib_t >= 1.2
    wall = M.ring(P, P.wall, 0)
    assert_min_feature_width(wall, P.wall - 0.05)
    assert wall.area == pytest.approx(M.cord_length(P) * P.wall, rel=0.01)   # same wall all round


# ------------------------------------------------------------------ R10 shape
def test_r10_round_top_flat_bottom():
    out = M.profile(P, P.wall)
    flat = [e for e in out.edges() if e.length > 50 and abs(e.center().Y + P.r_in + P.wall) < 1e-6]
    assert len(flat) == 1 and flat[0].length == pytest.approx(2 * (P.r_in - P.corner_r))
    assert flat[0].length >= 100.0
    # upper half is a semicircle round the spool axis
    half = out & Pos(0, 200) * M.Rectangle(600, 400)
    assert half.area == pytest.approx(math.pi * (P.r_in + P.wall) ** 2 / 2, rel=1e-4)


def test_r10_assembly_stands_on_its_flat_bottom():
    asm = M.assembly(P)
    bb = asm["tub"].bounding_box()
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)
    for k, v in asm.items():                                 # only the tub's skids touch the table
        if k != "tub":
            assert v.bounding_box().min.Z >= 0.5, f"{k} reaches the table"
    assert bb.max.Y == pytest.approx(0.0, abs=1e-6)          # back face at Y = 0
    cb = asm["cover"].bounding_box()
    assert cb.min.Y < bb.min.Y                               # cover on the viewer's side
    assert asm["ref_spool"].bounding_box().min.Z > 0


# ------------------------------------------------------------------ R11 printability
@pytest.mark.parametrize("name", ["tub", "cover", "roller", "clip", "cartridge", "cartridge_lid"])
def test_r11_valid_watertight_single_body_on_bed(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_watertight(part)
    assert_single_body(part)
    assert_fits_bed(part)
    x, y, _ = bbox(part)
    assert max(x, y) <= 215.0, "no room for a skirt"
    assert part.bounding_box().min.Z == pytest.approx(0.0, abs=1e-6)


# unsupported area allowed per part: bridges and roofs of small horizontal holes only
_BRIDGES = len(M.latch_sites(P)) * P.catch_window * P.catch_proud     # catch hook faces
_PORT_ROOFS = 90.0                                                    # two horizontal holes
_SLOT_ROOFS = P.lugs * 10.0 * 0.5                                     # bayonet grooves: 45 deg roofs, tiny flats
OVERHANG_BUDGET = {"tub": _BRIDGES + _PORT_ROOFS + _SLOT_ROOFS, "cover": 1.0, "clip": 1.0, "roller": 1.0,
                   "cartridge": 95.0, "cartridge_lid": 1.0 + _SLOT_ROOFS}


@pytest.mark.parametrize("name", list(OVERHANG_BUDGET))
def test_r11_support_free(parts, name):
    """Faces steeper than 45 deg overhang, off the bed, must be bridges / small holes."""
    m = to_trimesh(parts[name], tolerance=0.02, angular_tolerance=0.1)
    down = m.face_normals[:, 2] < -math.cos(math.radians(43))
    off_bed = m.triangles_center[:, 2] > 0.05
    area = float(m.area_faces[down & off_bed].sum())
    assert area <= OVERHANG_BUDGET[name], f"{name}: {area:.0f} mm2 of unsupported overhang"


def test_r11_bridges_are_short():
    # the only flat overhangs: catch hook faces and cartridge slot tops (both bridges)
    assert P.catch_window <= 10.0 and P.cart_slot_w <= 10.0
    assert set(M.quantities(P)) == set(M.build(P))
    # horizontal holes of the port are small enough to print without support
    assert P.insert_hole_d <= 10.0


def test_r11_front_view_sketch_printable_features():
    s = M.sketches(P)["front_elevation"]
    assert s.area > 0
    bb = s.bounding_box().size
    assert (bb.X, bb.Y) == pytest.approx((2 * (P.r_in + P.wall),) * 2)


def test_parts_do_not_collide(placed, ref):
    printed = {k: v for k, v in placed.items() if not k.startswith("clip")}
    for (an, a), (bn, b) in itertools.combinations(printed.items(), 2):
        assert _ivol(a, b) < EPS, f"{an} collides with {bn}"
    for (pn, pp), (rn, r) in itertools.product(printed.items(), ref.items()):
        assert _ivol(pp, r) < EPS, f"{pn} collides with {rn}"
