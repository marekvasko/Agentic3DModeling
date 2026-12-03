"""Requirement-traced tests for electronic_components (IDs refer to REQUIREMENTS.md)."""
import dataclasses
import math
from pathlib import Path

import pytest

from tools.checks import assert_single_body, assert_valid_solid, bbox, bbox2d
from tools.registry import load_model

M = load_model("electronic_components")
P = M.Params()
MODULES = [P.xiao, P.radar, P.display, P.bme]
DOCS = Path(__file__).parent / "docs"


def _r(xy):
    """A point rounded for set comparison."""
    return (round(xy[0], 6), round(xy[1], 6))


@pytest.fixture(scope="module")
def cat():
    return M.catalogue(P)


def test_r1_nothing_is_printed_everything_is_reference(cat):
    assert M.build(P) == {}
    asm = M.assembly(P)
    assert asm and all(k.startswith("ref_") for k in asm)
    assert {k.removeprefix("ref_") for k in asm} == set(cat)


def test_r2_outlines_match_the_cited_drawings():
    assert (P.xiao.w, P.xiao.l) == pytest.approx((17.78, 20.955))      # Seeed KiCad/DXF
    assert (P.radar.w, P.radar.l, P.radar.t) == pytest.approx((20.0, 20.0, 1.2))  # Hi-Link
    assert (P.display.w, P.display.l) == pytest.approx((27.78, 39.22))  # LCDwiki
    assert (P.display.active_w, P.display.active_l) == pytest.approx((23.4, 23.4))
    assert (P.battery.w_max, P.battery.l_max) == pytest.approx((40.5, 52.5))  # GEB
    assert P.battery.t_max + P.battery.swell == pytest.approx(10.8)
    assert (P.board.w, P.board.l, P.board.cols, P.board.rows) == (40.0, 60.0, 14, 20)


@pytest.mark.parametrize("c", MODULES, ids=lambda c: c.name)
def test_r3_pins_on_a_2p54_grid_inside_the_pcb(c):
    pins = c.pins()
    assert c.header.pitch == 2.54
    for x, y in pins:
        assert abs(x) <= c.w / 2 - 0.9 and abs(y) <= c.l / 2 - 0.9, "pin off the PCB"
    x0, y0 = pins[0]
    for x, y in pins:  # every pin is a whole number of pitches from the first one
        for d in (x - x0, y - y0):
            assert math.isclose(d / 2.54, round(d / 2.54), abs_tol=1e-6)


def test_r3_pin_counts_and_positions():
    assert len(P.xiao.pins()) == 14 and len(P.radar.pins()) == 5
    assert len(P.display.pins()) == 7 and len(P.bme.pins()) == 4
    # order (enclosures index pins()): rows run from -X; the XIAO lists its -X row first,
    # each row from -Y upwards
    for c in (P.radar, P.display, P.bme, P.battery_header):
        row = [x for x, _ in c.pins()]
        assert row == sorted(row) and len(set(row)) == len(row), c.name
    xp = P.xiao.pins()
    left, right = xp[:7], xp[7:]
    assert all(x < 0 for x, _ in left) and all(x > 0 for x, _ in right)
    for side in (left, right):
        ys = [y for _, y in side]
        assert ys == sorted(ys) and len(set(ys)) == 7
    xs = sorted({round(x, 3) for x, _ in P.xiao.pins()})
    assert xs[1] - xs[0] == pytest.approx(15.24)
    top = max(y for _, y in P.xiao.pins())
    assert P.xiao.l / 2 - top == pytest.approx(2.86)             # first pad from USB edge
    rx = sorted(x for x, _ in P.radar.pins())
    assert rx[0] + P.radar.w / 2 == pytest.approx(1.62)          # OT2 from the edge
    assert P.radar.w / 2 - rx[-1] == pytest.approx(8.22)
    dx = sorted(x for x, _ in P.display.pins())
    assert dx[0] + P.display.w / 2 == pytest.approx(6.27)


def test_r3_a_module_without_pins_still_builds():
    for c in (dataclasses.replace(P.xiao, pins_per_side=0), dataclasses.replace(P.radar, n_pins=0),
              dataclasses.replace(P.display, n_pins=0), dataclasses.replace(P.bme, n_pins=0)):
        assert c.pins() == []
        assert bbox(M.module(c)) == pytest.approx(bbox(M.module(c, header=False)))
        assert len(M.outline(c).faces()[0].inner_wires()) == len(c.holes())
    j = dataclasses.replace(P.battery_header, n_pins=0)
    assert j.pins() == []
    assert bbox(M.jst_header(j)) == pytest.approx((j.w, j.l, j.h))


def test_r4_display_window_geometry():
    d = P.display
    (glass,) = d.blocks()
    a = d.active_area()
    assert glass.x0 >= -d.w / 2 and glass.x1 <= d.w / 2
    assert d.l / 2 - glass.y1 == pytest.approx(5.0) and glass.y0 + d.l / 2 == pytest.approx(5.0)
    assert a.x0 >= glass.x0 and a.x1 <= glass.x1 and a.y0 >= glass.y0 and a.y1 <= glass.y1
    assert glass.y1 - a.y1 == pytest.approx(1.33, abs=0.01)      # active starts 1.33 in
    assert d.l / 2 - a.cy == pytest.approx(18.03)                # from the header edge
    hs = d.holes()
    assert len(hs) == 4 and all(abs(abs(h.cx) - 11.39) < 1e-6 for h in hs)
    assert all(d.w / 2 - abs(h.cx) == pytest.approx(2.5) for h in hs)


def test_r5_usb_overhangs_the_xiao_edge():
    usb = next(b for b in P.xiao.blocks() if b.name == "usb_c")
    assert usb.y1 - P.xiao.l / 2 == pytest.approx(1.51)
    assert P.xiao.top_h == pytest.approx(P.xiao.t + P.xiao.usb_h)   # USB is the tallest


def test_r6_perfboard_grid(cat):
    b = P.board
    assert b.margin_x == pytest.approx(3.49) and b.margin_y == pytest.approx(5.87)
    x0, y0 = b.hole_xy(0, 0)
    x1, y1 = b.hole_xy(b.cols - 1, b.rows - 1)
    assert (x0, y0) == pytest.approx((-x1, -y1))                 # centred grid
    grid = [(loc.position.X, loc.position.Y) for loc in b.grid_holes()]   # as modelled
    assert len(grid) == b.cols * b.rows
    assert set(map(_r, grid)) == {_r(b.hole_xy(c, r)) for c in range(b.cols) for r in range(b.rows)}
    mounts = [(loc.position.X, loc.position.Y) for loc in b.mount_holes()]
    assert len(mounts) == 4
    assert all(b.w / 2 - abs(x) == pytest.approx(b.mount_inset)
               and b.l / 2 - abs(y) == pytest.approx(b.mount_inset) for x, y in mounts)
    full = cat["perfboard_40x60"]
    assert len(full.faces().sort_by()[0].inner_wires()) == 14 * 20 + 4
    snapped = M.perfboard(b, snap_rows=(0, 18))
    assert bbox(snapped)[1] == pytest.approx(18 * 2.54)
    assert bbox(snapped)[0] == pytest.approx(40.0)


def test_r7_bodies_are_valid_and_sized_from_params(cat):
    for part in cat.values():
        assert_valid_solid(part)
        assert_single_body(part)
    hd = P.xiao.header
    for c in MODULES:
        x, y, z = bbox(cat[c.name])
        extra_y = P.xiao.usb_overhang if c is P.xiao else 0.0
        assert (x, y) == pytest.approx((c.w, c.l + extra_y), abs=0.01)
        assert z == pytest.approx(hd.spacer_h + hd.pin_len + max(c.top_h, c.t + hd.pin_up))
        bare = M.module(c, header=False)
        assert bbox(bare)[2] == pytest.approx(c.top_h)
    assert bbox(cat["lipo_104050"]) == pytest.approx(
        (P.battery.w, P.battery.l_total, P.battery.t), abs=0.01)
    for t in (4.0, 12.0):    # the protection PCB scales with the cell, never pokes out
        thin = M.battery(dataclasses.replace(P.battery, t=t))
        assert thin.bounding_box().min.Z == pytest.approx(0) and bbox(thin)[2] == pytest.approx(t)


def test_r7_antenna_and_bme_follow_the_users_ruler_photos(cat):
    a = P.antenna
    assert (a.w, a.l) == pytest.approx((20.0, 42.0))                 # photo 08
    assert a.cable_l == pytest.approx(70.0)                          # user measured
    assert bbox(cat["fpc_antenna"]) == pytest.approx((a.w, a.l, a.t + a.feed_h), abs=0.01)
    assert abs(a.feed_cx) + a.feed_w / 2 < a.w / 2 and abs(a.feed_cy) + a.feed_l / 2 < a.l / 2
    b = P.bme
    assert (b.w, b.l) == pytest.approx((10.5, 13.0))                 # photo 09
    assert b.hole_cx > 0 > b.sensor_cx      # VIN-side hole, SDA-side sensor (parts up)
    assert b.hole_cy == pytest.approx(b.sensor_cy)                   # side by side


def test_r7_battery_header_is_the_jst_ph_side_entry(cat):
    j = P.battery_header
    assert (j.w, j.l, j.h, j.pitch) == pytest.approx((5.9, 7.6, 4.8, 2.0))   # JST PH sheet
    x, y, z = bbox(M.jst_header(j))
    assert (x, y, z) == pytest.approx((j.w, j.l, j.h + j.pin_len), abs=0.01)
    assert bbox(cat["jst_ph_s2b"])[1] == pytest.approx(j.l + j.plug_out, abs=0.01)
    (x0, _), (x1, _) = j.pins()
    assert x1 - x0 == pytest.approx(2.0) and j.pitch != P.board.pitch       # off the grid


def test_r8_outline_sketches():
    sk = M.sketches(P)
    assert set(sk) == {"xiao_esp32c3", "ld2410s", "gmt130", "gy_bme280", "lipo_104050",
                       "perfboard_40x60"}
    for c in MODULES:
        assert bbox2d(sk[c.name]) == pytest.approx((c.w, c.l), abs=0.01)
        holes = sk[c.name].faces()[0].inner_wires()
        assert len(holes) == len(c.pins()) + len(c.holes())
    # the exported board outline is the sketch the 3D board is extruded from
    assert sk["perfboard_40x60"].area * P.board.t == pytest.approx(
        M.perfboard(P.board).volume, rel=1e-9)


def test_r9_every_component_is_sourced_and_drawn(cat):
    for name in cat:
        assert M.SOURCES.get(name), f"{name}: no source recorded"
    for name in M.sketches(P):
        assert (DOCS / f"{name}.png").exists(), f"docs/{name}.png missing - run drawings.py"


def test_r10_params_are_frozen_dataclasses_with_only_numbers():
    for c in dataclasses.fields(P):
        v = getattr(P, c.name)
        if dataclasses.is_dataclass(v):
            with pytest.raises(dataclasses.FrozenInstanceError):
                v.name = "x"


# --------------------------------------------- R12 Pi 5, cooler, cameras (hand_capture_cam)
def test_r12_pi5_follows_the_raspberry_pi_drawing(cat):
    pi = P.pi5
    assert (pi.w, pi.l, pi.hole_d) == pytest.approx((85.0, 56.0, 2.7))
    holes = pi.mount_holes()
    xs, ys = sorted({x for x, _ in holes}), sorted({y for _, y in holes})
    assert xs[1] - xs[0] == pytest.approx(58.0) and ys[1] - ys[0] == pytest.approx(49.0)
    assert xs[0] == pytest.approx(-pi.w / 2 + 3.5) and ys[0] == pytest.approx(-pi.l / 2 + 3.5)
    assert pi.block("usb_c").cx == pytest.approx(-pi.w / 2 + 11.2)
    assert pi.block("usb_lower").cy == pytest.approx(29.1 - pi.l / 2, abs=0.1)
    assert pi.block("usb_upper").cy == pytest.approx(47.0 - pi.l / 2, abs=0.1)
    assert pi.block("ethernet").cy == pytest.approx(10.2 - pi.l / 2, abs=0.1)
    x0, x1 = cat["raspberry_pi_5"].bounding_box().min.X, cat["raspberry_pi_5"].bounding_box().max.X
    assert x1 == pytest.approx(pi.w / 2 + 3.0)                       # ports overhang 3
    assert x0 == pytest.approx(-pi.w / 2 - pi.sd_out)                # microSD card


def test_r12_cooler_sits_on_the_hole_pattern_clear_of_the_cam_connectors(cat):
    pi, c = P.pi5, P.cooler
    assert (c.w, c.l, c.fan) == pytest.approx((63.5, 42.5, 30.0))
    cool = cat["pi5_active_cooler"]
    assert bbox(cool)[:2] == pytest.approx((63.5, 42.5), abs=0.01)
    # push pins (cooler holes) are (29, 18.5) either side of the cooler centre
    cx, cy = c.centre(pi)
    pins = [(h.cx, h.cy) for h in pi.holes() if h.name == "cooler"]
    assert [v for x, y in pins for v in (abs(x - cx), abs(y - cy))] == pytest.approx(
        [29.0, 18.5, 29.0, 18.5])
    board = M.module(pi, header=False)
    assert (cool & board).volume < 1e-6     # incl. the CAM/DISP connectors (notch)
    for name in ("cam0", "cam1"):
        b = pi.block(name)
        assert b.x0 > cx + c.notch_dx and b.y0 < cy + c.notch_dy


def test_r12_ai_camera_follows_the_product_brief(cat):
    a = P.ai_camera
    assert (a.w, a.l) == pytest.approx((25.0, 23.862))
    assert bbox(cat["rpi_ai_camera"])[2] == pytest.approx(11.9)        # overall depth
    hs = [(h.cx, h.cy) for h in a.holes()]
    assert max(y for _, y in hs) == pytest.approx(a.l / 2 - 2.0)
    assert {round(abs(x), 6) for x, _ in hs} == {10.5}
    assert a.lens_xy()[1] == pytest.approx(a.l / 2 - 14.4)


def test_r12_dart_follows_the_basler_drawing(cat):
    d = P.dart
    body = cat["basler_dart_cs"]
    bb = body.bounding_box()
    assert (d.w, d.l, d.collar_d, d.hole_pitch) == pytest.approx((29.0, 29.0, 28.3, 22.4))
    assert bb.max.Z - (-(d.body_len)) == pytest.approx(14.4)          # collar face to back
    assert bb.max.Z - bb.min.Z == pytest.approx(19.4)                  # incl. I/O socket
    assert bb.min.X == pytest.approx(-d.w / 2 - d.usb_out)             # USB on the -X side
    # the front holes are only just outside the collar: an M2 head would hit it
    r_hole = d.hole_pitch / 2 * math.sqrt(2)
    assert r_hole - d.collar_d / 2 < 1.9
