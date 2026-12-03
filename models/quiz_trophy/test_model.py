import itertools
import math
from dataclasses import replace

import numpy as np
import pytest
from build123d import Plane, Pos, Sketch, Vector, extrude, section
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
def meshes(parts):
    # fine: with Ø 10 strands a coarser mesh tilts some facets ~3 deg past the surfaces'
    # own slope (noise that the overhang checks would count)
    return {k: to_trimesh(v, tolerance=0.02, angular_tolerance=0.05) for k, v in parts.items()}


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


# --- R1 one part, printability basics ---------------------------------------------------
def test_r1_one_part_valid_single_watertight_on_bed(parts):
    """One piece (the helix runs from base to cup), standing on Z = 0, fitting the bed:
    <= 215 mm across (brim margin), <= 265 mm high (Z is 270)."""
    assert set(parts) == {"trophy"}
    part = parts["trophy"]
    assert_valid_solid(part)
    assert_watertight(part)
    assert_single_body(part)
    assert_fits_bed(part)
    lo, hi = bbox(part)
    assert abs(lo[2]) < 1e-6
    assert max(hi[0] - lo[0], hi[1] - lo[1]) <= 215 and hi[2] - lo[2] <= 265


def test_r1_envelope(parts):
    lo, hi = bbox(parts["trophy"])
    assert hi[0] - lo[0] == pytest.approx(2 * P.base_r, abs=0.01)
    assert hi[2] == pytest.approx(P.rim_z + P.cup_wall / 2, abs=0.05)


# --- R2 base: revolved cone, plaque ------------------------------------------------------
def test_r2_base_is_a_revolved_cone_with_a_flat_plaque_in_front(parts):
    part = parts["trophy"]
    # behind the plaque the base is round (revolve) and follows the cone
    for z in (20.0, 40.0, P.base_top_z - 2):
        bb = section_2d(part, Plane(origin=(0, 0, z))).bounding_box()
        assert bb.max.Y == pytest.approx(M.base_r_at(P, z), abs=0.05), z
    assert M.base_r_at(P, 30) - M.base_r_at(P, 20) == pytest.approx(
        -10 * math.tan(math.radians(P.base_cone_angle)))
    # the plaque: flat, its normal leans back by plaque_tilt, facing the front
    pl = M.plaque_plane(P)
    n = pl.z_dir
    flat = [f for f in part.faces() if f.geom_type.name == "PLANE"
            and (f.normal_at() - n).length < 1e-6
            and abs(pl.to_local_coords(f.center()).Z) < 1e-6]   # not the letters' tops
    assert sum(f.area for f in flat) > 1500
    assert math.degrees(math.atan2(n.Z, -n.Y)) == pytest.approx(P.plaque_tilt)


def test_r2_base_is_a_cone_cut_off_flat_with_a_rounded_rim(parts):
    """The cone stops in a flat top at the plaque's top edge; the top's rim is rounded all
    round by base_top_fillet: towards the cone (in the revolve) and towards the plaque
    (an edge fillet), so the flat top ends where those fillets start. The base only
    steps in going up (no support); the plaque starts right on the foot band."""
    part = parts["trophy"]
    top = [f for f in part.faces() if f.geom_type.name == "PLANE" and f.normal_at().Z > 0.999
           and abs(f.center().Z - P.base_top_z) < 1e-6]
    assert len(top) == 1
    bb = top[0].bounding_box(optimal=True)
    t = P.base_top_fillet * math.tan(math.radians(90 - P.plaque_tilt) / 2)
    assert bb.max.Y == pytest.approx(P.fillet_end_r, abs=0.05)            # fillet at the back
    plaque_top = M.plaque_plane(P).from_local_coords((0, M.plaque_h(P)))
    assert plaque_top.Z == pytest.approx(P.base_top_z)
    assert bb.min.Y == pytest.approx(plaque_top.Y + t, abs=0.15)          # fillet at the front
    assert not [e for e in top[0].edges() if e.geom_type.name == "LINE"
                and abs(e.center().Y - plaque_top.Y) < 0.05]               # no sharp edge left
    # the rim's fillet meets the cone tangentially
    zs = P.fillet_start[0]
    assert M.base_r_at(P, zs - 1e-4) == pytest.approx(M.base_r_at(P, zs + 1e-4), abs=1e-3)
    zz = np.linspace(P.base_foot_h, P.base_top_z, 400)
    rr = [M.base_r_at(P, z) for z in zz]
    assert all(b <= a + 1e-9 for a, b in itertools.pairwise(rr))         # never out going up
    assert P.plaque_z0 == P.base_foot_h                                  # plaque on the foot


def test_r2_overhangs_only_relief_rungs_and_balls(meshes):
    """Printed standing on its base: the only faces looking down steeper than 45 deg are
    the undersides of the relief on the plaque (<= 1.4 mm, exception R2), the rungs'
    undersides (bridges, exception R5), the bottom of the balls, and < 2 mm2 of 40-42 deg
    facets where the strands cross the corner under the cup (a crease, not a ledge)."""
    mesh = meshes["trophy"]
    bad = downward(mesh)
    c = mesh.triangles_center
    pl = M.plaque_plane(P)
    o, nz = np.array(tuple(pl.origin)), np.array(tuple(pl.z_dir))
    h = (c - o) @ nz
    relief = (h > -0.05) & (h < P.text_relief + P.logo_extra + 0.05) & (c[:, 2] < M.plaque_top_z(P))
    near_rung = np.zeros(len(c), bool)
    for zr in M.rung_heights(P):              # within the flare's radius of the rung's axis
        th = M.theta_at(P, zr)
        off_axis = np.hypot(c[:, 2] - zr, -c[:, 0] * math.sin(th) + c[:, 1] * math.cos(th))
        near_rung |= off_axis <= P.rung_flare_d / 2 + 0.3
    near_ball = np.zeros(len(c), bool)
    for u in (0, 1):
        end = np.array(tuple(M.strand_path(P) @ u))
        for e in (end, end * np.array([-1, -1, 1])):              # strand A, strand B
            near_ball |= np.linalg.norm(c - e, axis=1) <= P.ball_d / 2 + 0.3
    # the cap of each of the four balls that faces down steeper than 45 deg, at most
    cap = 2 * math.pi * (P.ball_d / 2) ** 2 * (1 - math.cos(math.radians(P.max_overhang)))
    assert mesh.area_faces[bad & near_ball].sum() < 4 * cap
    rest = bad & ~relief & ~near_rung & ~near_ball
    assert mesh.area_faces[rest].sum() < 2.0


# --- R3 plaque: logo + who it goes to --------------------------------------------------
def test_r3_plaque_relief_is_the_plaque_sketch(parts):
    pl = M.plaque_plane(P)
    art = M.sketches()["plaque"]
    low = section_2d(parts["trophy"], pl.offset(P.text_relief / 2))
    high = section_2d(parts["trophy"], pl.offset(P.text_relief + P.logo_extra / 2))

    def on_plaque(sk):        # the sections also cut the cone around the plaque: drop it
        keep = []
        for f in sk.faces():
            bb = f.bounding_box()
            if (bb.min.Y > -0.01 and bb.max.Y < M.plaque_h(P)
                    and max(-bb.min.X, bb.max.X) < M.plaque_half_width(P, bb.max.Y) - 1):
                keep.append(f)
        return Sketch() + keep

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
        assert bb.max.Y <= M.plaque_flat_h(P) - P.plaque_margin
        for v in (bb.min.Y, bb.max.Y):
            assert max(abs(bb.min.X), abs(bb.max.X)) <= M.plaque_half_width(P, v) - P.plaque_margin + 1e-6


def test_r3_long_name_shrinks_to_fit():
    """A longer name shrinks to the plaque's width, stays >= min_cap_h and >= 0.8 mm
    everywhere; one that would need smaller capitals is refused."""
    q = replace(P, awarded_to="PETR DVORAK")
    line = Sketch() + [f for f in M.plaque_text(q).faces() if f.bounding_box().max.Y < q.title_v]
    w = line.bounding_box()
    assert max(abs(w.min.X), abs(w.max.X)) <= M.plaque_half_width(q, q.awarded_v) - q.plaque_margin + 1e-6
    assert w.size.Y >= q.min_cap_h
    assert not thin_spots(line, 0.8)
    with pytest.raises(ValueError, match="does not fit"):
        M.plaque_text(replace(P, awarded_to="ANNA NOVAKOVA + PETR DVORAK"))


def test_r3_relief_min_feature_width():
    """No feature of the plaque relief narrower than 0.8 mm, except the monogram's
    tapering serif / strand tips (as on the medal, R10 there): <= 4.5 mm long."""
    spots = thin_spots(M.sketches()["plaque"], 0.8)
    assert all(extent <= 4.5 for _, _, extent in spots), spots
    assert len(spots) <= 8, spots
    text_spots = thin_spots(M.plaque_text(P), 0.8)
    assert not text_spots, text_spots


# --- R4 double helix: two strands, path following, widening ----------------------------
def test_r4_two_strands_half_a_turn_apart(parts):
    """Between the rungs, a horizontal section of the stem is two strand sections whose
    centres lie on the helix radius, at theta and theta + 180 deg."""
    zs = [z + P.rung_pitch / 2 for z in M.rung_heights(P)[:-3]]
    for z in zs:
        sec = section_2d(parts["trophy"], Plane(origin=(0, 0, z)))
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
        if not M.strand_bottom(P) + P.ball_d < c.Z < M.strand_top(P) - P.ball_d:
            continue                                   # the balls at the ends
        sec = section_2d(strand, Plane(origin=c, z_dir=path % t))
        assert sec.area == pytest.approx(math.pi * P.strand_r ** 2, rel=0.02), c.Z
        assert sec.faces()[0].center().length < 0.05, c.Z


def test_r4_strand_surface_is_clean():
    """The swept surface does not fold (a spinning Frenet frame folds it): its mesh is
    watertight and nothing on it but the two balls looks down steeper than the strand's
    own slope allows."""
    strand = M.strands(P)[0]
    # fine: on a Ø 10 tube the coarse mesh's facets tilt ~3 deg past the strand's own
    # slope (noise, not a fold: none at this tolerance)
    mesh = to_trimesh(strand, tolerance=0.01, angular_tolerance=0.05)
    assert mesh.is_watertight
    z = mesh.triangles_center[:, 2]
    away = ((np.abs(z - M.strand_top(P)) > P.ball_d / 2 + 0.3)
            & (np.abs(z - M.strand_bottom(P)) > P.ball_d / 2 + 0.3))
    bad = (mesh.face_normals[:, 2] < OVERHANG_NZ) & away
    assert mesh.area_faces[bad].sum() < 0.5


def test_r4_steep_neck_is_refused():
    """A short steep neck would fold the swept strand: Params refuses it."""
    assert M.inward_curvature(P) > 0
    with pytest.raises(ValueError, match="neck"):
        replace(P, cup_neck_h=10.0, cup_neck_r=17.0, cup_bowl_slope=0.54, cup_floor=12.0)


@pytest.mark.parametrize("change", [{"helix_angle": 52}, {"cup_h": 70}, {"cup_h": 85},
                                    {"cup_rim_r": 42}, {"cup_neck_h": 24, "cup_floor": 26},
                                    {"stem_low_h": 52}, {"helix_r0": 11}, {"helix_r0": 13},
                                    {"strand_d": 9}, {"stem_h": 60}])
def test_r4_usual_changes_are_accepted(change):
    """The fold guard leaves room: the knobs in the README can be turned on their own.
    Params demands fold_margin (0.004 1/mm): swept and checked like
    test_r4_strand_surface_is_clean, 0.0031 in the cup's neck began to fold (1.8 mm2 of
    steep facets), the lowest accepted variants here are clean (see the PR)."""
    q = replace(P, **change)
    assert M.inward_curvature(q) >= q.fold_margin


def test_r4_helix_runs_down_the_base_and_up_the_cup():
    """From the waist the helix widens both ways: down to the base's top edge, then down
    the base's cone (strand_proud outside it, to a ball above the foot), and up the stem
    into the cup; radius and slope run on smoothly at the base's edge, the waist, the
    cup's foot and its neck."""
    down = [M.helix_r_at(P, z) for z in np.linspace(P.stem_z0, M.strand_bottom(P), 400)]
    waist = int(np.argmin(down))                  # just under the waist: the lower stem
    assert down[waist] > P.helix_r0 - 0.5         # meets the stem's slope there
    assert all(b >= a - 1e-9 for a, b in itertools.pairwise(down[waist:]))
    assert M.helix_r_at(P, P.base_top_z + 5) < P.base_top_r + P.strand_proud      # leaves it
    for z in np.linspace(M.strand_bottom(P), P.fillet_start[0], 12):
        assert M.helix_r_at(P, z) - M.base_r_at(P, z) == pytest.approx(P.strand_proud)
    assert M.helix_samples(P)[0][0] == pytest.approx(M.strand_bottom(P))
    assert M.strand_bottom(P) - P.ball_d / 2 > P.base_foot_h            # ball on the cone
    zs = np.linspace(P.stem_z0, M.strand_top(P), 200)
    r = [M.helix_r_at(P, z) for z in zs]
    assert all(b >= a - 1e-9 for a, b in itertools.pairwise(r))                       # wider and wider
    assert r[0] == pytest.approx(P.helix_r0) and M.helix_r_at(P, P.cup_z0) == pytest.approx(P.helix_r1)
    assert r[-1] / P.helix_r0 >= 2
    # smooth hand-over to the cup: radius and slope continuous at the cup's foot
    e = 1e-4
    for z in (P.base_top_z, P.stem_z0, P.cup_z0):
        assert M.helix_r_at(P, z + e) == pytest.approx(M.helix_r_at(P, z - e), abs=1e-3)
        assert M.helix_slope_at(P, z + e) == pytest.approx(M.helix_slope_at(P, z - e), abs=1e-3)
    assert M.cup_slope_at(P, P.cup_z0) == pytest.approx(P.stem_slope)
    zn = P.cup_z0 + P.cup_neck_h
    assert M.cup_slope_at(P, zn - e) == pytest.approx(M.cup_slope_at(P, zn + e), abs=1e-3)


def test_r4_strands_twist_and_climb_the_cup():
    s = M.helix_samples(P)
    turns_stem = (M.theta_at(P, P.cup_z0) - M.theta_at(P, P.stem_z0)) / (2 * math.pi)
    turns_cup = (s[-1][2] - M.theta_at(P, P.cup_z0)) / (2 * math.pi)
    turns_base = (M.theta_at(P, P.stem_z0) - s[0][2]) / (2 * math.pi)
    assert turns_stem >= 0.4 and turns_cup > 0.1 and turns_base > 0.1
    # on the cup, the strand's centre is strand_proud outside the wall
    for z in np.linspace(P.cup_z0 + 1, M.strand_top(P), 10):
        assert M.helix_r_at(P, z) - M.cup_r_at(P, z) == pytest.approx(P.strand_proud)
    assert M.strand_top(P) < P.rim_z


def test_r4_strands_print_without_support():
    """The strands' centre line climbs at helix_angle on the stem and never flatter than
    90 - max_overhang (+ climb_margin) on the base and the cup, so the swept round
    section never overhangs more than max_overhang."""
    path = M.strand_path(P)
    els = [(math.degrees(math.asin(path.tangent_at(i / 900).Z)), (path @ (i / 900)).Z)
           for i in range(901)]
    assert min(e for e, z in els if P.stem_z0 + 2 < z < P.cup_z0 - 2) >= P.helix_angle - 0.5
    assert min(e for e, _ in els) >= 90 - P.max_overhang + P.climb_margin - 0.3


def test_r4_strands_keep_clear_of_the_plaque():
    """Neither strand nor its ball runs over the plaque: they keep plaque_clearance from
    its edges, and nothing of them is in the space straight in front of the plaque's
    face (beside it, a strand may stand proud of the cone in front of the plane)."""
    assert M.plaque_gap(P) >= P.plaque_clearance
    pl = M.plaque_plane(P)
    face = section(M._revolve_profile(M.base_profile(P)), section_by=pl)
    space = extrude(face, 30, dir=pl.z_dir)
    for s in M.strands(P):
        assert (s & space).volume < 1e-6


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


@pytest.mark.parametrize("i", [0, 1, 5, -1])
def test_r5_rung_is_a_rod_with_flared_ends(i):
    """Every rung, the shortest too: a rod of rung_d whose ends flare to rung_flare_d at
    the strand's centre line; the flare is visible outside the strand and ends
    rung_taper outside its surface, tangent to the rod."""
    length = 2 * M.helix_r_at(P, M.rung_heights(P)[i])
    r = M.rung(P, length)
    h = length / 2
    rod = math.pi * (P.rung_d / 2) ** 2
    assert section_2d(r, Plane.YZ).area == pytest.approx(rod, rel=0.01)
    end = section_2d(r, Plane.YZ.offset(h - 0.01))
    assert end.area == pytest.approx(math.pi * (P.rung_flare_d / 2) ** 2, rel=0.03)
    surface = section_2d(r, Plane.YZ.offset(h - P.strand_r - 0.05))
    assert surface.area > 1.2 * rod                                     # visible flare
    edge = section_2d(r, Plane.YZ.offset(h - P.strand_r - P.rung_taper + 0.05))
    assert edge.area == pytest.approx(rod, rel=0.02)
    assert length - 2 * (P.strand_r + P.rung_taper) >= P.rung_min_rod


def test_r5_rung_spans_and_count():
    spans = M.rung_spans(P)
    assert len(spans) >= 6
    assert max(spans) <= P.rung_max_span
    pitch = np.diff(M.rung_heights(P))
    assert np.allclose(pitch, P.rung_pitch)


# --- R6 cup ------------------------------------------------------------------------------
def test_r6_cup_outside_prints_without_support():
    zs = np.linspace(P.cup_z0, P.rim_z, 400)
    assert max(M.cup_slope_at(P, z) for z in zs) <= math.tan(math.radians(P.max_overhang))
    apex = M.belly_apex(P)
    assert apex in M.rung_heights(P)                                    # tip held by a rung
    assert math.degrees(math.atan2(P.cup_foot_r, P.cup_z0 - apex)) <= P.belly_max_angle


def test_r6_cup_wall_and_cavity(parts):
    """Measured on the solid, beside the strands: the wall is cup_wall thick
    horizontally (>= 2 mm normal to it), the cavity is open, the floor solid."""
    zf = P.cup_z0 + P.cup_floor
    cup = parts["trophy"]
    for z in np.linspace(zf + 1, P.rim_z - 2, 8):
        a = M.theta_at(P, z) + math.pi / 2            # half way between the strands
        d = Vector(math.cos(a), math.sin(a), 0)
        ro = M.cup_r_at(P, z)
        assert cup.is_inside(d * (ro - 0.1) + Vector(0, 0, z))
        assert cup.is_inside(d * (ro - P.cup_wall + 0.1) + Vector(0, 0, z))
        assert not cup.is_inside(d * (ro + 0.1) + Vector(0, 0, z))
        assert not cup.is_inside(d * (ro - P.cup_wall - 0.1) + Vector(0, 0, z))
        assert P.cup_wall / math.hypot(1, M.cup_slope_at(P, z)) >= 2.0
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


@pytest.mark.parametrize("bad", [{"helix_angle": 40}, {"rung_flare_d": 11.0},
                                 {"cup_floor": 10.0}, {"cup_floor": 80.0}, {"helix_r0": 1.0},
                                 {"helix_r1": 5.0}, {"plaque_tilt": 50.0},
                                 {"strand_proud": -1.0}, {"base_top_z": 95.0},
                                 {"base_top_fillet": 40.0},
                                 {"rung_taper": 12.0}, {"helix_r1": 22.0},
                                 {"helix_angle": 44}, {"helix_angle": 60},
                                 {"base_cone_angle": 45}, {"helix_phase": 90},
                                 {"logo_h": 40}])
def test_r7_params_validated(bad):
    with pytest.raises(ValueError):
        M.Params(**bad)


def test_r7_sketches():
    sk = M.sketches()
    assert set(sk) == {"plaque", "profile"}
    assert len(sk["profile"].faces()) == 2
