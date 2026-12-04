"""Requirement-traced tests for sprite_noctua_shroud (IDs refer to REQUIREMENTS.md)."""
import dataclasses
import math

import pytest
from build123d import Align, Box, Cylinder, Pos, Rot

from tools.checks import (
    assert_fits_bed,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
)
from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("sprite_noctua_shroud")
P = M.Params()
HD = P.head
EPS = 0.02  # mm3, boolean noise

needs_step = pytest.mark.skipif(not M.HEAD.STEP_PATH.exists(), reason="third-party STEP file not present")


@pytest.fixture(scope="module")
def duct():
    return M.duct(P)


@pytest.fixture(scope="module")
def printed():
    return M.build(P)["duct"]


def _vol(shape) -> float:
    return 0.0 if shape is None else shape.volume


def _xcyl(d, x0, x1, y, z):
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


# ------------------------------------------------------------------ R1 fan interface
def test_r1_fan_seat(duct):
    b = duct.bounding_box()
    assert b.max.X == pytest.approx(P.x_seat)
    seat = duct & (Pos(P.x_seat - 0.05, P.fan_cy, P.fan_cz) * Box(0.1, 60, 60))
    sb = seat.bounding_box()
    assert (sb.size.Y, sb.size.Z) == pytest.approx((P.fan_size, P.fan_size), abs=0.01)
    assert (P.fan_hole_pitch, P.fan_size, P.fan_t) == (32.0, 40.0, 10.0)   # Noctua NF-A4x10
    for y, z in P.fan_holes():
        pin = _xcyl(P.fan_pilot_d - 0.2, P.x_seat - 9.5, P.x_seat, y, z)   # M3x20: 10 fan + 10 thread
        assert _vol(duct & pin) < EPS, "pilot hole blocked"
        ring = _xcyl(P.fan_pilot_d + 2 * P.min_wall, P.x_seat - 9.5, P.x_seat, y, z) - pin
        assert _vol(duct & ring) > 0.8 * ring.volume, "not enough material around the pilot"
    assert _vol(duct & _xcyl(P.fan_bore - 0.5, P.x_fan, P.x_seat, P.fan_cy, P.fan_cz)) < EPS
    assert _vol(duct & M.fan(P)) < EPS


# ------------------------------------------------------------- R2 heatsink interface
def test_r2_port_matches_the_heatsink_end(duct):
    h = HD.heatsink
    y0, y1, z0, z1 = P.port
    assert (y0, y1, z0) == (h.y0, h.y1, h.z0)
    assert h.z1 - z1 == pytest.approx(P.top_wall + P.top_gap)
    assert (z1 - z0) / (h.z1 - h.z0) > 0.9, "the neck's top wall covers more than 10 % of the fins"
    assert duct.bounding_box().min.X == pytest.approx(h.x1 + P.face_gap)
    air = Pos(P.x_hs, (y0 + y1) / 2, (z0 + z1) / 2) * Box(2 * (P.x_standoff - P.x_hs), y1 - y0 - 0.1, z1 - z0 - 0.1)
    assert _vol(duct & air) < EPS, "air path through the neck is blocked"
    # closed tube all round the port at the heatsink end
    ring = Pos(P.x_hs + 0.5, (y0 + y1) / 2, (z0 + z1) / 2) * (
        Box(0.4, y1 - y0 + 1.6, z1 - z0 + 1.6) - Box(0.4, y1 - y0 + 0.2, z1 - z0 + 0.2))
    assert _vol(duct & ring) == pytest.approx(ring.volume, rel=0.01)


def test_r2_port_is_wider_than_the_free_area_between_the_fins():
    y0, y1, z0, z1 = P.port
    assert (y1 - y0) * (z1 - z0) > 2 * HD.heatsink_free_area
    assert math.pi / 4 * P.fan_bore**2 > (y1 - y0) * (z1 - z0)


# ---------------------------------------------------------------------- R3 mounting
def test_r3_flange_sits_on_the_bracket_plate_under_the_two_upper_screws(duct):
    plate = HD.right_plate
    assert P.x_face - plate.x1 == pytest.approx(P.plate_gap)
    for y, z in HD.right_top_screws:
        assert _vol(duct & _xcyl(P.screw_clear_d - 0.1, P.x_hs, P.x_face + P.flange_t, y, z)) < EPS
        under_head = _xcyl(HD.screw_head_d, P.x_face, P.x_face + P.flange_t, y, z) - _xcyl(
            P.screw_clear_d, P.x_face, P.x_face + P.flange_t, y, z)
        assert _vol(duct & under_head) > 0.95 * under_head.volume, "nothing for the screw head to clamp"
        assert plate.y0 < y < plate.y1 and z < plate.z1
    assert P.flange_t >= 2.0
    assert P.flange_z[1] <= plate.z1 and P.flange_y0 >= plate.y0 and P.flange_y1 <= plate.y1


def test_r3_hex_key_reaches_the_mounting_screws_with_the_fan_on(duct):
    for y, z in HD.right_top_screws:
        tool = _xcyl(HD.screw_head_d + 0.6, P.x_face + P.flange_t, P.right_extent + 30, y, z)
        assert _vol(duct & tool) < EPS
        assert _vol(M.fan(P) & tool) < EPS


def test_r3_other_screw_heads_stay_in_place(duct):
    plate = HD.right_plate
    heads = list(HD.right_low_screws) + [HD.right_mid_screw]
    for y, z in heads:
        d = HD.screw_head_d + (3.0 if (y, z) == HD.right_mid_screw else 0.6)   # mid screw: +-1.5 mm
        head = _xcyl(d, plate.x1, plate.x1 + HD.screw_head_h + 0.5, y, z)
        assert _vol(duct & head) < EPS, f"duct collides with the screw head at {y, z}"


# -------------------------------------------------------------- R4 fits on the head
def test_r4_clear_of_the_simplified_head(duct):
    for name, body in M.HEAD.bodies(HD).items():
        assert _vol(duct & body) < EPS, f"duct collides with {name}"
        assert _vol(M.fan(P) & body) < EPS, f"fan collides with {name}"


@needs_step
def test_r4_clear_of_the_step_head(duct):
    for name, body in M.HEAD.step_parts(HD).items():
        assert _vol(duct & body) < EPS, f"duct collides with {name}"
        assert _vol(M.fan(P) & body) < EPS, f"fan collides with {name}"


def test_r5_envelope(duct):
    b = duct.bounding_box()
    fan_bottom = P.fan_cz - P.fan_size / 2
    assert min(b.min.Z, fan_bottom) >= 8.0 - 1e-4, "lowest point must stay well above the nozzle tip"
    assert max(b.max.Y, P.fan_cy + P.fan_size / 2) <= HD.pcb.y1 + 1e-4, "nothing behind the breakout board"
    assert b.max.Z <= HD.right_plate.z1 + 1e-4
    assert P.right_extent == pytest.approx(58.12, abs=0.01)   # documented cost in X travel


# -------------------------------------------------------------------- R6 printable
def test_r6_printable(printed):
    assert_valid_solid(printed)
    assert_single_body(printed)
    assert_watertight(printed)
    assert_fits_bed(printed)
    b = printed.bounding_box()
    assert b.min.Z == pytest.approx(0, abs=1e-6)
    assert bbox(printed)[2] == pytest.approx(P.x_seat - P.x_hs)
    assert min(P.wall, P.back_wall, P.top_wall, P.flange_t) >= P.min_wall >= 1.0


def test_r6_support_free(printed):
    m = to_trimesh(printed, tolerance=0.02, angular_tolerance=0.1)
    n, a, c = m.face_normals, m.area_faces, m.triangles_center
    limit = -math.sin(math.radians(P.max_overhang + 1.0))
    steep = (n[:, 2] < limit) & (c[:, 2] > 0.05)
    # allowed: the two shoulders under the mounting screw heads (rings bridged over a 6.5 mm bore)
    shoulders = 2 * math.pi / 4 * (P.screw_bore_d**2 - P.screw_clear_d**2)
    assert a[steep].sum() <= shoulders + 1.0, f"{a[steep].sum():.1f} mm2 of unsupported overhang"
    assert P.screw_bore_d <= 10.0   # bridge limit
    assert a[(n[:, 2] < -0.99) & (c[:, 2] < 0.05)].sum() > 300, "needs a real first layer"


# ------------------------------------------------------------------- R7 parametric
def test_r7_follows_the_head_parameters():
    hs = dataclasses.replace(HD.heatsink, z1=HD.heatsink.z1 + 1.0, y0=HD.heatsink.y0 - 1.0)
    q = dataclasses.replace(P, head=dataclasses.replace(HD, heatsink=hs))
    assert q.port[0] == P.port[0] - 1.0 and q.port[3] == P.port[3] + 1.0
    thick = dataclasses.replace(P, fan_t=20.0)   # NF-A4x20
    assert thick.right_extent == P.right_extent + 10.0
    assert M.duct(q).is_valid
