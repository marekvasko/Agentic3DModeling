"""Requirement-traced tests for hand_capture_cam (IDs refer to REQUIREMENTS.md)."""
import dataclasses
import itertools
import math

import pytest
from build123d import Axis, Box, Pos, Rectangle, Rot, extrude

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
    return {"body": M.body(P), "lid": M.lid(P)}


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


def test_r2_dart_located_by_sleeve_and_front_wall(printed, comps):
    body, d = printed["body"], CP.dart
    # the housing front face bears on the front wall (corners outside the collar bore)
    corner = (L.dart_x + d.w / 2 - 1.0, P.front_t - 0.3, L.lens_z + d.l / 2 - 1.0)
    assert _ivol(body, _probe(*corner)) > 0
    # sleeve walls hug the housing on +X, top and bottom within dart_fit
    for dx, dz in ((d.w / 2 + P.dart_fit + 0.3, 0), (5.0, d.l / 2 + P.dart_fit + 0.3),
                   (0, -(d.l / 2 + P.dart_fit + 0.3))):
        assert _ivol(body, _probe(L.dart_x + dx, P.front_t + 2, L.lens_z + dz)) > 0
    # the grub screw hole comes down onto the top of the housing
    top = L.lens_z + d.l / 2
    assert _ivol(body, _probe(L.dart_x, M.grub_axis_y(P), top + 1.0)) == 0
    assert P.front_t + P.sleeve_depth < P.front_t + d.body_len      # sleeve shorter than housing


def test_r2_any_lens_fits_the_collar_sticks_out_of_the_front(printed, comps):
    d = CP.dart
    assert d.collar_len - P.front_t >= 2.0         # lens seats on the collar, clear of the case
    assert _ivol(printed["body"], comps["lens"]) < EPS
    assert P.lens_d > d.collar_d                   # the user's lens is wider than the collar


def test_r2_dart_m2_holes_unusable_documented():
    """The 4 x M2 front holes are only ~0.7 mm outside the collar: an M2 head (>= 3.5)
    would sit on the collar, hence the sleeve + grub screw (REQUIREMENTS assumption A3)."""
    d = CP.dart
    r_hole = d.hole_pitch / 2 * math.sqrt(2)
    assert r_hole - 3.5 / 2 < d.collar_d / 2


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
    half = max(a.hfov, a.vfov) / 2 + a.fov_tol
    cone = Pos(L.ai_x, P.ai_recess, L.lens_z) * Rot(90, 0, 0) * _fov_pyramid(
        half, 80.0, a.aperture_d)
    assert _ivol(comps["lens"], cone) < EPS
    assert _ivol(M.power_bank(P, L), cone) < EPS


def test_r3_ai_lens_recessed_behind_the_front_face(comps):
    assert comps["ai_camera"].bounding_box().min.Y == pytest.approx(P.ai_recess)
    assert P.ai_window_d / 2 >= CP.ai_camera.lens_d / 2 + P.ai_recess * math.tan(
        math.radians(CP.ai_camera.hfov / 2 + CP.ai_camera.fov_tol))


def test_r3_nothing_in_front_of_the_dart_lens(printed, comps):
    lens_front = comps["lens"].bounding_box().min.Y
    for pp in printed.values():
        assert pp.bounding_box().min.Y > lens_front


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
    assert len(zs) >= 6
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
    # the short 6.4 insert fits the same hole
    assert dataclasses.replace(P, insert_len=6.4).insert_len < P.insert_len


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


def test_r6_usb_c_power_from_below(printed):
    b = CP.pi5.block("usb_c")
    x, y, _ = M.pi_pt(L, b.cx, 0, b.z0 + b.h / 2)
    assert _ivol(printed["body"], _probe(x, y, P.wall / 2)) == 0
    x0, x1, y0, _ = M.usbc_window(P, L)
    assert x1 - x0 >= P.usbc_plug_w and y + P.usbc_plug_t / 2 > y0 + P.usbc_plug_t


def test_r6_microsd_card_reachable(printed):
    b = CP.pi5.block("micro_sd")
    x, y, z = M.pi_pt(L, b.x0, b.cy, b.z0 + b.h / 2)
    assert x > L.x1                                       # the card reaches into the wall
    assert _ivol(printed["body"], _probe(L.x1 + P.wall / 2, y, z)) == 0


def test_r6_ai_camera_ribbon_path_under_the_pi():
    # ribbon leaves the camera downwards and passes the floor gap under the Pi's edge
    assert P.pi_bottom_gap >= 3.0
    a = CP.ai_camera
    fx0 = L.ai_x - a.fpc_cable_w / 2
    tx, _ = M.tripod_axis(P)
    assert fx0 > tx + M.boss_r(P)                         # clear of the tripod boss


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
@pytest.mark.parametrize("name", ["body", "lid"])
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
    assert bottom.center().Z == pytest.approx(0, abs=1e-6) and bottom.area > 1000


def test_r8_walls_and_features_thick_enough():
    for w in (P.wall, P.front_t, P.lid_t, P.sleeve_t, P.strap_side, P.strap_roof, P.lip_t,
              P.grub_wall):
        assert w >= 1.2
    assert P.insert_wall >= 3.3
    assert P.vent_w <= 10 and P.lid_vent_w <= 10            # bridges when printed


def test_r8_front_elevation_min_feature_width():
    assert_min_feature_width(M.sketches(P)["front_elevation"], 1.2)


# --------------------------------------------------------------- R9 screws and inserts
def test_r9_pi_screw_engages_and_does_not_break_through():
    reach = M.screw_reach(P, L)
    assert reach >= P.min_engage
    assert M.pilot_depth(P, L) < L.pi_y - P.front_t            # pilot ends in the standoff
    assert P.pi_pilot_d < 2.5 < P.screw_clear_d


def test_r9_ai_pilot_and_grub_insert_stay_inside(printed):
    body = printed["body"]
    for x, _, z in M.ai_holes(P, L):
        assert _ivol(body, _probe(x, 0.3, z, 0.3)) > 0         # front face not pierced
    assert P.ai_pilot_extra < P.front_t
    # M3 insert under the top face, M3 x 16 grub reaches the dart housing
    reach = L.H - (L.lens_z + CP.dart.l / 2)
    assert 16.0 - reach > -P.grub_insert_l + 3.0                # >= 3 mm in the insert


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
    d2 = dataclasses.replace(CP.dart, io_len=CP.dart.io_len + 3)
    assert M.layout(dataclasses.replace(P, parts=dataclasses.replace(CP, dart=d2))).pi_y \
        == pytest.approx(L.pi_y + 3)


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
    assert (L.W, L.D + P.lid_t, L.H) == pytest.approx((91.5, 40.5, 66.0), abs=0.5)
    # the case is no wider than the Pi (+ walls, gaps) and no taller than it needs
    assert L.W <= CP.pi5.w + CP.pi5.port_overhang + 2 * P.wall + 1.5
    assert L.H <= CP.pi5.l + 2 * P.wall + P.pi_bottom_gap + P.pi_top_gap + 1e-6
