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
