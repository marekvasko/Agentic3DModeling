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
    for z in (2.0, 7.0, 15.0, 27.0):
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
    """Room for a few rings lying flat (a large ring is about 23 mm across)."""
    z = P.floor_z + 2.5 + P.bowl_floor_r
    sec = section_2d(part, Plane.XY.offset(z)).faces()[0]
    hole = sec.inner_wires()[0].bounding_box().size
    assert min(hole.X, hole.Y) >= 2 * 20


# R5 ---------------------------------------------------------------------------------
def wall_width(ring) -> float:
    """Narrowest place of a ring-shaped section: outer outline to the hole.
    (assert_min_feature_width cannot offset these many-point spline outlines.)"""
    return ring.outer_wire().distance(ring.inner_wires()[0])


@pytest.mark.parametrize("z", [18.5, 20.0, 24.0, 28.0, 31.0, 31.9])
def test_bowl_wall(part, z):
    """Above the floor the section is a ring; the bowl leans inward and the stump
    widens downward, so the wall is thinnest at the rim (where the fillet eats into it)."""
    ring = section_2d(part, Plane.XY.offset(z)).faces()[0]
    assert wall_width(ring) >= 2.0


def test_floor_thickness():
    assert P.floor_thickness >= 2.0
    assert P.sump_h > P.channel_h           # channels open into the sump below its roof


# R6 ---------------------------------------------------------------------------------
def test_floor_falls_to_the_pith(part):
    """The lowest point of the bowl floor is the rim of the pith hole."""
    def floor_z(r, angle):
        column = Rot(0, 0, angle) * Pos(r, 0, P.sump_h + 0.01) * Cylinder(0.2, P.height, align=LO)
        return (part & column).bounding_box().max.Z
    a0, a1 = (loc.orientation.Z for loc in M.crack_locations(P)[:2])
    mid_crack = (a0 + a1) / 2
    zs = [floor_z(r, mid_crack) for r in (P.pith_d / 2 + 0.3, 8.0, 14.0, 20.0)]
    assert zs == sorted(zs) and zs[-1] - zs[0] > 1.0
    assert zs[0] == pytest.approx(P.floor_z, abs=0.1)


def test_water_path_from_bowl_to_outside(part):
    # 1. straight down the pith into the sump
    pith = Pos(0, 0, -1) * Cylinder(P.pith_d / 2 - 0.05, P.floor_z + 2, align=LO)
    assert (part & pith).volume == pytest.approx(0, abs=1e-3)
    # 2. each crack is open from the floor into the sump
    for loc in M.crack_locations(P):
        slot = loc * Pos(P.pith_d / 2 + 2, 0, 0.5) * Box(1.5, P.crack_w - 0.2, P.height)
        assert (part & slot).volume == pytest.approx(0, abs=1e-3)
    # 3. each channel is open from the sump to the outside, along the bed
    for loc in M.channel_locations(P):
        duct = loc * Box(60, P.channel_w - 0.2, P.channel_wall_h - 0.2,
                         align=(Align.MIN, Align.CENTER, Align.MIN))
        assert (part & duct).volume == pytest.approx(0, abs=1e-3)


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


def test_drain_roofs_self_supporting():
    assert P.roof_angle >= 50               # sump cone and channel gables, deg from horizontal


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
                bowl_depth=20.0, crack_valleys=(1, 4))
    part = M.build(p)["stump"]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert bbox(part)[2] == pytest.approx(40.0, abs=0.01)


def test_cracks_lie_over_channels():
    """A crack beside a channel would leave a sliver between them; over one it merges."""
    channels = {round(loc.orientation.Z, 6) for loc in M.channel_locations(P)}
    cracks = [round(loc.orientation.Z, 6) for loc in M.crack_locations(P)]
    assert len(set(cracks)) == len(P.crack_valleys) and set(cracks) <= channels
    assert P.crack_w <= P.channel_w
    assert P.crack_r1 < P.sump_r            # cracks end over the sump


@pytest.mark.parametrize("z", [0.3, 1.5, 3.0, 5.0, 8.0, 11.0])
def test_no_slivers_below_the_floor(part, z):
    """Sections through sump, channels and cracks: the pieces are few and chunky."""
    faces = section_2d(part, Plane.XY.offset(z)).faces()
    assert len(faces) in (1, P.root_count)  # one piece, or one per root between channels
    for f in faces:
        assert f.area > 100
        # compactness: a sliver has much outline for little area
        assert f.area / f.outer_wire().length > 3.0
