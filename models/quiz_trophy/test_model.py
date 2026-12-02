import itertools
import math
from dataclasses import replace

import numpy as np
import pytest
from build123d import Plane, Pos, Sketch, Vector
from matplotlib.path import Path as MplPath
from scipy import ndimage

from tools.checks import (
    assert_fits_bed,
    assert_iou_at_least,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
)
from tools.mesh import to_trimesh
from tools.registry import load_model
from tools.sketch import _wire_xy, iou, section_2d

M = load_model("quiz_trophy")
MEDAL = load_model("quiz_medal")
P = M.Params()
OVERHANG_NZ = -math.cos(math.radians(P.max_overhang)) - 0.02   # mesh slack


@pytest.fixture(scope="module")
def parts():
    return M.build()


@pytest.fixture(scope="module")
def asm():
    return M.assembly()


@pytest.fixture(scope="module")
def meshes(parts):
    return {k: to_trimesh(v, tolerance=0.05, angular_tolerance=0.1) for k, v in parts.items()}


def bbox(part):
    """(min, max) corners of the part's bounding box."""
    bb = part.bounding_box()
    return tuple(bb.min), tuple(bb.max)


def downward(mesh, z_min=0.3):
    """Mask of the triangles that face down steeper than max_overhang, off the bed."""
    return (mesh.face_normals[:, 2] < OVERHANG_NZ) & (mesh.triangles_center[:, 2] > z_min)


def thin_spots(sketch, width, px=0.04):
    """(x, y, extent) of every region of the sketch narrower than `width`: opening with a
    disc of diameter `width` on a raster of `px` mm (as quiz_medal's tests do; OCCT
    cannot offset the monogram's spline outlines). Chips shorter than 2 x width are
    ignored, one pixel of slack keeps raster noise out."""
    bb = sketch.bounding_box()
    xs = np.arange(bb.min.X - 1, bb.max.X + 1, px)
    ys = np.arange(bb.min.Y - 1, bb.max.Y + 1, px)
    mask = np.zeros((len(ys), len(xs)), bool)
    for f in sketch.faces():
        fb = f.bounding_box()
        i0, i1 = np.searchsorted(xs, [fb.min.X - px, fb.max.X + px])
        j0, j1 = np.searchsorted(ys, [fb.min.Y - px, fb.max.Y + px])
        gx, gy = np.meshgrid(xs[i0:i1], ys[j0:j1])
        pts = np.column_stack([gx.ravel(), gy.ravel()])
        for wire in [f.outer_wire(), *f.inner_wires()]:          # even-odd: holes stay open
            mask[j0:j1, i0:i1] ^= MplPath(_wire_xy(wire)).contains_points(pts).reshape(gx.shape)
    r = width / 2 / px - 1.0
    core = ndimage.distance_transform_edt(mask) > r
    opened = ndimage.distance_transform_edt(~core) <= r
    labels, _ = ndimage.label(mask & ~opened)
    spots = []
    for sl in ndimage.find_objects(labels):
        extent = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) * px
        if extent > 2 * width:
            spots.append((round(float(xs[(sl[1].start + sl[1].stop) // 2]), 1),
                          round(float(ys[(sl[0].start + sl[0].stop) // 2]), 1),
                          round(extent, 1)))
    return spots


# --- R1 parts, printability basics ------------------------------------------------------
def test_r1_two_parts_valid_single_watertight_on_bed(parts):
    assert set(parts) == {"base", "trophy"}
    for name, part in parts.items():
        assert_valid_solid(part)
        assert_watertight(part)
        assert_single_body(part)
        assert_fits_bed(part)
        lo, hi = bbox(part)
        assert abs(lo[2]) < 1e-6, f"{name} does not stand on Z = 0"
        assert max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) <= 215, name


def test_r1_assembly_stacks_without_clash(asm):
    lo, _ = bbox(asm["trophy"])
    assert lo[2] == pytest.approx(P.base_h, abs=1e-6)      # stands on the base's top face
    clash = asm["base"] & asm["trophy"]
    assert clash.volume < 1e-3                               # the peg sits in the socket


def test_r1_envelope(asm):
    lo, hi = bbox(asm["base"])
    assert hi[0] - lo[0] == pytest.approx(2 * P.base_r, abs=0.01)
    assert bbox(asm["trophy"])[1][2] == pytest.approx(P.rim_z + P.cup_wall / 2, abs=0.05)
    assert 200 <= P.rim_z <= 270                              # a trophy, not a figurine


# --- R2 base: revolved plinth, plaque, peg ---------------------------------------------
def test_r2_base_is_revolved_with_a_flat_plaque_in_front(asm):
    base = asm["base"]
    # behind the plaque the outline is round (revolve): radius at the back = drum radius
    back = section_2d(base, Plane(origin=(0, 0, (P.drum_bottom + P.base_drum_top) / 2)))
    bb = back.bounding_box()
    assert bb.max.Y == pytest.approx(P.base_drum_r, abs=0.05)
    assert bb.max.X == pytest.approx(P.base_drum_r, abs=0.05)
    # the plaque: one flat face whose normal leans back by plaque_tilt, facing the front
    n = M.plaque_plane(P).z_dir
    pl = M.plaque_plane(P)
    flat = [f for f in base.faces() if f.geom_type.name == "PLANE"
            and (f.normal_at() - n).length < 1e-6
            and abs(pl.to_local_coords(f.center()).Z) < 1e-6]   # not the letters' tops
    assert sum(f.area for f in flat) > 2000          # the plaque (around the relief)
    assert math.degrees(math.atan2(n.Z, -n.Y)) == pytest.approx(P.plaque_tilt)


def test_r2_base_steps_in_going_up():
    """Every step of the plinth goes in (45 deg) while going up: no overhang."""
    pts = M.base_profile(P)[:7]
    for (r0, z0), (r1, z1) in itertools.pairwise(pts[1:]):
        assert z1 >= z0 and r1 - r0 <= (z1 - z0) + 1e-9


def test_r2_base_overhangs_only_under_the_relief(meshes):
    """The base prints upright without support: what faces down steeper than 45 deg is
    the underside of the relief letters on the plaque (short, <= relief height)."""
    mesh = meshes["base"]
    bad = downward(mesh)
    pl = M.plaque_plane(P)
    o, n = np.array(tuple(pl.origin)), np.array(tuple(pl.z_dir))
    h = (mesh.triangles_center[bad] - o) @ n
    assert np.all((h > -0.05) & (h < P.text_relief + P.logo_extra + 0.05))


def test_r2_peg_and_socket_keyed(asm):
    peg_top = section_2d(asm["base"], Plane(origin=(0, 0, P.base_h + P.peg_h / 2)))
    hole = section_2d(asm["trophy"], Plane(origin=(0, 0, P.base_h + P.peg_h / 2)))
    pb = peg_top.bounding_box()
    assert pb.max.Y == pytest.approx(P.peg_r - P.peg_flat, abs=0.01)   # the D's flat, at +Y
    assert pb.min.Y == pytest.approx(-P.peg_r, abs=0.01)
    inner = [w for f in hole.faces() for w in f.inner_wires()]
    assert len(inner) == 1
    ib = inner[0].bounding_box()
    assert ib.min.Y == pytest.approx(-P.peg_r - P.joint_clearance, abs=0.01)
    assert ib.max.Y == pytest.approx(P.peg_r - P.peg_flat + P.joint_clearance, abs=0.01)


# --- R3 plaque: logo + who it goes to --------------------------------------------------
def test_r3_plaque_relief_is_the_plaque_sketch(asm):
    pl = M.plaque_plane(P)
    art = M.sketches()["plaque"]
    low = section_2d(asm["base"], pl.offset(P.text_relief / 2))
    high = section_2d(asm["base"], pl.offset(P.text_relief + P.logo_extra / 2))
    # the sections also cut the base's body below the plaque's bottom edge: keep v > 0
    on_plaque = lambda sk: Sketch() + [f for f in sk.faces() if f.bounding_box().min.Y > -0.01]
    assert_iou_at_least(on_plaque(low), art, 0.98)
    assert_iou_at_least(on_plaque(high), M.plaque_art(P)["high"], 0.98)


def test_r3_logo_is_the_medals_monogram():
    lg = M.logo(P)["all"]
    m = MEDAL.monogram(MEDAL.Params(monogram_h=P.logo_h))["all"]
    c = m.bounding_box().center()
    assert iou(lg, Pos(-c.X, -c.Y) * m) > 0.999
    assert lg.bounding_box().size.Y == pytest.approx(m.bounding_box().size.Y)


def test_r3_wording_and_sizes():
    """Two centred lines, each the medal's lettering on its baseline at its capital
    height (they fit at the default size, so nothing shrinks)."""
    txt = M.plaque_text(P)
    for txt_, v, cap in ((P.awarded_to, P.awarded_v, P.awarded_cap_h),
                         (P.title, P.title_v, P.title_cap_h)):
        line = Sketch() + [f for f in txt.faces() if v - 2 < f.center().Y < v + cap]
        assert iou(line, Pos(0, v) * M.lettering(txt_, cap)) > 0.999
        assert M.lettering("H", cap).bounding_box().size.Y == pytest.approx(cap)
    assert min(P.awarded_cap_h, P.title_cap_h) >= 4


def test_r3_everything_inside_the_plaque_with_margin():
    """Lettering and logo stay plaque_margin inside the plaque face's outline."""
    for f in M.sketches()["plaque"].faces():
        bb = f.bounding_box()
        assert bb.min.Y >= P.plaque_margin - 0.15          # round letters dip under
        assert bb.max.Y <= M.plaque_height(P) - P.plaque_margin
        for v in (bb.min.Y, bb.max.Y):
            assert max(abs(bb.min.X), abs(bb.max.X)) <= M.plaque_half_width(P, v) - P.plaque_margin + 1e-6


def test_r3_long_name_shrinks_to_fit():
    q = replace(P, awarded_to="ANNA NOVAKOVA + PETR DVORAK")
    txt = M.plaque_text(q)
    line = [f for f in txt.faces() if f.bounding_box().max.Y < q.title_v]
    w = (Sketch() + line).bounding_box()
    assert max(abs(w.min.X), abs(w.max.X)) <= M.plaque_half_width(q, q.awarded_v) - q.plaque_margin + 1e-6


def test_r3_relief_min_feature_width():
    """No feature of the plaque relief narrower than 0.8 mm, except the monogram's
    tapering serif / strand tips (as on the medal, R10 there): <= 4.5 mm long."""
    spots = thin_spots(M.sketches()["plaque"], 0.8)
    assert all(extent <= 4.5 for _, _, extent in spots), spots
    assert len(spots) <= 8, spots
    text_spots = thin_spots(M.plaque_text(P), 0.8)
    assert not text_spots, text_spots


# --- R4 double helix: two strands, path following, widening ----------------------------
def test_r4_two_strands_half_a_turn_apart(asm):
    """Between the rungs, a horizontal section of the stem is two strand sections whose
    centres lie on the helix radius, at theta and theta + 180 deg."""
    zs = [z + P.rung_pitch / 2 for z in M.rung_heights(P)[:-3]]
    for z in zs:
        sec = section_2d(asm["trophy"], Plane(origin=(0, 0, z)))
        faces = sec.faces()
        assert len(faces) == 2, (z, len(faces))
        th = M.theta_at(P, z)
        centres = [f.center() for f in faces]
        r = [math.hypot(c.X, c.Y) for c in centres]
        assert r == pytest.approx([M.helix_r_at(P, z)] * 2, abs=0.3)
        assert (centres[0] + centres[1]).length < 0.3                       # opposite
        ang = [math.atan2(c.Y, c.X) for c in centres]
        assert min(abs(math.remainder(a - th, 2 * math.pi)) for a in ang) < math.radians(2)


def test_r4_strand_is_a_round_section_swept_along_the_path():
    """Every ~2 mm along the path, the strand's section square to the path is one round
    disc of strand_d centred on the path."""
    strand, path = M.strands(P)[0], M.strand_path(P)
    for t in np.linspace(0.01, 0.99, int(path.length / 2)):
        c = path @ t
        if c.Z > M.strand_top(P) - P.ball_d:           # the ball at the end
            continue
        sec = section_2d(strand, Plane(origin=c, z_dir=path % t))
        assert sec.area == pytest.approx(math.pi * P.strand_r ** 2, rel=0.02), c.Z
        assert sec.faces()[0].center().length < 0.05, c.Z


def test_r4_strand_surface_is_clean():
    """The swept surface does not fold (a spinning Frenet frame folds it): its mesh is
    watertight and nothing on it but the start, inside the collar, looks down steeper
    than the strand's own slope allows."""
    strand = M.strands(P)[0]
    mesh = to_trimesh(strand, tolerance=0.05, angular_tolerance=0.1)
    assert mesh.is_watertight
    up = mesh.triangles_center[:, 2] > P.stem_z0
    away = np.abs(mesh.triangles_center[:, 2] - M.strand_top(P)) > P.ball_d / 2 + 0.3
    bad = (mesh.face_normals[:, 2] < OVERHANG_NZ) & up & away
    assert mesh.area_faces[bad].sum() < 0.5


def test_r4_steep_neck_is_refused():
    """A short steep neck would fold the swept strand: it is refused, not built."""
    assert M.inward_curvature(P) > 0
    steep = replace(P, cup_neck_h=14.0, cup_neck_r=18.0, cup_bowl_slope=0.7, cup_floor=16.0)
    assert M.inward_curvature(steep) < 0
    with pytest.raises(ValueError, match="neck"):
        M.strands(steep)


def test_r4_helix_widens_into_the_cup():
    zs = np.linspace(P.stem_z0, M.strand_top(P), 200)
    r = [M.helix_r_at(P, z) for z in zs]
    assert all(b >= a - 1e-9 for a, b in itertools.pairwise(r))                       # wider and wider
    assert r[0] == pytest.approx(P.helix_r0) and M.helix_r_at(P, P.cup_z0) == pytest.approx(P.helix_r1)
    assert P.helix_r1 / P.helix_r0 >= 2
    # smooth hand-over to the cup: radius and slope continuous at the cup's foot
    e = 1e-4
    assert M.helix_r_at(P, P.cup_z0 + e) == pytest.approx(M.helix_r_at(P, P.cup_z0 - e), abs=1e-3)
    assert M.cup_slope_at(P, P.cup_z0) == pytest.approx(P.stem_slope)
    zn = P.cup_z0 + P.cup_neck_h
    assert M.cup_slope_at(P, zn - e) == pytest.approx(M.cup_slope_at(P, zn + e), abs=1e-3)


def test_r4_strands_twist_and_climb_the_cup():
    s = M.helix_samples(P)
    turns_stem = (M.theta_at(P, P.cup_z0) - s[0][2]) / (2 * math.pi)
    turns_cup = (s[-1][2] - M.theta_at(P, P.cup_z0)) / (2 * math.pi)
    assert turns_stem >= 1.0 and turns_cup > 0.1
    # on the cup, the strand's centre is strand_proud outside the wall
    for z in np.linspace(P.cup_z0 + 1, M.strand_top(P), 10):
        assert M.helix_r_at(P, z) - M.cup_r_at(P, z) == pytest.approx(P.strand_proud)
    assert M.strand_top(P) < P.rim_z


def test_r4_strands_print_without_support():
    """The strands' centre line keeps helix_angle (>= 45 deg) to the horizontal, so the
    swept round section never overhangs more than 45 deg."""
    path = M.strand_path(P)
    worst = min(math.degrees(math.asin(path.tangent_at(i / 600).Z)) for i in range(601))
    assert worst >= max(P.helix_angle - 0.5, 45.0)


# --- R5 rungs ----------------------------------------------------------------------------
def test_r5_rungs_horizontal_through_the_axis_and_into_both_strands():
    a, b = M.strands(P)
    for z, r in zip(M.rung_heights(P), M.rungs(P)):
        lo, hi = to_trimesh(r, tolerance=0.01).bounds[:, 2]
        assert (lo + hi) / 2 == pytest.approx(z, abs=0.02)
        assert hi - lo == pytest.approx(P.rung_flare_d, abs=0.05)           # horizontal
        th, R = M.theta_at(P, z), M.helix_r_at(P, z)
        end = Vector(R * math.cos(th), R * math.sin(th), z)
        assert a.is_inside(end) and b.is_inside(-end + Vector(0, 0, 2 * z))
        assert r.is_inside(Vector(0, 0, z))


def test_r5_rung_is_a_rod_with_flared_ends():
    length = 2 * P.helix_r1
    r = M.rung(P, length)
    mid = section_2d(r, Plane.YZ)
    assert mid.area == pytest.approx(math.pi * (P.rung_d / 2) ** 2, rel=0.01)
    end = section_2d(r, Plane.YZ.offset(length / 2 - 0.01))
    assert end.area == pytest.approx(math.pi * (P.rung_flare_d / 2) ** 2, rel=0.03)
    # the flare ends rung_taper outside the strand, smoothly (tangent to the rod)
    edge = section_2d(r, Plane.YZ.offset(length / 2 - P.strand_r - P.rung_taper + 0.05))
    assert edge.area == pytest.approx(math.pi * (P.rung_d / 2) ** 2, rel=0.02)


def test_r5_rung_spans_and_count():
    spans = M.rung_spans(P)
    assert len(spans) >= 10
    assert max(spans) <= P.rung_max_span
    pitch = np.diff(M.rung_heights(P))
    assert np.allclose(pitch, P.rung_pitch)


def test_r5_trophy_overhangs_are_rungs_and_balls_only(meshes):
    """Printed upright on its collar: the only faces looking down steeper than 45 deg
    are the rungs' undersides (bridges, R5 exception) and the bottom of the two balls."""
    mesh = meshes["trophy"]
    bad = downward(mesh)
    z = mesh.triangles_center[:, 2] + P.base_h
    near_rung = np.abs(z[:, None] - np.array(M.rung_heights(P))[None, :]).min(1) <= P.rung_flare_d / 2 + 0.3
    near_ball = np.abs(z - M.strand_top(P)) <= P.ball_d / 2 + 0.3
    rest = bad & ~near_rung & ~near_ball
    assert mesh.area_faces[rest].sum() < 1.0
    assert mesh.area_faces[bad & near_ball].sum() < 50.0


# --- R6 cup ------------------------------------------------------------------------------
def test_r6_cup_outside_prints_without_support():
    zs = np.linspace(P.cup_z0, P.rim_z, 400)
    assert max(M.cup_slope_at(P, z) for z in zs) <= math.tan(math.radians(P.max_overhang))
    apex = M.belly_apex(P)
    assert apex in M.rung_heights(P)                                    # tip held by a rung
    assert math.degrees(math.atan2(P.cup_foot_r, P.cup_z0 - apex)) <= P.belly_max_angle


def test_r6_cup_wall_and_cavity(asm):
    zf = P.cup_z0 + P.cup_floor
    for z in np.linspace(zf + 1, P.rim_z - 1, 12):
        normal = P.cup_wall / math.hypot(1, M.cup_slope_at(P, z))
        assert normal >= 2.0                                             # structural wall
    cup = asm["trophy"]
    assert not cup.is_inside(Vector(0, 0, (zf + P.rim_z) / 2))          # hollow
    assert cup.is_inside(Vector(0, 0, zf - 1))                          # solid floor
    cap = sum(math.pi * (M.cup_r_at(P, z) - P.cup_wall) ** 2 * 0.5
              for z in np.arange(zf, P.rim_z, 0.5))
    assert cap > 100_000                                                # > 100 ml


# --- R7 parameters -------------------------------------------------------------------------
def test_r7_overshoot_and_overlap_do_not_change_the_solid(parts):
    q = replace(P, cut_overshoot=2.0, fuse_overlap=0.05)
    other = M.build(q)
    for k in parts:
        assert other[k].volume == pytest.approx(parts[k].volume, rel=2e-4), k


@pytest.mark.parametrize("bad", [{"helix_angle": 40}, {"rung_flare_d": 7.0},
                                 {"cup_floor": 10.0}, {"helix_r0": 9.0},
                                 {"plaque_tilt": 50.0}])
def test_r7_params_validated(bad):
    with pytest.raises(ValueError):
        M.Params(**bad)


def test_r7_sketches():
    sk = M.sketches()
    assert set(sk) == {"plaque", "base_profile", "trophy_profile"}
    assert len(sk["base_profile"].faces()) == 1 and len(sk["trophy_profile"].faces()) == 2
