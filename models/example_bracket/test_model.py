import math

import pytest

from tools.checks import (
    assert_fits_bed,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
)
from tools.registry import load_model

M = load_model("example_bracket")


@pytest.fixture(scope="module")
def part():
    return M.build()["bracket"]


def test_dimensions(part):
    x, y, z = bbox(part)
    assert math.isclose(x, 30, abs_tol=0.01)
    assert math.isclose(y, 40, abs_tol=0.01)
    assert math.isclose(z, 40, abs_tol=0.01)


def test_wall_thickness():
    assert M.Params().thickness >= 1.2


def test_holes(part):
    p = M.Params()
    circles = [e for e in part.edges() if e.geom_type.name == "CIRCLE"
               and math.isclose(e.radius, p.hole_d / 2, abs_tol=1e-3)]
    assert len(circles) == 8  # 2 legs x 2 holes x 2 rims
    # rows are centred on the leg, hole_pitch apart, hole_from_corner along the leg
    xs = sorted({round(e.arc_center.X, 3) for e in circles})
    assert xs == [-p.hole_pitch / 2, p.hole_pitch / 2]
    base_rims = [e for e in circles if math.isclose(e.arc_center.Z, 0, abs_tol=1e-6)]
    wall_rims = [e for e in circles if math.isclose(e.arc_center.Y, 0, abs_tol=1e-6)]
    assert len(base_rims) == len(wall_rims) == 2
    assert all(math.isclose(e.arc_center.Y, p.hole_from_corner, abs_tol=1e-6) for e in base_rims)
    assert all(math.isclose(e.arc_center.Z, p.hole_from_corner, abs_tol=1e-6) for e in wall_rims)


def test_hole_row_follows_params():
    p = M.Params(hole_count=3, hole_pitch=10.0)
    part = M.build(p)["bracket"]
    circles = [e for e in part.edges() if e.geom_type.name == "CIRCLE"
               and math.isclose(e.radius, p.hole_d / 2, abs_tol=1e-3)]
    assert sorted({round(e.arc_center.X, 3) for e in circles}) == [-10.0, 0.0, 10.0]
    assert_valid_solid(part)


def test_printable(part):
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)


# --- 2D: reference drawing as requirement (R5) and sketch deliverable (R6) ---------
def test_side_profile_matches_reference(part):
    from build123d import Plane

    from tools.checks import assert_iou_at_least
    from tools.registry import MODELS_DIR
    from tools.sketch import import_reference, section_2d

    ref = import_reference(MODELS_DIR / "example_bracket/references/side_profile.dxf")
    # cut between the holes; plane local X = model Y (depth), local Y = model Z (height)
    profile = section_2d(part, Plane.YZ)
    assert_iou_at_least(profile, ref, 0.98)  # fillet is the only intended deviation


def test_drill_template():
    from tools.checks import assert_min_feature_width, bbox2d

    tpl = M.sketches()["drill_template"]
    assert bbox2d(tpl) == pytest.approx((30, 40))
    holes = tpl.faces()[0].inner_wires()
    assert len(holes) == M.Params().hole_count
    assert_min_feature_width(tpl, 1.2)
