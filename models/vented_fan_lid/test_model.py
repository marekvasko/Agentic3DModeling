import math

import pytest
from build123d import Plane

from tools.checks import (
    assert_fits_bed,
    assert_iou_at_least,
    assert_min_feature_width,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.mesh import to_trimesh
from tools.registry import load_model
from tools.sketch import section_2d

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


def test_corner_radius(template):
    # R2: the outline is four straight sides joined by four R4 arcs
    edges = template.faces()[0].outer_wire().edges()
    arcs = [e for e in edges if e.geom_type.name == "CIRCLE"]
    assert len(edges) == 8 and len(arcs) == 4
    assert all(e.radius == pytest.approx(4) for e in arcs)
    assert sorted((round(abs(e.arc_center.X), 6), round(abs(e.arc_center.Y), 6))
                  for e in arcs) == [(46, 31)] * 4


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


# --- 3D, design frame: underside on Z=0, top face on Z=3, ribs and pegs below ---------
T = 3.0  # plate thickness the user asked for


@pytest.fixture(scope="module")
def lid():
    return M.assembly()["lid"]


@pytest.fixture(scope="module")
def printed():
    return M.build()["lid"]


def filled(part, x, y, z):
    return part.solids()[0].is_inside((x, y, z))


def flat(points):
    return [v for pt in points for v in pt]


def cut(part, z):
    """Cross-section of the part at height z, as a sketch on XY."""
    return section_2d(part, Plane.XY.offset(z))


def test_plate_envelope(lid, printed):
    assert bbox(M.plate(P)) == pytest.approx((100, 70, 3))                     # R1
    assert bbox(lid) == pytest.approx((100, 70, 3 + 4))
    assert bbox(printed) == pytest.approx((100, 70, 3 + 4))
    bb = lid.bounding_box()
    assert (bb.min.Z, bb.max.Z) == pytest.approx((-4, 3))
    assert (bb.center().X, bb.center().Y) == pytest.approx((0, 0), abs=1e-6)


def test_plate_section_matches_template(lid, template):
    # R13: below the countersinks and dimples the plate *is* the template
    for z in (0.2, 1.0, 1.4):
        section = cut(lid, z)
        assert section.area == pytest.approx(template.area, rel=1e-6)
        assert_iou_at_least(section, template, 0.9999)


def test_top_chamfer(lid):
    # R3: 45 deg x 0.6 mm all round: full outline up to Z = T - 0.6, then shrinking
    # 1 mm in X and Y per 0.5 mm of height, 98.8 x 68.8 at the top face
    assert bbox2d(cut(lid, T - 0.6 - 0.01)) == pytest.approx((100, 70))
    assert bbox2d(cut(lid, T - 0.3)) == pytest.approx((99.4, 69.4), abs=1e-4)
    top = lid.faces().sort_by_distance((0, 0, 100))[0]
    assert top.center().Z == pytest.approx(T)
    assert (top.bounding_box().size.X, top.bounding_box().size.Y) == pytest.approx((98.8, 68.8))
    # the corners are chamfered too (rounded corner R4 -> R3.4 at the top face)
    d = (50 - 4) + (4 - 0.3) * math.cos(math.radians(45))
    assert filled(lid, d - 0.05, (d - 15) - 0.05, T - 0.3 - 0.01) is True
    assert not filled(lid, d + 0.05, (d - 15) + 0.05, T - 0.3 + 0.01)


def test_fan_opening(lid):
    # R4: dia 37 through, centred at (-25, 0)
    for z in (0.05, 1.5, 2.95):
        assert not filled(lid, -25, 0, z)
        for a in range(0, 360, 30):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            assert not filled(lid, -25 + 18.45 * c, 18.45 * s, z)
            assert filled(lid, -25 + 18.55 * c, 18.55 * s, z)


def test_fan_holes(lid):
    # R5: dia 3.4 through, on the 32 mm square around (-25, 0)
    assert xy(M.fan_holes(P)) == [(-41, -16), (-41, 16), (-9, -16), (-9, 16)]
    for x, y in [(-41, -16), (-41, 16), (-9, -16), (-9, 16)]:
        for z in (0.05, 1.5, 2.95):
            assert not filled(lid, x, y, z)
            assert not filled(lid, x + 1.65, y, z) and not filled(lid, x, y - 1.65, z)
            assert filled(lid, x + 1.75, y, z) and filled(lid, x, y - 1.75, z)


def test_dimples(lid):
    # R6: 8 x dia 2, 1 mm deep from the top, on dia 44 around the fan, from 22.5 deg
    want = sorted((round(-25 + 22 * math.cos(math.radians(22.5 + 45 * i)), 6),
                   round(22 * math.sin(math.radians(22.5 + 45 * i)), 6)) for i in range(8))
    assert flat(xy(M.dimples(P))) == pytest.approx(flat(want), abs=1e-5)
    rims = [e for e in lid.edges() if e.geom_type.name == "CIRCLE"
            and math.isclose(e.radius, 1.0, abs_tol=1e-6)
            and math.isclose(e.arc_center.Z, T, abs_tol=1e-6)]
    assert flat(sorted((round(e.arc_center.X, 6), round(e.arc_center.Y, 6))
                       for e in rims)) == pytest.approx(flat(want), abs=1e-5)
    for x, y in want:
        assert not filled(lid, x, y, T - 0.05) and not filled(lid, x, y, T - 0.95)
        assert filled(lid, x, y, T - 1.05)            # blind: floor at 1 mm depth
        assert filled(lid, x, y, 0.05)
        assert not filled(lid, x + 0.95, y, T - 0.5) and filled(lid, x + 1.05, y, T - 0.5)


def test_vent_slots(lid):
    # R7: through slots 2.4 x 30 (round ends), at X = 10, 15 ... 40, long side along Y
    assert xy(M.vents(P)) == [(x, 0) for x in range(10, 41, 5)]
    for x in range(10, 41, 5):
        for z in (0.05, 1.5, 2.95):
            assert not filled(lid, x, 0, z)
            assert not filled(lid, x, 14.95, z) and filled(lid, x, 15.05, z)
            assert not filled(lid, x, -14.95, z) and filled(lid, x, -15.05, z)
            assert not filled(lid, x + 1.15, 0, z) and filled(lid, x + 1.25, 0, z)
            assert not filled(lid, x - 1.15, 0, z) and filled(lid, x - 1.25, 0, z)
    assert filled(lid, 7.5, 0, 1.5) and filled(lid, 42.5, 0, 1.5)  # nothing outside the row
    # the default has round ends; square ends are one parameter away
    square = M.drill_template(M.Params(vent_round_ends=False))
    assert template_area_difference(square) == pytest.approx(7 * 2.4**2 * (1 - math.pi / 4))


def template_area_difference(other):
    return M.drill_template(P).area - other.area


def test_lid_screw_holes(lid):
    # R8: dia 3.4 through, 90 deg countersink dia 6.5 at the top face, 5 mm in
    want = [(-45, -30), (-45, 30), (45, -30), (45, 30)]
    assert xy(M.lid_screws(P)) == want
    mouths = [e for e in lid.edges() if e.geom_type.name == "CIRCLE"
              and math.isclose(e.radius, 3.25, abs_tol=1e-6)]
    assert sorted((round(e.arc_center.X, 6), round(e.arc_center.Y, 6)) for e in mouths) == want
    assert all(e.arc_center.Z == pytest.approx(T) for e in mouths)
    cone_depth = (6.5 - 3.4) / 2  # 90 deg: radius shrinks 1 mm per mm of depth
    for x, y in want:
        for z in (0.05, 1.0, 2.95):
            assert not filled(lid, x, y, z)
            assert not filled(lid, x + 1.65, y, z)
        assert filled(lid, x + 1.75, y, T - cone_depth - 0.05)     # below the cone
        assert not filled(lid, x + 3.2, y, T - 0.01)               # mouth
        assert filled(lid, x - 3.3, y, T - 0.01)
        r_half = 3.25 - 0.5                                        # 0.5 mm down the cone
        assert not filled(lid, x - (r_half - 0.05), y, T - 0.5)
        assert filled(lid, x - (r_half + 0.05), y, T - 0.5)


def below(lid, z):
    """Islands of the cross-section under the plate: (cx, cy, size x, size y, area)."""
    out = []
    for f in cut(lid, z).faces():
        bb = f.bounding_box()
        out.append((round(f.center().X, 4), round(f.center().Y, 4),
                    round(bb.size.X, 4), round(bb.size.Y, 4), f.area))
    return sorted(out)


def test_ribs(lid):
    # R9: 60 x 2 mm, 4 mm tall, outer face 3 mm in from each long edge, centred in X
    assert xy(M.ribs(P)) == [(0, -31), (0, 31)]
    for z in (-0.01, -2.0, -3.4):
        ribs = [i for i in below(lid, z) if i[2] > 10]
        assert [i[:4] for i in ribs] == [(0, -31, 60, 2), (0, 31, 60, 2)]
        assert all(i[4] == pytest.approx(120) for i in ribs)
    assert lid.bounding_box().min.Z == pytest.approx(-4)
    assert filled(lid, 0, 31.95, -2) and not filled(lid, 0, 32.05, -2)   # 35 - 3 = 32
    assert filled(lid, 0, -31.95, -2) and not filled(lid, 0, -32.05, -2)
    assert filled(lid, 0, 31, -3.95) and not filled(lid, 0, 31, -4.05)


def test_rib_lead_in(lid):
    # R10: 0.5 mm x 45 deg on the four edges of each rib's free (bottom) face
    ribs = [i for i in below(lid, -4 + 0.25) if i[2] > 10]
    assert [i[:4] for i in ribs] == [(0, -31, 59.5, 1.5), (0, 31, 59.5, 1.5)]
    ribs = [i for i in below(lid, -4 + 0.001) if i[2] > 10]
    assert [i[2:4] for i in ribs] == [pytest.approx((59, 1), abs=0.01)] * 2


def test_pegs(lid):
    # R11: 3 x dia 3, 4 mm tall, 15 mm pitch along Y, outer side 3 mm in from the
    # right edge (centre at X = 50 - 3 - 1.5 = 45.5)
    assert xy(M.pegs(P)) == [(45.5, -15), (45.5, 0), (45.5, 15)]
    for z in (-0.01, -2.0, -3.99):
        pegs = [i for i in below(lid, z) if i[2] < 10]
        assert [i[:4] for i in pegs] == [(45.5, -15, 3, 3), (45.5, 0, 3, 3), (45.5, 15, 3, 3)]
        assert all(i[4] == pytest.approx(math.pi * 1.5**2, rel=1e-4) for i in pegs)
    assert not filled(lid, 45.5, 0, -4.05)
    assert not filled(lid, 47.05, 0, -2)  # nothing within 3 mm of the right edge


# --- print orientation and printability -----------------------------------------------
def test_printable(printed, lid):
    for part in (printed, lid):
        assert_valid_solid(part)
        assert_single_body(part)
        assert_watertight(part)
    assert_fits_bed(printed)
    assert max(bbox(printed)[:2]) <= 215  # brim/skirt margin
    assert printed.volume == pytest.approx(lid.volume)


def test_print_orientation(printed):
    # R15: top face down on Z=0, ribs and pegs pointing up
    bb = printed.bounding_box()
    assert (bb.min.Z, bb.max.Z) == pytest.approx((0, 7), abs=1e-6)
    on_bed = [f for f in printed.faces() if f.geom_type.name == "PLANE"
              and abs(f.center().Z) < 1e-6 and abs(f.normal_at().Z) > 0.99]
    assert len(on_bed) == 1
    size = on_bed[0].bounding_box().size
    assert (size.X, size.Y) == pytest.approx((98.8, 68.8))      # the chamfered top face
    assert filled(printed, 0, 31, 6.5)                           # a rib, above the plate
    assert filled(printed, 45.5, 0, 6.9)                         # a peg
    assert not filled(printed, -45, 30, 0.5)                     # countersink at the bed
    assert not filled(printed, -45 + 2.5, 30, 0.5)


def test_no_unsupported_overhangs(printed):
    # R15: nothing faces down more steeply than 45 deg, except on the bed and the
    # roofs of the dimples, which are 2 mm bridges (limit 10 mm)
    mesh = to_trimesh(printed, tolerance=0.01, angular_tolerance=0.1)
    # the chamfer and the countersinks are exactly 45 deg; the facets of the meshed
    # cones deviate from that by up to ~1.5 deg, hence the 2.5 deg allowance
    limit = -math.sin(math.radians(45 + 2.5))
    centres = mesh.triangles_center
    down = [c for c, n in zip(centres, mesh.face_normals) if n[2] < limit and c[2] > 1e-6]
    assert down, "the dimple roofs should show up here"
    assert P.dimple_d <= 10
    spots = [(loc.position.X, -loc.position.Y) for loc in M.dimples(P)]  # turned over
    for c in down:
        assert c[2] == pytest.approx(P.dimple_depth, abs=1e-6)
        assert min(math.hypot(c[0] - x, c[1] - y) for x, y in spots) <= P.dimple_d / 2 + 1e-6


def test_structural_minimums():
    # R16 (AGENTS.md section 6)
    assert P.thickness >= 2.0 and P.rib_thickness >= 2.0 and P.peg_d >= 2.0
    assert P.thickness - P.dimple_depth >= 1.2                   # floor under a dimple
    assert P.rib_thickness - 2 * P.rib_lead_in >= 0.8            # flat left on the rib
    assert P.vent_pitch - P.vent_slot_w >= 1.2                   # web between slots
    assert P.screw_inset - P.screw_csk_d / 2 - P.top_chamfer >= 0.8  # land round the csk
    assert P.dimple_d >= 0.8 and P.dimple_depth >= 0.6           # relief minimums
