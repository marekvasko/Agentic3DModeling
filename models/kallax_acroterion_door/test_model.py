"""Requirement-traced tests for kallax_acroterion_door (IDs refer to REQUIREMENTS.md)."""
from dataclasses import replace

import pytest
from build123d import Box, Plane, Pos, Rectangle, Sketch, Vector, scale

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
    """Below the relief top the section is the front elevation (minus pin / magnet
    pockets, which are tiny); above it only the frame remains."""
    low = section_2d(M.front_body(P), Plane.XY.offset(P.relief_h / 2))
    assert_iou_at_least(low, fe, 0.999)
    assert_iou_at_least(section_2d(front, Plane.XY.offset(P.relief_h / 2)), fe, 0.99)
    z = (P.relief_h + P.frame_h) / 2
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
            assert not front.is_inside(Vector(c.X, c.Y, P.relief_h - 0.5))


def test_r11_lights_face_up():
    assert all(f.normal_at().Z > 0 for f in M.lights(P))


def test_r11_overshoot_does_not_change_the_solid():
    v0 = M.front_body(P).volume
    v1 = M.front_body(replace(P, cut_overshoot=2.5)).volume
    assert v1 == pytest.approx(v0, rel=1e-6)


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
