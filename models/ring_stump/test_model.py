import itertools
import math
from dataclasses import replace

import pytest
from build123d import Align, Axis, Box, Cylinder, Plane, Pos, Rot

from tools.checks import (
    assert_fits_bed,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
)
from tools.registry import load_model
from tools.sketch import section_2d

M = load_model("ring_stump")
P = M.Params()
LO = (Align.CENTER, Align.CENTER, Align.MIN)


@pytest.fixture(scope="module")
def part():
    return M.build()["stump"]


@pytest.fixture(scope="module")
def body():
    """The loft alone: the outer shape, before bowl and drains are cut."""
    return M.stump_body(P)


def outer(part, z):
    """Outer outline of the stump at height z, holes filled, as a face."""
    from build123d import Face
    faces = section_2d(part, Plane.XY.offset(z)).faces()
    return max((Face(f.outer_wire()) for f in faces), key=lambda f: f.area)


def mean_d(face):
    return 2 * math.sqrt(face.area / math.pi)


# R1 ---------------------------------------------------------------------------------
def test_envelope(part):
    x, y, z = bbox(part)
    assert z == pytest.approx(P.height, abs=0.01)
    assert 80 <= max(x, y) <= 100          # sits beside a tap, takes little room
    assert part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)


# R2 ---------------------------------------------------------------------------------
def test_one_loft_from_thick_ground_to_narrower_top(body):
    eps = 0.05
    ds = [mean_d(outer(body, z)) for z in (eps, P.height / 3, P.height - eps)]
    assert ds[0] == pytest.approx(P.base_d, rel=0.02)
    assert ds[2] == pytest.approx(P.top_d, rel=0.02)
    assert ds[0] > ds[1] > ds[2]
    # root flare: most of the narrowing happens in the lowest third
    assert ds[0] - ds[1] > 2 * (ds[1] - ds[2])
    # the loft's sections run from the ground to the top
    zs = M.section_heights(P)
    assert zs[0] == 0.0 and zs[-1] == pytest.approx(P.height) and zs == sorted(zs)


def test_loft_follows_the_flare_law(body):
    """Between its sections the loft stays on the intended profile."""
    for z in (0.06 * P.height, 0.22 * P.height, 0.47 * P.height, 0.85 * P.height):
        want = M.section(P, z)
        assert outer(body, z).area == pytest.approx(want.area, rel=0.01)


def test_narrows_gradually_without_overhang(body):
    """Every section lies inside the one below it: narrowing all the way, and no bark
    or root overhangs (prints without support)."""
    zs = [0.05 + i * (P.height - 0.6) / 12 for i in range(13)]
    faces = [outer(body, z) for z in zs]
    for lower, upper in itertools.pairwise(faces):
        assert upper.area < lower.area
        stick_out = upper - lower
        area = sum(f.area for f in stick_out.faces()) if stick_out else 0.0
        assert area < 0.02 * upper.area ** 0.5, f"overhang area {area:.3f} mm2"


# R3 ---------------------------------------------------------------------------------
def test_cross_section_is_an_irregular_stump():
    """Lobed roots at the ground, nearly round at the top, never a circle."""
    def spread(z, mean_r):
        rs = [M.radius_at(P, z, 2 * math.pi * i / 360) for i in range(360)]
        return (max(rs) - min(rs)) / mean_r
    assert spread(0.0, P.base_d / 2) > 0.25            # root flare: strongly lobed
    assert 0.05 < spread(P.height, P.top_d / 2) < 0.20  # trunk: out of round, bark ridges
    # roots: as many outward bulges on the ground section as root_count
    rs = [M.radius_at(P, 0.0, 2 * math.pi * i / 720, bark=False) for i in range(720)]
    peaks = sum(rs[i - 1] < rs[i] >= rs[(i + 1) % 720] for i in range(720))
    assert peaks == P.root_count


def test_sections_sketches():
    s = M.sketches()
    assert set(s) == {"section_ground", "section_top"}
    assert s["section_ground"].area > s["section_top"].area
    top = s["section_top"].faces()[0]
    assert len(top.inner_wires()) == 1                           # the bowl mouth
    assert wall_width(top) == pytest.approx(P.wall, abs=0.6)     # even rim, R5


# R4 ---------------------------------------------------------------------------------
def test_bowl_is_open_from_the_top(part):
    # a ring-sized probe dropped from above reaches the floor without touching anything
    probe = Pos(0, 0, P.floor_z + 11.0 * math.tan(math.radians(P.floor_slope))) * Cylinder(
        11.0, P.bowl_depth, align=LO)
    assert (part & probe).volume == pytest.approx(0, abs=1e-3)
    top = part.faces().sort_by(Axis.Z)[-1]
    assert len(top.inner_wires()) == 1
    assert mean_d(outer(part, P.height - 2)) - 2 * P.wall > 40   # mouth wide enough for fingers


def test_bowl_takes_rings(part):
    """A large ring (about 23 mm across) slides down the funnel and comes to rest well
    below the rim; the funnel is at least 40 mm across where it meets the wall."""
    ring_r, band = 11.5, 2.0
    rest = P.floor_z + (ring_r - P.pith_d / 2) * math.tan(math.radians(P.floor_slope))
    ring = Pos(0, 0, rest + 0.05) * Cylinder(ring_r, band, align=LO)
    assert (part & ring).volume == pytest.approx(0, abs=1e-3)
    assert P.height - (rest + band) >= 10
    sec = section_2d(part, Plane.XY.offset(P.height - 6)).faces()[0]
    hole = sec.inner_wires()[0].bounding_box().size
    assert min(hole.X, hole.Y) >= 2 * 20


# R5 ---------------------------------------------------------------------------------
def wall_width(ring) -> float:
    """Narrowest place of a ring-shaped section: outer outline to the hole.
    (assert_min_feature_width cannot offset these many-point spline outlines.)"""
    return ring.outer_wire().distance(ring.inner_wires()[0])


@pytest.mark.parametrize("below_rim", [0.1, 1.0, 3.0, 5.0, 7.0, 9.0])
def test_bowl_wall(part, below_rim):
    """Above the floor the section is a ring; the bowl leans inward and the stump
    widens downward, so the wall is thinnest at the rim (where the fillet eats into it)."""
    ring = section_2d(part, Plane.XY.offset(P.height - below_rim)).faces()[0]
    assert wall_width(ring) >= 2.0


def test_floor_is_a_minimal_bridge_over_the_channels(plain):
    """Measured on the part: over a channel, next to the pith hole, the bowl floor is
    floor_thickness thick (plus what the funnel has risen by there) - the bowl comes
    down as far as it can."""
    loc = M.channel_locations(P)[0]
    for r in (P.pith_d / 2 + 0.3, P.pith_d / 2 + 1.5):
        column = loc * Pos(r, 0, P.channel_h / 2) * Cylinder(0.2, P.height, align=LO)
        bb = (plain & column).bounding_box()
        rise = (r + 0.2 - P.pith_d / 2) * math.tan(math.radians(P.floor_slope))
        assert bb.min.Z == pytest.approx(P.channel_h, abs=0.01)       # flat channel roof
        assert P.floor_thickness - 0.05 <= bb.max.Z - bb.min.Z <= P.floor_thickness + rise + 0.05
    assert P.floor_z == pytest.approx(P.channel_h + P.floor_thickness)
    assert 1.2 <= P.floor_thickness <= 2.0   # minimal, but a printable wall


# R6 ---------------------------------------------------------------------------------
def test_floor_falls_to_the_pith(part):
    """The bowl is a funnel: its floor falls steeply, all the way from the wall, and its
    lowest point is the rim of the pith hole."""
    def floor_z(r, angle):
        column = Rot(0, 0, angle) * Pos(r, 0, P.channel_h + 0.01) * Cylinder(0.2, P.height, align=LO)
        return (part & column).bounding_box().max.Z
    a0, a1 = (loc.orientation.Z for loc in M.crack_locations(P)[:2])
    mid_crack = (a0 + a1) / 2
    rs = (P.pith_d / 2 + 0.3, 6.0, 11.0, 16.0)   # the wall and its fillet start further out
    zs = [floor_z(r, mid_crack) for r in rs]
    assert zs == sorted(zs)
    assert zs[0] == pytest.approx(P.floor_z, abs=0.3)
    for (r_a, z_a), (r_b, z_b) in itertools.pairwise(zip(rs[1:], zs[1:])):
        assert math.degrees(math.atan2(z_b - z_a, r_b - r_a)) == pytest.approx(P.floor_slope, abs=1.0)
    assert P.floor_slope >= 20              # a funnel, not a dish
    # the funnel takes up at least half of the bowl's depth
    assert zs[-1] - zs[0] >= 6


def assert_drains(part, p):
    """Open air all the way: pith, every crack over its full length, every channel."""
    pith = Pos(0, 0, -1) * Cylinder(p.pith_d / 2 - 0.05, p.floor_z + 2, align=LO)
    assert (part & pith).volume == pytest.approx(0, abs=1e-3)
    r0 = p.pith_d / 2
    for loc in M.crack_locations(p):
        # from inside the channel under it to above the rim
        slot = loc * Pos(r0, 0, 0.1) * Box(p.crack_r1 - r0 - 0.1, p.crack_w - 0.2, p.height,
                                           align=(Align.MIN, Align.CENTER, Align.MIN))
        assert (part & slot).volume == pytest.approx(0, abs=1e-3)
    for loc in M.channel_locations(p):
        duct = loc * Pos(r0, 0, 0) * Box(M.ground_reach(p), p.channel_w - 0.2, p.channel_h - 0.2,
                                         align=(Align.MIN, Align.CENTER, Align.MIN))
        assert (part & duct).volume == pytest.approx(0, abs=1e-3)


def test_water_path_from_bowl_to_outside(part):
    assert_drains(part, P)


def test_drains_are_hidden(part):
    """Channel mouths sit in the valleys between roots and stay low; nothing but the
    pith and the cracks shows from above."""
    assert len(M.channel_locations(P)) == P.root_count
    for loc in M.channel_locations(P):
        a = math.radians(loc.orientation.Z)
        r_here = M.radius_at(P, 0.0, a, bark=False)
        assert r_here < P.base_d / 2                               # a valley, not a root
        assert r_here < min(M.radius_at(P, 0.0, a + d, bark=False) for d in (-0.1, 0.1))
    assert P.channel_h <= 4.5
    assert P.channel_w <= 4.0 and P.crack_w <= 2.5 and P.pith_d <= 5.0  # no ring falls in
    # seen from above the bark is untouched: section just above the channels is whole
    sec = section_2d(part, Plane.XY.offset(P.channel_h + 0.3)).faces()
    assert len(sec) == 1


def test_only_overhangs_are_short_flat_bridges(part):
    """Every face of the finished part, sampled: the only surfaces above the bed that
    face down more steeply than 45 deg from vertical are the flat channel roofs, and
    those are bridges no longer than max_bridge."""
    limit = -math.cos(math.radians(45)) - 1e-3
    roofs = 0
    for f in part.faces():
        for u, v in itertools.product((0.1, 0.3, 0.5, 0.7, 0.9), repeat=2):
            pt = f.position_at(u, v)
            # the parameter grid of a trimmed face can lie off the face
            if pt.Z > 0.01 and f.normal_at(pt).Z < limit and f.distance_to(pt) <= 0.01:
                assert f.geom_type.name == "PLANE" and pt.Z == pytest.approx(P.channel_h, abs=1e-6)
                roofs += 1
    assert roofs > 0
    assert P.channel_w <= P.max_bridge <= 10.0
    # where the channels meet under the pith hole the open span is widest: out to where
    # the two closest channels part
    angles = M.valley_angles(P)
    gaps = [(b - a) % 360 for a, b in zip(angles, angles[1:] + angles[:1])]
    hub_r = P.channel_w / 2 / math.sin(math.radians(min(gaps)) / 2)
    assert 2 * hub_r <= P.max_bridge


def test_underside_is_only_hole_and_channels(plain):
    """No chamber under the floor: at mid channel height the void is the pith hole and
    the channels, nothing wider."""
    z = P.channel_h / 2
    near = P.pith_d / 2 + P.channel_w        # just outside the hub
    for a, b in itertools.pairwise(M.valley_angles(P)):
        post = Rot(0, 0, (a + b) / 2) * Pos(near, 0, z) * Cylinder(0.3, 0.5)
        assert (plain & post).volume == pytest.approx(post.volume, rel=1e-3)


# R7 ---------------------------------------------------------------------------------
def test_printable(part):
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)


def test_overshoot_does_not_change_the_solid(part):
    other = M.build(replace(P, cut_overshoot=2.5))["stump"]
    assert other.volume == pytest.approx(part.volume, rel=1e-6)


def test_other_params_build():
    p = replace(P, height=40.0, base_d=95.0, top_d=66.0, root_count=6, flare=2.0,
                channel_h=4.0, crack_valleys=(1, 4))
    part = M.build(p)["stump"]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert bbox(part)[2] == pytest.approx(40.0, abs=0.01)
    assert_drains(part, p)


@pytest.mark.parametrize("roots", [3, 4, 6, 7])
def test_root_counts(roots):
    """Other root counts: channels in real valleys, drains open, and the cut removed
    exactly what cutting the cutters one at a time removes."""
    p = replace(P, root_count=roots)
    part = M.build(p)["stump"]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_drains(part, p)
    valleys = M.valley_angles(p)
    assert len(valleys) == roots
    for a in valleys:
        assert M.radius_at(p, 0.0, math.radians(a), bark=False) < p.base_d / 2
    blank = M.stump_body(p) - M.bowl_cutter(p)
    one_by_one = blank
    for c in [*M.sump_cutters(p), *M.crack_cutters(p)]:
        one_by_one = one_by_one - c
    together = blank - M.sump_cutters(p) - M.crack_cutters(p)
    assert together.volume == pytest.approx(one_by_one.volume, rel=1e-6)


@pytest.mark.parametrize("bad", [{"floor_slope": 0.0}, {"channel_h": 25.0},
                                 {"channel_w": 12.0}, {"base_d": 60.0}])
def test_unworkable_params_are_refused(bad):
    with pytest.raises(ValueError):
        replace(P, **bad)


def test_cracks_lie_over_channels():
    """A crack beside a channel would leave a sliver between them; over one it merges."""
    channels = {round(loc.orientation.Z, 6) for loc in M.channel_locations(P)}
    cracks = [round(loc.orientation.Z, 6) for loc in M.crack_locations(P)]
    assert len(set(cracks)) == len(P.crack_valleys) and set(cracks) <= channels
    assert P.crack_w < P.channel_w


@pytest.mark.parametrize("z", [0.3, 1.5, 2.9, 5.0, 8.0, 11.0])
def test_no_slivers_below_the_floor(part, z):
    """Sections through channels, cracks and the funnel: the pieces are few and chunky."""
    faces = section_2d(part, Plane.XY.offset(z)).faces()
    assert len(faces) in (1, P.root_count)  # one piece, or one per root between channels
    for f in faces:
        assert f.area > 100
        # compactness: a sliver has much outline for little area
        assert f.area / f.outer_wire().length > 3.0


# R9 ---------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def plain():
    return M.build()["stump_no_cracks"]


def test_variant_without_cracks(part, plain):
    """Same stump, but the pith hole is the only opening in the bowl floor."""
    assert set(M.build()) == {"stump", "stump_no_cracks"}
    assert_valid_solid(plain)
    assert_single_body(plain)
    assert_watertight(plain)
    assert_fits_bed(plain)
    assert bbox(plain) == pytest.approx(bbox(part), abs=1e-6)
    # where the other variant has its cracks, this one is solid floor
    assert plain.volume - part.volume > 50
    for loc in M.crack_locations(P):
        r = (P.pith_d / 2 + P.crack_r1) / 2
        z = P.floor_z + (r - P.pith_d / 2) * math.tan(math.radians(P.floor_slope)) - 1.5
        probe = loc * Pos(r, 0, z) * Box(1.5, P.crack_w - 0.2, 1.0)
        assert (plain & probe).volume == pytest.approx(probe.volume, rel=1e-3)
        assert (part & probe).volume == pytest.approx(0, abs=1e-3)
    # one hole in the floor just above the pith rim, and it is the pith
    z = P.floor_z + 0.3
    floor = section_2d(plain, Plane.XY.offset(z)).faces()
    assert len(floor) == 1 and len(floor[0].inner_wires()) == 1
    # still drains: pith and every channel are open
    assert_drains(plain, replace(P, crack_valleys=()))
