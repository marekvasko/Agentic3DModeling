"""Requirement-traced tests for sprite_noctua_housing (IDs refer to REQUIREMENTS.md).

Tests marked ``needs_step`` use the third-party STEP file of the head and are skipped
when it is absent (CI); the others run against the simplified head of sprite_printhead
plus this model's keep-outs.
"""
import dataclasses
import math

import pytest
from build123d import Align, Box, Cylinder, Pos, Rot

from tools.checks import (
    assert_fits_bed,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
)
from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("sprite_noctua_housing")
P = M.Params()
HD = P.head
EPS = 0.02  # mm3, boolean noise

needs_step = pytest.mark.skipif(not M.HEAD.STEP_PATH.exists(), reason="third-party STEP file not present")


@pytest.fixture(scope="module")
def parts():
    return {name: make(P) for name, make in M.PARTS.items()}


@pytest.fixture(scope="module")
def printed():
    return M.build(P)


@pytest.fixture(scope="module")
def fan():
    return M.fan(P)


@pytest.fixture(scope="module")
def step():
    return M.step_head(P)


def _vol(shape) -> float:
    return 0.0 if shape is None else shape.volume


def _box(x0, x1, y0, y1, z0, z1):
    return Pos(x0, y0, z0) * Box(x1 - x0, y1 - y0, z1 - z0, align=(Align.MIN,) * 3)


def _xcyl(d, x0, x1, y, z):
    return Pos(x0, y, z) * Rot(0, 90, 0) * Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _ycyl(d, y0, y1, x, z):
    return Pos(x, y0, z) * Rot(-90, 0, 0) * Cylinder(d / 2, y1 - y0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _zcyl(d, z0, z1, x, y):
    return Pos(x, y, z0) * Cylinder(d / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))


def _open(part, cutter) -> bool:
    return _vol(part & cutter) < EPS


def _filled(part, region, frac=0.95) -> bool:
    return _vol(part & region) >= frac * region.volume


# ------------------------------------------------------------- R1 covers the board
def test_r1_back_plate_covers_the_board(parts):
    plate, pcb = parts["back_plate"], HD.pcb
    y1 = P.plate_y[1]
    assert y1 == pytest.approx(pcb.y0) and P.plate_x0 < pcb.x0 and P.plate_x1 >= pcb.x1
    face = _box(pcb.x0, pcb.x1, y1 - 0.1, y1, pcb.z0, pcb.z1)
    covered = _vol(plate & face) / face.volume
    assert covered > 0.80, f"only {covered:.0%} of the board's front face is covered"
    # where the back plate is notched for the fan plate, the fan plate covers the board
    strip = _box(pcb.x0, P.x_seat + P.side_t, P.duct_back - 0.1, P.duct_back, pcb.z0, P.bypass_z1 - 1)
    assert _filled(parts["fan_duct"], strip, 0.99)
    # the pins of the top connectors sit in V-grooves with a closed front
    assert _open(plate, M.keepouts(P)["pcb_pins"])
    gx0, gx1 = P.groove_x
    for z in P.pin_rows:
        front = _box(gx0, gx1, P.lip_y0, y1 - P.groove_h - 0.01, z - 0.5, z + 0.5)
        assert _filled(plate, front, 0.99), "groove open to the front"
    assert y1 - P.groove_h - P.lip_y0 >= P.min_wall


# ------------------------------------------------- R2 fixed where the stock housing is
def test_r2_stock_interfaces(parts):
    plate = parts["back_plate"]
    y0, y1 = P.plate_y
    assert (y0, y1) == pytest.approx((8.2, 11.0)) and P.plate_t == pytest.approx(2.8)
    for x, z in P.pcb_screws:   # the board's two screws: pilots with material around
        assert _open(plate, _ycyl(P.pcb_pilot_d - 0.1, P.boss_y0, y1, x, z))
        ring = _ycyl(P.pcb_pilot_d + 2 * P.min_wall, P.boss_y0, y1, x, z) - _ycyl(
            P.pcb_pilot_d, P.boss_y0, y1, x, z)
        assert _filled(plate, ring, 0.9)
        assert y1 - P.boss_y0 >= 3.5, "short thread for the board screws"
    for x, z in P.bracket_screws:   # the bracket's back screws cut their thread here (A2)
        assert _open(plate, _ycyl(P.bracket_pilot_d - 0.1, P.boss_y0, y1, x, z))
        ring = _ycyl(P.bracket_pilot_d + 2 * P.min_wall, P.boss_y0, y1, x, z) - _ycyl(
            P.bracket_pilot_d, P.boss_y0, y1, x, z)
        assert _filled(plate, ring, 0.9)
        assert y0 - P.boss_y0 > 0 and P.boss_y0 >= HD.gearbox.y1 + P.part_gap
    ty, tz = P.tab_screw   # the tab under the side-plate screw: clearance + material for the head
    assert _open(plate, _xcyl(P.snug_d - 0.1, P.plate_x1, P.tab_x1, ty, tz))
    under_head = _xcyl(HD.screw_head_d, P.plate_x1 + 0.1, P.tab_x1, ty, tz) - _xcyl(
        P.snug_d, P.plate_x1, P.tab_x1, ty, tz)
    assert _filled(plate, under_head, 0.85)   # the teardrop's point takes ~10 %


@needs_step
def test_r2_stock_interfaces_match_the_step_housing():
    stock = M.stock_housing(P)
    y0, y1 = P.plate_y
    assert _filled(stock, _box(-20, -19, y0 + 0.05, y1 - 0.05, 40, 41), 0.99)   # stock plate there
    assert _open(stock, _box(-20, -19, y1 + 0.05, y1 + 0.5, 40, 41))
    assert _open(stock, _box(-20, -19, y0 - 0.5, y0 - 0.05, 40, 41))
    for x, z in P.pcb_screws:   # a hole with material round it
        assert _open(stock, _ycyl(1.5, y0, y1, x, z)), "stock has no board screw there"
        assert _filled(stock, _ycyl(5.0, y0 + 0.1, y1 - 0.1, x, z) - _ycyl(3.0, y0, y1, x, z), 0.9)
    assert _open(stock, _xcyl(2.5, P.plate_x1 + 0.1, P.tab_x1 - 0.1, *P.tab_screw))
    assert _filled(stock, _xcyl(6.5, P.plate_x1 + 0.1, P.tab_x1 - 0.1, *P.tab_screw)
                   - _xcyl(3.2, P.plate_x1, P.tab_x1, *P.tab_screw), 0.9)
    zt = HD.probe.z1
    for x, y in P.probe_holes:
        assert _open(stock, _zcyl(2.0, zt, zt + P.platform_t, x, y)), "stock has no probe hole there"
        assert _filled(stock, _zcyl(5.0, zt + 0.1, zt + P.platform_t - 0.1, x, y)
                       - _zcyl(3.0, zt, zt + P.platform_t, x, y), 0.9)


@needs_step
def test_r2_bracket_screws_thread_into_the_housing(step):
    """Evidence for A2: on the bracket's back-screw axes the stock plate is solid and no
    gearbox part has a hole the screws could pass into."""
    stock = M.stock_housing(P)
    y0, y1 = P.plate_y
    gearbox = step["Extruer_gearbox_cover"] + step["Extruer_gearbox_mainframe"]
    for x, z in P.bracket_screws:
        assert _filled(stock, _ycyl(2.0, y0 + 0.1, y1 - 0.1, x, z), 0.99)
        assert not _open(gearbox, _ycyl(2.0, 0.0, HD.gearbox.y1, x, z)), "a hole through the gearbox"


# ----------------------------------------------------- R3 removable, screws reachable
def _obstacles(parts, fan, extra=()):
    out = dict(M.head_bodies(P)) | {"ref_fan": fan}
    return out | {k: parts[k] for k in extra}


def test_r3_module_screws_reachable_from_the_left(parts, fan):
    """Hex key along +X from the left onto the two module screws, with everything fitted."""
    obstacles = _obstacles(parts, fan, ("back_plate", "fan_duct", "probe_mount"))
    for z in P.post_screw_zs:
        key = _xcyl(HD.screw_head_d + 0.6, P.x_seat - 60, P.x_seat - 0.01, P.post_screw_y, z)
        for name, body in obstacles.items():
            assert _open(body, key), f"{name} blocks the module screw at Z {z}"


def test_r3_probe_mount_screws_reachable_from_the_front(parts, fan):
    y_head = P.y_front - P.mate_gap - P.mount_t
    obstacles = _obstacles(parts, fan, ("back_plate", "fan_duct", "probe_mount"))
    for z in P.mount_screw_zs:
        key = _ycyl(HD.screw_head_d + 0.6, y_head - 80, y_head - 0.01, P.mount_screw_x, z)
        for name, body in obstacles.items():
            assert _open(body, key), f"{name} blocks the probe-mount screw at Z {z}"


def test_r3_parts_come_off_without_touching_the_head(parts, fan):
    """Probe mount (with the probe) slides forward, the fan module (with the fan) left."""
    head = M.head_bodies(P)
    still = {k: v for k, v in head.items() if k != "probe"} | {"back_plate": parts["back_plate"]}
    mount = parts["probe_mount"] + HD.probe.solid()
    module = parts["fan_duct"] + fan
    for d in (2, 6, 12, 20, 30, 45):
        for name, body in still.items():
            assert _open(body, Pos(0, -d, 0) * mount), f"probe mount hits {name} {d} mm forward"
        for name, body in still.items():
            assert _open(body, Pos(-d, 0, 0) * module), f"fan module hits {name} {d} mm left"


# ----------------------------------------------------------------- R4 fan interface
def test_r4_fan_seat(parts, fan):
    duct = parts["fan_duct"]
    assert P.x_intake == pytest.approx(HD.probe.x0), "fan wider than the CR-Touch"
    assert duct.bounding_box().min.X == pytest.approx(P.x_seat)
    assert (P.fan_hole_pitch, P.fan_size, P.fan_t) == (32.0, 40.0, 10.0)   # NF-A4x10
    # the frame rests on the seat all round the opening except the rear-top corner
    frame = _box(P.x_seat, P.x_seat + 0.1, P.y_front, P.y_front + P.fan_size,
                 P.fan_cz - P.fan_size / 2, P.fan_cz + P.fan_size / 2)
    seat = _vol(duct & frame) / _vol(frame - _xcyl(P.fan_bore, P.x_seat - 1, P.x_seat + 1, P.fan_cy, P.fan_cz))
    assert seat > 0.6, f"fan frame rests on only {seat:.0%} of its face"
    assert len(P.fan_holes()) >= 3
    for y, z in P.fan_holes():
        x1 = P.x_seat + P.fan_pilot_depth
        assert _open(duct, _xcyl(P.fan_pilot_d - 0.1, P.x_seat, x1 - 0.1, y, z)), "pilot blocked"
        ring = _xcyl(P.fan_pilot_d + 2 * P.min_wall, P.x_seat, x1, y, z) - _xcyl(P.fan_pilot_d, P.x_seat, x1, y, z)
        assert _filled(duct, ring, 0.8), f"too little material around the fan pilot at {y, z}"
    assert P.fan_pilot_depth >= 16 - P.fan_t + 1, "M3 x 16 needs 6 mm of thread + 1 mm spare"
    assert _open(duct, fan)


def test_r4_no_air_bypasses_the_duct(parts):
    """Every part of the fan's opening either opens into the duct or is closed by the seat."""
    disk = Pos(P.x_seat, P.fan_cy, P.fan_cz) * Rot(0, 90, 0) * Cylinder(
        P.fan_bore / 2, 0.05, align=(Align.CENTER, Align.CENTER, Align.MIN))
    duct, air = parts["fan_duct"], M.air(P)
    seat = _vol(duct & disk) / 0.05
    into_duct = _vol(air & disk) / 0.05
    bypass = disk.volume / 0.05 - seat - into_duct
    # the sliver of the bore beyond Y 10.8 (~4 mm2, 0.3 %) faces the board's edge, which
    # the fan plate cannot reach past
    assert bypass < 5.0, f"{bypass:.1f} mm2 of the fan opening bypasses the duct"


def test_r4_fan_blows_into_the_duct():
    """Share of the fan's swept circle that opens into the duct (the rest is the seat)."""
    from build123d import Circle, Plane, RectangleRounded, Sketch

    circle = Plane.YZ * Pos(P.fan_cy, P.fan_cz) * Circle(P.fan_bore / 2)
    y0, y1, z0, z1 = P.inlet
    inlet = Plane.YZ * Pos((y0 + y1) / 2, (z0 + z1) / 2) * RectangleRounded(y1 - y0, z1 - z0, P.open_r)
    share = (Sketch() + circle & inlet).area / circle.area
    assert share > 0.8, f"only {share:.0%} of the fan opens into the duct"


# ---------------------------------------------------------------------- R5 the duct
def test_r5_port_is_the_heatsink_inlet_face(parts):
    duct, hs = parts["fan_duct"], HD.heatsink
    y0, y1, z0, z1 = P.port
    assert (y0, z0, z1) == (hs.y0, hs.z0, hs.z1)
    assert (y1 - y0) * (z1 - z0) / ((hs.y1 - hs.y0) * (hs.z1 - hs.z0)) > 0.95
    assert duct.bounding_box().max.X == pytest.approx(hs.x0 - P.face_gap)
    assert P.face_gap <= 0.5
    # closed tube all round the port at the mouth
    ring = _box(P.x_mouth - 0.06, P.x_mouth - 0.01, y0 - P.wall + 0.1, y1 + P.wall - 0.1,
                z0 - P.wall + 0.1, z1 + P.wall - 0.1) - _box(P.x_mouth - 1, P.x_mouth, y0 - 0.1, y1 + 0.1,
                                                             z0 - 0.1, z1 + 0.1)
    assert _filled(duct, ring, 0.9)   # rounded outer corners (r = wall + mouth_r)


def test_r5_air_path_free_and_never_narrower_than_the_port(parts):
    duct = parts["fan_duct"]
    air = M.air(P)
    inner = air & _box(P.x_seat, P.x_mouth, -60, 60, -10, 100)
    assert _vol(duct & inner) < 0.5, "the module intrudes into its own air path"
    y0, y1, z0, z1 = P.port
    port = (y1 - y0) * (z1 - z0)
    assert port > 2 * HD.heatsink_free_area
    areas = []
    for t in (0.02, 0.25, 0.5, 0.75, 0.98):
        x = P.x_seat + t * P.length
        areas.append(_vol(air & _box(x, x + 0.1, -60, 60, -10, 100)) / 0.1)
    assert all(a >= 0.98 * port for a in areas)
    assert areas == sorted(areas, reverse=True), "the duct must only converge"


def test_r5_wall_thickness_normal_to_the_walls(parts):
    """The sloping walls are `wall` thick measured normal to the wall, not only in section."""
    duct = parts["fan_duct"]
    x = P.x_seat + P.length / 2
    iy0, _, iz0, iz1 = P.inlet
    py0, _, pz0, pz1 = P.port
    probes = {   # (rod through the wall at mid-length, slope of that wall)
        "front": (_box(x - 0.025, x + 0.025, -40, -5, P.fan_cz - 0.025, P.fan_cz + 0.025), iy0 - py0),
        "bottom": (_box(x - 0.025, x + 0.025, -3.025, -2.975, 0, P.fan_cz), iz0 - pz0),
        "top": (_box(x - 0.025, x + 0.025, -3.025, -2.975, P.fan_cz, 60), iz1 - pz1),
    }
    for name, (rod, d) in probes.items():
        piece = duct & rod
        b = piece.solids()[0].bounding_box() if name != "top" else min(
            piece.solids(), key=lambda s: s.bounding_box().min.Z).bounding_box()
        section = b.size.Y if name == "front" else b.size.Z
        normal = section * math.cos(math.atan2(abs(d), P.length))
        assert normal >= P.wall - 0.02, f"{name} wall {normal:.2f} mm normal to the wall"


def test_r5_short_straight_and_gentle():
    """No turn: a straight loft along X; every wall converges at <= 45 deg (also printable)."""
    assert P.length <= 15.0
    iy0, iy1, iz0, iz1 = P.inlet
    py0, py1, pz0, pz1 = P.port
    for a, b in ((iy0, py0), (iy1, py1), (iz0, pz0), (iz1, pz1)):
        angle = math.degrees(math.atan2(abs(a - b), P.length))
        assert angle <= P.max_overhang - 1.0, f"wall converges at {angle:.1f} deg"


# ------------------------------------------------------------- R6 the CR-Touch holder
def test_r6_probe_in_the_stock_position(parts):
    mount = parts["probe_mount"]
    zt = HD.probe.z1
    b = mount.bounding_box()
    assert b.min.Z == pytest.approx(zt + P.mate_gap), "platform underside must sit on the probe's top face"
    assert P.mate_gap <= 0.1   # probe height vs stock: re-check the Z offset (README)
    (x0, ya), (x1, yb) = P.probe_holes
    assert x0 == x1 and abs(yb - ya) == pytest.approx(18.0)   # CR-Touch: 18 mm apart
    cx, cy = HD.probe.centre[:2]
    # the pilots are the stock holes (STEP check in R2), so the offsets stay as they are
    for x, y in P.probe_holes:
        top = zt + P.platform_t + P.probe_boss_h
        assert top - zt >= 6.0, "less than 6 mm of thread for the probe screws"
        assert _open(mount, _zcyl(P.probe_pilot_d - 0.1, zt, top - 0.01, x, y))
        assert _open(mount, _zcyl(P.probe_pilot_d - 0.1, top, top + 30, x, y)), "screw tip runs into material"
        ring = _zcyl(P.probe_pilot_d + 2 * P.min_wall, zt, top, x, y) - _zcyl(P.probe_pilot_d, zt, top, x, y)
        assert _filled(mount, ring, 0.9)
    # the connector on top of the probe (assumed at its centre) stays reachable
    assert _open(mount, _zcyl(6.0, zt, zt + 20, cx, cy))


# -------------------------------------------------------------------- R7 cable paths
def _screw_heads():
    """The module screws' heads on the outside of the fan plate."""
    return [_xcyl(HD.screw_head_d, P.x_seat - HD.screw_head_h, P.x_seat, P.post_screw_y, z)
            for z in P.post_screw_zs]


def _route_clear(parts, fan, route):
    bodies = dict(M.head_bodies(P)) | {"ref_fan": fan} | parts
    bodies |= {f"screw head {i}": h for i, h in enumerate(_screw_heads())}
    for seg in route:
        for name, body in bodies.items():
            assert _open(body, seg), f"cable route blocked by {name} at {seg.bounding_box()}"


def test_r7_probe_cable_route(parts, fan):
    """Probe top -> notch -> over the platform -> front-wall notch -> box -> exit slot."""
    cx, cy = HD.probe.centre[:2]
    zt = HD.probe.z1
    xr = (P.probe_cable_x0 + 0.3, P.x_mouth - 0.3)   # 3 mm wide lane through the notches
    route = [
        _zcyl(4.0, zt, 48.0, cx, cy),                                           # up from the probe
        _box(cx - 2, xr[1], cy - 2, cy + 2, 46.0, 49.0),                        # right, above the platform
        _box(xr[0], xr[1], cy - 2, -15.0, 46.0, 49.0),                          # back, into the box
        _box(-28.0, xr[1], -18.0, -15.0, 46.0, 49.0),                           # left, under the heads
        _box(-28.0, -25.0, -18.0, P.exit_slot[0] + 3, 46.0, 63.5),              # up, back
        *_exit_route(),
    ]
    _route_clear(parts, fan, route)


def _exit_route():
    """From inside the box out of the top-left corner, back outside the fan plate, up."""
    ey0, ey1, ez0, ex1 = P.exit_slot
    xo = (P.x_seat - 4.0, P.x_seat - 0.2)   # lane outside the fan plate
    return [
        _box(P.x_seat - 2, ex1 - 0.5, ey0 + 0.5, ey1 - 0.5, ez0 + 1.5, P.box_top + 0.5),   # out, left
        _box(*xo, ey0 + 0.5, P.plate_y[1] + 2, P.box_top - 2.0, P.box_top + 0.5),          # back
        _box(*xo, P.plate_y[1] - 2, P.plate_y[1] + 2, P.box_top - 2.0, 76.0),              # up
    ]


def test_r7_fan_cable_route(parts, fan):
    """Fan top -> slot in the fan plate -> box -> exit slot."""
    sy0, sy1, sz0, sz1 = P.fan_cable_slot
    ym = (sy0 + sy1) / 2
    route = [
        _box(P.x_intake + 1, P.x_seat - 0.01, ym - 1.5, ym + 1.5, P.fan_cz + P.fan_size / 2 + 0.2, sz1 - 0.5),
        _box(P.x_seat - 2, P.x_seat + P.side_t + 3, ym - 1.5, ym + 1.5, sz0 + 0.3, sz1 - 0.3),   # slot
        _box(P.x_seat + P.side_t + 0.5, P.x_seat + P.side_t + 3.5, ym - 1.5, ym + 1.5, sz0 + 0.3, 63.5),
        *_exit_route(),
    ]
    _route_clear(parts, fan, route)


# -------------------------------------------------------------------- R8 no collision
def test_r8_clear_of_the_simplified_head(parts, fan):
    for name, body in M.head_bodies(P).items():
        for pname, part in (parts | {"ref_fan": fan}).items():
            assert _open(body, part), f"{pname} collides with {name}"


def test_r8_parts_clear_of_each_other(parts, fan):
    items = list((parts | {"ref_fan": fan}).items())
    for i, (a, sa) in enumerate(items):
        for b, sb in items[i + 1:]:
            assert _open(sa, sb), f"{a} collides with {b}"


@needs_step
def test_r8_clear_of_the_step_head(parts, fan, step):
    for name, body in step.items():
        for pname, part in (parts | {"ref_fan": fan}).items():
            assert _open(body, part), f"{pname} collides with STEP {name}"


@needs_step
def test_r8_keepouts_cover_the_step_geometry(step):
    """The CI keep-outs contain what they stand for in the STEP file."""
    asm = step["bracket_pcb"]

    def within(shape, box, tol=0.05):
        b = shape.bounding_box()
        return (b.min.X >= box.x0 - tol and b.max.X <= box.x1 + tol and b.min.Y >= box.y0 - tol
                and b.max.Y <= box.y1 + tol and b.min.Z >= box.z0 - tol and b.max.Z <= box.z1 + tol)

    pins = asm & _box(-16, 9, 0, 10.99, 66, 71)
    plug = asm & _box(15, 23.5, 0, 10.99, 30, 40)
    lever = step["ASM"] & _box(-45, HD.heatsink.x0 - 0.05, -60, 60, 0, 100)
    assert within(pins, P.pcb_pins) and within(plug, P.pcb_plug) and within(lever, P.lever)
    assert within(step["Part_cooling_fan_shroud"], P.part_shroud)
    bracket = max(asm.solids(), key=lambda s: s.volume)
    assert within(bracket & _box(-40, 22.9, 16.55, 19.45, 0, 66), P.bracket_back)
    side = bracket & _box(23.0, 30, -30, 15.5, 30, 66)
    assert within(side, P.bracket_side)
    # the notch's front edge slopes from Y -2.5 (floor, Z 53) to Y -6.5 (top); the keep-out's
    # straight edge at Y -4 is generous only at the front-bottom corner, which the tab's round
    # end does not reach (test_r8_clear_of_the_step_head checks the real shape)
    assert _open(side, P.bracket_notch.solid() & _box(23.9, 27, -2.0, 11.4, 53.4, 60.5)), "tab's notch"


# ---------------------------------------------------------------------- R9 envelope
def test_r9_envelope(parts, fan):
    allb = [s.bounding_box() for s in (*parts.values(), fan)]
    assert min(b.min.X for b in allb) >= HD.probe.x0 - 1e-4, "wider than the stock head on the left"
    assert max(b.max.X for b in allb) <= HD.right_plate.x1 + 1e-4, "wider than the stock head on the right"
    assert min(b.min.Z for b in allb) >= HD.probe.z0, "lower than the stock probe"
    assert max(b.max.Z for b in allb) <= P.plate_z[1] + 1e-4, "higher than the stock housing"
    assert max(b.max.Y for b in allb) <= P.bracket_back.y0, "behind the bracket's back plate"
    sl = HD.heater_sleeve   # PETG: keep sock_clear above the silicone sock (A10)
    above = _box(sl.x0 - P.sock_margin, sl.x1 + P.sock_margin, sl.y0, sl.y1, sl.z0, sl.z1 + P.sock_clear)
    for name, part in parts.items():
        assert _open(part, above), f"{name} within {P.sock_clear} mm of the heater sock"


# -------------------------------------------------------------------- R10 printable
@pytest.mark.parametrize("name", list(M.PARTS))
def test_r10_printable(printed, name):
    part = printed[name]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)
    assert part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)


def _flat(d, length):
    """Flat top (short bridge) of a capped teardrop hole, mm2."""
    return M.tear_flat(d, P.roof, P.tear_cap) * length


#: the only downward faces allowed in print orientation: flat tops of the teardrop holes
ALLOWED = {
    "back_plate": _flat(P.snug_d, P.tab_x1 - P.plate_x1)
    + len(P.post_screw_zs) * _flat(P.pilot_d, P.post_w)
    + _flat(P.spigot_d + 2 * P.spigot_fit, P.spigot_h + P.spigot_end + P.mate_gap),
    "fan_duct": len(P.mount_screw_zs) * _flat(P.pilot_d, P.front_t + P.block_d),
    "probe_mount": (len(P.mount_screw_zs) - 1) * _flat(P.snug_d, P.mount_t),
}


@pytest.mark.parametrize("name", list(M.PARTS))
def test_r10_support_free(printed, name):
    """No face steeper than 45 deg faces down except the ~1 mm flat tops of the teardrop
    holes: grooves and the cable exit have pointed roofs (2 mm2 for tessellation)."""
    m = to_trimesh(printed[name], tolerance=0.02, angular_tolerance=0.1)
    n, a, c = m.face_normals, m.area_faces, m.triangles_center
    steep = (n[:, 2] < -math.sin(math.radians(P.max_overhang + 1.0))) & (c[:, 2] > 0.05)
    assert a[steep].sum() <= ALLOWED[name] + 2.0, f"{a[steep].sum():.1f} mm2 of unsupported overhang"
    assert M.tear_flat(P.spigot_d + 2 * P.spigot_fit, P.roof, P.tear_cap) <= 0.8   # below a line width
    assert P.roof > P.max_overhang + 5
    assert a[(n[:, 2] < -0.99) & (c[:, 2] < 0.05)].sum() > 150, "needs a real first layer"


def test_r10_walls():
    walls = {
        "duct (normal)": P.wall, "duct back": P.duct_back - P.port[1], "fan plate": P.side_t, "top": P.top_t,
        "spigot": (P.spigot_d - P.clear_d) / 2,
        "post in front of its pocket": P.post_screw_y - P.post_y0 - P.tear_cap * (P.spigot_d / 2 + P.spigot_fit),
        "front": P.front_t, "plate": P.plate_t, "probe upright": P.mount_t,
        "pin groove front": P.plate_y[1] - P.groove_h - P.lip_y0, "fan boss": (P.fan_boss_d - P.fan_pilot_d) / 2,
        "probe boss": (P.probe_boss_d - P.probe_pilot_d) / 2, "gusset": P.gusset_w,
    }
    thin = {k: v for k, v in walls.items() if v < P.min_wall}
    assert not thin, f"walls below {P.min_wall} mm: {thin}"
    # the tip of the tab's teardrop hole: not a wall, a feature (§6 minimum 0.8 mm); the
    # tab's height is the stock notch's, so it cannot grow
    assert (P.tab_z[1] - P.tab_z[0]) / 2 - P.tear_cap * P.snug_d / 2 >= 0.8
    assert P.platform_t >= 2.0 and P.plate_t >= 2.0   # structural


# ------------------------------------------------------------------- R11 parametric
def test_r11_follows_the_head_parameters():
    hs = dataclasses.replace(HD.heatsink, z1=HD.heatsink.z1 + 1.0, x0=HD.heatsink.x0 - 0.5)
    q = dataclasses.replace(P, head=dataclasses.replace(HD, heatsink=hs))
    assert q.port[3] == P.port[3] + 1.0 and q.x_mouth == P.x_mouth - 0.5
    assert M.fan_duct(q).is_valid


def test_r11_overshoot_and_overlap_do_not_change_the_solids(parts):
    q = dataclasses.replace(P, cut_overshoot=1.7, fuse_overlap=0.03)
    for name, make in M.PARTS.items():
        assert make(q).volume == pytest.approx(parts[name].volume, rel=1e-5), name


# --------------------------------------------------------- R15 located by form
def test_r15_module_located_on_the_back_plate(parts):
    """Spigots in pockets (Y, Z), side plate on the post (X), duct back on the plate (stop)."""
    duct, plate = parts["fan_duct"], parts["back_plate"]
    up = M.PRINT_UP["back_plate"]
    z = P.post_screw_zs[-1]   # snug: the spigot grown by its fit (+0.05) touches the pocket
    grown = Pos(P.x_seat + P.side_t, P.post_screw_y, z) * M._teardrop(
        P.spigot_d + 2 * (P.spigot_fit + 0.05), P.spigot_h, M.X_AXIS, up, P)
    assert not _open(plate, grown), "spigot loose in its pocket"
    assert _open(plate, Pos(P.x_seat + P.side_t, P.post_screw_y, z) * M._teardrop(
        P.spigot_d + 2 * (P.spigot_fit - 0.05), P.spigot_h, M.X_AXIS, up, P)), "spigot tight"
    for z in P.post_screw_zs[:-1]:   # the lower screw passes the fan plate in a snug hole
        assert _open(duct, _xcyl(P.snug_d - 0.05, P.x_seat, P.x_seat + P.side_t, P.post_screw_y, z))
        assert not _open(duct, _xcyl(P.snug_d + 0.1, P.x_seat, P.x_seat + P.side_t, P.post_screw_y, z))
    # the duct's back wall bears on the back plate over a large area
    slab = Pos(0, P.mate_gap + 0.01, 0) * (duct & _box(-60, 60, P.duct_back - 0.02, P.duct_back, 0, 100))
    contact = _vol(plate & slab) / 0.01
    assert contact > 150, f"duct back bears on {contact:.0f} mm2 of the plate"
    assert P.plate_y[0] - P.duct_back == pytest.approx(P.mate_gap)


def test_r15_module_weight_keeps_it_on_the_stop(parts, fan):
    """Module, fan, probe mount and probe hang forward of and below the module screws: their
    weight turns the duct's back onto the back plate."""
    petg = 1.27e-3                     # g / mm3
    m_duct = parts["fan_duct"].volume * petg
    c_duct = parts["fan_duct"].center()
    m_fan = 18.0                       # g, NF-A4x10
    c_fan = fan.center()
    m_mount = parts["probe_mount"].volume * petg + 10.0   # + CR-Touch, about 10 g
    c_mount = HD.probe.solid().center()
    masses = ((m_duct, c_duct), (m_fan, c_fan), (m_mount, c_mount))
    total = sum(m for m, _ in masses)
    cy = sum(m * c.Y for m, c in masses) / total
    cz = sum(m * c.Z for m, c in masses) / total
    assert cy < P.post_screw_y and cz < min(P.post_screw_zs)


def test_r15_probe_mount_hangs_on_its_upper_screw(parts):
    mount = parts["probe_mount"]
    y_up1 = P.y_front - P.mate_gap
    y_up0 = y_up1 - P.mount_t
    x, z_hi = P.mount_screw_x, P.mount_screw_zs[-1]
    slot = _box(x - P.snug_d / 2 + 0.05, x + P.snug_d / 2 - 0.05, y_up0, y_up1, z_hi, P.mount_z1)
    assert _open(mount, slot), "slot for the upper screw not open to the top"
    for side in (-1, 1):   # walls either side of the slot: X located to the screw shank
        wall = _box(x + side * (P.snug_d / 2 + 0.1) - 0.05, x + side * (P.snug_d / 2 + 0.1) + 0.05,
                    y_up0 + 0.1, y_up1 - 0.1, z_hi, P.mount_z1 - 0.1)
        assert _filled(mount, wall, 0.99)
    assert P.snug_d - 3.0 <= 0.25   # M3 shank


# ------------------------------------------------------------- R14 hardware / BOM
def test_r14_screw_lengths_fit():
    pocket = P.spigot_h + P.spigot_end + P.mate_gap   # the upper module screw passes the spigot
    for qty, length, use in M.SCREWS:
        joints = {   # (thread, room) for each screw of the joint
            "fan": [(length - P.fan_t, P.fan_pilot_depth)],
            # the module screws' tips may end up to 1 mm past the post, in the open box
            "module": [(length - P.side_t - pocket, P.post_w - pocket + 1.0),
                       (length - P.side_t - P.mate_gap, P.post_w + 1.0)],
            "probe_mount": [(length - P.mount_t - P.mate_gap, P.front_t + P.block_d)],
        }[use]
        for thread, room in joints:
            assert 5.0 <= thread <= room, f"M3 x {length} for {use}: {thread:.1f} mm of thread, room {room}"
    assert sum(q for q, _, u in M.SCREWS if u == "fan") == len(P.fan_holes())
