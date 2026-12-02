import itertools
import math
from dataclasses import replace

import numpy as np
import pytest
from build123d import Axis, Circle, Plane, Pos, Rectangle, Sketch, Vertex, mirror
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
from tools.mesh import to_trimesh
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


def inside_wall(sketch):
    """The sketch without its outermost 0.6 mm: the edge grooves (R16) cut into the wall
    at some heights and are checked on their own."""
    return sketch - (Sketch() + Circle(P.diameter) - Circle(P.radius - 0.6))


def ring_area(r_outer, r_inner):
    return math.pi * (r_outer ** 2 - r_inner ** 2)


# --- R1 size ---------------------------------------------------------------------------
def test_r1_envelope(parts):
    x, y, z = bbox(parts["medal"])
    assert x == pytest.approx(90, abs=0.01)                    # coaster-sized disc
    assert y == pytest.approx(90 + P.loop_rise, abs=0.01)      # + ribbon lug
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
    assert unscaled == {"helix_rung_shift", "quiz_text", "winner_text", "year", "star_points", "star_inner", "laurel_from",
                        "laurel_to", "laurel_tip", "laurel_tail", "laurel_leaves",
                        "laurel_splay"}


def test_r1_plain_coaster_without_loop():
    part = M.medal(replace(P, hang="none"))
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
    assert_iou_at_least(inside_wall(section_2d(part, Plane.XY.offset(t / 2))),
                        inside_wall(M.outline(p)), 0.999)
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
        assert inside_wall(rim).area == pytest.approx(inside_wall(band).area, rel=1e-3)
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


def test_r7_leaves_are_flat(parts):
    # user: no groove in the leaves (it would print badly): flat tops at relief height
    part = parts["medal"]
    low = P.field_thickness + P.relief_height
    for loc in M.laurel_leaf_locations(P):
        for t in (0.3, 0.5, 0.8):
            at = Pos(P.laurel_cx, P.laurel_cy) * loc * Pos(t * P.leaf_len, 0)
            for sx in (1, -1):
                x, y = sx * at.position.X, at.position.Y
                assert part.is_inside((x, y, low - 0.02)) and not part.is_inside((x, y, low + 0.02))
    # nothing slopes between the field and the top of the relief
    assert not [f for f in part.faces() if f.geom_type.name == "PLANE"
                and 0.05 < f.normal_at().Z < 0.95
                and P.field_thickness < f.center().Z < low
                and math.hypot(f.center().X, f.center().Y) < P.field_r]


def test_cut_overshoot_does_not_change_the_solid(parts):
    other = M.medal(replace(P, cut_overshoot=2.5))
    # (0.2 mm3 of 22 400: the edge grooves' lofted walls differ by microns between the
    # cross-sections when the cutter is taller; everything else is exact)
    assert other.volume == pytest.approx(parts["medal"].volume, abs=0.3)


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


# --- R9 hang point ---------------------------------------------------------------------
def test_r9_inset_arced_slot(parts):
    # user: the hang point inset into the medal, an arced hole with round ends, its
    # edges rounded inside on both sides
    assert P.hang == "slot"
    part = parts["medal"]
    assert bbox(part)[:2] == pytest.approx((90, 90), abs=0.01)     # nothing sticks out
    slot = M.hang_slot(P)
    w, r_mid, fil = P.hang_slot_w, P.hang_slot_r, P.hang_slot_fillet
    # an arc that follows the rim: both long sides are arcs about the medal's centre,
    # the two ends half circles
    edges = slot.faces()[0].outer_wire().edges()
    assert all(e.geom_type.name == "CIRCLE" for e in edges)
    assert {round(e.radius, 3) for e in edges} == {
        round(w / 2, 3), round(r_mid - w / 2, 3), round(r_mid + w / 2, 3)}
    mid_len = slot.area / w - (math.pi / 4 - 1) * w                # area = w * straight + disc
    assert mid_len == pytest.approx(P.hang_slot_len, rel=0.01)
    c = slot.bounding_box().center()
    assert c.X == pytest.approx(0, abs=1e-6) and c.Y > 0           # top, centred
    # inside the field, a little field left to the rim, clear of the artwork
    assert r_mid + w / 2 == pytest.approx(P.field_r - P.hang_slot_gap)
    assert P.hang_slot_gap >= fil
    assert min(slot.distance_to(g) for g in M.artwork_groups(P).values()) >= 1.5
    # through the whole plate
    for z in (fil + 0.05, P.field_thickness / 2, P.field_thickness - fil - 0.05):
        hole = Sketch() + Circle(P.field_r) - section_2d(part, Plane.XY.offset(z))
        assert_iou_at_least(hole, slot, 0.998)
    assert not part.is_inside((0, r_mid, P.field_thickness / 2))
    # rounded on the face and on the back: at the slot's edge the corner is gone,
    # by the fillet radius, and the hole is wider there than in the middle
    for z in (0.05, P.field_thickness - 0.05):
        for r in (r_mid + w / 2 + 0.2, r_mid - w / 2 - 0.2):       # outer and inner side
            assert not part.is_inside((0, r, z))
            assert part.is_inside((0, r, P.field_thickness / 2))
    for r in (r_mid + w / 2 + fil + 0.1, r_mid - w / 2 - fil - 0.1):
        assert part.is_inside((0, r, 0.05)) and part.is_inside((0, r, P.field_thickness - 0.05))
    assert w >= 3.0 and P.hang_slot_len >= 15                      # ribbon / split ring


def test_r9_lug_still_available():
    p = replace(P, hang="lug")
    part = M.medal(p)
    assert_valid_solid(part)
    assert_single_body(part)
    assert bbox(part)[1] == pytest.approx(90 + p.loop_rise, abs=0.01)
    cut = section_2d(part, Plane.XY.offset(p.thickness - p.edge_chamfer - 0.1))
    rim = max(cut.faces(), key=lambda f: f.area)
    holes = sorted(rim.inner_wires(), key=lambda wr: wr.length)
    bb = holes[0].bounding_box()                                   # the lug's slot
    assert (bb.size.X, bb.size.Y) == pytest.approx((p.loop_slot_w, p.loop_slot_h), abs=1e-3)
    assert bb.min.Y >= p.radius + p.loop_gap - 1e-6
    with pytest.raises(ValueError):
        replace(P, hang="hook")
    # with a lug the edge helix leaves the lug's stretch plain and covers the rest
    start, n, step = M.edge_twists(p)
    lug_half = math.degrees(math.asin((p.loop_slot_w / 2 + p.loop_wall) / p.radius))
    assert start - 90 > lug_half and 90 + 360 - (start + n * step) > lug_half
    assert n * step > 320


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
    chamfer_ring = math.pi * (P.radius ** 2 - (P.radius - P.bed_chamfer) ** 2)
    slot_rim = M.hang_slot(P).faces()[0].outer_wire().length * P.hang_slot_fillet
    flat = M.outline(P).area - M.back_art(P).area - chamfer_ring - slot_rim
    assert back == pytest.approx(flat, rel=0.005)


def test_r10_no_supports(parts):
    part = parts["medal"]
    steepest = -math.sin(math.radians(45)) - 0.02              # 45 deg, + spline wobble
    grid = (0.1, 0.3, 0.5, 0.7, 0.9)
    for f in part.faces():
        nz = [f.normal_at(f.position_at(u, v)).Z for u in grid for v in grid]
        if min(nz) < -1e-6:
            if max(nz) <= -1 + 1e-6:
                # flat and looking straight down: the back, or a ceiling of the
                # engraving in the back (narrow bridges, R15)
                assert f.bounding_box().max.Z <= P.back_depth + 1e-6
            elif M.hang_slot(P).distance_to(Vertex(f.center().X, f.center().Y, 0)) < 1.0:
                # the rounded back edge of the hang slot (user: rounded on both sides):
                # a short overhang, hang_slot_fillet wide, on the first layers
                assert f.bounding_box().max.Z <= P.hang_slot_fillet + 1e-6
            else:
                # sloping: the bed chamfer and the upper walls of the edge grooves (R16),
                # none steeper than 45 deg
                assert min(nz) >= steepest
                near_wall = abs(math.hypot(f.center().X, f.center().Y) - P.radius) < 1.5
                assert f.bounding_box().max.Z <= P.bed_chamfer + 1e-6 or near_wall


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


# --- R16 edge: double helix around the outside wall --------------------------------------
def wall_point(p, turns, sign, inset, dz=0.0):
    """Point `inset` inside the wall on a strand, `turns` twists from the helix's start."""
    start, _, step = M.edge_twists(p)
    a = math.radians(start + turns * step)
    r = p.radius - inset
    return (r * math.cos(a), r * math.sin(a), M.edge_height(p, turns, sign) + dz)


def solid_at(part, point):
    """Material at `point`? OCCT's point classifier now and then answers wrongly for a
    single point beside the B-spline groove walls (seen on 2 of 576 probes, each time
    between correct neighbours), so three points 0.01 mm apart along Z vote."""
    x, y, z = point
    return sum(part.is_inside((x, y, z + dz)) for dz in (-0.01, 0.0, 0.01)) >= 2


def test_r16_edge_helix(parts):
    # user: a double helix as V-grooves, twisting all the way round the outside
    assert P.edge_style == "helix"
    part = parts["medal"]
    start, n, step = M.edge_twists(P)
    d, w, amp = P.edge_groove_depth, P.edge_groove_w, P.edge_swing
    assert math.radians(step) * P.radius == pytest.approx(P.edge_period, rel=0.05)
    # all the way round: the hang slot is inside the medal, so nothing interrupts the edge
    assert n >= 20 and n * step == pytest.approx(360)
    # two strands that wind around each other: apart, crossing, apart and swapped
    assert M.edge_height(P, 0, 1) - M.edge_height(P, 0, -1) == pytest.approx(2 * amp)
    assert M.edge_height(P, 0.25, 1) == pytest.approx(M.edge_height(P, 0.25, -1))
    assert M.edge_height(P, 0.5, -1) - M.edge_height(P, 0.5, 1) == pytest.approx(2 * amp)
    # in the part: on each strand a groove exactly edge_groove_depth deep, a V in section
    # (half as deep a quarter width off its line), solid wall between the strands
    for k in (0, n // 2, n - 1):                               # (all around: next test)
        # clear of the crossings (1/4, 3/4); 0.01 / 0.99: right beside a joint of two twists
        for frac in (0.01, 0.1, 0.4, 0.5, 0.9, 0.99):
            t = k + frac
            for sign in (1, -1):
                assert not solid_at(part, wall_point(P, t, sign, d - 0.06))
                assert solid_at(part, wall_point(P, t, sign, d + 0.06))
                assert not solid_at(part, wall_point(P, t, sign, d / 2 - 0.06, dz=w / 4))
                assert solid_at(part, wall_point(P, t, sign, d / 2 + 0.08, dz=w / 4))
        mid = (M.edge_height(P, k, 1) + M.edge_height(P, k, -1)) / 2
        a = math.radians(start + k * step)
        r = P.radius - 0.05
        assert solid_at(part, (r * math.cos(a), r * math.sin(a), mid))
    # the grooves stay on the flat of the wall, between the two edge chamfers
    assert M.edge_height(P, 0, 1) + w / 2 <= P.thickness - P.edge_chamfer + 1e-9
    assert M.edge_height(P, 0, -1) - w / 2 >= P.bed_chamfer - 1e-9
    # printable sideways: 45 deg V, wide enough for two layers each side
    assert d <= w / 2 + 1e-9 and w >= 0.8


def test_r16_edge_helix_runs_all_around(parts):
    # user: is the helix there all around the medal? The bottom of each V-groove is the
    # only place on the wall at radius R - depth. Looking at the part's mesh, there must
    # be such points in every 5 degrees of the circumference, for both strands, with no
    # gap anywhere (the hang slot is inside the medal and does not interrupt the edge).
    mesh = to_trimesh(parts["medal"], tolerance=0.02, angular_tolerance=0.1)
    v = mesh.vertices
    r = np.hypot(v[:, 0], v[:, 1])
    on_wall = (v[:, 2] > P.bed_chamfer + 0.05) & (v[:, 2] < P.thickness - P.edge_chamfer - 0.05)
    deep = v[on_wall & (np.abs(r - (P.radius - P.edge_groove_depth)) < 0.02)]
    assert len(deep) > 1000
    angle = np.degrees(np.arctan2(deep[:, 1], deep[:, 0])) % 360
    counts, _ = np.histogram(angle, bins=72, range=(0, 360))
    assert counts.min() >= 4, f"no groove around {np.flatnonzero(counts < 4) * 5} deg"
    # and they are where the two strands should be, at every angle
    start, _, step = M.edge_twists(P)
    turns = ((angle - start) % 360) / step
    z0 = (P.bed_chamfer + P.thickness - P.edge_chamfer) / 2
    expected = P.edge_swing * np.abs(np.cos(2 * np.pi * turns))
    assert np.abs(np.abs(deep[:, 2] - z0) - expected).max() < 0.03
    above = deep[:, 2] > z0 + 0.3 * P.edge_swing
    below = deep[:, 2] < z0 - 0.3 * P.edge_swing
    for half in (above, below):                                # both strands, all around
        c, _ = np.histogram(angle[half], bins=24, range=(0, 360))
        assert c.min() >= 2


def test_r16_edge_grooves_are_smooth(parts):
    # user: a real curve (NURBS), not a polyline: the cutter's long faces are B-spline
    # surfaces through the curve, and the groove walls in the part are not planar facets
    cutter = M.edge_groove(P, 1)
    kinds = sorted(f.geom_type.name for f in cutter.faces())
    assert kinds == ["BSPLINE", "BSPLINE", "BSPLINE", "PLANE", "PLANE"]
    curved = [f for f in parts["medal"].faces() if f.geom_type.name == "BSPLINE"
              and abs(f.center().length - P.radius) < 1.0]
    assert len(curved) >= 2 * 2 * M.edge_twists(P)[1] * 0.9    # 2 walls x 2 strands x twists


def test_r16_plain_edge_and_overshoot(parts):
    plain = M.medal(replace(P, edge_style="plain"))
    removed = plain.volume - parts["medal"].volume
    _, n, step = M.edge_twists(P)
    # two strands, V of w x d / 2 in section, each a little longer than the edge
    edge_len = math.radians(n * step) * P.radius
    v = P.edge_groove_w * P.edge_groove_depth / 2
    assert 2 * edge_len * v * 0.9 < removed < 2 * edge_len * v * 1.1
    with pytest.raises(ValueError):
        replace(P, edge_style="reeded")                        # the earlier styles are gone
    # a strand never leaves the flat wall: the swing shrinks on a thinner medal
    assert replace(P, edge_amplitude=5.0).edge_swing == pytest.approx(
        (P.thickness - P.edge_chamfer - P.bed_chamfer) / 2 - P.edge_groove_w / 2)
    assert replace(P, field_thickness=2.0).edge_swing < P.edge_swing == P.edge_amplitude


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
    field = Sketch() + Circle(P.field_r - 10)                  # clear of the hang slot
    removed = field - cut
    assert_iou_at_least(removed, mirror(art, Plane.YZ), 0.995)
    assert iou(removed, art) < 0.9                             # not the unmirrored text
    deeper = Sketch() + Circle(P.field_r - 10) - section_2d(part, Plane.XY.offset(
        P.back_depth + 0.05))
    assert deeper.area < 1e-6                                  # and no deeper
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
    assert_iou_at_least(inside_wall(cut), inside_wall(fronts["front"]), 0.999)
    assert bbox2d(fronts["front"]) == pytest.approx((90, 90 + P.loop_rise), abs=0.01)
