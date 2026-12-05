"""Requirement-traced tests for sprite_printhead (IDs refer to REQUIREMENTS.md)."""
import dataclasses

import pytest
from build123d import Box as BBox
from build123d import Pos

from models.sprite_printhead.surface import surface_x
from tools.registry import load_model

M = load_model("sprite_printhead")
P = M.Params()
TOL = 0.05  # mm, bounding-box agreement with the STEP file
ENTRY = 6.0  # mm of each screw hole that is checked, from its open end

needs_step = pytest.mark.skipif(not M.STEP_PATH.exists(), reason="third-party STEP file not present")


@pytest.fixture(scope="module")
def step():
    return M.step_parts(P)


def _bbox(shape):
    b = shape.bounding_box()
    return (b.min.X, b.max.X, b.min.Y, b.max.Y, b.min.Z, b.max.Z)


def test_r1_nothing_is_printed_everything_is_reference():
    assert M.build() == {}
    asm = M.assembly()
    assert asm and all(k.startswith("ref_") for k in asm)
    for part in asm.values():
        assert part.is_valid and part.volume > 0


def test_r2_frame_origin_is_the_nozzle_tip():
    n = P.nozzle
    assert n.z0 == 0 and n.centre[:2] == pytest.approx((0, 0))
    assert all(b.z0 >= 0 for b in P.boxes().values()), "nothing may reach below the nozzle tip"


@needs_step
@pytest.mark.parametrize("name", sorted(M.STEP_COMPONENTS))
def test_r3_envelopes_match_the_step_file(step, name):
    got = _bbox(M.bodies(P)[name])
    lo = [min(_bbox(step[c])[i] for c in M.STEP_COMPONENTS[name]) for i in (0, 2, 4)]
    hi = [max(_bbox(step[c])[i] for c in M.STEP_COMPONENTS[name]) for i in (1, 3, 5)]
    assert got[0::2] == pytest.approx(lo, abs=TOL)
    assert got[1::2] == pytest.approx(hi, abs=TOL)


@needs_step
def test_r3_stock_blower_boxes_cover_the_step_blower(step):
    b = _bbox(step["30mm_fan_ASM"])
    boxes = (P.stock_blower, P.stock_blower_duct, P.stock_blower_plate)
    assert min(x.x0 for x in boxes) == pytest.approx(b[0], abs=TOL)
    assert max(x.x1 for x in boxes) == pytest.approx(b[1], abs=TOL)
    assert min(x.z0 for x in boxes) == pytest.approx(b[4], abs=TOL)
    assert max(x.z1 for x in boxes) == pytest.approx(b[5], abs=TOL)
    assert P.stock_blower.size == pytest.approx((10, 30, 30))


def test_r4_probe_offset_matches_klipper_config():
    # Klipper printer-creality-ender3-s1-2021.cfg: [bltouch] x_offset -31.8, y_offset -40.5
    cx, cy, _ = P.probe.centre
    assert cx == pytest.approx(-31.8, abs=1.5)
    assert cy == pytest.approx(-40.5, abs=1.5)


@needs_step
def test_r5_screw_axes_are_open_holes_in_the_step_file(step):
    for h in P.holes():
        part = step[h.part]
        entry = dataclasses.replace(h, hi=min(h.hi, h.lo + ENTRY))   # the end a screw enters
        pin = entry.solid(d=h.d - 0.3)
        assert (part & pin).volume < 0.15 * pin.volume, f"{h.use} at {h.u, h.v} is not open"
        plug = entry.solid(d=h.d + 1.0)
        assert (part & plug).volume > 0.25 * plug.volume, f"{h.use} at {h.u, h.v}: no wall around it"


def test_r5_blower_holes_are_on_the_3010_pattern():
    (y0, z0), (y1, z1) = P.blower_holes
    assert (y1 - y0, z1 - z0) == pytest.approx((P.blower_hole_pitch, P.blower_hole_pitch))
    b = P.stock_blower
    assert ((y0 + y1) / 2, (z0 + z1) / 2) == pytest.approx(b.centre[1:])


@needs_step
def test_r6_heatsink_inlet_and_free_area(step):
    hs = step["Extruder_throat_heatsink"]
    y0, y1, z0, z1 = P.inlet_yz
    full = (y1 - y0) * (z1 - z0)
    slab = 0.2
    cut = Pos(P.free_area_x, (y0 + y1) / 2, (z0 + z1) / 2) * BBox(slab, y1 - y0, z1 - z0)
    solid = sum(s.volume for s in (hs & cut).solids()) / slab
    assert full - solid == pytest.approx(P.heatsink_free_area, abs=2.0)
    assert _bbox(hs)[0] == pytest.approx(P.inlet_x, abs=TOL)


@needs_step
def test_r7_left_extent_is_the_probe(step):
    left = min(_bbox(s)[0] for s in step.values())
    assert P.left_extent == pytest.approx(left, abs=TOL)
    assert P.left_extent == P.probe.x0


def test_r8_all_dimensions_are_frozen_dataclass_fields():
    assert dataclasses.is_dataclass(P) and P.__dataclass_params__.frozen
    wider = dataclasses.replace(P, heatsink=dataclasses.replace(P.heatsink, x0=-20.0))
    assert wider.inlet_x == -20.0
    assert _bbox(M.bodies(wider)["heatsink"])[0] == pytest.approx(-20.0)


@needs_step
def test_r10_right_plate_and_its_screws(step):
    """The bracket plate on the right covers the gearbox down to the heatsink top; the
    screws used for mounting pass through it."""
    asm = step["PCB_fan_shroud_print_head_gantry_bracket_ASM"]
    b = P.right_plate
    inside = Pos(b.x1 - 0.5, 8.0, 44.0) * BBox(0.4, 6, 4)
    assert (asm & inside).volume > 0.95 * inside.volume, "no plate where the model says"
    beyond = Pos(b.x1 + 0.5, 8.0, 44.0) * BBox(0.4, 6, 4)
    assert (asm & beyond) is None or (asm & beyond).volume < 1e-3, "plate is thicker than modelled"
    below = Pos(b.x1 - 0.5, -3.0, b.z0 - 1.0) * BBox(0.4, 16, 1.6)
    assert (asm & below) is None or (asm & below).volume < 1e-3, "plate reaches below the heatsink top"
    assert b.z0 == P.heatsink.z1
    mid = P.screw("plate_mid")    # the plate has an opening where the photo shows a screw
    hole = Pos(b.x1 - 0.5, mid.y, mid.z) * BBox(0.4, 2, 2)
    assert (asm & hole) is None or (asm & hole).volume < 1e-3
    for s in P.right_screws:
        if s.seat_x == b.x1:
            assert b.y0 < s.y < b.y1 and b.z0 < s.z < b.z1, f"{s.name} is not on the plate"


@needs_step
@pytest.mark.parametrize("s", [s for s in P.right_screws if s.checked], ids=lambda s: s.name)
def test_r11_right_screws_have_a_hole_and_a_seat(s):
    """A ray along the axis goes deeper than the seat (hole); a ring just inside the head
    meets the seat face (the head rests there)."""
    import numpy as np

    r = 2.4                                   # inside the M3 head (2.75), outside the hole
    ang = np.radians(np.arange(0, 360, 30))
    ring = np.c_[s.y + r * np.cos(ang), s.z + r * np.sin(ang)]
    x = surface_x(np.vstack([[s.y, s.z], ring]), P)
    assert x[0] < s.seat_x - 1.0, f"{s.name}: no hole at {s.y, s.z}"
    on_seat = np.abs(x[1:] - s.seat_x) < 0.15
    assert on_seat.sum() >= 7, f"{s.name}: seat at X={s.seat_x} under {on_seat.sum()}/12 ring points ({x[1:].round(2)})"
    assert not (x[1:] > s.seat_x + 0.15).any(), f"{s.name}: something stands proud of the seat inside the head"


def test_r11_right_screws_match_the_photo_pattern():
    """Photo 02: top row of four (two on the motor, two on the plate), one in the middle,
    two above the heatsink, two on the metal shroud's tabs below the motor."""
    by = {s.name: s for s in P.right_screws}
    assert len(by) == 9
    tops = [by[n] for n in ("motor_top_front", "motor_top_back", "plate_top_front", "plate_top_back")]
    assert max(s.z for s in tops) - min(s.z for s in tops) <= 1.5
    assert by["sheet_front"].y == by["motor_top_front"].y and by["sheet_back"].y == by["motor_top_back"].y
    assert by["sheet_front"].z < P.sheet_tab_top < by["motor_top_front"].z
    assert P.heatsink.z1 < by["plate_low_front"].z < by["plate_mid"].z < by["plate_top_front"].z
