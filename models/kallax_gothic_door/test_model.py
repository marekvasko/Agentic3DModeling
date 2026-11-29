"""Requirement-traced tests for kallax_gothic_door (IDs refer to REQUIREMENTS.md)."""
import itertools
import math

import pytest
from build123d import (
    Axis,
    Box,
    Plane,
    Pos,
    Sketch,
    Vector,
    mirror,
)

from tools.checks import (
    assert_iou_at_least,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.registry import load_model
from tools.sketch import section_2d

M = load_model("kallax_gothic_door")
P = M.Params()


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


@pytest.fixture(scope="module")
def front():
    return M.front(P)


@pytest.fixture(scope="module")
def assembly():
    return M.assembly(P)


@pytest.fixture(scope="module")
def segments():
    return M.front_segments(P)


def _ivol(a, b) -> float:
    r = a & b
    return 0.0 if r is None else r.volume


def _section_area(shape, z, t=0.2):
    W, H = P.door_w + 10, P.door_h + 10
    return (shape & (Pos(0, 0, z) * Box(W, H, t))).volume / t


# --- R1 / R2: envelope ---------------------------------------------------------------
def test_r1_door_envelope_matches_kallax_opening(front):
    x, y, z = bbox(front)
    assert math.isclose(x, P.cell_w - 2 * P.gap_side, abs_tol=0.01)
    assert math.isclose(y, P.cell_h - 2 * (P.gap_tb + P.pivot_plate_t), abs_tol=0.01)
    assert math.isclose(z, P.frame_h, abs_tol=0.01)
    # KALLAX compartment per IKEA: 33.6 x 33.6 cm
    assert (P.cell_w, P.cell_h) == (336.0, 336.0)


def test_r2_clearances(assembly):
    """Measured on the assembly: side gaps, top/bottom gaps to the pivot collars."""
    door = [v for k, v in assembly.items() if k.startswith("front_")]
    x0 = min(d.bounding_box().min.X for d in door)
    x1 = max(d.bounding_box().max.X for d in door)
    z0 = min(d.bounding_box().min.Z for d in door)
    z1 = max(d.bounding_box().max.Z for d in door)
    for gap in (x0 + P.cell_w / 2, P.cell_w / 2 - x1):
        assert 1.0 <= gap <= 3.0
    bottom_collar = assembly["pivot_plate_bottom"]
    top_collar = assembly["pivot_plate_top"]
    # door rests on the bottom collar and has vertical play below the top collar
    assert z0 == pytest.approx(-P.cell_h / 2 + P.pivot_plate_t + P.pivot_collar_h, abs=1e-3)
    top_gap = (P.cell_h / 2 - P.pivot_plate_t - P.pivot_collar_h) - z1
    assert top_gap >= 0.5
    # the plates' flat faces stay outside the door (only the pins enter it)
    assert bottom_collar.bounding_box().min.Z == pytest.approx(-P.cell_h / 2)
    assert top_collar.bounding_box().max.Z == pytest.approx(P.cell_h / 2)
    assert 15.0 <= M.door_depth(P) <= 25.0


# --- R3: gothic composition ------------------------------------------------------------
def test_r3_main_arch_is_pointed_and_reaches_top_rail(front):
    L = M.layout(P)
    R = P.arch_k * L.span
    # two arcs with different centres meet at an angle -> pointed apex on the axis
    c_left, c_right = -L.span / 2 + R, L.span / 2 - R
    assert c_left - c_right > 1.0
    apex = L.ys + math.sqrt(R**2 - (R - L.span / 2) ** 2)
    assert apex == pytest.approx(P.inner_h / 2, abs=0.01)
    # apex angle between the two arc tangents is < 180 deg
    half_angle = math.degrees(math.asin((R - L.span / 2) / R))
    assert 2 * (90 - half_angle) < 180 - 10
    assert 0.5 < P.arch_k <= 1.2
    # built solid: the apex bar merges into the top rail (material all the way up),
    # while just beside the apex (below the rail) the spandrel lights are open
    hy = P.inner_h / 2
    for y in (hy - 3, hy - 8, hy + 3):
        assert front.is_inside(Vector(0, y, 1.0)), y
    assert not front.is_inside(Vector(30, hy - 3, 1.0))


def test_r3_rose_window_centred_and_tangent_to_arches():
    L = M.layout(P)
    x, y, r = L.rose
    assert x == 0.0
    R = P.arch_k * L.span
    # internally tangent to the main arch arc, externally to each lancet's inner arc
    assert math.hypot(x - (R - L.span / 2), y - L.ys) == pytest.approx(R - r, abs=1e-6)
    assert math.hypot(x + R / 2, y - L.ys) == pytest.approx(R / 2 + r, abs=1e-6)
    assert r > 0.2 * L.span   # "one big centre arch with ruzica": the rose is large


def test_r3_rose_spokes_radial():
    L = M.layout(P)
    x, y, r = L.rose
    n, r_hub, r_end, _, angles = M._rose_geometry(P, x, y, r - P.bar_primary / 2)
    assert n == P.rose_spokes >= 6
    steps = {round(math.degrees(b - a), 6) for a, b in itertools.pairwise(angles)}
    assert steps == {round(360 / n, 6)}
    # no spoke on the vertical seam (glue joint would run along a spoke)
    assert all(abs(math.cos(a)) > 0.05 for a in angles)
    assert r_hub < r_end


def test_r3_lights_symmetric_about_axis():
    fe = M.front_elevation(P)
    assert_iou_at_least(mirror(fe, Plane.YZ), fe, 0.999)


# --- R4: transparency --------------------------------------------------------------------
def test_r4_open_area_fraction(front):
    material = _section_area(front, 0.5)
    door = P.door_w * P.door_h
    field = P.inner_w * P.inner_h
    open_area = door - material
    assert open_area / field > 0.55, open_area / field
    assert open_area / door > 0.45, open_area / door


def test_r4_spandrels_are_glazed():
    # a point in each upper corner between the main arch and the frame is open
    lights = M.lights(P)
    hx, _hy = P.inner_w / 2, P.inner_h / 2
    for s in (-1, 1):
        pt = Vector(s * (hx - 5), 40, 0)   # spandrel sliver beside the arch
        assert any(f.is_inside(pt) for f in lights), pt


def test_r4_3d_front_is_built_from_the_approved_sketch(front):
    """Sketch-first (AGENTS.md 5a): the back face of the 3D front equals the 2D
    front_elevation sketch."""
    sec = section_2d(front, Plane.XY.offset(0.5))
    assert_iou_at_least(sec, M.front_elevation(P), 0.99)
    assert bbox2d(M.front_elevation(P)) == pytest.approx((P.door_w, P.door_h))


# --- R5: connectivity ---------------------------------------------------------------------
def test_r5_tracery_is_one_connected_body(front):
    assert_valid_solid(front)
    assert_single_body(front)


# --- R6: moulded bar section ("wein" profile) ------------------------------------------
def test_r6_profile_function_shape():
    pts = M.mullion_profile(P)
    ds, zs = zip(*pts)
    assert all(b >= a for a, b in itertools.pairwise(ds)), "d must be monotone (height field)"
    assert all(b >= a for a, b in itertools.pairwise(zs)), "z must be monotone (no overhang)"
    assert pts[0] == (0.0, 0.0) and pts[1] == (0.0, P.reveal_h)


@pytest.mark.parametrize("width", [P.bar_primary, P.bar_secondary])
def test_r6_bar_section_width_height_and_raised_fillet(width):
    sec = M.bar_section(P, width)
    xs, zs = zip(*sec)
    assert max(xs) - min(xs) == pytest.approx(width)
    top = max(zs)
    assert top >= P.reveal_h + P.roll_r
    # the highest part is a central fillet: flat, >= 0.8 mm wide, centred
    top_x = [x for x, z in sec if z >= top - 1e-9]
    assert max(top_x) - min(top_x) >= 0.8
    assert (max(top_x) + min(top_x)) / 2 == pytest.approx(0.0, abs=1e-9)
    # raised: >= 0.6 mm above the rolls (the "half arches") at the bar sides
    roll_top = M.profile_height(P, P.roll_r)
    assert top - roll_top >= 0.6
    # the rolls are convex: mid-roll point lies above the chord
    z_mid = M.profile_height(P, P.roll_r / 2)
    assert z_mid > P.reveal_h + P.roll_r / 2


def test_r6_built_mullion_follows_profile(front):
    """Probe the real geometry across a secondary sub-mullion below the springing."""
    x0 = -M.layout(P).span / 4
    y = M.layout(P).ys - 30

    def height(x):
        hits = front.find_intersection_points(Axis((x, y, 50), (0, 0, -1)))
        return max(pt.Z for pt, _ in hits) if hits else 0.0

    half = P.bar_secondary / 2
    assert height(x0) == pytest.approx(M.profile_height(P, half), abs=0.15)
    assert height(x0 + half - P.roll_r) == pytest.approx(
        P.reveal_h + P.roll_r, abs=0.25)
    assert height(x0 + half + 2) == 0.0           # light: open
    assert height(x0) > height(x0 + half - 0.3)   # centre higher than the edge


# --- R8: minimum feature sizes ------------------------------------------------------------
def test_r8_front_elevation_min_feature_width():
    """No bar of the approved tracery sketch is narrower than the secondary bar width
    (0.5 mm allowance for curve discretisation; cusp tips are short chips by design)."""
    assert_min_feature_width(M.front_elevation(P), P.bar_secondary - 0.5)


def test_r8_bar_widths():
    assert P.bar_secondary >= 2.0 and P.bar_primary >= P.bar_secondary
    assert P.frame_w >= 10.0
    assert P.lip_t >= 1.2 and P.pivot_plate_t >= 2.0


# --- R9: glazing ----------------------------------------------------------------------------
def test_r9_plexi_sheet_cutting_outline():
    """The DXF outline covers every light and fits the rebate (§6 tolerances)."""
    sheet = M.sketches(P)["plexi_sheet"]
    assert bbox2d(sheet) == pytest.approx((P.sheet_w, P.sheet_h))
    lights = Sketch() + list(M.lights(P))
    assert (lights - sheet).area == pytest.approx(0, abs=1e-6)
    assert P.pocket_t >= P.sheet_t + 0.3
    assert P.sheet_clear_xy >= 0.3


def test_r9_back_frame_pocket_geometry():
    ring = M.back_frame(P)
    # inside the pocket (just behind the door) there is no material ...
    x = P.sheet_w / 2 - 1
    assert not ring.is_inside(Vector(x, 0, -P.pocket_t + 0.1))
    # ... but the lip behind the sheet edge is solid, and the wall outside is solid
    assert ring.is_inside(Vector(x, 0, -P.ring_t + P.lip_t / 2))
    assert ring.is_inside(Vector(P.door_w / 2 - 1, 0, -1))
    # lip opening equals the glazed field: no light is shadowed by the lip
    assert not ring.is_inside(Vector(P.inner_w / 2 - 0.5, 0, -P.ring_t + 0.5))
    # the measured pocket (built geometry) is >= sheet + clearance in X, Y and depth
    pocket_x = max(x for x in [P.sheet_w / 2 + d / 10 for d in range(20)]
                   if not ring.is_inside(Vector(x - 0.01, 0, -1)))
    assert pocket_x >= P.sheet_w / 2 + 0.3


def test_r9_back_frame_screws_engage():
    engage = P.ring_screw_len - P.ring_t
    assert 6.0 <= engage <= P.screw_pilot_depth - 0.5


# --- R10: printability ----------------------------------------------------------------------
def test_r10_every_part_printable(parts):
    for name, part in parts.items():
        assert_valid_solid(part)
        assert_single_body(part)
        assert_watertight(part)
        bb = part.bounding_box()
        assert bb.min.Z == pytest.approx(0, abs=1e-6), name
        assert bb.size.X <= P.bed[0] and bb.size.Y <= P.bed[1] and bb.size.Z <= P.bed[2], (
            name, bb.size)


def test_r10_expected_parts(parts):
    assert set(parts) == {
        "front_tl", "front_tr", "front_bl", "front_br",
        "back_tl", "back_tr", "back_br", "back_bl",
        "pivot_plate_top", "pivot_plate_bottom", "stop_plate", "knob",
    }


# --- R11: support-free (height field) --------------------------------------------------
def test_r11_front_is_a_height_field():
    """Every horizontal section is contained in the one below -> no overhangs.
    (Checked on the body before the horizontal pin/pivot holes, which are short
    bridges of <= pivot_pin_d + clearance.)"""
    front = M.front_body(P)
    zs = [0.5, P.reveal_h + 0.5, P.reveal_h + P.roll_r + 0.3, M.tracery_top(P) - 0.2,
          M.tracery_top(P) + 1, P.frame_h - 0.2]
    t = 0.2
    W, H = P.door_w + 10, P.door_h + 10
    slabs = [front & (Pos(0, 0, z) * Box(W, H, t)) for z in zs]
    for (z0, lo), (z1, hi) in zip(zip(zs, slabs), zip(zs[1:], slabs[1:])):
        overhang = hi.translate((0, 0, z0 - z1)) - lo
        assert overhang.volume < 1.0, (z0, z1, overhang.volume)


# --- R12: segmentation & alignment pins -------------------------------------------------------
def test_r12_segments_tile_the_door(segments, front):
    total = sum(s.volume for s in segments.values())
    assert total == pytest.approx(front.volume, rel=1e-4)
    for s in segments.values():
        assert_single_body(s)


def test_r12_pin_holes_match_across_seams(segments):
    holes = M.pin_holes(P)
    assert sum(1 for *_, d in holes if d == P.mullion_pin_d) == 2   # sub-mullion pins
    for axis, (x, y, z), d in holes:
        r = (d + P.pin_hole_clear) / 2
        hits = 0
        for seg in segments.values():
            for side in (-1, 1):
                off = side * P.pin_depth / 2
                c = Vector(x + off, y, z) if axis == "x" else Vector(x, y + off, z)
                bb = seg.bounding_box()
                if not (bb.min.X - 1e-6 <= c.X <= bb.max.X + 1e-6
                        and bb.min.Y - 1e-6 <= c.Y <= bb.max.Y + 1e-6):
                    continue
                # hole is empty, wall around it is solid
                assert not seg.is_inside(c)
                assert seg.is_inside(c + Vector(0, 0, r + 1.0))
                hits += 1
        assert hits == 2, (axis, x, y, hits)   # one half in each neighbouring segment


def test_r12_back_frame_bridges_front_seams():
    top_x, right_y, bottom_x, left_y = P.ring_seams
    for seam in (top_x, bottom_x):
        assert abs(seam - 0.0) >= 20
    for seam in (right_y, left_y):
        assert abs(seam - P.split_y) >= 20
    regions = M._ring_regions(P)
    screws = M.ring_screws(P)
    # each front seam (x=0 on top/bottom rail, y=split_y on stiles) has screws on
    # both sides inside the same back-frame segment
    W, H = P.door_w, P.door_h
    seams = [("x", 0.0, H / 2), ("x", 0.0, -H / 2), ("y", P.split_y, -W / 2),
             ("y", P.split_y, W / 2)]
    for axis, pos, edge in seams:
        ok = False
        for x0, y0, x1, y1 in regions.values():
            near = [(sx, sy) for sx, sy in screws if x0 <= sx <= x1 and y0 <= sy <= y1
                    and (abs(sy - edge) < 20 if axis == "x" else abs(sx - edge) < 20)]
            coord = [sx if axis == "x" else sy for sx, sy in near]
            if any(c < pos for c in coord) and any(c > pos for c in coord):
                ok = True
        assert ok, (axis, pos, edge)


def test_r12_back_segments_count_and_seams(parts):
    backs = [k for k in parts if k.startswith("back_")]
    assert len(backs) == 4
    total = sum(M.back_segments(P)[k].volume for k in backs)
    assert total == pytest.approx(M.back_frame(P).volume, rel=1e-4)


# --- R13: hinge, stop, knob ----------------------------------------------------------------------
def test_r13_pivot_holes_on_axis(segments):
    ax, az = M.pivot_axis(P)
    depth = M.pivot_hole_depth(P)
    # the pin never bottoms out, whatever the door's vertical position
    assert depth >= P.pivot_pin_h + M.vertical_play(P) + 0.5
    found = 0
    for seg in segments.values():
        for s in (-1, 1):
            c = Vector(ax, s * (P.door_h / 2 - depth / 2), az)
            bb = seg.bounding_box()
            if bb.min.X <= c.X <= bb.max.X and bb.min.Y <= c.Y <= bb.max.Y:
                assert not seg.is_inside(c)
                assert seg.is_inside(c + Vector(0, 0, P.pivot_pin_d / 2 + 1.5))
                found += 1
    assert found == 2


def test_r13_hinge_side_swing_clearance(segments):
    """Front edge on the hinge side must clear the cell wall while swinging open."""
    ax, az = M.pivot_axis(P)
    seg = segments["front_tl" if P.hinge_left else "front_tr"]
    reach = max(math.hypot(v.X - ax, v.Z - az) for v in seg.vertices()
                if abs(v.X) > abs(ax) and v.Z >= az)
    assert reach < P.pivot_a + P.gap_side - 0.3
    assert P.pivot_pin_d + P.pivot_hole_clear <= 10.0   # bridge rule (AGENTS.md 6)


def test_r13_pivot_hole_is_fully_inside_material():
    """The pivot holes must not break out into the frame chamfer / moulding."""
    body, env = M.front_body(P), M._envelope(P)
    for hole in M.front_holes(P)["pivot"]:
        assert (hole & body).volume == pytest.approx((hole & env).volume, rel=1e-4)


def test_r13_pin_and_plate_mate(assembly):
    """Built pin vs built door hole: coaxial, sliding fit, pin inside the hole."""
    plate = M.pivot_plate(P)
    bb = plate.bounding_box()
    assert bb.max.Z == pytest.approx(P.pivot_plate_t + P.pivot_collar_h + P.pivot_pin_h)
    assert 0.2 <= P.pivot_hole_clear <= 0.6   # AGENTS.md 6 sliding fit
    door = [v for k, v in assembly.items() if k.startswith("front_")]
    for name in ("pivot_plate_bottom", "pivot_plate_top"):
        pl = assembly[name]
        for d in door:
            assert _ivol(pl, d) < 1e-3, name   # pin sits in the hole, no collision


def test_r13_hardware_does_not_collide(assembly):
    door = [v for k, v in assembly.items() if k.startswith("front_")] + [
        assembly["back_frame"]]
    for name in ("pivot_plate_bottom", "pivot_plate_top", "stop_plate", "knob",
                 "ref_plexi"):
        for d in door:
            assert _ivol(assembly[name], d) < 1e-3, name
    cell = assembly["ref_kallax_cell"]
    for k, v in assembly.items():
        if k != "ref_kallax_cell":
            assert _ivol(v, cell) < 1e-3, k


def test_r13_plate_screw_heads_behind_door():
    assert M.plate_screw_y(P) - P.screw_head_d / 2 >= M.door_depth(P) + 1.0
    py = P.pivot_plate[1]
    assert M.plate_screw_y(P) + P.screw_head_d / 2 <= py


def test_r13_door_can_be_installed_with_plates_on_its_pins():
    """Install: plates on the pins, slide door+plates into the cell, open, screw down."""
    stack = P.door_h + 2 * (P.pivot_plate_t + P.pivot_collar_h)
    assert stack <= P.cell_h - 0.5
    assert P.pivot_collar_h < P.gap_tb


def test_r13_knob_seats_flat_and_clears_the_sheet(front):
    kx, ky = M.knob_xy(P)
    r = P.knob_d / 2 - 0.05     # the whole knob footprint lies on the flat boss
    for i in range(8):
        a = 2 * math.pi * i / 8
        x, y = kx + r * math.cos(a), ky + r * math.sin(a)
        hits = front.find_intersection_points(Axis((x, y, 50), (0, 0, -1)))
        assert max(pt.Z for pt, _ in hits) == pytest.approx(P.frame_h, abs=1e-3)
    assert abs(kx) + P.knob_d / 2 <= P.door_w / 2
    # screw hole keeps >= 1 mm from the acrylic pocket edge
    assert abs(kx) - P.knob_screw_d / 2 - (P.sheet_w / 2 + P.sheet_clear_xy) >= 1.0


def test_r13_magnet_catch_aligned(assembly):
    ring = M.back_frame(P)
    mx, my = M.stop_magnet(P)
    # pocket fully inside the door outline (>= 1 mm wall to the bottom edge)
    md = P.magnet_d + P.magnet_clear
    assert abs(my) + md / 2 <= P.door_h / 2 - 1.0
    assert abs(mx) + md / 2 <= P.door_w / 2 - 1.0
    # pocket in the back frame (from the back face) inside solid wall
    assert not ring.is_inside(Vector(mx, my, -P.ring_t + 0.5))
    assert ring.is_inside(Vector(mx, my, -P.ring_t + P.magnet_t + P.magnet_clear + 0.5))
    assert ring.is_inside(Vector(mx, my + P.magnet_d / 2 + 0.8, -P.ring_t + 0.5))
    # stop-plate pocket on the same axis (assembly coordinates)
    st = assembly["stop_plate"]
    door_dz = -M.vertical_play(P) / 2
    y_face = M.door_depth(P) + P.stop_gap
    assert not st.is_inside(Vector(mx, y_face + 0.5, my + door_dz))
    assert st.is_inside(Vector(mx, y_face + 0.5, my + door_dz + P.magnet_d / 2 + 1.0))


def test_r13_knob_hole_through_door_and_back_frame(front):
    kx, ky = M.knob_xy(P)
    assert not front.is_inside(Vector(kx, ky, P.frame_h / 2))
    assert not M.back_frame(P).is_inside(Vector(kx, ky, -P.ring_t / 2))
    assert abs(P.knob_y - P.split_y) > P.knob_d


def test_r13_assembly_contains_reference_geometry(assembly):
    asm = assembly
    assert "ref_plexi" in asm and "ref_kallax_cell" in asm
    door = [v for k, v in asm.items() if k.startswith("front_")]
    for d in door:
        bb = d.bounding_box()
        # inside the cell opening, front flush with the cell front (Y=0)
        assert bb.min.Y >= -1e-3
        assert -P.cell_w / 2 < bb.min.X and bb.max.X < P.cell_w / 2
        assert -P.cell_h / 2 < bb.min.Z and bb.max.Z < P.cell_h / 2
