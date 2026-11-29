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
    circles = [e for e in part.edges() if e.geom_type.name == "CIRCLE"
               and math.isclose(e.radius, 4.5 / 2, abs_tol=1e-3)]
    assert len(circles) == 4  # 2 holes x 2 rims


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
    # cut beside the holes; plane local X = model Y (depth), local Y = model Z (height)
    profile = section_2d(part, Plane.YZ.offset(10))
    assert_iou_at_least(profile, ref, 0.98)  # fillet is the only intended deviation


def test_drill_template():
    from tools.checks import assert_min_feature_width, bbox2d

    tpl = M.sketches()["drill_template"]
    assert bbox2d(tpl) == pytest.approx((30, 40))
    hole = tpl.faces()[0].inner_wires()
    assert len(hole) == 1
    assert_min_feature_width(tpl, 1.2)
