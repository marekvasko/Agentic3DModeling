"""Requirement-traced tests for sprite_noctua_shroud (IDs refer to REQUIREMENTS.md)."""
import dataclasses
import math
from itertools import pairwise

import pytest
from build123d import Align, Box, Cylinder, Pos, Rot, extrude

from models.sprite_printhead.surface import surface_x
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


def _slab(x, rect, rad, grow=0.0, t=0.2):
    y0, y1, z0, z1 = rect
    return extrude(M._rr(x - t / 2, (y0 - grow, y1 + grow, z0 - grow, z1 + grow), max(rad + grow, 0.05)), t)


# ------------------------------------------------------------------ R1 fan interface
def test_r1_fan_seat(duct):
    b = duct.bounding_box()
    assert b.max.X == pytest.approx(P.x_seat)
    seat = duct & (Pos(P.x_seat - 0.05, P.fan_cy, P.fan_cz) * Box(0.1, P.fan_size + 4, P.fan_size + 4))
    assert _vol(seat) > 0.1 * (P.fan_size**2 - math.pi / 4 * P.fan_bore**2) * 0.95, "no flat seat for the fan frame"
    assert (P.fan_hole_pitch, P.fan_size, P.fan_t) == (32.0, 40.0, 10.0)   # Noctua NF-A4x10
    assert _vol(duct & _xcyl(P.fan_bore - 0.5, P.x_fan, P.x_seat, P.fan_cy, P.fan_cz)) < EPS, "fan opening blocked"
    assert _vol(duct & M.fan(P)) < EPS


def test_r1_fan_screws_go_in_from_the_hot_end_side_and_only_bite_the_fan(duct):
    """User: Noctua's self-tapping screws tap into the fan. The duct has a thin flat plate
    with a free, countersunk hole, so the head's taper bears on the plate."""
    assert P.fan_screw_clear_d >= P.fan_frame_hole_d + 0.3, "the screw would cut into the duct first"
    assert P.fan_plate_t <= 2.0, "thin plate: the supplied screws must reach into the fan"
    assert P.fan_screw_head_d < P.fan_screw_cs_d
    half = math.radians(P.fan_screw_cs_angle / 2)
    cs_depth = (P.fan_screw_cs_d - P.fan_screw_clear_d) / 2 / math.tan(half)
    assert cs_depth < P.fan_plate_t, "countersink must not go through the plate"
    for y, z in P.fan_holes():
        free = _xcyl(P.fan_screw_clear_d - 0.05, P.x_plate - 1, P.x_seat + 1, y, z)
        assert _vol(duct & free) < EPS, "fan screw hole not free"
        # the cone: open at the surface to the countersink diameter, closing to the hole
        mouth = _xcyl(P.fan_screw_cs_d - 0.1, P.x_plate, P.x_plate + 0.05, y, z)
        assert _vol(duct & mouth) < EPS, "no countersink at the plate surface"
        x_mid = P.x_plate + cs_depth / 2
        d_mid = (P.fan_screw_cs_d + P.fan_screw_clear_d) / 2
        cone_wall = _xcyl(d_mid + 1.0, x_mid - 0.05, x_mid + 0.05, y, z) - _xcyl(d_mid + 0.2, x_mid - 0.05, x_mid + 0.05, y, z)
        assert _vol(duct & cone_wall) == pytest.approx(cone_wall.volume, rel=0.02), "countersink is not a cone in the plate"
        below = _xcyl(P.fan_screw_cs_d + 1.0, P.x_plate + cs_depth + 0.05, P.x_seat - 0.05, y, z) - _xcyl(
            P.fan_screw_clear_d + 0.05, P.x_plate, P.x_seat, y, z)
        assert _vol(duct & below) == pytest.approx(below.volume, rel=0.01), "plate under the cone is not solid"
        # flat plate round the hole, open on the hot-end side for head and screwdriver
        driver = _xcyl(P.fan_screw_cs_d + 0.2, P.x_c0 - 30, P.x_plate, y, z)
        assert _vol(duct & driver) < EPS, f"no access to the fan screw at {y, z}"
    corner = math.hypot(P.fan_hole_pitch / 2, P.fan_hole_pitch / 2)
    bore_reach = P.bore_r + (P.fan_bore / 2 - P.bore_r) * math.sqrt(2)
    assert corner - P.fan_screw_cs_d / 2 - bore_reach >= P.min_wall


# ------------------------------------------------------------- R2 heatsink interface
def test_r2_port_matches_the_heatsink_end(duct):
    h = HD.heatsink
    y0, y1, z0, z1 = P.port
    c = P.port_clear
    assert (y0, y1, z0) == pytest.approx((h.y0 - c, h.y1 + c, h.z0 - c))
    assert P.web_z - P.web_t / 2 > P.screws()[1].z + P.tube_od / 2
    assert h.z1 - z1 == pytest.approx(P.top_wall + P.top_gap)
    assert (z1 - h.z0) / (h.z1 - h.z0) > 0.9, "the neck's top wall covers more than 10 % of the fins"
    assert duct.bounding_box().min.X == pytest.approx(h.x1 + P.face_gap - P.cup_len)
    inside = _slab(P.x_hs + 1, P.port, P.port_r, grow=-0.1, t=2 * (P.x_c0 - P.x_hs) - 2)
    assert _vol(duct & inside) < EPS, "air path through the neck is blocked"
    ring = _slab(P.x_hs + 0.5, P.port, P.port_r, grow=P.min_wall) - _slab(P.x_hs + 0.5, P.port, P.port_r, grow=0.05)
    assert _vol(duct & ring) == pytest.approx(ring.volume, rel=0.01), "neck not closed all round"


def test_r2_floor_reaches_under_the_heatsink(duct):
    h = HD.heatsink
    y0, y1, z0, _ = P.port
    under = Pos(h.x1 - P.cup_len / 2 + P.face_gap / 2, (y0 + y1) / 2, z0 - P.wall / 2) * Box(
        P.cup_len - P.face_gap - 0.1, y1 - y0, P.wall - 0.1)
    assert _vol(duct & under) == pytest.approx(under.volume, rel=0.01)
    assert z0 < h.z0 and _vol(duct & h.solid()) < EPS


def test_r2_contraction_is_long_and_smooth():
    assert P.funnel_len >= 25.0, "user: a gentler taper than the first version (14.5 mm)"
    n = 200
    worst = 0.0
    for side in range(4):
        for outer in (False, True):
            v = [P.section(i / n, outer)[1][side] for i in range(n + 1)]
            dx = P.funnel_len / n
            slopes = [abs(b - a) / dx for a, b in pairwise(v)]
            worst = max(worst, max(slopes))
            assert slopes[0] < 0.02 and slopes[-1] < 0.02, "walls must meet neck and fan tangentially"
    assert math.degrees(math.atan(worst)) <= 36.0
    areas = [(r[1] - r[0]) * (r[3] - r[2]) for r in (P.section(i / 20, False)[1] for i in range(21))]
    assert all(b >= a for a, b in pairwise(areas)), "air path must narrow steadily towards the heatsink"


def test_r2_straight_section_before_the_contraction(duct):
    """User: breathing room for the fan before the taper."""
    assert P.plenum_len >= 8.0
    for x in (P.x_fan + 0.3, P.x_plate - 0.3):
        assert _vol(duct & _slab(x, P.bore4, P.bore_r, grow=-0.1)) < EPS
    straight = _slab((P.x_fan + P.x_seat) / 2, P.bore4, P.bore_r, grow=0.1, t=P.x_seat - P.x_fan - 0.2)
    ring = _slab((P.x_fan + P.x_seat) / 2, P.bore4, P.bore_r, grow=P.min_wall, t=P.x_seat - P.x_fan - 0.2) - straight
    assert _vol(duct & ring) == pytest.approx(ring.volume, rel=0.01), "straight section is not a closed tube"


@pytest.mark.parametrize("t", [0.2, 0.5, 0.8])
def test_r2_contraction_geometry_follows_the_profile(duct, t):
    x, inner, ri = P.section(t, outer=False)
    _, outer, ro = P.section(t, outer=True)
    assert _vol(duct & _slab(x, inner, ri, grow=-0.25)) < EPS, f"air path blocked at t={t}"
    wall = _slab(x, outer, ro, grow=-0.25) - _slab(x, inner, ri, grow=0.25)
    assert _vol(duct & wall) == pytest.approx(wall.volume, rel=0.01), f"wall missing at t={t}"


def test_r2_openings_larger_than_the_fins_free_area():
    y0, y1, z0, z1 = P.port
    port = (y1 - y0) * (z1 - z0)
    assert port > 2 * HD.heatsink_free_area
    assert math.pi / 4 * P.fan_bore**2 > 3 * port


# ---------------------------------------------------------------------- R3 mounting
def test_r3_uses_the_two_front_screws_reachable_past_the_fan():
    a, b = P.screws()
    assert (a.name, b.name) == ("motor_top_front", "sheet_front")   # user: motor's top-left edge / below
    for i, s in enumerate((a, b)):
        assert max(_positions(i)) + HD.screw_head_d / 2 < P.fan_cy - P.fan_size / 2, f"{s.name} is behind the fan"


def _positions(i):
    """Screw positions along mounting screw i's slot: both ends and the STEP position."""
    s, (a, b) = P.screws()[i], P.mount_slots[i]
    return sorted({s.y + a, s.y, s.y + b})


def test_r3_top_screw_is_adjustable_the_lower_one_locates():
    """User: the top tube sat in front of the motor's tapped hole; forcing it in dropped
    the duct ~5 mm (rotation about the lower screw: 5 mm x 25 / 36 = 3.5 mm)."""
    (a0, b0), (a1, b1) = P.mount_slots
    assert a0 <= -0.5 and b0 >= 3.5 + 2.5, "slot must cover the STEP position and 3.5 +- 2.5 mm back"
    assert (a1, b1) == (0.0, 0.0), "the lower screw stays round: it locates the duct in Y"


@pytest.mark.parametrize("i", [0, 1])
def test_r3_thin_floor_under_each_screw_head(duct, i):
    s = P.screws()[i]
    x0 = s.seat_x + P.seat_gap
    assert P.membrane_t <= 3 * P.layer_h + 1e-9, "user: 2-3 layers"
    assert P.membrane_t + P.seat_gap <= 0.7, "the stock screw must still reach its thread"
    assert _vol(duct & M._slot(P, x0 - 1, i, P.screw_clear_d - 0.05, P.membrane_t + 1)) < EPS, "hole/slot blocked"
    for y in _positions(i):
        floor = _xcyl(HD.screw_head_d, x0, x0 + P.membrane_t, y, s.z) - M._slot(
            P, x0 - 1, i, P.screw_clear_d, P.membrane_t + 2)
        assert _vol(duct & floor) == pytest.approx(floor.volume, rel=0.01), f"no floor under the head at Y={y}"
        assert _vol(duct & _xcyl(HD.screw_head_d + 0.6, x0 - 1, x0, y, s.z)) < EPS, "nothing between floor and seat"
        head = _xcyl(HD.screw_head_d + 0.6, x0 + P.membrane_t, x0 + P.membrane_t + HD.screw_head_h, y, s.z)
        assert _vol(duct & head) < EPS, f"no room for the head at Y={y}"


@pytest.mark.parametrize("i", [0, 1])
def test_r3_hex_key_reaches_each_screw_with_the_fan_on(duct, i):
    s = P.screws()[i]
    x0 = s.seat_x + P.seat_gap + P.membrane_t
    for y in _positions(i):
        key = _xcyl(HD.screw_head_d, x0, P.right_extent + 40, y, s.z)
        assert _vol(duct & key) < EPS, f"key blocked at Y={y}"
        assert _vol(M.fan(P) & key) < EPS


def test_r3_other_screw_heads_stay_in_place(duct):
    for s in HD.right_screws:
        if s.name in P.mount_screws:
            continue
        clear = 1.5 if not s.checked else 0.4   # photo-only positions +-1.5; else >= 0.4 all round
        head = s.head(HD.screw_head_d, HD.screw_head_h, clear)
        assert _vol(duct & head) < EPS, f"duct collides with the head of {s.name}"
        assert _vol(M.fan(P) & head) < EPS


# -------------------------------------------------------------- R4 fits on the head
def test_r4_clear_of_the_simplified_head(duct):
    for name, body in M.HEAD.bodies(HD).items():
        if name.startswith("stock_blower"):
            continue                       # removed by the user
        assert _vol(duct & body) < EPS, f"duct collides with {name}"
        assert _vol(M.fan(P) & body) < EPS, f"fan collides with {name}"


@needs_step
def test_r4_clear_of_the_step_head(duct):
    for name, body in M.HEAD.step_parts(HD).items():
        if name == "30mm_fan_ASM":
            continue                       # removed by the user
        assert _vol(duct & body) < EPS, f"duct collides with {name}"
        assert _vol(M.fan(P) & body) < EPS, f"fan collides with {name}"


@needs_step
def test_r4_floors_and_neck_land_on_the_step_surfaces():
    """The two floors lie on their seat faces, the neck end stops just short of the
    flat face round the heatsink end (STEP ray cast)."""
    import numpy as np

    for s in P.screws():
        ang = np.radians(np.arange(0, 360, 30))
        ring = np.c_[s.y + 2.4 * np.cos(ang), s.z + 2.4 * np.sin(ang)]
        x = surface_x(ring, HD)
        assert (np.abs(x - s.seat_x) < 0.15).sum() >= 7
        assert (x < s.seat_x + P.seat_gap).all()
    # The neck end never touches the head. Its front wall lies on the flat face in front of
    # the heatsink end (flat from Z 27 up; below that the face is chamfered and leaves a
    # wedge of < 1 mm2 open). Behind the heatsink a 1 mm slot runs to the left side: an
    # extra channel, not a leak, so the back wall only has to clear it.
    oy0, py0 = P.neck_outer[0], P.port[0]
    front = [(y, z) for y in np.linspace(oy0 + 0.2, py0 - 0.2, 4) for z in np.linspace(27.0, 35.0, 9)]
    x = surface_x(front, HD)
    assert (P.x_hs - x).max() < 0.25 and (x < P.x_hs).all(), f"front wall gap {(P.x_hs - x).max():.2f} mm"
    y0, y1, z0, z1 = P.neck_outer
    rim = [(y, z) for y in np.linspace(y0 + 0.1, y1 - 0.1, 30) for z in np.linspace(z0 + 0.1, z1 - 0.1, 30)]
    assert (surface_x(rim, HD) < P.x_hs).all(), "neck end collides with the head"


def test_r5_envelope(duct):
    b = duct.bounding_box()
    assert min(b.min.Z, P.fan_cz - P.fan_size / 2) >= P.bed_clear, "user: clearance above the nozzle tip"
    assert max(b.max.Y, P.fan_cy + P.fan_size / 2) <= HD.pcb.y1 + 1e-4, "nothing behind the breakout board"
    assert b.max.Z <= HD.right_plate.z1 + 1e-4
    assert P.x_in == pytest.approx(76.62, abs=0.01)   # fan's intake face
    assert P.right_extent == pytest.approx(89.37, abs=0.01)   # with the intake: documented cost in X travel


# -------------------------------------------------------------------- R6 printable
def test_r6_printable(printed):
    assert_valid_solid(printed)
    assert_single_body(printed)
    assert_watertight(printed)
    assert_fits_bed(printed)
    assert printed.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    assert bbox(printed)[2] == pytest.approx(P.x_seat - P.x_hs + P.cup_len)
    assert min(P.wall, P.back_wall, P.top_wall, P.funnel_wall, P.tube_wall) >= P.min_wall >= 1.0


def test_r6_support_free(printed):
    """Every face steeper than 45 deg (print orientation) is one of the two screw floors,
    which are bridged across their 1.55 mm wide rings."""
    import numpy as np

    m = to_trimesh(printed, tolerance=0.02, angular_tolerance=0.1)
    n, c = m.face_normals, m.triangles_center
    steep = (n[:, 2] < -math.sin(math.radians(P.max_overhang + 1.0))) & (c[:, 2] > 0.05)
    # print -> head frame (inverse of to_print)
    xh, yh, zh = P.x_seat - c[steep, 2], c[steep, 1] + P.fan_cy, c[steep, 0] + P.fan_cz
    on_floor = np.zeros(steep.sum(), bool)
    for i, s in enumerate(P.screws()):
        yc, c2c = P.slot(i)
        r = np.hypot(np.clip(np.abs(yh - yc) - c2c / 2, 0, None), zh - s.z)   # distance to the slot's axis
        x_floor = s.seat_x + P.seat_gap + P.membrane_t
        on_floor |= (np.abs(xh - x_floor) < 0.05) & (r > P.screw_clear_d / 2 - 0.1) & (r < P.screw_bore_d / 2 + 0.1)
    stray = np.c_[xh, yh, zh][~on_floor].round(1)
    assert on_floor.all(), f"{len(stray)} overhanging faces outside the screw floors, e.g. {stray[:5].tolist()}"
    assert (P.screw_bore_d - P.screw_clear_d) / 2 < 10.0          # bridge limit
    assert m.area_faces[(n[:, 2] < -0.99) & (c[:, 2] < 0.05)].sum() > 300, "needs a real first layer"


# ------------------------------------------------------------------- R7 parametric
def test_r7_follows_the_parameters():
    hs = dataclasses.replace(HD.heatsink, z1=HD.heatsink.z1 + 1.0, y0=HD.heatsink.y0 - 1.0)
    q = dataclasses.replace(P, head=dataclasses.replace(HD, heatsink=hs))
    assert q.port[0] == P.port[0] - 1.0 and q.port[3] == P.port[3] + 1.0
    longer = dataclasses.replace(P, funnel_len=32.0)
    assert longer.right_extent == pytest.approx(P.right_extent + 6.0)
    assert dataclasses.replace(P, fan_t=20.0).right_extent == pytest.approx(P.right_extent + 10.0)   # NF-A4x20
    assert M.duct(q).is_valid and M.duct(longer).is_valid


def test_r7_overshoot_and_overlap_do_not_change_the_solid(duct):
    """AGENTS.md 3a rule 6."""
    other = M.duct(dataclasses.replace(P, cut_overshoot=2.5, fuse_overlap=0.03))
    assert other.volume == pytest.approx(duct.volume, rel=1e-4)
    assert len(other.solids()) == 1


# --------------------------------------------------------------------- R10 intake
@pytest.fixture(scope="module")
def intake():
    return M.intake(P)


def test_r10_intake_holds_the_fan(intake):
    """The fan sits in the intake's sleeve, held by crush ribs; no screws, no contact
    with the duct."""
    interference = P.intake_rib_h - P.intake_fit
    assert 0 < interference <= 0.15
    on_y, on_z = M.rib_locations(P)
    kept = len(on_y) + len(on_z)
    assert kept == 8, "two ribs on each wall, none in the cable notch"
    ribs = kept * P.intake_rib_w * interference * (P.x_in - P.x_seat - P.intake_gap - P.intake_rib_lead)
    assert _vol(intake & M.fan(P)) == pytest.approx(ribs, rel=0.25), "only the ribs may touch the fan"
    assert P.x_in - (P.x_seat + P.intake_gap) >= 0.95 * P.fan_t, "sleeve must cover the fan"
    assert _vol(intake & M.duct(P)) < EPS and P.intake_gap > 0
    # face ring on the fan's intake face: solid between the throat and the fan's outline
    x = P.x_in + P.intake_face_t / 2
    ring = (Pos(x, P.fan_cy, P.fan_cz) * Box(0.2, P.fan_size - 1, P.fan_size - 1)) - _xcyl(
        P.intake_throat_d + 0.2, x - 0.1, x + 0.1, P.fan_cy, P.fan_cz)
    assert _vol(intake & ring) == pytest.approx(ring.volume, rel=0.01)


def test_r10_intake_lets_the_fan_cable_out_at_the_top(intake):
    """User: the cable comes out of the top of the fan; the notch only by the screw hole
    nearest the gantry, about 1 cm, no more."""
    assert P.intake_cable_w <= 10.0
    top = P.fan_cz + P.fan_size / 2
    y_back = P.fan_cy + P.fan_size / 2 + P.intake_fit
    gap = Pos((P.x_seat + P.x_in) / 2, y_back - P.intake_cable_w / 2, top + 3) * Box(
        P.x_in - P.x_seat - 0.1, P.intake_cable_w - 0.2, 8)
    assert _vol(intake & gap) < EPS, "the top wall must be open over the notch, from the rim"
    screw_y = max(y for y, _ in P.fan_holes())
    assert y_back - P.intake_cable_w < screw_y < y_back, "notch beside the back top screw hole"
    rest = Pos((P.x_seat + P.x_in) / 2 + 1, P.fan_cy - 5, top + P.intake_fit + P.intake_wall / 2) * Box(
        P.x_in - P.x_seat - 3, 20, P.intake_wall - 0.4)
    assert _vol(intake & rest) == pytest.approx(rest.volume, rel=0.01), "the rest of the top wall stays"
    _, on_z = M.rib_locations(P)
    assert all(not (z > P.fan_cz and abs(y - (y_back - P.intake_cable_w / 2)) < (P.intake_cable_w + P.intake_rib_w) / 2)
               for y, z in on_z), "a rib falls in the notch"


def test_r10_intake_straight_inlet_and_bell(intake):
    """User: a hood that widens the area the fan draws from and straightens the flow."""
    assert P.intake_throat_d >= P.fan_bore
    assert P.intake_straight >= 4.0 and P.intake_lip >= 3.0
    path = _xcyl(P.intake_throat_d - 0.2, P.x_in - 1, P.x_far + 1, P.fan_cy, P.fan_cz)
    assert _vol(intake & path) < EPS, "air path through the intake is blocked"
    for x in (P.x_in + P.intake_face_t + 0.3, P.x_bell - 0.3):     # straight: constant bore
        wall = _xcyl(P.intake_throat_d + 2 * P.min_wall, x - 0.1, x + 0.1, P.fan_cy, P.fan_cz) - _xcyl(
            P.intake_throat_d + 0.2, x - 0.1, x + 0.1, P.fan_cy, P.fan_cz)
        assert _vol(intake & wall) == pytest.approx(wall.volume, rel=0.01)
    n = 200
    r = [P.bell_r(i / n) for i in range(n + 1)]
    slopes = [(b - a) / (P.bell_len / n) for a, b in pairwise(r)]
    assert slopes[0] < 0.02, "bell must leave the straight inlet tangentially"
    assert max(slopes) <= math.tan(math.radians(P.intake_bell_angle)) + 1e-6
    assert P.intake_bell_angle <= P.max_overhang
    assert P.bell_r(1.0) == pytest.approx(P.intake_throat_d / 2 + P.intake_lip)


def test_r10_intake_printable():
    part = M.build(P)["intake"]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)
    assert part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    m = to_trimesh(part, tolerance=0.02, angular_tolerance=0.1)
    n, a, c = m.face_normals, m.area_faces, m.triangles_center
    steep = (n[:, 2] < -math.sin(math.radians(P.max_overhang + 1.0))) & (c[:, 2] > 0.05)
    assert a[steep].sum() < 0.5, f"{a[steep].sum():.1f} mm2 of overhang"
    assert min(P.intake_wall, P.intake_rim_wall, P.intake_face_t) >= P.min_wall


def test_r10_intake_envelope(intake):
    b = intake.bounding_box()
    assert b.min.Z >= P.bed_clear, "user: clearance above the nozzle tip"
    assert b.max.Y <= 17.0, "nothing behind the front face of the X carriage plate"
    assert b.max.X == pytest.approx(P.right_extent)
    for name, body in M.HEAD.bodies(HD).items():
        assert _vol(intake & body) < EPS, f"intake collides with {name}"


def test_r5_nothing_reaches_down_to_the_nozzle_tip(duct, intake):
    """User: nothing may go past the nozzle tip towards the bed, with some clearance. The
    tip is Z = 0; every new part stays bed_clear above it, and the stock parts left on the
    head (heater block, part-cooling duct) are not lowered."""
    assert P.bed_clear >= 5.0
    lowest = {"duct": duct.bounding_box().min.Z, "intake": intake.bounding_box().min.Z,
              "fan": M.fan(P).bounding_box().min.Z}
    assert all(z >= P.bed_clear for z in lowest.values()), lowest
    assert HD.nozzle.z0 == 0 and min(b.z0 for b in HD.boxes().values()) >= 0
