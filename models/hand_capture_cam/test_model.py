"""Requirement-traced tests for hand_capture_cam (IDs refer to REQUIREMENTS.md)."""
import dataclasses
import itertools
import math

import pytest
from build123d import Axis, Box, Plane, Pos, Rectangle, Rot, extrude, mirror

from tools.checks import (
    BED,
    assert_fits_bed,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.registry import load_model

M = load_model("hand_capture_cam")
P = M.Params()
L = M.layout(P)
CP = P.parts
EPS = 0.02  # mm3, boolean noise


@pytest.fixture(scope="module")
def printed():
    return {"body": M.body(P), "lid": M.lid(P), "dart_mount": M.dart_mount(P)}


@pytest.fixture(scope="module")
def comps():
    return M.components(P)


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


def _ivol(a, b) -> float:
    r = a & b
    return 0.0 if r is None else r.volume


def _probe(x, y, z, s=0.4):
    return Pos(x, y, z) * Box(s, s, s)


# --------------------------------------------------------------- R1 holds every part
def test_r1_no_printed_part_collides_with_a_bought_part(printed, comps):
    # the tripod insert is an interference fit (8.7 insert in an 8.1 hole): R5
    for (pn, pp), (cn, c) in itertools.product(printed.items(), comps.items()):
        if cn != "tripod_insert":
            assert _ivol(pp, c) < EPS, f"{pn} collides with {cn}"


def test_r1_bought_parts_do_not_collide_with_each_other(comps):
    for (an, a), (bn, b) in itertools.combinations(comps.items(), 2):
        if {an, bn} != {"pi5", "cooler"}:            # the cooler sits on the SoC
            assert _ivol(a, b) < EPS, f"{an} collides with {bn}"


def test_r1_body_and_lid_do_not_overlap(printed):
    assert _ivol(printed["body"], printed["lid"]) < EPS


def test_r1_pi_is_clamped_between_front_and_lid_standoffs(printed):
    pi = CP.pi5
    for x, y, z in M.pi_holes(P, L):
        # front standoff ends on the Pi underside, lid standoff starts on its top
        assert _ivol(printed["body"], _probe(x + 2.0, y - 0.3, z)) > 0
        assert _ivol(printed["lid"], _probe(x + 2.0, y + pi.t + 0.3, z)) > 0


# ---------------------------------------------------- R2 cameras: fixed, known geometry
def test_r2_optical_axes_parallel_same_height_baseline_apart():
    d_axis = (M.dart_loc(P, L) * Pos(0, 0, 1)).position - M.dart_loc(P, L).position
    a_axis = (M.ai_loc(P, L) * Pos(0, 0, 1)).position - M.ai_loc(P, L).position
    assert tuple(d_axis) == pytest.approx((0, -1, 0)) and tuple(a_axis) == pytest.approx((0, -1, 0))
    assert L.ai_x - L.dart_x == pytest.approx(P.baseline)
    ai_lens = M.ai_loc(P, L) * Pos(*CP.ai_camera.lens_xy(), 0)
    assert ai_lens.position.Z == pytest.approx(L.lens_z)
    assert ai_lens.position.X == pytest.approx(L.ai_x)
    assert M.dart_loc(P, L).position.Z == pytest.approx(L.lens_z)


def test_r2_dart_held_by_its_rear_mount(printed, comps):
    """The mount's posts sit on the dart's 4 back-PCB pads with the screw holes lined up;
    the mount sits on 4 standoffs of the front wall with an insert under each screw; the
    dart's front face is dart_gap behind the front wall, its collar in the wall's hole."""
    mount, body, d = printed["dart_mount"], printed["body"], CP.dart
    pcb_back = L.dart_y + d.body_len + d.pcb_t
    for x, z in M.dart_screws(P, L):
        assert _ivol(mount, _probe(x + 1.7, pcb_back + 0.3, z, 0.3)) > 0     # post on pad
        assert _ivol(mount, _probe(x, L.mount_y + 1.0, z, 0.3)) == 0         # screw hole
    for x, z in M.mount_screws(P, L):
        assert _ivol(mount, _probe(x, L.mount_y + P.mount_t / 2, z, 0.3)) == 0  # hole
        assert _ivol(mount, _probe(x + 2.0, L.mount_y + P.mount_t / 2, z, 0.3)) > 0  # pad
        assert _ivol(body, _probe(x + 2.5, L.mount_y - 0.3, z, 0.3)) > 0     # standoff
        assert _ivol(body, _probe(x, L.mount_y - P.mount_insert_l, z, 0.3)) == 0   # insert
        r = P.mount_insert_d / 2 + P.mount_insert_wall - 0.2
        for dx, dz in ((r, 0), (-r, 0), (0, r), (0, -r)):
            assert _ivol(body, _probe(x + dx, L.mount_y - 2.0, z + dz, 0.2)) > 0
    assert _ivol(body, comps["dart"]) < EPS and _ivol(mount, comps["dart"]) < EPS
    # M2 inserts in the mount, pressed in from its flat back: hole 3.2, blind = plate,
    # wall >= 1.3; the M2 x 16 from the dart's front face ends inside the insert
    back = L.mount_y + P.mount_t
    assert P.mount_t >= P.dart_insert_l + 1.0
    for x, z in M.dart_screws(P, L):
        assert _ivol(mount, _probe(x + 1.4, back - 1.0, z, 0.1)) == 0      # insert hole
        assert _ivol(mount, _probe(x + 1.75, back - 1.0, z, 0.1)) > 0      # its wall
        for dx, dz in ((2.8, 0), (-2.8, 0), (0, 2.8), (0, -2.8)):
            assert _ivol(mount, _probe(x + dx, back - 1.0, z + dz, 0.1)) > 0
    tip = L.dart_y + P.dart_screw_len
    assert back - P.dart_insert_l + 2.0 <= tip <= back
    reach = P.mount_screw_len - P.mount_t                     # into the case's M2.5 insert
    assert 3.0 <= reach <= P.mount_insert_l + P.insert_extra - 0.5
    # the housing sits in the front wall's square cutout, flush with the front face
    assert comps["dart"].bounding_box().max.Y > P.front_t
    assert (M.dart_loc(P, L) * Pos(0, 0, 0)).position.Y == pytest.approx(0.0)
    for dx, dz in ((d.w / 2 + P.dart_fit + 0.6, 0), (0, d.l / 2 + P.dart_fit + 0.6),
                   (0, -(d.l / 2 + P.dart_fit + 0.6)), (-(d.w / 2 + P.dart_fit + 0.6), 0)):
        assert _ivol(body, _probe(L.dart_x + dx, P.front_t / 2, L.lens_z + dz)) > 0  # frame
    assert _ivol(body, _probe(L.dart_x + d.w / 2 - 0.5, P.front_t / 2, L.lens_z)) == 0


def test_r2_dart_and_mount_slide_in_from_the_back(printed):
    """Before the Pi goes in: the dart with its mount enters through the open back."""
    unit = M.dart_loc(P, L) * load_model("electronic_components").dart(CP.dart) \
        + printed["dart_mount"]
    for dy in (2.0, 8.0, 20.0):
        assert _ivol(printed["body"], Pos(0, dy, 0) * unit) < EPS, dy


def test_r2_any_lens_fits_the_collar_sticks_out_of_the_front(printed, comps):
    d = CP.dart
    assert d.collar_len >= 2.0               # collar in front of the flush front face
    assert _ivol(printed["body"], comps["lens"]) < EPS
    assert P.lens_d > d.collar_d                   # the user's lens is wider than the collar


# ------------------------------------------------------ R3 unobstructed fields of view
def _fov_pyramid(half_angle_deg: float, length: float, aperture: float):
    """Pyramid of the widest half-angle from the lens aperture, along -Y."""
    sk = Rectangle(aperture, aperture)
    return extrude(sk, length, taper=-half_angle_deg)


def test_r3_ai_camera_field_of_view_is_clear(printed):
    a = CP.ai_camera
    half = max(a.hfov, a.vfov) / 2 + a.fov_tol + 1.0            # widest, worst case + 1
    cone = Pos(L.ai_x, P.ai_recess, L.lens_z) * Rot(90, 0, 0) * _fov_pyramid(
        half, 40.0, a.aperture_d)
    for pn, pp in printed.items():
        assert _ivol(pp, cone) < EPS, f"{pn} in the AI camera's view"


def test_r3_dart_lens_and_power_bank_out_of_the_ai_cameras_view(comps):
    a = CP.ai_camera
    half = max(a.hfov, a.vfov) / 2 + a.fov_tol + 1.0          # worst case + 1 deg margin
    cone = Pos(L.ai_x, P.ai_recess, L.lens_z) * Rot(90, 0, 0) * _fov_pyramid(
        half, 80.0, a.aperture_d)
    assert _ivol(comps["lens"], cone) < EPS
    assert _ivol(M.power_bank(P, L), cone) < EPS


def test_r3_ai_lens_recessed_behind_the_front_face(comps):
    assert comps["ai_camera"].bounding_box().min.Y == pytest.approx(P.ai_recess)
    assert P.ai_window_d / 2 >= CP.ai_camera.lens_d / 2 + P.ai_recess * math.tan(
        math.radians(CP.ai_camera.hfov / 2 + CP.ai_camera.fov_tol))


# --------------------------------------------------------------- R4 Pi 5 cooling
def test_r4_intake_gap_over_the_cooler_and_grille_over_the_fan(comps):
    assert L.D - comps["cooler"].bounding_box().max.Y >= P.intake_gap - 1e-6
    fx, fz = M.fan_xz(P, L)
    cx, cz = M.grille_xz(P, L)
    span = (P.lid_vent_n - 1) * P.lid_vent_pitch + P.lid_vent_w
    assert abs(fx - cx) + CP.cooler.fan / 2 <= span / 2 + 1e-6    # grille covers the fan
    assert abs(fz - cz) + CP.cooler.fan / 2 <= P.lid_vent_l / 2 + 1e-6
    assert M.lid_vent_area(P) >= CP.cooler.fan ** 2                # open area >= fan area


def test_r4_grille_is_open_through_the_lid(printed):
    cx, cz = M.grille_xz(P, L)
    assert _ivol(printed["lid"], _probe(cx, L.D + P.lid_t / 2, cz, 0.3)) == 0 or \
        _ivol(printed["lid"], _probe(cx + P.lid_vent_pitch / 2, L.D + P.lid_t / 2, cz, 0.3)) == 0


def test_r4_exhaust_slots_beside_the_cooler_fins(printed):
    zs = M.side_vent_zs(P, L)
    assert len(zs) >= 5
    y = (P.side_vent_y0 + P.side_vent_y1) / 2
    for z in zs:
        assert _ivol(printed["body"], _probe(L.x1 + P.wall / 2, y, z, 0.3)) == 0
    # camera bay breathes through top and bottom slots (every slot open)
    y = (P.bay_vent_y0 + P.bay_vent_y1) / 2
    for x0, n, z in ((P.top_vent_x, P.top_vent_n, L.H - P.wall / 2),
                     (P.bottom_vent_x, P.bottom_vent_n, P.wall / 2)):
        for i in range(n):
            x = x0 + (i - (n - 1) / 2) * P.vent_pitch
            assert _ivol(printed["body"], _probe(x, y, z, 0.3)) == 0


# --------------------------------------------------------------- R5 tripod insert
def test_r5_insert_hole_size_depth_and_wall(printed):
    body = printed["body"]
    tx, ty = M.tripod_axis(P)
    depth = P.insert_len + P.insert_extra
    assert P.insert_hole_d == pytest.approx(8.1) and depth >= P.insert_len + 1.0
    # open from the bottom face up to the depth, closed above it (blind hole)
    assert _ivol(body, _probe(tx, ty, 0.3)) == 0
    assert _ivol(body, _probe(tx, ty, depth - 0.3)) == 0
    assert _ivol(body, _probe(tx, ty, depth + 0.5)) > 0
    # wall >= 3.3 mm all round the hole
    r = P.insert_hole_d / 2 + P.insert_wall - 0.2
    for ang in range(0, 360, 30):
        x, y = tx + r * math.cos(math.radians(ang)), ty + r * math.sin(math.radians(ang))
        assert _ivol(body, _probe(x, y, depth / 2, 0.2)) > 0, f"thin wall at {ang} deg"


def test_r5_insert_axis_vertical_on_the_bottom_face_between_the_cameras():
    tx, _ = M.tripod_axis(P)
    assert L.dart_x < tx < L.ai_x



def test_r5_insert_sits_in_the_boss(printed, comps):
    """The 8.7 insert melts into the 8.1 hole: it overlaps the boss by at most the
    annulus between the two, i.e. the hole is where the insert goes."""
    ins = comps["tripod_insert"]
    annulus = math.pi * ((P.insert_d / 2) ** 2 - (P.insert_hole_d / 2) ** 2) * P.insert_len
    assert 0 < _ivol(printed["body"], ins) <= annulus * 1.01


# ----------------------------------------------------- R6 ports and cables reachable
def test_r6_usb_ethernet_and_dart_usb_open_on_the_left(printed, comps):
    body = printed["body"]
    pi = CP.pi5
    for n in ("ethernet", "usb_lower", "usb_upper"):
        b = pi.block(n)
        _, y, z = M.pi_pt(L, b.x1 - 0.5, b.cy, b.z0 + b.h / 2)
        assert _ivol(body, _probe(L.x0 - P.wall / 2, y, z)) == 0, n
    # the mated USB 3 Micro-B plug of the dart passes the wall (comps include the plug)
    assert _ivol(body, comps["dart"]) < EPS
    assert comps["dart"].bounding_box().min.X < L.x0 - P.wall        # plug sticks out
    # ... through a closed window (plugged in after assembly): wall behind it and
    # between the port slots
    xw = L.x0 - P.wall / 2
    dy1 = M.dart_usb_window(P, L)[1]
    slots = M.port_windows(P, L)
    assert dy1 < slots[0][0] - 1.2                                    # >= 1.2 bar
    assert _ivol(body, _probe(xw, (dy1 + slots[0][0]) / 2, L.lens_z, 0.3)) > 0
    for (_, _, _, z1), (_, _, z0, _) in itertools.pairwise(slots):
        assert z0 - z1 >= 1.2
        assert _ivol(body, _probe(xw, L.D - 2.0, (z0 + z1) / 2, 0.3)) > 0


def test_r6_usb_c_power_from_below(printed):
    b = CP.pi5.block("usb_c")
    x, y, _ = M.pi_pt(L, b.cx, 0, b.z0 + b.h / 2)
    assert _ivol(printed["body"], _probe(x, y, P.wall / 2)) == 0
    plug = M.usbc_plug(P, L)                 # mated plug overmold, from the receptacle down
    assert plug.bounding_box().min.Z < 0     # comes out of the bottom face ...
    assert _ivol(printed["body"], plug) < EPS   # ... without touching the case
    # a closed hole (plug goes in after assembly): floor behind it up to the rim
    x0, x1, _, y1 = M.usbc_window(P, L)
    assert y1 <= L.D - 1.2
    assert _ivol(printed["body"], _probe((x0 + x1) / 2, L.D - 0.6, P.wall / 2, 0.3)) > 0


def test_r6_microsd_slot_card_goes_in_after_assembly(printed):
    """The card slides in through a card-sized slot in the closed +X wall and ends
    recessed; the wall is closed round the slot and the slot does not reach the rim."""
    body, c = printed["body"], CP.pi5.block("sd_card")
    _, y0, z0 = M.pi_pt(L, 0, c.y0, c.z0)
    _, y1, z1 = M.pi_pt(L, 0, c.y1, c.z1)
    tip_x = M.pi_pt(L, c.x0, 0)[0]
    assert L.x1 < tip_x < L.x1 + P.wall                     # card end inside the wall
    path = M._box(L.x1 - 3.0, L.x1 + P.wall + 5.0, y0, y1, z0, z1)  # card pushed in
    assert _ivol(body, path) < EPS
    sy0, sy1, sz0, sz1 = M.card_slot(P, L)
    xw = L.x1 + P.wall / 2
    for y, z in (((sy0 + sy1) / 2, sz0 - 1.0), ((sy0 + sy1) / 2, sz1 + 1.0),
                 (sy1 + 1.0, (sz0 + sz1) / 2),
                 (L.D - 1.0, (sz0 + sz1) / 2)):
        assert _ivol(body, _probe(xw, y, z, 0.3)) > 0         # wall closed round the slot


def test_r6_pi_without_card_slides_in(printed):
    """Lowering the Pi (card removed) into the open back along -Y hits nothing."""
    bare = M.pi_loc(P, L) * load_model("electronic_components").module(
        dataclasses.replace(CP.pi5, sd_out=0.0), header=False)
    for dy in (2.0, 6.0, 12.0, 18.0):
        assert _ivol(printed["body"], Pos(0, dy, 0) * bare) < EPS, dy


def test_r6_ai_camera_ribbon_path_under_the_pi(printed, comps):
    """The ribbon (0.5 mm slabs): (a) down from the camera and along the floor in front of
    the Pi, (b) under the Pi's lower edge at the CAM0 connector, (c) up the Pi's back,
    beyond the micro-HDMI sockets. The diagonal fold between (a) and (b) is behind the
    tripod boss. Nothing may be in the way."""
    a, pi = CP.ai_camera, CP.pi5
    t = 0.5
    rib = a.fpc_cable_w / 2
    y_rib = L.ai_back_y + a.back_h / 2               # leaves the connector's lower edge
    cam_z0 = L.lens_z - a.lens_xy()[1] - a.l / 2     # camera PCB lower edge
    _, ty = M.tripod_axis(P)
    behind_boss = ty + M.boss_r(P)
    cx, _, _ = M.pi_pt(L, pi.block("cam0").cx, 0)
    narrow = 11.5 / 2                                # 22-pin end of the Pi 5 ribbon
    edge_z = L.pi_z - pi.l / 2
    hdmi_top = L.pi_y + pi.t + pi.hdmi_h
    slabs = [
        M._box(L.ai_x - rib, L.ai_x + rib, y_rib, y_rib + t, L.z0 + 0.3, cam_z0),      # a
        M._box(L.ai_x - rib, L.ai_x + rib, y_rib, behind_boss, L.z0 + 0.3, L.z0 + 0.3 + t),
        M._box(cx - narrow, cx + narrow, behind_boss, hdmi_top + 1.0, L.z0 + 0.3,       # b
               L.z0 + 0.3 + t),
        M._box(cx - narrow, cx + narrow, hdmi_top + 0.5, hdmi_top + 0.5 + t, L.z0 + 0.3,  # c
               edge_z + pi.cam_y0),
    ]
    assert edge_z - (L.z0 + 0.3 + t) >= 2.5           # room to pass under the Pi's edge
    obstacles = [printed["body"], *(v for k, v in comps.items() if k != "ai_camera")]
    for i, slab in enumerate(slabs):
        for o in obstacles:
            assert _ivol(slab, o) < EPS, f"ribbon slab {i} blocked"


# ------------------------------------------------------------- R7 power bank straps
def test_r7_two_zip_tie_tunnels_on_top(printed):
    body = printed["body"]
    assert P.strap_w >= 5.0 and P.strap_h >= 2.0
    for loc in M.strap_locs(P, L):
        x = loc.position.X
        # tunnel open through the whole depth, roof above it
        for y in (1.0, L.D / 2, L.D - 1.0):
            assert _ivol(body, _probe(x, y, L.H + P.strap_h / 2, 0.3)) == 0
        assert _ivol(body, _probe(x, L.D / 2, L.H + P.strap_h + P.strap_roof / 2, 0.3)) > 0
    xs = sorted(loc.position.X for loc in M.strap_locs(P, L))
    assert xs[1] - xs[0] == pytest.approx(P.strap_pitch)


def test_r7_power_bank_clear_of_the_case_and_the_lid(printed):
    bank = M.power_bank(P, L)
    for pp in printed.values():
        assert _ivol(pp, bank) < EPS
    assert bank.bounding_box().min.Z >= L.H + P.strap_h       # air under it (top vents)


# ------------------------------------------------------------------ R8 printability
@pytest.mark.parametrize("name", ["body", "lid", "dart_mount"])
def test_r8_valid_watertight_single_body_on_the_bed(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)
    bb = part.bounding_box()
    assert bb.min.Z == pytest.approx(0, abs=1e-6)
    x, y, z = bbox(part)
    assert x <= BED[0] - 5 and y <= BED[1] - 5 and z <= BED[2]
    # the largest planar face lies on the bed
    bottom = part.faces().sort_by(Axis.Z)[0]
    assert bottom.center().Z == pytest.approx(0, abs=1e-6) and bottom.area > 0.4 * x * y


def test_r8_walls_and_features_thick_enough():
    for w in (P.wall, P.front_t, P.lid_t, P.mount_t, P.strap_side, P.strap_roof, P.lip_t,
              P.mount_insert_wall):
        assert w >= 1.2
    for d, hole in ((P.lid_standoff_d, P.screw_clear_d), (P.pi_standoff_d, P.pi_insert_d),
                    (P.ai_insert_d + 2 * P.ai_insert_wall, P.ai_insert_d)):
        assert (d - hole) / 2 >= 1.2                       # standoff / boss walls
    assert P.insert_wall >= 3.3
    assert P.vent_w <= 10 and P.lid_vent_w <= 10            # bridges when printed


def test_r8_front_elevation_min_feature_width():
    assert_min_feature_width(M.sketches(P)["front_elevation"], 1.2)


# --------------------------------------------------------------- R9 screws and inserts
def test_r9_pi_and_lid_screws_go_into_m25_inserts(printed):
    """M2.5 x 4 inserts (poster: hole 4.0, blind >= 5) at the tops of the front
    standoffs; the M2.5 x 25 from the lid engages >= 3 mm and does not bottom out."""
    body = printed["body"]
    assert (P.pi_insert_d, P.pi_insert_l) == (4.0, 4.0)
    assert P.pi_insert_depth >= P.pi_insert_l + 1.0
    reach = M.screw_reach(P, L)
    assert P.min_engage <= reach <= P.pi_insert_depth - 0.3
    for x, y, z in M.pi_holes(P, L):
        assert _ivol(body, _probe(x, y - P.pi_insert_depth + 0.3, z, 0.3)) == 0   # hole
        assert _ivol(body, _probe(x, y - P.pi_insert_depth - 0.5, z, 0.3)) > 0    # blind
        r = P.pi_insert_d / 2 + 0.3                                  # wall all round
        for dx, dz in ((r, 0), (-r, 0), (0, r), (0, -r)):
            assert _ivol(body, _probe(x + dx, y - 2.0, z + dz, 0.2)) > 0
    assert (P.pi_standoff_d - P.pi_insert_d) / 2 >= 1.2


def test_r9_ai_camera_screws_go_into_m2_inserts(printed):
    """M2 x 3 inserts (poster: hole 3.2, wall >= 1.3, blind >= 4) at the tops of the AI
    Camera standoffs; M2 x 5 reaches 4 past the PCB, short of the hole's bottom; the
    holes stay inside (front face not pierced)."""
    body, ai = printed["body"], CP.ai_camera
    assert P.ai_insert_depth >= P.ai_insert_l + 1.0
    assert P.ai_screw_len - ai.t < P.ai_insert_depth
    top = L.ai_back_y - ai.t
    for x, _, z in M.ai_holes(P, L):
        assert _ivol(body, _probe(x, top - P.ai_insert_depth + 0.3, z, 0.3)) == 0
        assert _ivol(body, _probe(x, top - P.ai_insert_depth - 0.3, z, 0.3)) > 0
        assert _ivol(body, _probe(x, 0.3, z, 0.3)) > 0                 # front face intact
        r = P.ai_insert_d / 2 + 0.3
        for dx, dz in ((r, 0), (-r, 0), (0, r), (0, -r)):
            assert _ivol(body, _probe(x + dx, top - 2.0, z + dz, 0.2)) > 0


def test_r9_insert_standoffs_clear_of_everything_else(printed, comps):
    """The bigger standoffs touch no bought part (R1) and keep >= 1.2 mm from the other
    holes and features round them."""
    a = CP.ai_camera
    ai_r = P.ai_insert_d / 2 + P.ai_insert_wall
    lx = a.lens_xy()[0]
    for h in a.holes():                              # sensor housing beside the standoffs
        gap = abs(h.cx - lx) - ai_r - a.housing_w / 2
        assert gap >= 1.0
    for k in ("pi5", "ai_camera", "cooler", "dart"):
        assert _ivol(printed["body"], comps[k]) < EPS, k
    tx = M.tripod_axis(P)[0]                         # Pi insert vs tripod insert hole
    for x, y, z in M.pi_holes(P, L):
        if z < P.insert_len + P.insert_extra + P.insert_hole_d:
            assert abs(x - tx) - P.pi_insert_d / 2 - P.insert_hole_d / 2 >= 1.2


# ----------------------------------------------------------------- R10 idioms / hygiene
def test_r10_overshoot_and_overlap_do_not_change_the_solids():
    base = {k: v.volume for k, v in M.build(P).items()}
    q = dataclasses.replace(P, cut_overshoot=1.7, fuse_overlap=0.03)
    alt = {k: v.volume for k, v in M.build(q).items()}
    for k, v in base.items():
        assert alt[k] == pytest.approx(v, rel=1e-6), k


def test_r10_layout_follows_the_parts():
    # wider ports gap -> wider case; a longer dart pushes the Pi back
    q = dataclasses.replace(P, port_gap=P.port_gap + 2)
    assert M.layout(q).W == pytest.approx(L.W + 2)
    d2 = dataclasses.replace(CP.dart, back_len=CP.dart.back_len + 3)
    q = dataclasses.replace(P, parts=dataclasses.replace(CP, dart=d2))
    assert M.layout(q).pi_y == pytest.approx(
        M.layout(q).mount_y + P.mount_t + P.bay_gap + CP.pi5.under_h)
    assert M.layout(q).pi_y > L.pi_y


# ---------------------------------------------------------- R11 2D deliverables
def test_r11_front_elevation_shows_both_optical_axes():
    sk = M.sketches(P)["front_elevation"]
    assert bbox2d(sk) == pytest.approx((L.W, L.H), abs=0.01)
    holes = sorted((round(w.bounding_box().center().X, 3), round(w.bounding_box().center().Y, 3))
                   for w in sk.faces()[0].inner_wires())
    assert holes == [(pytest.approx(L.dart_x, abs=1e-3), pytest.approx(L.lens_z, abs=1e-3)),
                     (pytest.approx(L.ai_x, abs=1e-3), pytest.approx(L.lens_z, abs=1e-3))]


def test_r11_bottom_sketch_shows_the_tripod_axis():
    sk = M.sketches(P)["bottom_tripod"]
    (w,) = sk.faces()[0].inner_wires()
    c = w.bounding_box().center()
    assert (c.X, c.Y) == pytest.approx(M.tripod_axis(P))


# ------------------------------------------------------------------ R12 compact
def test_r12_envelope():
    assert (L.W, L.D + P.lid_t, L.H) == pytest.approx((91.5, 39.8, 66.0), abs=0.5)
    # the case is no wider than the Pi (+ walls, gaps) and no taller than it needs
    assert L.W <= CP.pi5.w + CP.pi5.port_overhang + 2 * P.wall + 1.5
    assert L.H <= CP.pi5.l + 2 * P.wall + P.pi_bottom_gap + P.pi_top_gap + 1e-6


# ------------------------------------------------------------ R13 fields of view shown
def test_r13_view_cones_in_the_assembly_from_each_lens():
    asm = M.assembly(P)
    vs = M.views(P, L)
    for k, v in vs.items():
        cone = asm[f"ref_view_{k}"]
        bb = cone.bounding_box()
        assert bb.min.Y == pytest.approx(-P.view_dist, abs=1e-3)    # ends on the target
        assert bb.max.Y == pytest.approx(v.apex[1], abs=1e-3)       # starts at the lens
        x0, x1, z0, z1 = M.footprint(v, P.view_dist)
        assert (bb.min.X, bb.max.X, bb.min.Z, bb.max.Z) == pytest.approx(
            (x0, x1, z0, z1), abs=1e-3)
    a = CP.ai_camera
    assert (vs["ai_camera"].h_deg, vs["ai_camera"].v_deg) == (a.hfov, a.vfov)


def test_r13_dart_angles_from_sensor_and_lens():
    h, v = M.dart_fov(P)
    d = CP.dart
    assert (d.sensor_w, d.sensor_h) == pytest.approx((2472 * 2.74e-3, 2064 * 2.74e-3), abs=0.01)
    assert h == pytest.approx(45.87, abs=0.05) and v == pytest.approx(38.96, abs=0.05)


def test_r13_ai_camera_sees_everything_the_dart_sees(printed):
    vs = M.views(P, L)
    d = M.full_overlap_dist(P, L)
    assert d < P.view_dist
    assert M.covered(M.footprint(vs["dart"], P.view_dist), M.footprint(vs["ai_camera"], P.view_dist))
    assert not M.covered(M.footprint(vs["dart"], d - 5), M.footprint(vs["ai_camera"], d - 5))
    # the case does not block the dart's view either
    cone = M.view_cone(vs["dart"], P.view_dist)
    for pp in printed.values():
        assert _ivol(pp, cone) < EPS


def test_r13_footprint_sketch():
    sk = M.sketches(P)["view_footprints"]
    fps = [M.footprint(v, P.view_dist) for v in M.views(P, L).values()]
    bb = sk.bounding_box()
    assert (bb.min.X, bb.max.X) == pytest.approx(
        (min(f[0] for f in fps), max(f[1] for f in fps)), abs=1e-3)
    assert (bb.min.Y, bb.max.Y) == pytest.approx(
        (min(f[2] for f in fps), max(f[3] for f in fps)), abs=1e-3)


# ------------------------------------------------------------------- R14 snap-fit lid
def _snap_points():
    y = M.snap_tab_y(P, L)
    return [(loc.position.X, y, side) for loc in M.snap_locs(P) for side in (1, -1)]


def test_r14_four_arms_tabs_engage_their_grooves(printed):
    lid, body = printed["lid"], printed["body"]
    pts = _snap_points()
    assert len(pts) == 4
    c = P.lip_clear
    for x, y, side in pts:
        wall = L.z1 if side > 0 else L.z0
        tip = wall + side * (P.snap_depth - c - 0.15)       # tab tip, inside the wall line
        assert _ivol(lid, _probe(x, y, tip, 0.2)) > 0         # the tab reaches there ...
        assert _ivol(body, _probe(x, y, tip, 0.2)) == 0       # ... into the groove
        assert _ivol(body, _probe(x, y, wall + side * 1.5, 0.2)) > 0   # wall behind it
    assert P.snap_depth - c >= 0.4                            # engagement


def test_r14_arms_have_room_to_flex_and_do_not_overstrain(comps):
    """Pushed in by the tab height (+ clearance, conservative) the arms hit no bought
    part; the bending strain 1.5 t d / L^2 stays under PETG's ~4 %."""
    d = P.snap_depth + P.lip_clear
    arm = M.snap_arm(P, L)
    c = P.lip_clear
    flexed = (Pos(0, L.D, L.z1 - c - d) * M.snap_locs(P) * arm
              + Pos(0, L.D, L.z0 + c + d) * M.snap_locs(P) * mirror(arm, Plane.XY))
    for k, v in comps.items():
        for a in flexed:
            assert _ivol(a, v) < EPS, k
    bend = P.snap_depth - P.lip_clear                       # tab over the wall's edge
    assert 1.5 * P.snap_t * bend / P.snap_len ** 2 <= 0.04
    assert P.snap_w >= 10 and P.snap_t >= 1.2


def test_r14_screws_still_hold_the_lid(printed):
    for x, _, z in M.pi_holes(P, L):
        assert _ivol(printed["lid"], _probe(x, L.D + P.lid_t / 2, z, 0.3)) == 0


def test_r9_pcb_contact_only_on_the_datasheet_pads(printed):
    """Every standoff that touches a PCB does so inside that PCB's bare pad (Pi 5: 5.8,
    measured on the drawing; AI Camera: 4.75, brief; dart back PCB: 4.2) and keeps
    pad_step clear of the board just outside the pad."""
    body = printed["body"]
    pi, ai, d = CP.pi5, CP.ai_camera, CP.dart
    cases = [(M.pi_holes(P, L), pi.pad_d, -1)]                    # Pi underside, from front
    ai_face = L.ai_back_y - ai.t
    cases.append(([(x, ai_face, z) for x, _, z in M.ai_holes(P, L)], ai.pad_d, -1))
    for holes, pad, side in cases:
        for x, y, z in holes:
            inside = pad / 2 - P.pad_margin - 0.15
            outside = pad / 2 + 0.05
            for ang in (0, 90, 180, 270):
                c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                assert _ivol(body, _probe(x + inside * c, y - 0.3, z + inside * s, 0.1)) > 0
                for depth in (0.3, P.pad_step - 0.2):           # clear outside the pad
                    assert _ivol(body, _probe(x + outside * c, y + side * depth,
                                              z + outside * s, 0.1)) == 0
    assert P.lid_standoff_d <= pi.pad_d - 2 * P.pad_margin        # Pi top side
    assert P.post_d <= d.back_pad_d                               # dart back PCB
    assert P.pad_step >= 1.0


# ------------------------------------------------------------- R15 assembly drawings
def test_r15_insert_illustration_matches_the_model():
    D = pytest.importorskip("models.hand_capture_cam.drawings")
    rows = D.insert_table(P)
    pts = [pt for r in rows for pt in r["pts"]]
    assert len(pts) == 16
    assert sum(len(r["pts"]) for r in rows if r["key"] == "m25") == 8
    assert sum(len(r["pts"]) for r in rows if r["key"] == "m2") == 8
    model = ([(x, z) for x, z in M.mount_screws(P, L)]
             + [(x, z) for x, _, z in M.pi_holes(P, L)]
             + [(x, z) for x, _, z in M.ai_holes(P, L)]
             + list(M.dart_screws(P, L)))
    assert pts == model
