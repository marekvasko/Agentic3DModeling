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


# Default printer: Creality Ender 3 S1 (X, Y, Z) in mm — see AGENTS.md §5
BED = (220.0, 220.0, 270.0)


def assert_fits_bed(shape: Shape, bed=BED) -> None:
    """Fits the bed in *some* axis-aligned orientation (sorted dims comparison)."""
    s = shape.bounding_box().size
    dims, bdims = sorted([s.X, s.Y, s.Z]), sorted(bed)
    assert all(d <= b for d, b in zip(dims, bdims)), f"part {dims} does not fit bed {bed}"


def bbox(shape: Shape):
    s = shape.bounding_box().size
    return s.X, s.Y, s.Z


# ----------------------------------------------------------------- 2D sketch checks
def bbox2d(sketch) -> tuple[float, float]:
    s = sketch.bounding_box().size
    return s.X, s.Y


def assert_iou_at_least(actual, reference, min_iou: float = 0.98) -> None:
    """Planar regions must overlap (intersection/union) by at least `min_iou`."""
    from tools.sketch import iou

    v = iou(actual, reference)
    assert v >= min_iou, f"sketch IoU {v:.4f} < {min_iou} vs reference"


def assert_min_feature_width(sketch, min_width: float, min_extent: float | None = None) -> None:
    """No region of the sketch is narrower than `min_width` (sharp tips included)."""
    from tools.sketch import thin_regions

    thin = thin_regions(sketch, min_width, min_extent)
    where = [(round(f.center().X, 1), round(f.center().Y, 1)) for f in thin]
    assert not thin, f"{len(thin)} region(s) thinner than {min_width} mm at {where}"
