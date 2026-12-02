"""Requirement-traced tests for kallax_acroterion_door (IDs refer to REQUIREMENTS.md)."""
from dataclasses import replace

import pytest
from build123d import Pos, Rectangle, Sketch, scale

from tools.checks import assert_iou_at_least, assert_min_feature_width, bbox2d
from tools.registry import load_model

M = load_model("kallax_acroterion_door")
P = M.Params()
PHOTO_RATIO = 0.594   # motif width : height measured on the reference photo


@pytest.fixture(scope="module")
def fe():
    return M.front_elevation(P)


@pytest.fixture(scope="module")
def motif():
    return M.motif(P)


def test_r1_door_envelope(fe):
    assert P.door_w == pytest.approx(336 - 2 * 2.0)
    assert P.door_h == pytest.approx(336 - 2 * 2.0)
    assert bbox2d(fe) == pytest.approx((332.0, 332.0), abs=1e-3)


def test_r2_plain_frame(fe):
    ring = Sketch() + Rectangle(P.door_w, P.door_h) - Rectangle(P.inner_w, P.inner_h)
    assert ((Sketch() + fe.faces()) & ring).area == pytest.approx(ring.area, rel=1e-6)
    (face,) = fe.faces()
    assert len(face.outer_wire().edges()) == 4   # the door outline is the plain square


def test_r3_traced_from_the_photo(motif):
    # the motif IS the traced reference outline, uniformly scaled and placed
    k = P.inner_h / M.OUTLINE_H
    ref = (Pos(0, -P.inner_h / 2 + k * M.OUTLINE_H / 2) * scale(M.outline(), k)
           & Rectangle(P.inner_w, P.inner_h))
    assert_iou_at_least(motif, ref, 0.999)


def test_r3_original_proportions(motif):
    w, h = bbox2d(motif)
    assert h == pytest.approx(P.inner_h, abs=0.1)          # default: fills the field height
    assert w / h == pytest.approx(PHOTO_RATIO, abs=0.02)
    assert w < P.inner_w - 2 * 50                          # side margins stay open


def test_r3_uniform_scale(motif):
    small = M.motif(replace(P, motif_h=240.0))
    (w0, h0), (w1, h1) = bbox2d(motif), bbox2d(small)
    assert h1 == pytest.approx(240.0, abs=1.0)
    assert w1 / h1 == pytest.approx(w0 / h0, abs=0.01)
    assert small.bounding_box().min.Y == pytest.approx(-P.inner_h / 2, abs=0.6)  # on the rail


def test_r5_one_piece(fe, motif):
    assert len(fe.faces()) == 1
    bb = motif.bounding_box()
    assert bb.max.Y == pytest.approx(P.inner_h / 2, abs=0.5)    # apex at the top rail
    assert bb.min.Y == pytest.approx(-P.inner_h / 2, abs=0.1)   # acanthus on the bottom rail


def test_r6_min_feature_width(fe):
    # the trace is denoised at 1.2 mm; the printable minimum (3 mm) is an open question
    assert_min_feature_width(fe, 1.2)


def test_r9_sketch_first(fe):
    sk = M.sketches(P)
    assert set(sk) == {"front_elevation"}
    assert_iou_at_least(sk["front_elevation"], fe, 0.999)
    assert M.build(P) == {}
