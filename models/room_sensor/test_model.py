"""Requirement-traced tests for room_sensor (IDs refer to REQUIREMENTS.md)."""
import itertools
import math

import numpy as np
import pytest
from build123d import Pos

from tools.checks import (
    assert_fits_bed,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.mesh import to_trimesh
from tools.registry import load_model

M = load_model("room_sensor")
P = M.Params()
L = M.layout(P)
CP = P.parts
EPS = 0.02  # mm3, boolean noise


@pytest.fixture(scope="module")
def printed():
    """Printed parts in the case frame (as assembled)."""
    return {"base": M.base(P), "carrier": M.carrier(P), "cover": M.cover(P)}


@pytest.fixture(scope="module")
def comps():
    return M.components(P)


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


def _ivol(a, b) -> float:
    r = a & b
    return 0.0 if r is None else r.volume


_box = M._box


# ------------------------------------------------------------------ R1 holds it all
def test_r1_no_printed_part_collides_with_a_component(printed, comps):
    for (pn, pp), (cn, c) in itertools.product(printed.items(), comps.items()):
        assert _ivol(pp, c) < EPS, f"{pn} collides with {cn}"


def test_r1_printed_parts_do_not_collide_with_each_other(printed):
    for (an, a), (bn, b) in itertools.combinations(printed.items(), 2):
        assert _ivol(a, b) < EPS, f"{an} collides with {bn}"


def test_r1_components_do_not_collide_with_each_other(comps):
    for (an, a), (bn, b) in itertools.combinations(comps.items(), 2):
        if "board" in (an, bn):
            continue  # header pins pass through the board: see R2
        assert _ivol(a, b) < EPS, f"{an} collides with {bn}"
    # bare module PCBs / bodies clear the board; only pins go through it
    for m in (L.xiao, L.radar, L.display):
        assert m.z == pytest.approx(L.z_b1 + m.c.header.spacer_h)
    gap = 0.3
    mods = [L.xiao, L.radar, L.display]
    for a, b in itertools.combinations(mods, 2):
        sep_x = max(a.x0 - b.x1, b.x0 - a.x1)
        sep_y = max(a.y0 - b.y1, b.y0 - a.y1)
        assert max(sep_x, sep_y) >= gap, "modules closer than 0.3 mm"


def test_r1_everything_is_inside_the_case(printed, comps):
    for name, c in comps.items():
        bb = c.bounding_box()
        assert bb.min.X >= L.ox0 and bb.max.X <= L.ox1, name
        assert bb.min.Y >= 0 and bb.max.Y <= L.height, name
        assert bb.min.Z >= P.back_t - 1e-6 and bb.max.Z <= L.z_fi + 1e-6, name


# ---------------------------------------------------------------- R2 perfboard grid
def test_r2_every_header_pin_sits_on_a_hole_of_the_snapped_board():
    pb = CP.board
    rows = range(P.snap_top_row + 1, P.snap_bottom_row)
    holes = {(round(pb.hole_xy(c, r)[0] + L.board_x, 3), round(pb.hole_xy(c, r)[1] + L.board_y, 3))
             for c in range(pb.cols) for r in rows}
    used = []
    for m in (L.xiao, L.radar, L.display):
        for x, y in m.pins():
            assert (round(x, 3), round(y, 3)) in holes, f"{m.c.name} pin off the grid"
            used.append((round(x, 3), round(y, 3)))
    assert len(set(used)) == len(used) == 14 + 5 + 7, "two pins share a hole"
    assert L.by1 - L.by0 == pytest.approx((P.snap_bottom_row - P.snap_top_row) * pb.pitch)


def test_r2_board_layout_sketch_is_the_soldering_map():
    sk = M.sketches(P)["board_layout"]
    assert bbox2d(sk) == pytest.approx((CP.board.w, L.by1 - L.by0))
    assert len(sk.faces()[0].inner_wires()) == 26
    assert_min_feature_width(sk, 0.8)


# ------------------------------------------------------------------- R3 compactness
def test_r3_envelope_is_battery_plus_walls():
    bat = CP.battery
    assert L.width <= bat.w_max + 6.5            # <= 47.0: battery + ledges + walls
    assert L.height <= bat.l_max + P.bay_h + 5.0  # battery + sensor bay + 3 walls
    assert (L.width, L.height, L.depth) == pytest.approx((46.8, 63.9, 25.7), abs=0.05)


def test_r3_no_dead_layer_in_the_stack():
    bat, xi = CP.battery, CP.xiao
    stack = (P.back_t + bat.t_max + bat.swell + P.carrier_t + P.solder_clear + CP.board.t
             + xi.header.spacer_h + xi.top_h + P.front_t)
    assert L.depth - stack <= 0.8               # only the two clearances
    # the cavity is no larger than the battery / the modules need
    assert (L.x_hi - L.x_lo) <= bat.w_max + P.pocket_fit + 2 * P.step_w + 0.6 + 1e-6
    assert (L.ym1 - L.ym0) <= bat.l_max + P.pocket_fit + 1e-6
    bx0 = L.board_x - CP.board.w / 2
    span = max(L.xiao.x1, L.radar.x1, L.display.x1) - min(L.xiao.x0, L.radar.x0, L.display.x0,
                                                           bx0)
    film = CP.antenna.t + P.antenna_gap
    assert (L.x_hi - L.x_lo) - span <= 2 * P.fit + film + 1e-6   # fit + antenna film only


def test_r3_fill_ratio(comps):
    inner = (L.x_hi - L.x_lo) * (L.ym1 - L.ym0) * (L.z_fi - P.back_t)
    occupied = sum(M._box(*_bb(c)).volume for n, c in comps.items() if n != "bme280")
    assert occupied / inner >= 0.60, f"main cavity only {occupied / inner:.0%} filled"


def _bb(c):
    b = c.bounding_box()
    return b.min.X, b.max.X, b.min.Y, b.max.Y, b.min.Z, b.max.Z


# ------------------------------------------------------- R4 flat, one-sided, battery
def test_r4_all_modules_on_the_front_of_the_board_battery_behind(comps):
    for m in (L.xiao, L.radar, L.display):
        assert m.z > L.z_b1
    assert comps["battery"].bounding_box().max.Z <= L.z_pocket
    assert comps["board"].bounding_box().min.Z >= L.z_car


def test_r4_battery_pocket_takes_the_datasheet_maximum_plus_swelling(printed):
    bat = CP.battery
    assert L.px1 - L.px0 >= bat.w_max + 0.3 and L.py1 - L.py0 >= bat.l_max + 0.3
    assert L.z_pocket - P.back_t >= bat.t_max + bat.swell
    worst = _box(-bat.w_max / 2, bat.w_max / 2, (L.py0 + L.py1 - bat.l_max) / 2,
                 (L.py0 + L.py1 + bat.l_max) / 2, P.back_t, P.back_t + bat.t_max + bat.swell)
    assert _ivol(printed["base"], worst) < EPS and _ivol(printed["carrier"], worst) < EPS


def test_r4_carrier_shields_the_pouch_from_every_solder_joint(printed):
    # a probe under each pin, from the board down to the battery, must hit the plate
    for m in (L.xiao, L.radar, L.display):
        for x, y in m.pins():
            probe = _box(x - 0.3, x + 0.3, y - 0.3, y + 0.3, L.z_pocket, L.z_car)
            assert _ivol(printed["carrier"], probe) == pytest.approx(probe.volume, rel=1e-3)
    assert P.solder_clear >= P.pin_stub + 0.5
    assert P.carrier_t >= 0.8


def test_r4_carrier_rests_on_the_tray_steps(printed):
    """Full ledge on the left; on the right (antenna wall) a post at each end."""
    assert L.px0 - L.x_lo - P.slide >= 0.8
    bb = printed["carrier"].bounding_box()
    assert bb.min.Z == pytest.approx(L.z_pocket)
    ay0, ay1, _, _ = M.antenna_zone(P, L)
    assert ay0 - L.ym0 >= 5.0 and L.ym1 - ay1 >= 2.5          # the two posts
    spots = [(L.x_lo + 0.5, (L.ym0 + L.ym1) / 2), (L.x_hi - 0.5, (L.ym0 + ay0) / 2),
             (L.x_hi - 0.5, (ay1 + L.ym1) / 2)]
    for x, y in spots:   # tray material right under the plate, plate right above it
        under = _box(x - 0.2, x + 0.2, y - 0.5, y + 0.5, L.z_pocket - 0.5, L.z_pocket)
        assert _ivol(printed["base"], under) == pytest.approx(under.volume, rel=1e-3)
        plate = _box(x - 0.2, x + 0.2, y - 0.5, y + 0.5, L.z_pocket, L.z_pocket + 0.5)
        assert _ivol(printed["carrier"], plate) == pytest.approx(plate.volume, rel=1e-3)
    # the battery cannot slide into the antenna recess: both posts stand beside it
    bat = CP.battery
    assert (L.py1 - L.py0) - bat.l < 2 * min(ay0 - L.ym0, L.ym1 - ay1)


def test_r4_display_free_edge_is_supported(printed):
    rx0, rx1, ry0, ry1 = M.rest_wall(P, L)
    assert rx1 - rx0 >= 10 and ry1 - ry0 >= 1.2
    assert ry0 >= L.display.y0 - 1e-6 and ry1 <= L.by0   # under the display, below the board
    top = printed["carrier"].bounding_box().max.Z
    assert L.z_mod - top == pytest.approx(P.slide)
    rest = _box(rx0 + 1, rx1 - 1, ry0 + 0.3, ry1 - 0.3, L.z_mod - 1.5, L.z_mod - P.slide)
    assert _ivol(printed["carrier"], rest) == pytest.approx(rest.volume, rel=1e-3)


# ---------------------------------------------------------------- R5 sensor outside
def test_r5_bme280_sits_in_its_own_bay_below_everything(comps):
    bb = comps["bme280"].bounding_box()
    pcb_top = L.bme_y                        # header-side face
    assert pcb_top < L.y_bay1 and bb.min.Y > L.y_bay0
    for n in ("xiao", "radar", "display", "battery", "board"):
        assert comps[n].bounding_box().min.Y >= L.ym0 - 1e-6, f"{n} reaches into the bay"
    # sensor to the XIAO (regulator, radio): far end of the case
    sensor_y = L.bme_y - CP.bme.t
    assert L.xiao.y0 - sensor_y >= 35


def test_r5_partition_separates_the_bay(printed):
    wall = _box(L.x_lo, L.x_hi, L.y_bay1 + P.slide, L.ym0 - P.slide, P.back_t, L.z_fi)
    solid = (_ivol(printed["base"], wall) + _ivol(printed["cover"], wall)) / wall.volume
    assert solid >= 0.93, f"partition only {solid:.1%} closed"
    assert P.partition_t >= 1.2
    # what stays open: the pins' own slot height and the coax notch
    sx0, sx1, _ = M.pin_slot(P, L)
    pins_h = CP.bme.header.pin_w + 2 * P.pin_slot_play
    lx0, lx1, zs = M.lead_windows(P, L)
    leads = sum((lx1 - lx0) * (z1 - z0) for z0, z1 in zs)
    open_mm2 = (sx1 - sx0) * pins_h + leads
    assert open_mm2 <= 48            # of 1000 mm2; the lead windows are mostly full of wire


def test_r5_bay_is_ventilated(printed):
    """Cross-flow: in through both side walls, out through the cover."""
    xs = M._vent_xs(P, L)
    vz0, vz1 = M.side_vent_z(P, L)
    front = [x for x in xs if abs(x - P.bme_x) >= P.stop_w / 2 + P.vent_w]
    sides = 2 * P.side_vent_h * (vz1 - vz0)
    out = len(front) * P.vent_w * (P.bay_h - 2 * P.front_vent_inset)
    bxs = M.back_vent_xs(P, L)
    by0, by1 = M.back_vent_y(P, L)
    back = len(bxs) * P.vent_w * (by1 - by0)
    ez0, ez1 = M.end_vent_z(P, L)
    end = len(xs) * P.vent_w * (ez1 - ez0)
    assert sides >= 100 and out >= 50 and back >= 65 and end >= 200, (sides, out, back, end)
    zm = (ez0 + ez1) / 2
    for x in xs:                  # through the end wall the sensor faces
        assert _ivol(printed["base"], _box(x - 0.3, x + 0.3, 0, P.wall, zm, zm + 1)) < EPS
    sensor = (P.bme_x + CP.bme.sensor_cx, L.bme_z + CP.bme.sensor_cy)
    assert min(abs(x - sensor[0]) for x in xs) <= P.vent_pitch / 2 and ez0 <= sensor[1] <= ez1
    for x in bxs:                 # a clear column above each back slot, in front of the PCB
        col = _box(x - 0.5, x + 0.5, by0 + 0.2, by0 + 0.8, P.back_t, P.back_t + 8)
        assert _ivol(printed["base"], col) < EPS
    for x in bxs:                 # through the back wall, into the bay
        assert _ivol(printed["base"], _box(x - 0.5, x + 0.5, by0 + 1, by1 - 1, 0, P.back_t)) < EPS
    assert by1 <= L.y_bay1 - 1.2
    assert min(b - a for a, b in itertools.pairwise(bxs)) >= P.vent_w + 1.2 - 1e-6
    # at least two back slots open straight into the gap in front of the sensor can
    sx = P.bme_x + CP.bme.sensor_cx
    assert sum(1 for x in bxs if abs(x - sx) <= 2.5) >= 2
    assert by0 <= L.bme_y - CP.bme.top_h - 0.5 and by0 == pytest.approx(L.y_bay0)
    assert P.side_vent_h <= 10 and P.bay_h - P.side_vent_h >= 1.2   # bridge, bar above
    zs, y = (vz0 + vz1) / 2, (L.y_bay0 + L.y_bay1) / 2
    ys = L.y_bay0 + P.side_vent_h / 2
    for x in (L.ox0, L.x_hi):   # the slots really go through the walls
        assert _ivol(printed["base"], _box(x, x + P.wall, ys - 1, ys + 1, zs, zs + 1)) < EPS
    for x in front:
        assert _ivol(printed["cover"], _box(x - 0.3, x + 0.3, y - 1, y + 1, L.z_fi, L.depth)) < EPS
    # the side slots span the air gap in front of the sensor can, at the sensor's depth
    bm = CP.bme
    gap_y0, gap_y1 = L.y_bay0, L.bme_y - bm.top_h
    assert L.y_bay0 + P.side_vent_h >= gap_y1 and gap_y1 - gap_y0 >= 1.0
    assert vz0 <= L.bme_z + bm.sensor_cy <= vz1


def test_r5_antenna_sits_flat_on_the_side_wall(printed, comps):
    """User decision (#17): antenna on the inside of the right-hand wall, near the XIAO."""
    a = CP.antenna
    ay0, ay1, az0, az1 = M.antenna_zone(P, L)
    assert ay0 >= L.ym0 and ay1 <= L.ym1 and az0 >= P.back_t + 0.3
    assert az1 <= L.z_fi - P.lip_h                       # below the cover's snap lip
    bb = comps["antenna"].bounding_box()
    assert bb.max.X == pytest.approx(L.x_hi)             # film against the wall
    assert bb.size.Y == pytest.approx(a.l) and bb.size.Z == pytest.approx(a.w)
    assert bb.min.Y >= ay0 and bb.max.Y <= ay1 and bb.min.Z >= az0 and bb.max.Z <= az1
    # the wall behind it is one flat, closed face: no ledge, no slot
    wall = _box(L.x_hi, L.x_hi + P.wall, ay0, ay1, az0, az1)
    assert _ivol(printed["base"], wall) == pytest.approx(wall.volume, rel=1e-3)
    face = _box(L.x_hi - a.t, L.x_hi, ay0, ay1, az0, az1)
    assert _ivol(printed["base"], face) < EPS and _ivol(printed["carrier"], face) < EPS
    # it can be pressed on from the open front with the tray empty
    for dz in (2, 8, 20):
        assert _ivol(printed["base"], Pos(0, 0, dz) * comps["antenna"]) < EPS
    # solder blob: above the battery, beside the board edge, in the carrier's notch
    _, fz = M.antenna_feed(P, L)
    assert fz - a.feed_w / 2 >= L.z_car and fz + a.feed_w / 2 <= L.z_mod
    blob_x = L.x_hi - a.t - a.feed_h
    assert blob_x - (L.board_x + CP.board.w / 2) >= 0.3
    for n in ("radar", "display", "xiao", "battery", "bme280", "board"):
        assert _ivol(comps[n], comps["antenna"]) < EPS, n
    # the film clears every module edge
    assert (L.x_hi - a.t) - max(L.radar.x1, L.display.x1) >= 0.4


def test_r5_coax_is_short_and_has_a_route(printed, comps):
    """Feed -> down beside the board edge in the carrier notch -> onto the board under
    the display corner -> under the radar -> up between radar and XIAO to the U.FL."""
    a = CP.antenna
    d = a.cable_d
    fy, fz = M.antenna_feed(P, L)
    nx0, ny0, _, _ = M.feed_notch(P, L)
    zt = L.z_b1 + 0.2                                  # just above the board
    probes = {
        "beside the board edge": _box(nx0 + 0.1, L.x_hi - a.t - 0.2, ny0 + 0.5,
                                      fy - a.feed_l / 2, fz - d / 2, fz + d / 2),
        "up onto the board": _box(nx0 + 0.1, nx0 + 0.1 + d, ny0 + 0.5, ny0 + 5, fz - d / 2,
                                  zt + d),
        "under the display corner": _box(L.display.x1 - 8, nx0 + 0.1 + d, ny0 + 0.5,
                                         ny0 + 0.5 + d, zt, zt + d),
        "under the radar": _box(L.radar.x0 + 0.5, L.radar.x1 - 6, L.radar.y0 + 1,
                                L.radar.y0 + 1 + d, zt, zt + d),
        "between radar and xiao": _box((L.xiao.x1 + L.radar.x0 - d) / 2,
                                       (L.xiao.x1 + L.radar.x0 + d) / 2, L.radar.y0 + 1,
                                       L.radar.y0 + 6, zt, L.z_fi - 0.2),
    }
    assert L.radar.x0 - L.xiao.x1 >= d + 0.5
    solids = {**printed, **{k: v for k, v in comps.items() if k != "antenna"}}
    for where, probe in probes.items():
        for n, part in solids.items():
            assert _ivol(part, probe) < EPS, f"coax blocked {where} by {n}"
    # length: down the notch, across under display / radar, up to the U.FL on the XIAO
    gap_x = (L.xiao.x1 + L.radar.x0) / 2
    run = (fy - ny0) + (L.x_hi - gap_x) + (L.radar.y0 + 3 - ny0) + (L.z_fi - zt) \
        + (gap_x - L.xiao.x)
    assert run <= 0.8 * a.cable_l, f"coax run {run:.0f} mm vs pigtail {a.cable_l:.0f}"


def test_r5_bme280_is_held_and_slides_in_from_the_front(printed, comps):
    bm = CP.bme
    assert P.bay_h >= bm.header.spacer_h + bm.t + P.bme_fit + P.bme_lip_t
    assert P.bay_h - bm.header.spacer_h - bm.top_h >= 1.0     # air in front of the sensor
    y_face = L.bme_y - bm.t
    for dz in (2, 6, 12, 20):   # insertion path along Z is free
        assert _ivol(printed["base"], Pos(0, 0, dz) * comps["bme280"]) < EPS
    # rail lips under both PCB edges (stop it moving towards the end wall)
    y = y_face - P.bme_fit - P.bme_lip_t / 2
    for s in (-1, 1):
        x = P.bme_x + s * (bm.w / 2 - 0.3)
        probe = _box(x - 0.1, x + 0.1, y - 0.1, y + 0.1, L.bme_z - 1, L.bme_z + 1)
        assert _ivol(printed["base"], probe) == pytest.approx(probe.volume, rel=1e-3)
    # rib on the partition behind the rear half (stops it tilting off the lips)
    z_rear = L.bme_z - bm.l / 2
    rib = _box(P.bme_x - 1, P.bme_x + 1, L.bme_y + P.bme_fit + 0.05, L.y_bay1,
               z_rear + 0.2, z_rear + P.back_rib_l - 0.2)
    assert _ivol(printed["base"], rib) == pytest.approx(rib.volume, rel=1e-3)
    assert z_rear + P.back_rib_l < L.bme_pin_zc - bm.header.spacer_w / 2 - 1
    assert M.back_vent_y(P, L)[1] <= L.bme_y + P.bme_fit      # back vents end before the rib
    # the lips leave the sensor can free
    assert abs(bm.sensor_cx) + bm.sensor_w / 2 <= bm.w / 2 - P.bme_lip_w - 0.3
    # out of the front: the cover finger
    front_edge = L.bme_z + bm.l / 2
    probe = _box(P.bme_x - 1, P.bme_x + 1, L.bme_y - bm.t, L.bme_y, front_edge + P.fit,
                 front_edge + P.fit + 1)
    assert _ivol(printed["cover"], probe) == pytest.approx(probe.volume, rel=1e-3)


# ---------------------------------------------------------------------- R6 display
def test_r6_window_shows_the_whole_active_area(printed):
    a = L.display.c.active_area()
    assert (a.sx, a.sy) == pytest.approx((23.4, 23.4))
    cx, cy = L.display.to_case(a.cx, a.cy)
    wx0, wx1, wy0, wy1 = M.window(P, L)
    assert ((wx0 + wx1) / 2, (wy0 + wy1) / 2) == pytest.approx((cx, cy))
    assert wx1 - wx0 == pytest.approx(23.4 + 2 * P.window_margin)
    assert wy1 - wy0 == pytest.approx(23.4 + 2 * P.window_margin)
    view = _box(cx - 11.7, cx + 11.7, cy - 11.7, cy + 11.7, L.z_mod + L.display.c.top_h,
                L.depth + 5)
    for n, part in printed.items():
        assert _ivol(part, view) < EPS, f"{n} covers pixels"
    # flared towards the front for off-axis viewing
    flare = P.front_t * math.tan(math.radians(P.window_flare))
    m = P.window_margin + flare
    ring_front = _box(cx - 11.7 - m + 0.05, cx - 11.7 - P.window_margin, cy - 5, cy + 5,
                      L.depth - 0.05, L.depth)
    assert _ivol(printed["cover"], ring_front) < EPS
    just_outside = _box(cx - 11.7 - m - 0.3, cx - 11.7 - m - 0.05, cy - 5, cy + 5,
                        L.depth - 0.05, L.depth)
    assert _ivol(printed["cover"], just_outside) == pytest.approx(just_outside.volume, rel=1e-2)


def test_r6_light_ring_lands_on_the_glass(printed):
    d = L.display
    g = d.c.blocks()[0]
    gx, gy = d.to_case(g.cx, g.cy)
    wx0, wx1, wy0, wy1 = M.window(P, L)
    assert wx0 - P.ring_t >= gx - g.sy / 2 - 0.2 and wx1 + P.ring_t <= gx + g.sy / 2 + 0.2
    assert wy0 - P.ring_t >= gy - g.sx / 2 - 0.2 and wy1 + P.ring_t <= gy + g.sx / 2 + 0.2
    z_glass = L.z_mod + d.c.top_h
    probe = _box(wx0 - 0.5, wx0 - 0.1, (wy0 + wy1) / 2 - 1, (wy0 + wy1) / 2 + 1,
                 z_glass + P.ring_gap, L.z_fi)
    assert _ivol(printed["cover"], probe) == pytest.approx(probe.volume, rel=1e-3)


# ------------------------------------------------------------------------ R7 radar
def test_r7_radar_looks_through_thin_plain_plastic(printed, comps):
    r = L.radar
    assert P.radar_wall <= r.c.radome_wall_max
    beam = _box(r.x0 + 0.5, r.x1 - 0.5, r.y0 + 0.5, r.y1 - 0.5, r.z + r.c.top_h, L.depth)
    plastic = sum(_ivol(part, beam) for part in printed.values())
    area = (r.x1 - r.x0 - 1) * (r.y1 - r.y0 - 1)
    assert plastic / area == pytest.approx(P.radar_wall, abs=0.02)   # uniform, parallel
    for n, c in comps.items():
        if n != "radar":
            assert _ivol(c, beam) < EPS, f"{n} in front of the radar"
    gap = (L.depth - P.radar_wall) - (r.z + r.c.t)
    assert gap >= 2.5      # A4: flat case; Hi-Link's ideal is 6.2 mm (see REQUIREMENTS)


# -------------------------------------------------------------------------- R8 USB
def test_r8_usb_c_is_reachable(printed):
    xi = L.xiao.c
    ux0, ux1, uz0, uz1 = M.usb_opening(P, L)
    assert ux0 <= L.xiao.x - xi.usb_w / 2 - 0.3 and ux1 >= L.xiao.x + xi.usb_w / 2 + 0.3
    assert uz0 <= L.z_mod + xi.t - 0.3 and uz1 >= L.z_mod + xi.t + xi.usb_h
    face = L.xiao.y1 + xi.usb_overhang
    recess = L.height - face
    assert 0 <= recess <= 0.6, f"USB-C face {recess:.2f} mm behind the outside"
    plug = _box(L.xiao.x - xi.usb_w / 2, L.xiao.x + xi.usb_w / 2, L.ym1, L.height + 5,
                L.z_mod + xi.t, L.z_mod + xi.t + xi.usb_h)
    assert _ivol(printed["base"], plug) < EPS and _ivol(printed["cover"], plug) < EPS
    assert ux1 - ux0 <= 10.0     # closed above by the cover: bridge-free, but keep it small


# ------------------------------------------------------------------------- R9 tape
def test_r9_flat_back_for_tape(parts):
    m = to_trimesh(parts["base"], 0.05, 0.2)
    down = (m.face_normals[:, 2] < -0.99) & (np.abs(m.triangles_center[:, 2]) < 1e-3)
    area = m.area_faces[down].sum()
    assert area >= 0.96 * L.width * L.height     # less the 11 back vent slots
    assert L.width >= 2 * 19 and L.height >= 50     # two strips of 19 mm tape, 50 long


# ----------------------------------------------------------------- R10 printability
@pytest.mark.parametrize("name", ["base", "carrier", "cover"])
def test_r10_printable(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)
    assert part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    assert max(bbox(part)[:2]) <= 215


def test_r10_walls_and_features():
    assert min(P.wall, P.back_t, P.front_t, P.partition_t, P.lip_t, P.bme_rail_t) >= 1.2
    assert min(P.carrier_t, P.ring_t, P.bme_lip_w, P.bme_lip_t, P.radar_wall, P.hold_w) >= 0.8
    assert P.back_vent_bar >= 1.2
    # wall left at the outer corner (inner corner is sharp, outer one is rounded)
    c = P.corner_r - math.hypot(P.corner_r - P.wall, P.corner_r - P.wall)
    assert c >= 1.2
    # local override of the 1.2 mm rule: the 1.1 mm high V-groove leaves 1.05 mm (A8)
    assert P.wall - P.bead - P.groove_play >= 1.0
    assert P.partition_t - 2 * P.slide + P.tongue_extra >= 1.2   # pin-slot tongue
    assert P.vent_pitch - P.vent_w >= 2.0         # bars between vents


@pytest.mark.parametrize("name", ["base", "carrier", "cover"])
def test_r10_support_free(parts, name):
    """Downward faces steeper than 45 deg, off the bed, are only short bridges."""
    m = to_trimesh(parts[name], 0.05, 0.2)
    over = (m.face_normals[:, 2] < -0.75) & (m.triangles_center[:, 2] > 0.05)
    tris = m.triangles[over]
    area = m.area_faces[over].sum()
    if name == "base":
        # bridges: side vent slot tops (4.5 mm), lead windows (4 mm), end vents (1.6 mm)
        allowed = (2 * P.side_vent_h * P.wall + 2 * P.lead_slot_w * P.partition_t
                   + len(M._vent_xs(P, L)) * P.vent_w * P.wall)
        assert area <= allowed + 1.0, f"unexpected overhang {area:.1f} mm2"
    elif name == "cover":
        assert area <= 1.0, f"unexpected overhang {area:.1f} mm2"
    else:
        assert area <= 1.0, f"unexpected overhang {area:.1f} mm2 at {tris[:1]}"


# ------------------------------------------------------------- R11 assembly / snap
def test_r11_board_assembly_drops_in_from_the_front(printed, comps):
    for dz in (1, 3, 6, 10):
        for n in ("board", "xiao", "radar", "display"):
            moved = Pos(0, 0, dz) * comps[n]
            assert _ivol(printed["base"], moved) < EPS, f"{n} blocked by base at +{dz}"
            assert _ivol(printed["carrier"], moved) < EPS, f"{n} blocked by carrier at +{dz}"
    for dz in (1, 5, 12):
        assert _ivol(printed["base"], Pos(0, 0, dz) * printed["carrier"]) < EPS


def test_r11_cover_snaps(printed):
    assert P.bead - P.slide >= 0.3 and P.bead_z + P.bead < P.lip_h   # real engagement
    lips = M.lips(P, L)
    assert len(lips) == 2 and all(y1 - y0 >= 20 for _, _, y0, y1, _ in lips)
    zb = L.z_fi - P.bead_z
    for x0, x1, y0, y1, s in lips:
        xw = L.x_lo if s < 0 else L.x_hi
        ym = (y0 + y1) / 2
        # bead reaches past the cavity wall into the groove ...
        tip = _box(*sorted((xw + s * 0.05, xw + s * 0.2)), ym - 1, ym + 1, zb - 0.05, zb + 0.05)
        assert _ivol(printed["cover"], tip) == pytest.approx(tip.volume, rel=1e-2)
        # ... and the groove is there for it
        assert _ivol(printed["base"], tip) < EPS
    # lifted by the bead height the cover is blocked: that is the snap
    lifted = Pos(0, 0, P.bead) * printed["cover"]
    assert _ivol(printed["base"], lifted) > 0.5


def test_r11_cover_is_located_in_every_direction(printed, comps):
    """Shifted 0.4 mm either way in X or Y the cover hits the tray, never a component."""
    for dx, dy in ((0.4, 0), (-0.4, 0), (0, 0.4), (0, -0.4)):
        moved = Pos(dx, dy, 0) * printed["cover"]
        assert _ivol(printed["base"], moved) > 0.3, f"cover free to move {dx, dy}"
    d = P.slide - 0.01
    for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):   # as far as its stops allow
        moved = Pos(dx, dy, 0) * printed["cover"]
        for n, c in comps.items():
            assert _ivol(c, moved) < EPS, f"cover pushed {dx, dy} loads {n}"


def test_r5_nothing_touches_the_bme_header_joints(printed):
    bm = CP.bme
    y_face = L.bme_y - bm.t
    for i in range(bm.n_pins):       # pad-sized keep-out on the sensor side of each pin
        x = P.bme_x + (i - (bm.n_pins - 1) / 2) * bm.header.pitch
        pad = _box(x - P.pad_r, x + P.pad_r, y_face - 1.5, y_face, L.bme_pin_zc - P.pad_r,
                   L.bme_pin_zc + P.pad_r)
        assert _ivol(printed["base"], pad) < EPS and _ivol(printed["cover"], pad) < EPS


def test_r1_estimated_dimensions_have_margin():
    """Clearances to dimensions that are estimates (see electronic_components)."""
    xi = L.xiao.c
    assert L.z_fi - (L.z_mod + xi.top_h) >= 0.5          # USB shell height, XIAO PCB t
    assert P.ring_gap >= 0.4                              # LCD thickness, header seating
    assert L.x_hi - L.radar.x1 >= 0.5 and (L.board_x - CP.board.w / 2) - L.x_lo >= 0.5
    assert L.radar.y0 - L.display.y1 >= 0.4               # radar pin-row inset +-0.3


def test_r11_cover_holds_the_board_down(printed):
    x0 = L.x_lo + P.slide
    bx0 = L.board_x - CP.board.w / 2
    assert x0 + P.hold_w - bx0 >= 1.0             # overlap on the board's free margin
    assert x0 + P.hold_w <= L.xiao.x0 - 0.3       # beside, not on, the XIAO
    probe = _box(bx0 + 0.3, bx0 + 0.8, L.xiao.y - 1, L.xiao.y + 1, L.z_b1 + P.hold_gap,
                 L.z_b1 + P.hold_gap + 1)
    assert _ivol(printed["cover"], probe) == pytest.approx(probe.volume, rel=1e-3)


def test_r11_battery_leads_have_a_route(printed, comps):
    """Pocket -> lower window -> edge of the bay -> upper window above the carrier ->
    under the board. Each probe is big enough for both leads side by side."""
    d = CP.battery.lead_d
    lx0, lx1, ((zl0, zl1), (zh0, zh1)) = M.lead_windows(P, L)
    assert lx1 - lx0 >= 2 * d + 0.8 and zl1 - zl0 >= 2 * d and zh1 - zh0 >= d + 1.0
    assert zh0 >= L.z_car and zh1 <= L.z_b0 + CP.board.t          # lands under the board
    assert lx0 >= L.px0 and lx1 <= L.px1                           # inside the pocket width
    xm0, xm1 = lx0 + 0.3, lx1 - 0.3
    probes = {
        "lower window": _box(xm0, xm1, L.y_bay1, L.ym0, zl0 + 0.2, zl1 - 0.2),
        "rise in the bay": _box(xm0, xm1, L.y_bay1 - d - 0.3, L.y_bay1 - 0.1, zl0 + 0.2,
                                zh1 - 0.2),
        "upper window": _box(xm0, xm1, L.y_bay1, L.ym0, zh0 + 0.1, zh1 - 0.1),
        "over the carrier edge": _box(xm0 - 3.5, xm1, L.ym0, L.display.y0 - 0.2, zh0 + 0.1,
                                      zh0 + 0.1 + d),
        "under the board": _box(xm0 - 3.5, xm0 - 0.5, L.ym0 + 0.5, L.by0 + 8, L.z_car + 0.1,
                                L.z_car + 0.1 + d),
    }
    solids = {**printed, **comps}
    for where, probe in probes.items():
        for n, part in solids.items():
            assert _ivol(part, probe) < EPS, f"battery leads blocked {where} by {n}"
    # the battery's lead end is at the windows; the BME280 is at the other end of the bay
    bat = comps["battery"]
    bb = bat.bounding_box()                      # the full-thickness cell stops short of
    corner = _box(-5, 5, bb.min.Y, bb.min.Y + CP.battery.pcm_l - 0.2,   # the lead end
                  bb.max.Z - 1.5, bb.max.Z)
    assert _ivol(bat, corner) < EPS, "battery not turned: cell body at the window end"
    far = _box(-5, 5, bb.max.Y - 1.5, bb.max.Y, bb.max.Z - 1.5, bb.max.Z)
    assert _ivol(bat, far) == pytest.approx(far.volume, rel=1e-3)
    assert abs((lx0 + lx1) / 2 - P.bme_x) >= 20
    side = 1 if P.bme_x < 0 else -1
    assert (lx0 - (P.bme_x + side * (CP.bme.w / 2 + P.bme_fit + P.bme_rail_t))) * side >= 15


# -------------------------------------------------------------------- R12 hygiene
def test_r12_layout_follows_params():
    import dataclasses

    p2 = dataclasses.replace(P, bay_h=8.0, wall=2.0)
    L2 = M.layout(p2)
    assert L2.height == pytest.approx(L.height + 1.5 + 0.8)
    cp2 = dataclasses.replace(CP, battery=dataclasses.replace(CP.battery, t_max=8.0))
    L3 = M.layout(dataclasses.replace(P, parts=cp2))
    assert L3.depth == pytest.approx(L.depth - 2.0)
