"""Tests for the 2D sketch tooling itself."""
import pytest
from build123d import Align, Box, Circle, Plane, Pos, Rectangle, Sketch, Triangle

from tools.checks import assert_iou_at_least, assert_min_feature_width
from tools.sketch import export_sketch, import_reference, iou, section_2d, thin_regions


@pytest.fixture
def plate():
    sk = Sketch() + Pos(10, 5) * Rectangle(60, 40, align=Align.MIN)
    return sk - Pos(40, 25) * Circle(8)


@pytest.mark.parametrize("fmt", ["svg", "dxf"])
def test_roundtrip_preserves_geometry(plate, tmp_path, fmt):
    paths = export_sketch(plate, tmp_path, "plate")
    assert all(p.exists() for p in paths)
    back = import_reference(tmp_path / f"plate.{fmt}")
    bb = back.bounding_box()
    assert (round(bb.min.X, 3), round(bb.min.Y, 3)) == (10, 5)  # no flip / no re-align
    assert (round(bb.max.X, 3), round(bb.max.Y, 3)) == (70, 45)
    assert len(back.faces()) == 1 and len(back.faces()[0].inner_wires()) == 1  # hole kept
    assert_iou_at_least(back, plate, 0.999)


def test_iou_detects_difference(plate):
    shifted = Pos(5, 0) * plate
    assert iou(plate, plate) == pytest.approx(1.0)
    assert iou(plate, shifted) < 0.9


def test_thin_regions():
    frame = Sketch() + Rectangle(50, 50) - Rectangle(46, 46)  # 2 mm walls
    assert_min_feature_width(frame, 1.2)
    assert thin_regions(frame, 3.0)
    with_bar = frame + Rectangle(0.8, 46)
    lost = thin_regions(with_bar, 1.2)
    assert len(lost) == 1 and lost[0].area == pytest.approx(0.8 * 46, rel=0.01)
    sharp = Sketch() + Triangle(a=40, b=40, C=20)  # 20° tip is a printability problem
    assert thin_regions(sharp, 1.2)


def test_section_2d():
    box = Box(10, 20, 30, align=Align.MIN)
    sec = section_2d(box, Plane.YZ.offset(5))
    s = sec.bounding_box().size
    assert (round(s.X, 3), round(s.Y, 3)) == (20, 30)


def test_raster_rejected(tmp_path):
    p = tmp_path / "photo.png"
    p.write_bytes(b"\x89PNG")
    with pytest.raises(ValueError, match="raster"):
        import_reference(p)
