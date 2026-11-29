"""Reusable printability / geometry assertions for model tests."""
from __future__ import annotations

from build123d import Part, Shape

from tools.mesh import to_trimesh


def assert_valid_solid(shape: Shape) -> None:
    assert shape.is_valid, "OCCT reports invalid shape"
    assert len(shape.solids()) >= 1, "no solids"
    assert shape.volume > 0, "zero volume"


def assert_watertight(shape: Shape) -> None:
    m = to_trimesh(shape, tolerance=0.1, angular_tolerance=0.3)
    assert m.is_watertight, "exported mesh is not watertight (non-manifold)"


def assert_single_body(shape: Part) -> None:
    n = len(shape.solids())
    assert n == 1, f"expected one connected solid, got {n} (floating islands?)"


def assert_fits_bed(shape: Shape, bed=(250.0, 210.0, 220.0)) -> None:
    """Fits the bed in *some* axis-aligned orientation (sorted dims comparison)."""
    s = shape.bounding_box().size
    dims, bdims = sorted([s.X, s.Y, s.Z]), sorted(bed)
    assert all(d <= b for d, b in zip(dims, bdims)), f"part {dims} does not fit bed {bed}"


def bbox(shape: Shape):
    s = shape.bounding_box().size
    return s.X, s.Y, s.Z
