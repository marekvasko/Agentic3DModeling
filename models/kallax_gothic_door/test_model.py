"""Requirement-traced tests for kallax_gothic_door (IDs refer to REQUIREMENTS.md)."""
import itertools
import math

import pytest
from build123d import Axis, Box, Plane, Pos, Sketch, Vector, mirror

from tools.checks import (
    assert_fits_bed,
    assert_iou_at_least,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.mesh import to_trimesh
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


def _height(shape, x, y):
    hits = shape.find_intersection_points(Axis((x, y, 100), (0, 0, -1)))
    return max(pt.Z for pt, _ in hits) if hits else 0.0


# --- R1 / R2: envelope ---------------------------------------------------------------
def test_r1_door_envelope_matches_kallax_opening(front):
    x, y, _ = bbox(front)
    assert math.isclose(x, P.cell_w - 2 * P.gap_side, abs_tol=0.01)
    assert math.isclose(y, P.cell_h - 2 * P.gap_tb, abs_tol=0.01)
    assert (P.cell_w, P.cell_h) == (336.0, 336.0)   # KALLAX compartment per IKEA


def test_r2_door_sits_in_the_cell(assembly):
    """Measured on the assembly (foam tape included): side gaps, door on the bottom
    tongues, top clearance > the corner rise when tipping out, front flush."""
    door = [v for k, v in assembly.items() if k.startswith("front_")] + [
        assembly["ref_plexi"]]
    bb = [d.bounding_box() for d in door]
    x0, x1 = min(b.min.X for b in bb), max(b.max.X for b in bb)
    z0, z1 = min(b.min.Z for b in bb), max(b.max.Z for b in bb)
    assert x0 + P.cell_w / 2 == pytest.approx(P.gap_side, abs=1e-3)
    assert P.cell_w / 2 - x1 == pytest.approx(P.gap_side, abs=1e-3)
    bottom_tongue = max(assembly[k].bounding_box().min.Z for k in ("holder_bl", "holder_br"))
    assert bottom_tongue == pytest.approx(-P.cell_h / 2 + P.tape_t, abs=1e-3)
    assert z0 == pytest.approx(bottom_tongue + M.tongue_t(P), abs=1e-3)   # rests on it
    top_tongue_underside = P.cell_h / 2 - P.tape_t - M.tongue_t(P)
    clearance = top_tongue_underside - z1
    assert clearance == pytest.approx(M.top_clearance(P), abs=1e-3)
    assert clearance >= 1.2                      # lift-off + cell tolerance
    rise = math.hypot(P.door_h, P.door_depth) - P.door_h
    assert clearance > rise + 0.5
    assert max(b.max.Y for b in bb) == pytest.approx(P.door_depth, abs=1e-3)
    for k in ("ref_tape_bl", "ref_tape_tr"):     # tape modelled between holder and board
        assert assembly[k].bounding_box().size.Z == pytest.approx(P.tape_t)


# --- R3: gothic composition ------------------------------------------------------------
def test_r3_main_arch_is_pointed_and_reaches_top_rail(front):
    L = M.layout(P)
    R = P.arch_k * L.span
    c_left, c_right = -L.span / 2 + R, L.span / 2 - R
    assert c_left - c_right > 1.0                     # two centres -> pointed apex
    half_angle = math.degrees(math.asin((R - L.span / 2) / R))
    assert 2 * (90 - half_angle) < 170
    hy = P.inner_h / 2
    for y in (hy - 3, hy - 8, hy + 3):               # built apex merges into the rail
        assert front.is_inside(Vector(0, y, 1.0)), y
    assert not front.is_inside(Vector(30, hy - 3, 1.0))


def test_r3_rose_window_centred_and_tangent_to_arches():
    L = M.layout(P)
    x, y, r = L.rose
    assert x == 0.0
    R = P.arch_k * L.span
    assert math.hypot(x - (R - L.span / 2), y - L.ys) == pytest.approx(R - r, abs=1e-6)
    assert math.hypot(x + R / 2, y - L.ys) == pytest.approx(R / 2 + r, abs=1e-6)
    assert r > 0.2 * L.span


def test_r3_rose_spokes_radial():
    L = M.layout(P)
    x, y, r = L.rose
    n, r_hub, r_end, _, angles = M._rose_geometry(P, x, y, r - P.bar_primary / 2)
    assert n == P.rose_spokes >= 6
    steps = {round(math.degrees(b - a), 6) for a, b in itertools.pairwise(angles)}
    assert steps == {round(360 / n, 6)}
    assert all(abs(math.cos(a)) > 0.05 for a in angles)
    assert r_hub < r_end


def test_r3_lights_symmetric_about_axis():
    fe = M.front_elevation(P)
    assert_iou_at_least(mirror(fe, Plane.YZ), fe, 0.999)


# --- R0 / R4: approved sketch & transparency ------------------------------------------
def test_r0_3d_front_is_built_from_the_approved_sketch(front):
    """The back face of the 3D front equals the approved front_elevation sketch plus
    the grip footprint (the boss fills the rose hub light)."""
    sec = section_2d(front, Plane.XY.offset(0.5))
    ref = M.front_elevation(P)
    g = M.grip(P)
    if g.footprint is not None:
        ref = ref + g.footprint
    assert_iou_at_least(sec, ref, 0.99)
    assert bbox2d(M.front_elevation(P)) == pytest.approx((P.door_w, P.door_h))


def test_r4_open_area_fraction(front):
    material = _section_area(front, 0.5)
    door = P.door_w * P.door_h
    field = P.inner_w * P.inner_h
    open_area = door - material
    assert open_area / field > 0.55, open_area / field
    assert open_area / door > 0.45, open_area / door


def test_r4_spandrels_are_glazed():
    lights = M.lights(P)
    hx = P.inner_w / 2
    for s in (-1, 1):
        pt = Vector(s * (hx - 5), 40, 0)
        assert any(f.is_inside(pt) for f in lights), pt


# --- R5: connectivity ---------------------------------------------------------------------
def test_r5_tracery_is_one_connected_body(front):
    assert_valid_solid(front)
    assert_single_body(front)


# --- R6: moulded bar section ----------------------------------------------------------------
def test_r6_profile_function_shape():
    pts = M.mullion_profile(P)
    ds, zs = zip(*pts, strict=True)
    assert all(b >= a for a, b in itertools.pairwise(ds))
    assert all(b >= a for a, b in itertools.pairwise(zs))
    assert pts[0] == (0.0, 0.0) and pts[1] == (0.0, P.reveal_h)


@pytest.mark.parametrize("width", [P.bar_primary, P.bar_secondary])
def test_r6_bar_section_width_height_and_raised_fillet(width):
    sec = M.bar_section(P, width)
    xs, zs = zip(*sec, strict=True)
    assert max(xs) - min(xs) == pytest.approx(width)
    top = max(zs)
    assert top >= P.reveal_h + P.roll_r
    top_x = [x for x, z in sec if z >= top - 1e-9]
    assert max(top_x) - min(top_x) >= 0.8
    assert (max(top_x) + min(top_x)) / 2 == pytest.approx(0.0, abs=1e-9)
    roll_top = M.profile_height(P, P.roll_r)
    assert top - roll_top >= 0.6
    assert M.profile_height(P, P.roll_r / 2) > P.reveal_h + P.roll_r / 2


def test_r6_built_mullion_follows_profile(front):
    x0 = -M.layout(P).span / 4
    y = M.layout(P).ys - 30
    half = P.bar_secondary / 2
    assert _height(front, x0, y) == pytest.approx(M.profile_height(P, half), abs=0.15)
    assert _height(front, x0 + half - P.roll_r, y) == pytest.approx(
        P.reveal_h + P.roll_r, abs=0.25)
    assert _height(front, x0 + half + 2, y) == 0.0
    assert _height(front, x0, y) > _height(front, x0 + half - 0.3, y)


# --- R8: minimum feature sizes -----------------------------------------------------------------
def test_r8_front_elevation_min_feature_width():
    assert_min_feature_width(M.front_elevation(P), P.bar_secondary - 0.5)


def test_r8_bar_widths():
    assert P.bar_secondary >= 2.0 and P.bar_primary >= P.bar_secondary
    assert P.frame_w >= 10.0
    assert P.gap_side - P.lip_clear >= 1.2           # holder side lip printable


# --- R9: glazing ----------------------------------------------------------------------------------
def test_r9_plexi_sheet_covers_the_back_flush():
    """The DXF outline equals the door outline (glued flush, aligned on a square) and
    covers every light and every magnet pocket."""
    sheet = M.sketches(P)["plexi_sheet"]
    assert bbox2d(sheet) == pytest.approx((P.door_w, P.door_h))
    lights = Sketch() + list(M.lights(P))
    assert (lights - sheet).area == pytest.approx(0, abs=1e-6)
    md, _ = M.magnet_pocket(P)
    for x, y in M.door_magnets(P):
        assert abs(x) + md / 2 < P.door_w / 2 and abs(y) + md / 2 < P.door_h / 2


def test_r9_back_is_flat_for_gluing(front):
    """The whole back is one plane at Z=0 (glue face for the acrylic)."""
    assert front.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    material = _section_area(front, 0.1)
    assert material > 0.4 * P.door_w * P.door_h


# --- R10: printability ----------------------------------------------------------------------------
def test_r10_every_part_printable_on_the_ender3(parts):
    ux, uy, uz = M.usable_bed(P)
    assert (ux, uy) == (P.bed[0] - 5, P.bed[1] - 5)
    for name, part in parts.items():
        assert_valid_solid(part)
        assert_single_body(part)
        assert_watertight(part)
        assert_fits_bed(part, bed=P.bed)
        bb = part.bounding_box()
        assert bb.min.Z == pytest.approx(0, abs=1e-6), name
        assert bb.size.X <= ux and bb.size.Y <= uy and bb.size.Z <= uz, (name, bb.size)


def test_r10_expected_parts(parts):
    assert set(parts) == {
        "front_tl", "front_tr", "front_bl", "front_br", "front_rose",
        "holder_bl", "holder_br", "holder_tl", "holder_tr",
    }


# --- R11: support-free ----------------------------------------------------------------------------
def test_r11_front_is_a_height_field():
    """Moulded front (without the grip): every horizontal section is contained in the
    one below (smoke test, one level per profile region)."""
    front = M.front_moulded(P)
    zt = M.tracery_top(P)
    zs = [0.5, P.reveal_h + 0.5, P.reveal_h + P.roll_r + 0.3, zt - 0.2, zt + 1,
          P.frame_h - 0.2]
    t = 0.2
    W, H = P.door_w + 10, P.door_h + 10
    slabs = [front & (Pos(0, 0, z) * Box(W, H, t)) for z in zs]
    for z0, z1, lo, hi in zip(zs, zs[1:], slabs, slabs[1:], strict=False):
        overhang = hi.translate((0, 0, z0 - z1)) - lo
        assert overhang.volume < 1.0, (z0, z1, overhang.volume)


def test_r11_grip_overhangs_at_most_45_degrees():
    """The boss finial's necking groove is the only overhang on the front: <= 45 deg."""
    m = to_trimesh(M.grip(P).solid, tolerance=0.02, angular_tolerance=0.1)
    nz = m.face_normals[:, 2]
    zc = m.triangles_center[:, 2]
    down = (nz < -math.cos(math.radians(45)) - 1e-3) & (zc > 1e-3)
    assert not down.any(), zc[down][:5]
    assert (nz < -0.5).any()          # the groove exists (it is the finger hold)


def test_r11_holder_is_support_free():
    """Holder sections only shrink upwards, except the magnet pocket (a horizontal
    bridge of magnet diameter <= 10 mm)."""
    h = M.magnet_holder(P)
    md, _ = M.magnet_pocket(P)
    assert md <= 10.0
    solid = h + M._cyl_along("y", (P.gap_side + P.frame_w / 2, P.door_depth + 5,
                                   M.tongue_t(P) + P.frame_w / 2), md + 0.01, 10)
    zs = [0.5, M.tongue_t(P) + 0.5, M.tongue_t(P) + P.lip_h - 0.5, P.holder_block_h - 0.5]
    slabs = [solid & (Pos(0, 0, z) * Box(100, 100, 0.2)) for z in zs]
    for z0, z1, lo, hi in zip(zs, zs[1:], slabs, slabs[1:], strict=False):
        assert _ivol(hi.translate((0, 0, z0 - z1)), lo) == pytest.approx(hi.volume, rel=1e-3)


# --- R12: segmentation & alignment pins --------------------------------------------------------
def test_r12_segments_tile_the_door(segments, front):
    assert sum(s.volume for s in segments.values()) == pytest.approx(front.volume, rel=1e-4)
    for s in segments.values():
        assert_single_body(s)


def test_r12_rose_hub_is_not_split(segments):
    x, y, _ = M.layout(P).rose
    rose = segments["front_rose"]
    for k, s in segments.items():
        if k != "front_rose":
            assert not s.is_inside(Vector(x + 15, y, 1.0))
    assert rose.is_inside(Vector(x, y, P.frame_h))           # boss is in the rose piece


def test_r12_pin_holes_match_across_seams(segments):
    sp = M.split(P)
    assert len(sp.pins) >= 8
    for axis, (x, y, z), d, depth in sp.pins:
        r = (d + P.pin_hole_clear) / 2
        if axis == "x":
            u = Vector(1, 0, 0)
        elif axis == "y":
            u = Vector(0, 1, 0)
        else:
            t = math.radians(float(axis))
            u = Vector(math.cos(t), math.sin(t), 0)
        hits = 0
        for seg in segments.values():
            for side in (-1, 1):
                c = Vector(x, y, z) + u * (side * depth / 2)
                if seg.is_inside(c + Vector(0, 0, r + 1.0)):
                    assert not seg.is_inside(c)                # hole is empty
                    hits += 1
        assert hits == 2, (axis, x, y, hits)                 # one half in each piece


def test_r12_pins_allow_an_assembly_order():
    """TL+TR and BL+BR join along x (rail pins); then the rose drops onto the bottom
    half and the top half onto both along y - so every other pin must be along y."""
    sp = M.split(P)
    x_pins = [pin for pin in sp.pins if pin[0] == "x"]
    assert len(x_pins) == 2 and all(abs(pin[1][0]) < 1e-9 for pin in x_pins)
    assert all(pin[0] in ("x", "y") for pin in sp.pins)


def test_r12_every_bar_cut_by_the_seam_is_pinned():
    """Intersect the horizontal seam with the built 2D material (minus the rose disk):
    every tracery bar it cuts gets a pin, the stiles get the frame pins."""
    x, y, r = M.layout(P).rose
    mat = M.front_elevation(P) - M._disk(x, y, r)
    crossings = M.seam_crossings(mat, P.split_y, -P.door_w / 2, P.door_w / 2)
    pins_x = [pin[1][0] for pin in M.split(P).pins if abs(pin[1][1] - P.split_y) < 1e-9]
    for a, b in crossings:
        assert any(a < px < b for px in pins_x), (a, b)
    assert len(crossings) == 6            # stile, main arch, rose-ring half per side


# --- R13: mounting (magnet holders) ----------------------------------------------------------
def test_r13_holder_tape_pad(parts):
    width, depth = M.holder_dims(P)
    assert width >= P.tape_w and depth >= P.tape_min_len
    h = M.magnet_holder(P)
    pad = _section_area(h, 0.1)
    assert pad >= 0.95 * width * depth          # flat, full tape face


def test_r13_magnet_pockets_sized_and_aligned(front, assembly):
    md, mt = M.magnet_pocket(P)
    assert md == pytest.approx(P.magnet_d + P.magnet_clear)
    assert mt == pytest.approx(P.magnet_t + P.magnet_clear)
    # door pockets open on the back (covered by the acrylic), with material around
    for x, y in M.door_magnets(P):
        assert not front.is_inside(Vector(x, y, mt - 0.3))
        assert front.is_inside(Vector(x, y, mt + 0.5))
        assert front.is_inside(Vector(x + md / 2 + 1.0, y, 1.0))
    # every holder magnet faces a door magnet (bottom: coaxial; top: within the
    # door's vertical play)
    dz = M.mount(P).door_z
    y_face = P.door_depth
    for name, (sx, sy) in M.holder_placements(P).items():
        h = assembly[name]
        x = sx * (P.door_w / 2 - P.frame_w / 2)
        z = sy * (P.door_h / 2 - P.frame_w / 2) + dz
        assert not h.is_inside(Vector(x, y_face + 0.5, z)), name   # coaxial pocket
        assert h.is_inside(Vector(x, y_face + mt + 0.5, z)), name


def test_r13_nothing_collides(assembly):
    door = [v for k, v in assembly.items() if k.startswith("front_")] + [
        assembly["ref_plexi"]]
    cell = assembly["ref_kallax_cell"]
    for k, v in assembly.items():
        if k.startswith("holder_"):
            for d in door:
                assert _ivol(v, d) < 1e-3, k
            assert _ivol(v, cell) < 1e-3, k
    for d in door:
        assert _ivol(d, cell) < 1e-3


def test_r13_holders_centre_the_door(assembly):
    """Measured: the holder lips sit in the side gap with lip_clear to the door."""
    door = [v for k, v in assembly.items() if k.startswith("front_")]
    dx0 = min(d.bounding_box().min.X for d in door)
    dx1 = max(d.bounding_box().max.X for d in door)
    zmid = -P.cell_h / 2 + P.tape_t + M.tongue_t(P) + P.lip_h / 2
    probe = Pos(0, P.door_depth / 2, zmid) * Box(P.cell_w + 10, 1, 1)
    left = assembly["holder_bl"] & probe
    right = assembly["holder_br"] & probe
    assert dx0 - left.bounding_box().max.X == pytest.approx(P.lip_clear, abs=1e-3)
    assert right.bounding_box().min.X - dx1 == pytest.approx(P.lip_clear, abs=1e-3)


# --- R15: grip -------------------------------------------------------------------------------
def test_r15_grip_present_and_graspable(front):
    """The rose boss stands proud, is in the rose hub, and has a finger groove: the
    section at the neck is narrower than above and below it."""
    x, y, _ = M.layout(P).rose
    assert _height(front, x, y) >= P.frame_h + 15.0
    z_shaft = P.frame_h + P.boss_shaft_h - 0.5
    z_neck = P.frame_h + P.boss_shaft_h + P.boss_neck
    z_cap = z_neck + P.boss_neck + 0.3

    def width(z):
        s = front & (Pos(x, y, z) * Box(60, 1, 0.1))
        return s.bounding_box().size.X

    assert width(z_neck) < width(z_shaft) - 3 and width(z_neck) < width(z_cap) - 3
    assert width(z_shaft) >= 20.0                     # pinchable


# --- R16: modularity ---------------------------------------------------------------------------
def test_r16_components_are_registered_and_selectable():
    assert P.layout in M.TRACERY_LAYOUTS and P.profile in M.PROFILES
    assert P.split in M.SPLITS and P.mount in M.MOUNTS and P.grip in M.GRIPS


def test_r16_variant_builds():
    """A non-default variant (plain quarters split, no grip) builds printable parts."""
    v = M.Params(split="quarters", grip="none")
    parts = M.build(v)
    assert {k for k in parts if k.startswith("front_")} == {
        "front_tl", "front_tr", "front_bl", "front_br"}
    for name, part in parts.items():
        assert_valid_solid(part)
        assert_single_body(part)
        bb = part.bounding_box()
        assert bb.size.X <= M.usable_bed(v)[0] and bb.size.Y <= M.usable_bed(v)[1], name
    assert M.grip(v).solid is None

