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


def test_thin_regions_at_placed_circles():
    """A circle placed with a Location is checked where it is (its offset used to land
    at twice its centre, so webs next to round holes were never seen)."""
    from build123d import Ellipse, GridLocations, Rot

    from tools.sketch import _offset_wire

    for hole in (Pos(-45, -30) * Circle(1.7), Rot(0, 0, 30) * Pos(-45, -30) * Circle(1.7)):
        wire = hole.faces()[0].outer_wire()
        grown = _offset_wire(wire, 0.6, arc=False)[0]
        assert tuple(grown.bounding_box().center()) == pytest.approx(
            tuple(wire.bounding_box().center()), abs=1e-6)
        assert grown.bounding_box().size.X == pytest.approx(2 * (1.7 + 0.6), abs=1e-6)

    tiny = (Pos(3, 2) * Circle(0.5)).faces()[0].outer_wire()
    assert _offset_wire(tiny, -0.6, arc=True) == []      # vanishes (OCCT itself crashes here)
    oval = (Pos(10, 3) * Rot(0, 0, 30) * Ellipse(3, 2)).faces()[0].outer_wire()
    assert tuple(_offset_wire(oval, 0.5, arc=False)[0].center()) == pytest.approx((10, 3, 0), abs=1e-3)

    plate = Sketch() + Rectangle(100, 70)
    assert_min_feature_width(plate - Pos(-24, 0) * Circle(1.7), 1.2)
    assert_min_feature_width(plate - GridLocations(30, 20, 2, 2) * Circle(1.7), 1.2)
    with pytest.raises(AssertionError):             # 0.5 mm web to the edge
        assert_min_feature_width(plate - Pos(-47.8, 0) * Circle(1.7), 1.2)
    # 0.6 mm web between two holes: a neck shorter than the default extent (2 * w), so
    # it is only reported when asked for short regions - and then between the holes
    close = plate - GridLocations(4, 0, 2, 1) * Circle(1.7)
    lost = thin_regions(close, 1.2, min_extent=0.3)
    assert any(abs(f.center().X) < 0.1 and abs(f.center().Y) < 0.1 for f in lost)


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


def test_svg_separate_shapes_nest_as_holes(tmp_path):
    """Hand-drawn SVGs (Inkscape) often have the outline and hole as separate shapes."""
    p = tmp_path / "user.svg"
    p.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="60mm" height="40mm" '
        'viewBox="0 0 60 40">'
        '<rect x="0" y="0" width="60" height="40" fill="grey"/>'
        '<circle cx="30" cy="20" r="8" fill="white"/></svg>'
    )
    sk = import_reference(p)
    assert len(sk.faces()) == 1
    assert len(sk.faces()[0].inner_wires()) == 1
    assert sk.area == pytest.approx(60 * 40 - 3.14159265 * 64, rel=1e-3)


def test_render_with_extra_layers(plate, tmp_path):
    from build123d import Rectangle

    from tools.sketch import render_sketch

    out = render_sketch(plate, tmp_path / "x.png", extra={"cut": Sketch() + Rectangle(5, 5)},
                        overlay=plate)
    assert out.stat().st_size > 1000
