import itertools
import math
from dataclasses import replace

import numpy as np
import pytest
from build123d import Axis, Circle, Plane, Pos, Rectangle, Sketch, mirror
from matplotlib.path import Path as MplPath
from scipy import ndimage

from tools.checks import (
    assert_fits_bed,
    assert_iou_at_least,
    assert_single_body,
    assert_valid_solid,
    assert_watertight,
    bbox,
    bbox2d,
)
from tools.registry import load_model
from tools.sketch import _wire_xy, iou, section_2d

M = load_model("quiz_medal")
P = M.Params()
SMALLEST = 85.0   # mm, smallest diameter that keeps every feature >= 0.8 mm (A9)


@pytest.fixture(scope="module")
def parts():
    return M.build()


@pytest.fixture(scope="module")
def groups():
    return M.artwork_groups(P)


@pytest.fixture(scope="module")
def fronts():
    return M.sketches()


def up_levels(part):
    """Heights of the horizontal faces that look up, rounded to 1 um."""
    return sorted({round(f.center().Z, 3) for f in part.faces()
                   if f.geom_type.name == "PLANE" and f.normal_at().Z > 0.999})


def thin_spots(sketch, width, px=0.04):
    """(x, y, extent) of every region of the sketch narrower than `width`.

    Same rule as tools.checks.assert_min_feature_width (opening with a disc of diameter
    `width`; chips shorter than 2 x width at sharp corners are ignored), but on a raster
    of `px` mm: the offset-based check reports whole faces of this artwork as thin,
    because OCCT cannot offset its spline and many-arc outlines. One pixel of slack
    (regions down to `width` - 2 px pass) keeps raster noise out.
    """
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
                          round(float(ys[(sl[0].start + sl[0].stop) // 2]), 1), round(extent, 1)))
    return spots


def ring_area(r_outer, r_inner):
    return math.pi * (r_outer ** 2 - r_inner ** 2)


# --- R1 size ---------------------------------------------------------------------------
def test_r1_envelope(parts):
    x, y, z = bbox(parts["medal"])
    # coaster-sized disc + ribbon lug (a flute of the edge pattern may sit on an extreme)
    assert 90 - 2 * P.edge_depth <= x <= 90 + 1e-6
    assert 90 + P.loop_rise - P.edge_depth <= y <= 90 + P.loop_rise + 1e-6
    assert z == pytest.approx(P.field_thickness + P.rim_height, abs=0.01)
    assert 80 <= P.diameter <= 110                             # coaster range


@pytest.mark.parametrize("d", [80.0, 120.0])
def test_r1_diameter_is_configurable(d):
    p = replace(P, diameter=d)
    part = M.medal(p)
    assert bbox(part)[0] == pytest.approx(d, abs=0.01)
    assert_valid_solid(part)
    assert_single_body(part)
    # the artwork follows the field: inside it, and the same share of it at every size
    art, art0 = M.artwork_groups(p), M.artwork_groups(P)
    for name, sk in art.items():
        assert (sk - Circle(p.field_r - P.art_margin * p.art_scale)).area < 1e-6
        assert sk.area / p.field_r ** 2 == pytest.approx(art0[name].area / P.field_r ** 2,
                                                         rel=0.01), name


def test_r1_every_artwork_length_scales():
    # R12: a length forgotten in ART_LENGTHS would stay at its 90 mm size on another medal
    q = M.art_params(replace(P, diameter=120.0))
    assert q.art_scale == pytest.approx(1.0)
    names = list(M.Params.__dataclass_fields__)
    block = names[names.index("art_field_r") + 1:]
    unscaled = {n for n in block if getattr(q, n) == getattr(P, n)}
    # texts, counts, angles (deg) and ratios are the same at every size
    assert unscaled == {"vein_depth", "vein_from", "vein_peak", "vein_to", "helix_rung_shift", "quiz_text", "winner_text", "year", "star_points", "star_inner", "laurel_from",
                        "laurel_to", "laurel_tip", "laurel_tail", "laurel_leaves",
                        "laurel_splay"}


def test_r1_plain_coaster_without_loop():
    part = M.medal(replace(P, loop=False))
    assert bbox(part)[:2] == pytest.approx((90, 90), abs=0.01)
    assert_single_body(part)


# --- R2 thickness of the inner part ------------------------------------------------------
@pytest.mark.parametrize("t", [2.0, 3.0, 5.0])
def test_r2_field_thickness_is_configurable(t):
    p = replace(P, field_thickness=t)
    part = M.medal(p)
    levels = up_levels(part)
    assert levels[0] == pytest.approx(t)                       # the flat field
    assert levels[-1] == pytest.approx(t + p.rim_height)
    # a cut inside the plate is the full silhouette: nothing is hollow
    solid = M.outline(p) - M.edge_footprint(p, t / 2)
    assert_iou_at_least(section_2d(part, Plane.XY.offset(t / 2)), solid, 0.999)
    assert_single_body(part)


# --- R3 rim ------------------------------------------------------------------------------
def test_r3_flat_rim(parts):
    # one version only (user): a plain flat band all around, no groove
    assert set(parts) == {"medal"}
    part = parts["medal"]
    band = M.rim_band(P)
    for z in (P.field_thickness + 0.1, P.thickness - P.edge_chamfer - 0.1):
        rim = section_2d(part, Plane.XY.offset(z)) - Circle(P.field_r)
        assert len(rim.faces()) == 1
        assert rim.area == pytest.approx(band.area, rel=1e-3)
    assert P.field_r == pytest.approx(P.radius - P.rim_w)
    top = part.faces().sort_by(Axis.Z)[-1]                     # the band's flat top
    assert top.center().Z == pytest.approx(P.thickness)
    assert 0.8 * band.area < top.area < band.area              # less the edge chamfer


# --- R4 monogram -------------------------------------------------------------------------
def test_r4_monogram_is_the_traced_reference(groups):
    letters = M.monogram_regions(P, "letter")
    front, back = M.monogram_regions(P, "front"), M.monogram_regions(P, "back")
    assert set(letters) == {"j", "j_hook", "f", "f_arm"}
    assert sorted(front) == ["dot_front", "strand_front"]      # one dot: its cross-section
    assert sorted(back) == ["dot_back", "strand_back_lower", "strand_back_upper"]
    assert set(M.monogram_regions(P, "window")) == {"window_lower", "window_upper"}
    for dot, strand in ((front["dot_front"], front["strand_front"]),
                        (back["dot_back"], back["strand_back_lower"])):
        assert 0.2 < dot.distance_to(strand) < 1.5             # just beyond the strand's end
        assert 1.2 < min(bbox2d(dot)) and max(bbox2d(dot)) < 3.0
    w, h = bbox2d(groups["letters"])
    assert h == pytest.approx(P.monogram_h, abs=0.01)          # top of the J to the F's foot
    assert 0.5 * P.field_r < w and h < P.field_r               # the dominant motif
    c = groups["letters"].bounding_box().center()
    assert (c.X, c.Y) == pytest.approx((P.monogram_x, P.monogram_y), abs=0.01)
    # every region is a region of its own, as in the image: nothing overlaps
    regions = [*letters.values(), *front.values(), *back.values(), *M.rungs(P).faces(),
               *M.j_under(P).faces()]
    total = sum(r.area for r in regions)
    assert (Sketch() + regions).area == pytest.approx(total, rel=1e-6)
    # proportions of the image: the J's stem is about 0.18 letter heights wide
    stem = letters["j"] & (Pos(P.monogram_x, P.monogram_y + 0.25 * P.monogram_h)
                           * Rectangle(P.monogram_h, 0.02 * P.monogram_h))
    assert bbox2d(stem)[0] / P.monogram_h == pytest.approx(0.18, abs=0.02)


def test_r4_rungs_are_even():
    rungs = sorted(M.rungs(P).faces(), key=lambda f: f.center().Y)
    boxes = [f.bounding_box() for f in rungs]
    assert len(rungs) >= 10
    # one size: every rung is helix_rung_w high (a lobe tip may clip the last one) ...
    assert all(b.size.Y <= P.helix_rung_w + 1e-6 for b in boxes)
    full = [b for b in boxes if b.size.Y == pytest.approx(P.helix_rung_w, abs=1e-6)]
    assert len(full) >= len(boxes) - 2
    assert all(f.area >= P.helix_rung_min * P.helix_rung_w for f in rungs)
    # ... one pitch: all sit on the same row grid, neighbours exactly one pitch apart
    rows = [(b.center().Y - full[0].center().Y) / P.helix_rung_pitch for b in full]
    assert all(r == pytest.approx(round(r), abs=1e-6) for r in rows)
    steps = [round(b - a) for a, b in itertools.pairwise(rows)]
    assert steps.count(1) == len(steps) - 1                    # one jump: lobe to lobe
    # cut to the windows between the strands, so they follow the strands' curves
    windows = Sketch() + list(M.monogram_regions(P, "window").values())
    assert (M.rungs(P) - windows).area < 1e-6
    strands = Sketch() + [*M.monogram_regions(P, "front").values(),
                          *M.monogram_regions(P, "back").values()]
    assert 0.2 <= M.rungs(P).distance_to(strands) <= 0.6       # a groove, not a gap
    # moving the row keeps pitch and size
    moved = M.rungs(replace(P, helix_rung_shift=0.7))
    assert max(f.bounding_box().size.Y for f in moved.faces()) == pytest.approx(
        P.helix_rung_w, abs=1e-6)


def test_r4_j_shows_through_the_lower_lobe(groups):
    # the J's own shape (user): its hook continued along its two arcs, cut by the helix
    piece = M.j_under(P)
    assert len(piece.faces()) == 1 and piece.area > 2.0
    hook = M.monogram_regions(P, "letter")["j_hook"]
    crescent = M.hook_disc(P, "outer") - M.hook_disc(P, "inner")
    # the two circles are the hook's: the traced hook lies between them (its two blunt
    # ends aside), and so does the piece
    assert (hook - crescent).area < 0.06 * hook.area
    assert (piece - crescent).area < 1e-6
    assert (piece - M.monogram_regions(P, "window")["window_lower"]).area < 1e-6
    # the rungs keep their distance from it
    assert M.rungs(P).distance_to(piece) >= P.helix_gap - 0.02
    assert len(groups["letters"].faces()) == 5                 # J, hook, this, F, F arm
    assert (piece - groups["letters"]).area < 1e-6


def test_r4_keep_out_between_the_letters():
    # user: the rungs end as if the back strand ran on between its two pieces; they
    # do not reach the F, and nothing is raised in the strip between the letters
    letters = M.monogram_regions(P, "letter")
    back = M.monogram_regions(P, "back")
    gap_to_f = M.rungs(P).distance_to(letters["f"])
    assert gap_to_f >= 1.0                                     # about a strand's width
    lower = [f for f in M.rungs(P).faces() if f.center().Y < P.monogram_y]
    assert min(f.distance_to(back["strand_back_lower"]) for f in lower) >= 0.2


def test_r4_front_strand_over_back_strand(parts, groups):
    low = P.field_thickness + P.relief_height
    high = low + P.helix_extra
    assert P.relief_height + P.helix_extra < P.rim_height      # rim protects the relief
    field = Circle(P.field_r)
    for part in parts.values():
        assert {low, high} <= set(up_levels(part))
        # above the letters only the front strand and its dots are left ...
        top = Sketch() + (section_2d(part, Plane.XY.offset(low + P.helix_extra / 2)) & field).faces()
        assert_iou_at_least(top, groups["helix_front"], 0.999)
        # ... and at letter height the back strand, rungs, dots and letters join it
        mid = Sketch() + (section_2d(part, Plane.XY.offset(low - 0.05)) & field).faces()
        for name in ("helix_front", "helix_back", "letters"):
            assert (groups[name] - mid).area < 1e-3 * groups[name].area, name


def test_r4_back_strand_fades_into_the_letters():
    back = M.monogram_regions(P, "back")
    front = M.monogram_regions(P, "front")["strand_front"].bounding_box()
    upper, lower = (back[f"strand_back_{k}"].bounding_box() for k in ("upper", "lower"))
    # the back strand is in two pieces with nothing in the middle: only the front strand
    # crosses the strip between the J's and the F's stem
    assert upper.min.Y - lower.max.Y > 0.15 * P.monogram_h
    assert lower.max.Y < front.center().Y < upper.min.Y
    # the front strand is one piece from the lower lobe to the top
    assert front.size.Y > 0.6 * P.monogram_h


# --- R5 wording, R6 star and year --------------------------------------------------------
def test_r5_wording(groups):
    assert (P.quiz_text, P.winner_text) == ("QUIZ", "WINNER")
    assert len(groups["wording"].faces()) == len("QUIZ") + len("WINNER")
    assert bbox2d(M.lettering("H", 5.0))[1] == pytest.approx(5.0, abs=1e-3)
    # on the medal: two rows of glyphs, QUIZ (4) above WINNER (6), each centred
    glyphs = groups["wording"].faces()
    split = (P.quiz_y + P.winner_y + P.winner_cap_h) / 2
    rows = {"QUIZ": Sketch() + [f for f in glyphs if f.center().Y > split],
            "WINNER": Sketch() + [f for f in glyphs if f.center().Y < split]}
    for (txt, row), base, cap in zip(rows.items(), (P.quiz_y, P.winner_y),
                                     (P.quiz_cap_h, P.winner_cap_h)):
        bb = row.bounding_box()
        assert len(row.faces()) == len(txt)
        assert bb.center().X == pytest.approx(0, abs=0.2)
        assert bb.max.Y == pytest.approx(base + cap, abs=0.15)   # round letters overshoot
        assert bb.min.Y == pytest.approx(base, abs=0.5)          # baseline (the Q's tail dips)
    assert rows["WINNER"].bounding_box().max.Y < rows["QUIZ"].bounding_box().min.Y
    assert min(P.quiz_cap_h, P.winner_cap_h) >= 5.0            # readable at arm's length


def test_r6_star_and_year(groups):
    star = groups["star"].faces()
    assert len(star) == 1 and len(star[0].vertices()) == 10    # five tips, five notches
    sb = star[0].bounding_box()
    assert (star[0].center().X, sb.max.Y) == pytest.approx((0, P.star_y + P.star_r), abs=1e-6)
    assert sb.size.X == pytest.approx(2 * P.star_r * math.cos(math.radians(18)), abs=1e-6)
    assert P.year == "2026"
    row = groups["year_row"]
    digits = [f for f in row.faces() if f.bounding_box().size.Y > 2 * P.bar_w]
    assert len(digits) == 4
    assert all(f.bounding_box().size.Y == pytest.approx(P.year_cap_h, abs=0.15) for f in digits)
    assert len(row.faces()) == 6                               # + a bar on each side
    assert sum(f.center().X < 0 for f in digits) == 2          # "20" left, "26" right
    assert row.distance_to(groups["star"]) >= P.star_gap - 0.3


def test_r6_year_is_configurable():
    row = M.year_row(replace(P, year="2031", bar_len=0))
    assert len(row.faces()) == 4
    assert row.area != pytest.approx(M.year_row(replace(P, bar_len=0)).area, rel=1e-3)
    for bad in ("", "202"):                                    # cannot be halved
        with pytest.raises(ValueError):
            replace(P, year=bad)


# --- R7 laurels --------------------------------------------------------------------------
def test_r7_laurels(groups):
    left, right = sorted(groups["laurels"].faces(), key=lambda f: f.center().X)
    assert left.center().X < -0.5 * P.field_r and right.center().X > 0.5 * P.field_r
    assert left.area == pytest.approx(right.area, rel=1e-6)    # mirror images
    assert left.center().Y == pytest.approx(right.center().Y, abs=1e-6)
    assert left.center().X == pytest.approx(-right.center().X, abs=1e-6)
    # 11 leaves: each one's far half is part of the laurel, and it ends at its tip
    locs = M.laurel_leaf_locations(P)
    assert len(locs) == 11
    for loc in locs:
        at = Pos(P.laurel_cx, P.laurel_cy) * loc
        assert left.is_inside((at * Pos(0.9 * P.leaf_len, 0)).position)
        assert not left.is_inside((at * Pos(P.leaf_len + 0.3, 0)).position)
    feet = {(round(loc.position.X, 3), round(loc.position.Y, 3)) for loc in locs}
    assert len(feet) == 11                                     # no two on the same spot


def test_r7_leaf_veins(parts):
    # a diamond V-groove along the middle of every leaf, from its foot to its very tip,
    # fading out at both ends (user)
    part = parts["medal"]
    low = P.field_thickness + P.relief_height
    d, w, L = P.vein_depth, P.vein_w, P.leaf_len
    grooves = M.veins(P)
    assert len(grooves.faces()) == 2 * 11
    assert (grooves - M.laurels(P)).area < 1e-6                # inside the leaves
    plan = M.vein(P)
    assert len(plan.vertices()) == 4                           # a diamond seen from above
    assert bbox2d(plan) == pytest.approx((L, w), abs=1e-6)     # foot to tip
    assert (P.vein_from, P.vein_to) == (0.0, 1.0)
    assert plan.bounding_box().center().Y == pytest.approx(0, abs=1e-9)   # on the midline
    assert d >= 0.4 and d < P.relief_height

    def probe(loc, t, off, depth):
        """Is there material `depth` below the leaf top, at share t of the leaf's length
        and `off` beside its midline? Checked on the left laurel and its mirror image."""
        at = Pos(P.laurel_cx, P.laurel_cy) * loc * Pos(t * L, off)
        hits = {part.is_inside((sx * at.position.X, at.position.Y, low - depth)) for sx in (1, -1)}
        assert len(hits) == 1                                  # both laurels agree
        return hits.pop()

    for loc in M.laurel_leaf_locations(P):
        # deepest at vein_peak: open just above the point, solid just below it
        assert not probe(loc, P.vein_peak, 0, d - 0.05)
        assert probe(loc, P.vein_peak, 0, d + 0.05)
        # a V: a quarter width off the midline it is half as deep
        assert not probe(loc, P.vein_peak, w / 4, d / 2 - 0.05)
        assert probe(loc, P.vein_peak, w / 4, d / 2 + 0.05)
        # fading towards the tip: at 3/4 of the way it is about half as deep (0.45 d)
        t = P.vein_peak + 0.5 * (P.vein_to - P.vein_peak)
        assert not probe(loc, t, 0, d / 2 - 0.05)
        assert probe(loc, t, 0, d / 2 + 0.05)
    # the leaf beside the groove is at full height: tip leaf, 0.8 mm off its midline
    assert probe(M.laurel_leaf_locations(P)[-1], 0.5, 0.8, 0.05)
    # the grooves stay in the leaves: the rim's inner edge is still one clean circle
    # (a cutter that widened above the leaf once notched it), at every height
    for z in (low + 0.05, P.thickness - 0.05):
        rim = max(section_2d(part, Plane.XY.offset(z)).faces(), key=lambda f: f.area)
        edge = min(rim.inner_wires(), key=lambda wr: abs(wr.length - 2 * math.pi * P.field_r))
        assert len(edge.edges()) == 1 and edge.edges()[0].geom_type.name == "CIRCLE"
        assert edge.edges()[0].radius == pytest.approx(P.field_r, abs=1e-6)
    # no flat floor: the groove's faces are the only sloping faces above the field
    sloping = [f for f in part.faces() if f.geom_type.name == "PLANE"
               and 0.05 < f.normal_at().Z < 0.95 and f.center().Z > P.field_thickness
               and f.center().Z < low]
    assert len(sloping) >= 4 * 22 * 0.9                        # 4 per groove (some merge)


def test_cut_overshoot_does_not_change_the_solid(parts):
    other = M.medal(replace(P, cut_overshoot=2.5))
    assert other.volume == pytest.approx(parts["medal"].volume, rel=1e-9)


# --- R8 layout ---------------------------------------------------------------------------
def test_r8_artwork_inside_the_field(groups):
    keep_out = Circle(P.field_r - P.art_margin)
    for name, sk in groups.items():
        assert (sk - keep_out).area < 1e-6, f"{name} closer than {P.art_margin} mm to the rim"


def test_r8_motifs_do_not_touch(groups):
    names = sorted(groups)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if {a, b} <= {"letters", "helix_front", "helix_back"}:
                continue                                       # R4: the monogram's own parts
            d = groups[a].distance_to(groups[b])
            assert d >= 0.8, f"{a} <-> {b}: {d:.2f} mm"


def test_r8_faces_look_up(fronts):
    # a face turned over would be extruded downwards (caught once on the traced letters)
    assert all(f.normal_at().Z > 0.999 for sk in fronts.values() for f in sk.faces())


# --- R9 ribbon loop ----------------------------------------------------------------------
def test_r9_loop(parts):
    for part in parts.values():
        cut = section_2d(part, Plane.XY.offset(P.thickness / 2))
        holes = cut.faces()[0].inner_wires()
        assert len(cut.faces()) == 1 and len(holes) == 1       # the slot goes right through
        bb = holes[0].bounding_box()
        assert (bb.size.X, bb.size.Y) == pytest.approx((P.loop_slot_w, P.loop_slot_h), abs=1e-3)
        assert bb.center().X == pytest.approx(0, abs=1e-6)
        assert bb.min.Y >= P.radius + P.loop_gap - 1e-6        # clear of the disc's rim
        assert cut.bounding_box().max.Y - bb.max.Y == pytest.approx(P.loop_wall, abs=1e-3)
    assert P.loop_wall >= 2.0                                  # structural wall
    assert P.loop_slot_w >= 15.5                               # 15 mm ribbon


# --- R10 printability --------------------------------------------------------------------
def test_r10_printable(parts):
    part = parts["medal"]
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    assert_fits_bed(part)
    assert max(bbox(part)[:2]) <= 215
    assert part.bounding_box().min.Z == pytest.approx(0, abs=1e-6)
    # flat back on the bed: everything but the engraving (and the bed chamfer's width)
    back = sum(f.area for f in part.faces().filter_by(Axis.Z).group_by(Axis.Z)[0])
    flat = M.outline(P).area - M.back_art(P).area - (M.edge_footprint(P, 0) & M.outline(P)).area
    assert back == pytest.approx(flat, rel=0.02)


def test_r10_no_supports(parts):
    part = parts["medal"]
    steepest = -math.sin(math.radians(45)) - 1e-6
    for f in part.faces():
        nz = [f.normal_at(f.position_at(u, v)).Z for u in (0.25, 0.75) for v in (0.25, 0.75)]
        if min(nz) < -1e-6:
            # the only faces that look down: the back, the 45 deg bed chamfer above it
            # and the ceilings of the engraving in the back (narrow bridges, R15)
            assert f.bounding_box().max.Z <= max(P.bed_chamfer, P.back_depth) + 1e-6
            assert max(nz) <= -1 + 1e-6 or min(nz) >= steepest


def test_r10_feature_sizes(fronts):
    assert P.field_thickness >= 2.0
    assert min(P.relief_height, P.rim_height) >= 0.6
    assert min(P.rim_w, P.stem_w, P.bar_w) >= 0.8
    check_feature_widths(P, fronts["front"])


def check_feature_widths(p, front):
    """No feature under 0.8 mm, with one stated exception (REQUIREMENTS.md, R10): the
    monogram follows the reference image, whose serifs and strand ends taper to a point.
    Those tips may run under 0.8 mm for their last 3.5 mm (the printer blunts them)."""
    art = M.artwork_groups(p)
    mono = Sketch() + [f for n in ("letters", "helix_front", "helix_back") for f in art[n].faces()]
    assert thin_spots(front - Circle(p.field_r), 0.8) == []
    assert thin_spots(Sketch() + [f for n in ("wording", "star", "year_row", "laurels")
                                  for f in art[n].faces()], 0.8) == []
    tips = thin_spots(mono, 0.8)
    assert len(tips) <= 8 and all(extent <= 3.5 for _, _, extent in tips), tips
    # under one extrusion line (0.4 mm) only the very points, 1.5 mm at most
    assert all(extent <= 1.5 for _, _, extent in thin_spots(mono, 0.4))


def test_r10_smallest_printable_size():
    # the artwork scales with the medal: the same holds down to this size
    small = replace(P, diameter=SMALLEST)
    check_feature_widths(small, M.front_elevation(small))
    # ... and the motifs still keep their distance
    art = M.artwork_groups(small)
    assert art["star"].distance_to(art["year_row"]) >= 0.8
    assert art["wording"].distance_to(art["year_row"]) >= 0.8


def test_thin_spots_finds_thin_features():
    bars = Sketch() + [Rectangle(10, 0.6), Pos(0, 5) * Rectangle(10, 1.0)]
    assert [(x, y) for x, y, _ in thin_spots(bars, 0.8)] == [(0.0, 0.0)]
    # and on the medal itself: the helix strands are thinner than 2 mm
    assert thin_spots(M.helix(P), 2.0)


# --- R16 edge pattern --------------------------------------------------------------------
def on_edge(part, p, angle_deg, z, inset=0.15):
    r = p.radius - inset
    a = math.radians(angle_deg)
    return part.is_inside((r * math.cos(a), r * math.sin(a), z))


def cutter_angles(p, z=None):
    locs, _ = M.edge_pattern(p, z)
    return [math.degrees(math.atan2(v.position.Y, v.position.X)) % 360 for v in locs]


def test_r16_reeded_edge_is_the_default(parts):
    # coin-like flutes all around the outside (user), the ribbon lug left plain
    assert P.edge_style == "reeded"
    part = parts["medal"]
    angles = cutter_angles(P)
    pitch = (angles[1] - angles[0]) % 360
    assert math.radians(pitch) * P.radius == pytest.approx(P.edge_pitch, rel=0.03)
    assert len(angles) >= 100
    for z in (P.bed_chamfer + 0.3, P.thickness / 2, P.thickness - P.edge_chamfer - 0.3):
        for a in angles[::9]:
            assert not on_edge(part, P, a, z)                  # a flute, top to bottom
            assert on_edge(part, P, a + pitch / 2, z)          # the land between two
            assert on_edge(part, P, a, z, inset=P.edge_depth + 0.15)   # and no deeper
    # symmetric left / right, and nothing cut near the lug
    assert sorted(round((180 - a) % 360, 6) for a in angles) == sorted(round(a, 6) for a in angles)
    lug_half = math.degrees(math.asin((P.loop_slot_w / 2 + P.loop_wall) / P.radius))
    assert all(abs(a - 90) > lug_half for a in angles)
    assert min(P.edge_depth, P.edge_pitch - 2 * P.edge_depth) >= 0.6   # flute and land print


@pytest.mark.parametrize("style", ["plain", "twisted", "wavy"])
def test_r16_other_edge_styles(parts, style):
    p = replace(P, edge_style=style)
    part = M.medal(p)
    assert_valid_solid(part)
    assert_single_body(part)
    assert_watertight(part)
    plain = style == "plain"
    assert (part.volume < parts["medal"].volume + 400) and (
        part.volume > parts["medal"].volume if plain else True)
    if plain:
        assert not M.edge_footprint(p).faces()
        return
    mid = p.thickness / 2
    a = cutter_angles(p)[40 if style == "twisted" else 10]
    assert not on_edge(part, p, a, mid)                        # cut where the pattern says
    if style == "twisted":
        # the flute leans: higher up it has moved along the edge, as edge_pattern(z) says
        low, high = mid - 0.8, mid + 0.8
        lo, hi = cutter_angles(p, low)[40], cutter_angles(p, high)[40]
        assert lo - hi == pytest.approx(math.degrees(
            (high - low) * math.tan(math.radians(p.edge_twist)) / p.radius), abs=1e-6)
        assert not on_edge(part, p, lo, low) and not on_edge(part, p, hi, high)
        assert on_edge(part, p, hi, low) and on_edge(part, p, lo, high)   # land there
        assert p.edge_twist <= 45                              # prints without support
    else:
        # scallops meet in cusps on the original edge: there the medal keeps its radius
        angles = cutter_angles(p)
        cusp = (angles[10] + angles[11]) / 2
        assert on_edge(part, p, cusp, mid, inset=0.25)
        assert not on_edge(part, p, angles[10], mid, inset=p.wave_depth - 0.1)
        assert on_edge(part, p, angles[10], mid, inset=p.wave_depth + 0.15)
    with pytest.raises(ValueError):
        replace(P, edge_style="knurled")


# --- R15 back --------------------------------------------------------------------------
def test_r15_back_engraving(parts, fronts):
    part, art = parts["medal"], fronts["back"]
    assert (P.back_top, P.back_bottom) == ("NCBR", "CEITEC")
    # heart outline, 4 + 6 letters, the plus
    assert len(art.faces()) == 1 + len("NCBR") + 1 + len("CEITEC")
    ring = max(art.faces(), key=lambda f: f.bounding_box().size.X)
    assert bbox2d(ring) == pytest.approx((P.heart_w, P.heart_h), abs=0.05)
    assert len(ring.inner_wires()) == 1                        # an outline, not a filled heart
    assert ring.area == pytest.approx(ring.outer_wire().length * P.heart_line, rel=0.06)
    # a heart: two lobes with a notch between them at the top, one point at the bottom
    bb = ring.bounding_box()
    assert not ring.is_inside((0, bb.max.Y - 2.0, 0))          # the notch
    assert ring.is_inside((P.heart_w / 2 - P.heart_lobe_r, bb.max.Y - P.heart_line / 2, 0))
    assert ring.is_inside((0, bb.min.Y + P.heart_line / 2, 0))
    # inside it, top to bottom: NCBR, plus, CEITEC, each centred, nothing touching
    inside = sorted((f for f in art.faces() if f.bounding_box().size.X < P.heart_w / 2),
                    key=lambda f: -f.center().Y)
    rows = [inside[:4], inside[4:5], inside[5:]]
    for row in rows:
        box = (Sketch() + row).bounding_box()
        assert box.center().X == pytest.approx(0, abs=0.25)
    assert min(f.center().Y for f in rows[0]) > rows[1][0].center().Y > max(
        f.center().Y for f in rows[2])
    plus = rows[1][0]
    assert bbox2d(plus) == pytest.approx((P.plus_size, P.plus_size)) and len(plus.vertices()) == 12
    text = Sketch() + inside
    assert text.distance_to(ring) >= 1.0                       # clear of the heart's line
    for a, b in itertools.pairwise(rows):
        assert (Sketch() + a).distance_to(Sketch() + b) >= 0.8
    # small, and well inside the back
    assert P.heart_w <= P.diameter / 2
    assert (art - Circle(P.field_r - 10)).area < 1e-6
    # inset into the bed side, mirrored there so that it reads when the medal is turned
    # over: the cut 0.1 mm above the bed is the outline minus the mirrored art
    cut = section_2d(part, Plane.XY.offset(P.back_depth / 2))
    removed = (Sketch() + Circle(P.field_r)) - cut
    assert_iou_at_least(removed, mirror(art, Plane.YZ), 0.995)
    assert iou(removed, art) < 0.9                             # not the unmirrored text
    assert (Sketch() + Circle(P.field_r) - section_2d(part, Plane.XY.offset(
        P.back_depth + 0.05))).area < 1e-6                     # and no deeper
    assert 0.3 <= P.back_depth <= 0.6


def test_r15_back_engraving_prints_on_the_bed(fronts):
    # every groove is bridged by the layer above it: narrow, far below the 10 mm limit;
    # and wide enough not to close up on the first layer
    art = fronts["back"]
    assert thin_spots(art, 0.7) == []
    assert thin_spots(art, 2.0)                                # i.e. it is all lines
    widest = max(min(bbox2d(f)) for f in art.faces() if not f.inner_wires())
    assert widest <= 5.0                                       # a letter's box, not a span


# --- R11 2D deliverables = the 3D parts --------------------------------------------------
def test_r11_front_elevation_is_the_relief(parts, fronts):
    cut = section_2d(parts["medal"], Plane.XY.offset(P.field_thickness + 0.3))
    assert_iou_at_least(cut, fronts["front"], 0.999)
    assert bbox2d(fronts["front"]) == pytest.approx((90, 90 + P.loop_rise), abs=0.01)
