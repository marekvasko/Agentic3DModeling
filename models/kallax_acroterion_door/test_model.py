"""Requirement-traced tests for kallax_acroterion_door (IDs refer to REQUIREMENTS.md)."""
from dataclasses import replace

import pytest
from build123d import Circle, Plane, Pos, Rectangle, Sketch, mirror

from tools.checks import assert_iou_at_least, assert_min_feature_width, bbox2d
from tools.registry import load_model
from tools.sketch import iou

M = load_model("kallax_acroterion_door")
P = M.Params()
REF_RATIO = 672 / 1129   # reference width : height (references/SOURCES.md), 0.594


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
    # nothing protrudes: the door outline is the plain square
    (face,) = fe.faces()
    assert face.outer_wire().bounding_box().size.X == pytest.approx(P.door_w, abs=1e-3)
    assert len(face.outer_wire().edges()) == 4


def test_r3_original_proportions(motif):
    w, h = bbox2d(motif)
    assert h == pytest.approx(P.inner_h, abs=0.1)          # default: fills the field height
    assert w / h == pytest.approx(REF_RATIO, abs=0.02)
    assert w < P.inner_w - 2 * 50                          # side margins stay open


def test_r3_uniform_scale(motif):
    small = M.motif(replace(P, motif_h=240.0))
    (w0, _), (w1, h1) = bbox2d(motif), bbox2d(small)
    # the apex petal tips run into the top rail by their tip radius (clipped at the
    # default size, where that overlap joins them to the rail)
    tip_r = P.petal_prof[-1][1] / 2
    assert 240.0 <= h1 <= 240.0 + tip_r
    assert w1 == pytest.approx(w0 * 240.0 / P.inner_h, abs=0.01)
    assert small.bounding_box().min.Y == pytest.approx(-P.inner_h / 2, abs=0.1)  # on the rail


def test_r4_symmetric(motif):
    assert iou(motif, mirror(motif, about=Plane.YZ)) > 0.999


def test_r5_one_piece(fe, motif):
    assert len(fe.faces()) == 1
    bb = motif.bounding_box()
    assert bb.max.Y == pytest.approx(P.inner_h / 2, abs=0.1)    # apex on the top rail
    assert bb.min.Y == pytest.approx(-P.inner_h / 2, abs=0.1)   # acanthus on the bottom rail


def test_r6_min_feature_width(fe):
    assert_min_feature_width(fe, 3.0)


def test_r7_slits_by_construction():
    prof = M.slit_profile(P)
    assert P.min_slit >= 3.0 and min(w for _, w in prof) >= P.min_slit
    fan = M._fan(P)
    slits = M._slits(P)
    assert len(slits) == P.petals - 1
    # each slit starts inside solid fan (round slit end) and cuts it: it separates the
    # two petals from where they still overlap
    for path, sl in zip(M._slit_paths(P), slits, strict=True):
        start = Pos(*path[0]) * Circle(P.min_slit / 2)
        assert (fan & start).area == pytest.approx(start.area, rel=1e-3)
        assert (fan & sl).area > 0.3 * sl.area


def test_r9_sketch_first(fe):
    sk = M.sketches(P)
    assert set(sk) == {"front_elevation"}
    assert_iou_at_least(sk["front_elevation"], fe, 0.999)
    assert M.build(P) == {}
