import math

import pytest

from tools.checks import assert_min_feature_width, bbox2d
from tools.registry import load_model

M = load_model("vented_fan_lid")
P = M.Params()


def xy(locations):
    return sorted((round(loc.position.X, 6), round(loc.position.Y, 6)) for loc in locations)


def circles(wires, d):
    """Centres of the full circles of diameter d among the wires."""
    out = []
    for w in wires:
        es = w.edges()
        if len(es) == 1 and es[0].geom_type.name == "CIRCLE" and math.isclose(
                es[0].radius, d / 2, abs_tol=1e-6):
            out.append((round(es[0].arc_center.X, 6), round(es[0].arc_center.Y, 6)))
    return sorted(out)


# --- 2D deliverable: drill template (R12) ---------------------------------------------
@pytest.fixture(scope="module")
def template():
    return M.sketches()["drill_template"]


def test_template_outline(template):
    assert bbox2d(template) == pytest.approx((100, 70))
    assert len(template.faces()) == 1
    # 1:1, plate centred on the origin
    c = template.bounding_box().center()
    assert (c.X, c.Y) == pytest.approx((0, 0), abs=1e-6)


def test_template_openings(template):
    holes = template.faces()[0].inner_wires()
    assert len(holes) == 1 + 4 + 4 + 7  # fan opening, fan holes, lid screws, vents
    assert circles(holes, 37) == [(-25, 0)]                                    # R4
    # R5 and R8 share Ø3.4: fan holes on the 32 mm square, lid screws 5 mm in
    fan = [(-41, -16), (-41, 16), (-9, -16), (-9, 16)]
    lid = [(-45, -30), (-45, 30), (45, -30), (45, 30)]
    assert circles(holes, 3.4) == sorted(fan + lid)
    slots = [w for w in holes if len(w.edges()) > 1]
    assert len(slots) == 7
    for w, x in zip(sorted(slots, key=lambda w: w.center().X), range(10, 41, 5)):
        bb = w.bounding_box()
        assert (bb.size.X, bb.size.Y) == pytest.approx((2.4, 30))
        assert (bb.center().X, bb.center().Y) == pytest.approx((x, 0), abs=1e-6)


def baked(sketch):
    """The same region with every circular hole rebuilt as location-free geometry.

    Workaround for tools.sketch._offset_wire: a one-edge circle wire that carries a
    location (every `Pos(...) * Circle(...)` hole) is offset about twice its centre, so
    `assert_min_feature_width` would look at holes in the wrong place. Circles made
    directly at their centre are offset correctly.
    """
    from build123d import Edge, Face, Plane, Sketch, Wire

    face = sketch.faces()[0]
    holes = []
    for w in face.inner_wires():
        es = w.edges()
        if len(es) == 1 and es[0].geom_type.name == "CIRCLE":
            c = es[0].arc_center
            w = Wire([Edge.make_circle(es[0].radius, Plane(origin=(c.X, c.Y, 0)))])
        holes.append(Face(w))
    return Sketch() + Face(face.outer_wire()) - holes


def test_template_min_feature(template):
    # R16: no web between openings / to the edge thinner than a 3-perimeter wall
    same = baked(template)
    assert same.area == pytest.approx(template.area, rel=1e-9)
    assert_min_feature_width(same, 1.2)
    # short necks are below the check's extent threshold, so the narrowest one (fan
    # hole <-> fan opening) is checked by hand: hypot(16, 16) - 18.5 - 1.7 = 2.43 mm
    neck = (math.hypot(P.fan_hole_pitch, P.fan_hole_pitch) - P.fan_opening_d - P.fan_hole_d) / 2
    assert neck >= 2.0


def test_min_feature_check_sees_thin_webs():
    # the check is live: slots at 3 mm pitch leave 0.6 mm webs
    thin = M.drill_template(M.Params(vent_pitch=3.0))
    with pytest.raises(AssertionError):
        assert_min_feature_width(baked(thin), 1.2)


def test_vent_count():
    # R7: 7 slots span 6 * 5 + 2.4 = 32.4 <= 36; an 8th would need 37.4
    assert M.vent_count(P) == 7
    xs = [x for x, _ in xy(M.vents(P))]
    assert xs[0] - P.vent_slot_w / 2 >= P.vent_offset_x - P.vent_zone_w / 2
    assert xs[-1] + P.vent_slot_w / 2 <= P.vent_offset_x + P.vent_zone_w / 2
    assert (xs[0] + xs[-1]) / 2 == pytest.approx(25)


@pytest.mark.parametrize("zone,n", [(36, 7), (37.3, 7), (37.4, 8), (2.4, 1), (12.4, 3)])
def test_vent_count_follows_zone(zone, n):
    assert M.vent_count(M.Params(vent_zone_w=zone)) == n
