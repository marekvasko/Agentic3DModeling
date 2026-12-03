"""Requirement-traced tests for kallax_acroterion_door (IDs refer to REQUIREMENTS.md)."""
import itertools
import json
import math
from dataclasses import replace

import pytest
from build123d import Box, Compound, Plane, Pos, Rectangle, Sketch, Vector, scale

from tools.checks import (
    assert_fits_bed,
    assert_iou_at_least,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox2d,
)
from tools.registry import load_model
from tools.sketch import section_2d

M = load_model("kallax_acroterion_door")
P = M.Params()
G = M.G
PHOTO_RATIO = 0.594   # motif width : height measured on the reference photo


@pytest.fixture(scope="module")
def fe():
    return M.front_elevation(P)


@pytest.fixture(scope="module")
def motif():
    return M.motif(P)


@pytest.fixture(scope="module")
def front():
    return M.front(P)


@pytest.fixture(scope="module")
def parts():
    return M.build(P)


@pytest.fixture(scope="module")
def assembly():
    return M.assembly(P)


def _motif_h(p=P):
    return p.motif_h or p.inner_h + p.apex_overlap


# --- R1-R3: envelope, frame, motif ---------------------------------------------------------
def test_r1_door_envelope(fe, front):
    assert P.door_w == pytest.approx(336 - 2 * 2.0)
    assert P.door_h == pytest.approx(336 - 2 * 2.0)
    assert bbox2d(fe) == pytest.approx((332.0, 332.0), abs=1e-3)
    s = front.bounding_box().size
    assert (s.X, s.Y, s.Z) == pytest.approx((332.0, 332.0, P.frame_h), abs=1e-3)


def test_r2_plain_frame(fe):
    ring = Sketch() + Rectangle(P.door_w, P.door_h) - Rectangle(P.inner_w, P.inner_h)
    assert ((Sketch() + fe.faces()) & ring).area == pytest.approx(ring.area, rel=1e-6)
    (face,) = fe.faces()
    assert len(face.outer_wire().edges()) == 4   # the door outline is the plain square


def test_r3_traced_from_the_photo(motif):
    # the motif IS the traced reference outline, uniformly scaled and placed
    k = _motif_h() / M.OUTLINE_H
    ref = (Pos(0, -P.inner_h / 2 + k * M.OUTLINE_H / 2) * scale(M.outline(), k)
           & Rectangle(P.inner_w, P.inner_h))
    assert_iou_at_least(motif, ref, 0.999)


def test_r3_original_proportions(motif):
    w, h = bbox2d(motif)
    assert h == pytest.approx(P.inner_h, abs=0.1)          # fills the field (apex clipped)
    assert w / _motif_h() == pytest.approx(PHOTO_RATIO, abs=0.02)
    assert w < P.inner_w - 2 * 50                          # side margins stay open


def test_r3_uniform_scale(motif):
    small = M.motif(replace(P, motif_h=240.0))
    (w0, _), (w1, h1) = bbox2d(motif), bbox2d(small)
    assert h1 == pytest.approx(240.0, abs=1.0)
    assert w1 / h1 == pytest.approx(w0 / _motif_h(), abs=0.01)
    assert small.bounding_box().min.Y == pytest.approx(-P.inner_h / 2, abs=0.6)  # on the rail


# --- R5: one connected piece ----------------------------------------------------------------
def test_r5_one_piece(fe, motif):
    assert len(fe.faces()) == 1
    bb = motif.bounding_box()
    assert bb.min.Y == pytest.approx(-P.inner_h / 2, abs=0.1)   # acanthus on the bottom rail
    # the apex runs into the top rail along a real width, on both sides of the x = 0 seam
    strip = Pos(0, P.inner_h / 2 - 0.25) * Rectangle(P.inner_w, 0.5)
    top = (Sketch() + motif.faces()) & strip
    tb = top.bounding_box()
    assert tb.min.X < -5 and tb.max.X > 5, (tb.min.X, tb.max.X)


# --- R6: minimum feature ---------------------------------------------------------------------
def test_r6_min_feature_width(fe):
    # the trace is only denoised (0.5 mm); the printable minimum is an open question
    assert_min_feature_width(fe, 0.5)


# --- R9: sketches ----------------------------------------------------------------------------
def test_r9_sketches(fe):
    sk = M.sketches(P)
    assert set(sk) == {"front_elevation", "plexi_sheet"}
    assert_iou_at_least(sk["front_elevation"], fe, 0.999)


# --- R11: 3D front from the approved sketch ----------------------------------------------------
def test_r11_3d_front_is_the_sketch_extruded(fe, front):
    """Below the relief top (and the crown's groove floor) the section is the front
    elevation (minus pin / magnet pockets, which are tiny); above the crown's rim only
    the frame remains."""
    z = min(P.relief_h, P.crown_floor_h) / 2
    low = section_2d(M.front_body(P), Plane.XY.offset(z))
    assert_iou_at_least(low, fe, 0.999)
    assert_iou_at_least(section_2d(front, Plane.XY.offset(z)), fe, 0.99)
    assert P.rim_h < P.frame_h
    z = (P.rim_h + P.frame_h) / 2
    field = Pos(0, 0, z) * Box(P.inner_w - 1, P.inner_h - 1, 0.5)
    above = M.front_body(P) & field
    assert above is None or above.volume == pytest.approx(0, abs=1e-6)


def test_r11_relief_heights(front):
    assert P.relief_h < P.frame_h                 # the motif sits back in the frame
    # every opening is open through the full thickness
    for f in M.lights(P):
        c = f.center()
        if f.is_inside(c):
            assert not front.is_inside(Vector(c.X, c.Y, 0.5))
            assert not front.is_inside(Vector(c.X, c.Y, P.crown_floor_h - 0.5))


def test_r11_lights_face_up():
    assert all(f.normal_at().Z > 0 for f in M.lights(P))


def test_r11_heights_in_order():
    assert P.crown_floor_h < P.rib_h - P.shoulder_h < P.rib_h < P.rim_h < P.frame_h


def test_r11_overshoot_does_not_change_the_solid():
    v0 = M.front_body(P).volume
    v1 = M.front_body(replace(P, cut_overshoot=2.5)).volume
    # 1e-5, not 1e-6: the swept groove surfaces are B-spline approximations, and a
    # taller cutter section is approximated a hair differently along the curved hole
    # lines (~0.7 mm3 of 524000). An overshoot that really changed the solid would
    # show at the percent level.
    assert v1 == pytest.approx(v0, rel=1e-5)


# --- R12: split and pins -----------------------------------------------------------------------
def test_r12_segments_tile_the_door(front):
    segs = M.front_segments(P)
    assert set(segs) == {"front_tl", "front_tr", "front_bl", "front_br"}
    assert sum(s.volume for s in segs.values()) == pytest.approx(front.volume, rel=1e-4)
    for s in segs.values():
        assert_single_body(s)


def test_r12_every_bar_cut_by_the_seam_is_pinned():
    seam = [pin for pin in M.pins(P) if pin[0] == "y" and abs(pin[1][1] - P.split_y) < 1e-9]
    xs = sorted(pin[1][0] for pin in seam)
    # two stiles, two stems, two tendrils
    assert len(xs) >= 6, xs
    assert xs[0] < -P.inner_w / 2 and xs[-1] > P.inner_w / 2


# --- R13: printable parts ----------------------------------------------------------------------
def test_r13_expected_parts(parts):
    assert set(parts) == {"front_tl", "front_tr", "front_bl", "front_br",
                          "holder_tl", "holder_tr", "holder_bl", "holder_br"}


@pytest.mark.parametrize("name", ["front_tl", "front_tr", "front_bl", "front_br",
                                  "holder_tl", "holder_bl"])
def test_r13_every_part_printable(parts, name):
    part = parts[name]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    bb = part.bounding_box()
    assert bb.min.Z == pytest.approx(0, abs=1e-6)
    usable = (P.bed[0] - P.bed_margin, P.bed[1] - P.bed_margin, P.bed[2])
    assert_fits_bed(part, usable)


# --- R14: mount, acrylic and grip --------------------------------------------------------------
def test_r14_mount_parts_and_pockets(front, assembly):
    m = G.mount(M.gothic_params(P))
    assert set(m.parts) <= set(assembly)
    for k in m.parts:
        assert k in assembly
    # the door has the mount's pockets: front volume < body volume
    assert front.volume < M.front_body(P).volume


def test_r14_plexi_sheet_and_finger_hole():
    sheet = M.plexi_sheet(P)
    grip = M.grip_hole(P)
    x, y = P.grip_probe
    assert grip.faces()[0].is_inside((x, y, 0))
    assert not any(f.is_inside((x, y, 0)) for f in sheet.faces())
    gb = grip.bounding_box()
    assert gb.size.X > 18 and gb.size.Y > 18           # a fingertip fits (about 16 mm)
    # the hole lies inside the heart loop: it never shows acrylic edge through the motif
    loop = next(f for f in M.lights(P) if f.is_inside((x, y, 0)))
    assert ((Sketch() + grip.faces()) - loop).area == pytest.approx(0, abs=1e-3)


# --- R15: the crown, laid out by the measured rule --------------------------------------------
LAYOUT = json.loads((M.OUTLINE.parent / "crown_layout.json").read_text())


def test_r15_params_are_the_measured_layout():
    """The crown Params are crown_layout.py's measurements (rounded to 0.01)."""
    assert P.fan_centre == pytest.approx(tuple(LAYOUT["fan_centre"]), abs=0.01)
    assert len(P.crown_holes) == 6 == len(LAYOUT["holes"])
    for h, m in zip(P.crown_holes, LAYOUT["holes"], strict=True):
        assert (h.angle, h.r_tip, h.r_top, h.w, h.r_w) == pytest.approx(
            (m["angle"], m["r_min"], m["r_max"], m["w"], m["r_w"]), abs=0.01)
        assert P.line_step == m["line"]["step"]
        assert h.line_r0 == pytest.approx(m["line"]["r0"], abs=0.01)
        assert h.line == pytest.approx(tuple(m["line"]["angles"]), abs=0.01)


def test_r15_hole_lines_follow_the_measured_curve():
    """The model's hole line passes through every measured angle, and bends the way
    the bands do (the angle rises, then turns back towards the apex, for the upper
    holes)."""
    for h in P.crown_holes:
        for i, a in enumerate(h.line):
            t, _ = M._line_angle(P, h, h.line_r0 + i * P.line_step)
            assert math.degrees(t) == pytest.approx(a, abs=1e-6)
    for h in P.crown_holes[:3]:
        assert max(h.line) - h.line[-1] > 1.0 and max(h.line) - h.line[0] > 1.0
    e = LAYOUT["rim_ellipse"]
    assert P.rim_ellipse == pytest.approx((e["a"], e["b"], e["yc"]), abs=0.01)


@pytest.fixture(scope="module")
def crown():
    return M.crown(P)


def _probe(c, pt, z, side):
    """Is (outline point pt, mirrored to the right half for side = 1) material at z?"""
    (x, y), = M._place(P, [(pt[0] * (-1 if side > 0 else 1), pt[1])])
    return c.is_inside(Vector(x, y, z))


def _rib_points():
    """One point in the middle of each of the 7 ribs (left half): beside the lancet,
    between consecutive hole lines, and beyond the last one; below the holes."""
    hs = P.crown_holes
    pts = [M.hole_point(P, hs[0], hs[0].r_tip - 8, -6.0)]
    for a, b in itertools.pairwise(hs):
        r = min(a.r_tip, b.r_tip) - 3
        (xa, ya), (xb, yb) = M.hole_point(P, a, r), M.hole_point(P, b, r)
        pts.append(((xa + xb) / 2, (ya + yb) / 2))
    pts.append(M.hole_point(P, hs[-1], hs[-1].r_w, 5.0))      # beside the hole
    return pts


@pytest.mark.parametrize("side", [-1, 1])
def test_r15_seven_ribs_per_half(crown, side):
    """Each rib stands above the shoulder line, which the ridges never reach. (Where
    two hole lines are closer than the grooves' width at the rib tops, ~11.6 mm, the
    rib peaks below rib_h, rounded by the shoulders.)"""
    pts = _rib_points()
    assert len(pts) == 7
    for pt in pts:
        assert _probe(crown, pt, P.rib_h - P.shoulder_h + 0.2, side), pt
        assert not _probe(crown, pt, P.rib_h + 0.2, side), pt
    # well up the crown, between hole lines 1 and 2, a rib reaches its full height
    a, b = P.crown_holes[:2]
    (xa, ya), (xb, yb) = M.hole_point(P, a, a.r_tip - 2), M.hole_point(P, b, a.r_tip - 2)
    assert _probe(crown, ((xa + xb) / 2, (ya + yb) / 2), P.rib_h - 0.2, side)


@pytest.mark.parametrize("side", [-1, 1])
def test_r15_six_ridges_with_a_hole_above(crown, side):
    """Along each hole line: a ridge between two grooves, lower than the ribs, ending
    where the hole begins; the hole is open through."""
    for h in P.crown_holes:
        below = M.hole_point(P, h, h.r_tip - 4)
        assert _probe(crown, below, P.crown_floor_h + 1.5, side), h       # ridge
        assert not _probe(crown, below, P.rib_h - P.shoulder_h, side), h  # lower than ribs
        for s in (1, -1):                                                 # its grooves
            g = M.hole_point(P, h, h.r_tip - 4, s * P.ridge_off)
            assert not _probe(crown, g, P.crown_floor_h + 0.2, side), h
            assert _probe(crown, g, P.crown_floor_h - 0.2, side), h
        hole = M.hole_point(P, h, h.r_w)
        assert not _probe(crown, hole, 0.5, side), h
        assert not _probe(crown, hole, P.rib_h - 0.5, side), h


def test_r15_hole_shape():
    for h in P.crown_holes:
        f = M._hole(P, h)
        for s in (1, -1):
            assert f.is_inside((*M.hole_point(P, h, h.r_w, s * (h.w / 2 - 0.05)), 0))
            assert not f.is_inside((*M.hole_point(P, h, h.r_w, s * (h.w / 2 + 0.05)), 0))
        assert f.is_inside((*M.hole_point(P, h, h.r_tip + 0.5), 0))
        assert not f.is_inside((*M.hole_point(P, h, h.r_tip - 0.5), 0))
        assert not f.is_inside((*M.hole_point(P, h, h.r_top + 0.5), 0))
    # a hole is only ever shortened, by little, to keep the wall to the traced edge
    edge = Compound([f.outer_wire() for f in M.crown_base(P).faces()])
    for h in P.crown_holes:
        for side in (-1, 1):
            assert h.r_top - 1.0 < M._hole_top(P, h, side, edge) <= h.r_top


def test_r15_the_rim_covers_every_hole():
    """At least rim_min (the minimum wall) stays between each hole and the crown's
    outer edge: no hole breaks through it."""
    assert P.rim_min >= 1.2
    (crown,) = M.crown_material(P).faces()          # the holes are its inner wires
    edge = crown.outer_wire()
    assert len(crown.inner_wires()) == 12
    holes = M.crown_holes(P).faces()
    assert len(holes) == 12
    for f in holes:
        assert f.distance(edge) >= P.rim_min - 1e-3, f.center()


def test_r15_rim_stands_above_the_ribs(crown):
    assert crown.bounding_box().max.Z == pytest.approx(P.rim_h, abs=1e-3)
    # on the rim band, between the rim ellipse and the outline, near the apex
    for side in (-1, 1):
        assert _probe(crown, (-15.0, 144.3), P.rim_h - 0.2, side)
        assert not _probe(crown, (-15.0, 135.0), P.rib_h + 0.2, side)   # inside it
