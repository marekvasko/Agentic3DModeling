"""Quiz winner medal: coaster-sized disc with a raised JF + DNA-helix monogram, laurels,
"QUIZ WINNER", a star and the year, inside a plain flat rim.

The medal is modelled as it lies when used as a coaster and as it is printed: back on
Z = 0, face up, centre of the disc on the Z axis, +Y towards the ribbon loop. Everything
on the face is a 2D sketch (`artwork`, `rim_band`, ...) extruded upwards, so the 2D
front elevations of `sketches()` and the 3D parts cannot drift apart.

The monogram is traced from `references/medal_reference.jpg` by `trace_reference.py`
into `monogram_trace.json`, which this file reads (standard library only); the
lettering uses the font committed next to this file (TeX Gyre Heros Bold, GUST Font
License), so the model builds the same on every machine, with no system fonts.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

from build123d import (
    Axis,
    CenterArc,
    Circle,
    Compound,
    Face,
    GridLocations,
    Part,
    Plane,
    PolarLocations,
    Polygon,
    Pos,
    RadiusArc,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    Text,
    TextAlign,
    Vertex,
    chamfer,
    extrude,
    loft,
    make_face,
    make_hull,
    mirror,
    offset,
    trace,
)

FONT = Path(__file__).parent / "fonts" / "texgyreheros-bold.otf"

EDGE_STYLES = ("helix", "plain")
EDGE_SAMPLES = 12   # cross-sections per twist of an edge strand (the loft is smooth between)
TRACE = Path(__file__).parent / "monogram_trace.json"


@dataclass(frozen=True)
class Params:
    # --- overall ---
    diameter: float = 90.0          # mm, medal disc (coaster size)
    field_thickness: float = 3.0    # mm, the "inner part": back to the flat field
    rim_height: float = 1.6         # mm, rim band above the field
    relief_height: float = 1.0      # mm, letters / laurels / star above the field
    helix_extra: float = 0.4        # mm, front strand of the helix above letters / back strand
    rim_w: float = 4.0              # mm, flat raised band all around; the field is inside it
    # --- double helix around the outside wall: two V-grooves that wind around each
    # other all the way round (the ribbon lug's stretch is left plain) ---
    edge_style: str = "helix"       # "helix" or "plain"
    edge_period: float = 12.0       # mm along the edge for one full twist (two crossings);
    #                                 rounded so that a whole number fits the edge
    edge_amplitude: float = 1.1     # mm, each strand swings this far above / below centre
    #                                 (less if the wall is lower: see edge_swing)
    edge_groove_w: float = 0.8      # mm, width of the V-groove at the surface
    edge_groove_depth: float = 0.4  # mm, depth of the V (w / 2 = 45 deg sides, no support)
    edge_chamfer: float = 0.6       # mm, top outer edge
    bed_chamfer: float = 0.4        # mm, bottom outer edge (hides elephant foot)
    # --- ribbon loop ---
    loop: bool = True               # False = plain disc (pure coaster)
    loop_slot_w: float = 16.0       # mm, slot for a 15 mm ribbon / lanyard
    loop_slot_h: float = 4.0        # mm
    loop_slot_r: float = 1.2        # mm, slot corner radius
    loop_wall: float = 3.0          # mm, material around the slot
    loop_r: float = 2.5             # mm, outer corner radius of the lug
    loop_gap: float = 1.0           # mm, slot above the disc's edge
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this
    # --- back: a small heart with two names and a plus, engraved into the bed side ---
    back_top: str = "NCBR"          # upper line
    back_bottom: str = "CEITEC"     # lower line
    back_depth: float = 0.4         # mm, engraving depth (2 layers, bridged above)
    back_y: float = 0.0             # mm, centre of the heart above the medal's centre
    heart_w: float = 44.0           # mm
    heart_h: float = 40.0           # mm
    heart_lobe_r: float = 11.5      # mm, the two round lobes (> heart_w / 4: they overlap)
    heart_tip_r: float = 0.8        # mm, rounding of the bottom tip
    heart_line: float = 0.8         # mm, width of the engraved heart outline
    back_cap_h: float = 4.2         # mm, capital height of both lines
    back_top_y: float = 4.5         # mm, baseline of the upper line, from the heart's centre
    back_bottom_y: float = -6.5     # mm, baseline of the lower line
    plus_y: float = 0.6             # mm, centre of the plus
    plus_size: float = 3.2          # mm, length of each bar of the plus
    plus_w: float = 0.9             # mm, width of each bar
    # --- artwork: sizes in mm, positions from the medal centre, all drawn for a field of
    # radius art_field_r. On another diameter or rim width every length below is scaled by
    # field_r / art_field_r (see art_params), so it always fills the field the same way.
    art_field_r: float = 41.0       # mm, field radius the numbers below are drawn for
    art_margin: float = 1.0         # mm, min. distance artwork <-> rim (at art_field_r)
    monogram_h: float = 38.6        # mm, top of the J to the foot of the F
    monogram_x: float = -1.4        # mm, centre of the letters (hook tip to F arm)
    monogram_y: float = 9.8         # mm
    helix_rung_w: float = 1.0       # mm, every rung
    helix_rung_pitch: float = 2.0   # mm, rung to rung (they are horizontal)
    helix_rung_shift: float = 0.0   # mm, moves the whole row of rungs up
    helix_rung_min: float = 1.6     # mm, shorter stubs in the lobe tips are left out
    helix_gap: float = 0.5          # mm, rungs <-> the J seen through the lower lobe
    quiz_text: str = "QUIZ"
    quiz_cap_h: float = 6.6         # mm, capital height
    quiz_y: float = -18.5           # mm, baseline
    winner_text: str = "WINNER"
    winner_cap_h: float = 7.0       # mm
    winner_y: float = -27.9         # mm, baseline
    year: str = "2026"              # even number of characters: halves around the star
    year_cap_h: float = 5.6         # mm
    star_y: float = -32.8           # mm, centre of the star / year row
    star_r: float = 2.7             # mm, tip radius
    star_points: int = 5
    star_inner: float = 0.42        # inner / tip radius (0.382 = regular pentagram)
    star_gap: float = 1.6           # mm, star <-> year halves <-> bars
    bar_len: float = 5.0            # mm, rule left and right of the year (0 = none)
    bar_w: float = 1.0              # mm
    # --- laurels (left one; the right one is its mirror image) ---
    laurel_r: float = 30.3          # mm, radius of the stem arc
    laurel_cx: float = -3.4         # mm, centre of the stem arc
    laurel_cy: float = 3.3          # mm
    laurel_from: float = 218.0      # deg, lowest outer leaf (0 = +X, counter-clockwise)
    laurel_to: float = 166.0        # deg, highest outer leaf; inner ones half a pitch on
    laurel_tip: float = 148.0       # deg, the single leaf at the top
    laurel_tail: float = 4.0        # deg, stem beyond the lowest pair / into the top leaf
    laurel_leaves: int = 5          # leaves on each side of one stem
    laurel_splay: float = 25.0      # deg, leaf off the stem direction
    leaf_len: float = 8.8           # mm
    leaf_w: float = 3.0             # mm
    stem_w: float = 1.0             # mm
    # leaf vein: a V-groove along the middle of every leaf, a slim diamond seen from
    # above: nothing at the foot, widest and deepest at vein_peak, nothing again at the tip
    vein_w: float = 0.9             # mm, at its widest
    vein_depth: float = 0.5         # mm, at its deepest, below the leaf's top
    vein_from: float = 0.0          # share of the leaf length where it starts (0 = foot)
    vein_peak: float = 0.45         # ... where it is widest and deepest
    vein_to: float = 1.0            # ... where it ends (1 = the very tip)

    def __post_init__(self) -> None:
        if self.edge_style not in EDGE_STYLES:
            raise ValueError(f"edge_style must be one of {EDGE_STYLES}, got {self.edge_style!r}")
        if self.edge_groove_depth > self.edge_groove_w / 2 + 1e-9:
            raise ValueError("edge groove steeper than 45 deg: depth must be <= width / 2")
        if self.edge_style == "helix" and self.edge_swing < self.edge_groove_w / 2:
            raise ValueError("the wall between the edge chamfers is too low for the edge helix")
        if not self.year or len(self.year) % 2:
            raise ValueError(f"year needs an even number of characters, got {self.year!r}")
        if self.laurel_leaves < 2:
            raise ValueError("laurel_leaves must be at least 2")
        if not 0 < self.back_depth < self.field_thickness - 1.0:
            raise ValueError("back_depth must leave at least 1 mm of the field")
        if not 0 < self.vein_depth < self.relief_height:
            raise ValueError("vein_depth must be smaller than relief_height")
        if self.relief_height + self.helix_extra >= self.rim_height:
            raise ValueError("the relief (relief_height + helix_extra) must stay below the rim")
        if self.edge_chamfer >= self.rim_w or self.bed_chamfer >= self.field_thickness:
            raise ValueError("chamfers must be smaller than the rim band / the field thickness")

    @property
    def radius(self) -> float:
        return self.diameter / 2

    @property
    def edge_swing(self) -> float:
        """How far each strand of the edge helix really swings: edge_amplitude, or less on
        a thin medal, so that the grooves stay on the flat wall between the chamfers."""
        wall = (self.thickness - self.edge_chamfer - self.bed_chamfer) / 2
        return min(self.edge_amplitude, wall - self.edge_groove_w / 2)

    @property
    def field_r(self) -> float:
        """Radius of the flat field inside the rim."""
        return self.radius - self.rim_w

    @property
    def art_scale(self) -> float:
        return self.field_r / self.art_field_r

    @property
    def thickness(self) -> float:
        return self.field_thickness + self.rim_height

    @property
    def loop_rise(self) -> float:
        """Top of the lug above the disc's edge."""
        return self.loop_gap + self.loop_slot_h + self.loop_wall


# Every artwork length of Params: the fields art_params() scales with the field radius.
ART_LENGTHS = (
    "art_margin", "monogram_h", "monogram_x", "monogram_y", "helix_rung_w",
    "helix_rung_pitch", "helix_rung_shift", "helix_rung_min", "helix_gap",
    "quiz_cap_h", "quiz_y",
    "winner_cap_h", "winner_y", "year_cap_h", "star_y", "star_r", "star_gap", "bar_len",
    "bar_w", "laurel_r", "laurel_cx", "laurel_cy", "leaf_len", "leaf_w", "stem_w", "vein_w")


def art_params(p: Params) -> Params:
    """`p` with the artwork lengths scaled to this medal's field (art_scale becomes 1).

    The parameters are scaled, not the finished sketch: `Sketch.scale()` misplaces
    patterned children, and scaled input keeps true arcs.
    """
    s = p.art_scale
    scaled = {name: getattr(p, name) * s for name in ART_LENGTHS}
    return replace(p, art_field_r=p.field_r, **scaled)


# ------------------------------------------------------------------------------- outline
def loop_slot(p: Params) -> Sketch:
    slot = RectangleRounded(p.loop_slot_w, p.loop_slot_h, p.loop_slot_r)
    return Pos(0, p.radius + p.loop_gap + p.loop_slot_h / 2) * slot


def outline(p: Params) -> Sketch:
    """Silhouette: the disc, plus the ribbon lug with its slot."""
    disc = Sketch() + Circle(p.radius)
    if not p.loop:
        return disc
    # the lug starts inside the rim band, so its lower corners vanish in the disc
    lug_w = p.loop_slot_w + 2 * p.loop_wall
    lug_h = p.loop_rise + p.rim_w
    lug = Pos(0, p.radius + p.loop_rise - lug_h / 2) * RectangleRounded(lug_w, lug_h, p.loop_r)
    return disc + lug - loop_slot(p)


def edge_twists(p: Params) -> tuple[float, int, float]:
    """The edge helix's layout: (start angle, number of twists, angle of one twist), in
    degrees. It runs counter-clockwise from one side of the ribbon lug to the other (all
    the way round without a loop), in a whole number of twists."""
    lug = p.loop_slot_w / 2 + p.loop_wall + p.edge_groove_w
    skip = 2 * math.degrees(math.asin(lug / p.radius)) if p.loop else 0.0
    arc = 360 - skip
    n = max(1, round(math.radians(arc) * p.radius / p.edge_period))
    return 90 + skip / 2, n, arc / n


def edge_height(p: Params, t: float, sign: float) -> float:
    """Height of a strand above the bed, t twists along the edge: a cosine around the
    middle of the wall. sign +1 / -1 gives the two strands; they start apart (t = 0),
    cross at t = 1/4 and 3/4 and are apart again, swapped, at t = 1/2."""
    z0 = (p.bed_chamfer + p.thickness - p.edge_chamfer) / 2
    return z0 + sign * p.edge_swing * math.cos(2 * math.pi * t)


def edge_groove(p: Params, sign: float) -> Part:
    """One twist of one strand as a cutter, starting at angle 0: a V whose point is
    edge_groove_depth inside the wall, lofted smoothly (B-spline surfaces) through its
    cross-sections at EDGE_SAMPLES + 1 exact positions of the strand's curve. Outside
    the wall the V simply continues by cut_overshoot.

    A loft through sections and not a sweep along the curve: OCCT's pipe sweep failed on
    the full-length path and gave solids that broke the cut when made twist by twist.
    """
    _, _, step = edge_twists(p)
    d, out = p.edge_groove_depth, p.cut_overshoot
    half_mouth = p.edge_groove_w / 2 * (d + out) / d

    def section(t: float) -> Face:
        z = edge_height(p, t, sign)
        # in the radial plane through the axis: X = radius, Y = height
        v = Plane.XZ * Polygon((p.radius - d, z), (p.radius + out, z - half_mouth),
                               (p.radius + out, z + half_mouth), align=None)
        return (Rot(0, 0, t * step) * v).face()

    return loft([section(i / EDGE_SAMPLES) for i in range(EDGE_SAMPLES + 1)])


def edge_cutters(p: Params) -> list[Part]:
    """The double helix all around: one twist of each strand, repeated. A twist begins
    and ends where the strands are furthest apart, so neighbouring cutters meet in one
    cross-section each and the two strands never end on the same spot."""
    start, n, step = edge_twists(p)
    around = PolarLocations(0, n, start, n * step)
    return around * edge_groove(p, 1) + around * edge_groove(p, -1)


def rim_band(p: Params) -> Sketch:
    """The flat raised rim, with the ribbon lug."""
    return outline(p) - Circle(p.field_r)


# ------------------------------------------------------------------------------ monogram
@cache
def _trace() -> dict:
    """The monogram as traced from the reference image by trace_reference.py: regions
    (J, hook, F, F arm, helix strands, rungs, dots) as polygons in units of the letter
    height, origin at the centre of the letters, Y up."""
    return json.loads(TRACE.read_text())


def monogram_regions(p: Params, role: str) -> dict[str, Sketch]:
    """Every traced region of one role ("letter", "front", "back", or "window": the two
    openings between the strands), by name, on the medal.

    The outlines are polygons on purpose: they follow the image's contour point by
    point (0.04 mm apart at most from it), which arcs fitted by hand did not.
    """
    place = Pos(p.monogram_x, p.monogram_y)

    def face(region: dict) -> Sketch:
        # the regions differ in shape, so each is built on its own (one boolean each
        # only where a region has holes)
        outer, *holes = ([(x * p.monogram_h, y * p.monogram_h) for x, y in ring]
                         for ring in (region["outer"], *region["holes"]))
        sk = Sketch() + Polygon(*outer, align=None)
        return place * (sk - [Polygon(*h, align=None) for h in holes] if holes else sk)

    return {r["name"]: face(r) for r in _trace()["regions"] if r["role"] == role}


def hook_disc(p: Params, which: str, grow: float = 0.0) -> Sketch:
    """Disc of the "outer" or "inner" circle of the J's hook (fitted to the traced hook),
    its radius changed by `grow`. The hook is the crescent between the two."""
    x, y, r = _trace()["hook_arcs"][which]
    return Pos(p.monogram_x + x * p.monogram_h, p.monogram_y + y * p.monogram_h) * Circle(
        r * p.monogram_h + grow)


def j_under(p: Params) -> Sketch:
    """The J itself where it shows between the strands: its hook, continued along its
    own two arcs through the lower window of the helix."""
    window = monogram_regions(p, "window")["window_lower"]
    return window & hook_disc(p, "outer") - hook_disc(p, "inner")


def letters(p: Params) -> Sketch:
    """J (bar and stem, hook, the piece seen through the helix) and F (stem with foot
    and middle arm, top arm)."""
    return Sketch() + [*monogram_regions(p, "letter").values(), *j_under(p).faces()]


def rungs(p: Params) -> Sketch:
    """The rungs of the helix: one bar, an even row of them, cut to the two windows
    between the strands (traced; they keep a groove's distance from the strands)."""
    n = int(p.monogram_h // p.helix_rung_pitch) + 1
    bars = (Pos(p.monogram_x, p.monogram_y + p.helix_rung_shift)
            * GridLocations(0, p.helix_rung_pitch, 1, n) * Rectangle(p.monogram_h, p.helix_rung_w))
    w = monogram_regions(p, "window")
    # in the lower window the rungs keep helix_gap away from the J that shows there
    free = Sketch() + [w["window_upper"],
                       w["window_lower"] & hook_disc(p, "inner", grow=-p.helix_gap)]
    cut = free & (Sketch() + bars)
    # a stub in a lobe tip (shorter than helix_rung_min at full width) is left out
    return Sketch() + [f for f in cut.faces() if f.area >= p.helix_rung_min * p.helix_rung_w]


def helix_groups(p: Params) -> dict[str, Sketch]:
    """The DNA helix by height. `helix_front`: the strand that passes over the other and
    the dot at its end; it stands helix_extra above the rest. `helix_back`: the two
    pieces of the other strand, the rungs and the dot at its end, level with the
    letters. As in the image, the back strand stops at the letters and leaves the strip
    between the J's and the F's stem open."""
    return {"helix_front": Sketch() + list(monogram_regions(p, "front").values()),
            "helix_back": Sketch() + [*monogram_regions(p, "back").values(), *rungs(p).faces()]}


def helix(p: Params) -> Sketch:
    """The whole DNA double helix."""
    g = helix_groups(p)
    return g["helix_front"] + g["helix_back"]


# ------------------------------------------------------------------------------- wording
@cache
def _cap_ratio() -> float:
    """Capital height of the font per unit of font size."""
    return Text("H", 1.0, font_path=str(FONT)).bounding_box().size.Y


def lettering(txt: str, cap_h: float) -> Sketch:
    """Text with capital height `cap_h`: centred in X, baseline on Y = 0."""
    return Text(txt, cap_h / _cap_ratio(), font_path=str(FONT),
                text_align=(TextAlign.CENTER, TextAlign.BOTTOM))


def wording(p: Params) -> Sketch:
    return (Pos(0, p.quiz_y) * lettering(p.quiz_text, p.quiz_cap_h)
            + Pos(0, p.winner_y) * lettering(p.winner_text, p.winner_cap_h))


def star(p: Params) -> Sketch:
    n, up = p.star_points, 90
    tips = PolarLocations(p.star_r, n, start_angle=up, rotate=False)
    notches = PolarLocations(p.star_r * p.star_inner, n, start_angle=up + 180 / n, rotate=False)
    pts = [loc.position for pair in zip(tips, notches) for loc in pair]
    return Pos(0, p.star_y) * (Sketch() + Polygon(*[(v.X, v.Y) for v in pts], align=None))


def year_row(p: Params) -> Sketch:
    """<bar> 20 * 26 <bar>: the year's halves and a rule on each side of the star."""
    half = len(p.year) // 2
    left, right = lettering(p.year[:half], p.year_cap_h), lettering(p.year[half:], p.year_cap_h)
    wl, wr = left.bounding_box().size.X, right.bounding_box().size.X
    base = p.star_y - p.year_cap_h / 2
    x = p.star_r + p.star_gap
    row = [Pos(-x - wl / 2, base) * left, Pos(x + wr / 2, base) * right]
    if p.bar_len > 0:
        bar = Rectangle(p.bar_len, p.bar_w)
        row += [Pos(-x - wl - p.star_gap - p.bar_len / 2, p.star_y) * bar,
                Pos(x + wr + p.star_gap + p.bar_len / 2, p.star_y) * bar]
    return Sketch() + row


# ------------------------------------------------------------------------------- laurels
def leaf(p: Params) -> Sketch:
    """Lens from the origin (on the stem) to its tip on +X."""
    sag = p.leaf_w / 2
    r = (p.leaf_len ** 2 / 4 + sag ** 2) / (2 * sag)
    return make_face([RadiusArc((0, 0), (p.leaf_len, 0), r),
                      RadiusArc((p.leaf_len, 0), (0, 0), r)])


def laurel_leaf_locations(p: Params) -> list:
    """Foot and direction (+X) of every leaf of the left laurel, about the arc's centre:
    outer leaves, inner leaves half a pitch further up, then the tip leaf."""
    span = p.laurel_to - p.laurel_from
    half_pitch = span / (p.laurel_leaves - 1) / 2
    outer = PolarLocations(p.laurel_r, p.laurel_leaves, p.laurel_from, span, endpoint=True)
    inner = PolarLocations(p.laurel_r, p.laurel_leaves, p.laurel_from + half_pitch, span,
                           endpoint=True)
    tip = PolarLocations(p.laurel_r, 1, p.laurel_tip)
    # PolarLocations makes +X radial; the stem grows clockwise, i.e. at -90 deg from
    # there, and a leaf is splayed off that direction, outwards or inwards
    turns = ((outer, p.laurel_splay), (inner, -p.laurel_splay), (tip, 0))
    return [loc * Rot(0, 0, -90 + splay) for pattern, splay in turns for loc in pattern]


def laurel(p: Params) -> Sketch:
    """Left laurel: a stem arc, leaves alternating outside / inside, one leaf at the tip."""
    leaves = laurel_leaf_locations(p) * leaf(p)
    start = p.laurel_from + p.laurel_tail
    # the stem runs on a little past the top leaf's foot, inside that leaf
    end = p.laurel_tip - p.laurel_tail
    stem = trace(CenterArc((0, 0), p.laurel_r, start, end - start), p.stem_w)
    return Pos(p.laurel_cx, p.laurel_cy) * (Sketch() + leaves + stem)


def laurels(p: Params) -> Sketch:
    left = laurel(p)
    return left + mirror(left, Plane.YZ)


def vein(p: Params) -> Sketch:
    """The vein of one leaf as seen from above, in the leaf's frame (foot at the
    origin, tip on +X): a slim diamond."""
    x0, xm, x1 = (t * p.leaf_len for t in (p.vein_from, p.vein_peak, p.vein_to))
    half = p.vein_w / 2
    return Sketch() + Polygon((x0, 0), (xm, -half), (x1, 0), (xm, half), align=None)


def vein_cutter(p: Params) -> Part:
    """The groove of one leaf as a cutter, leaf top at Z = 0: an upside-down pyramid
    with its point vein_depth below the top. Every cross-section is a V, and width and
    depth fade to nothing at both ends. Above the top it goes straight up by
    cut_overshoot, staying inside the leaf's outline, so it cannot touch the rim."""
    diamond = vein(p)
    # a loft to a point, not an extrusion with taper: the four faces must meet in one
    # point below the widest spot, which an even inward taper of a slim diamond does not do
    point = Vertex(p.vein_peak * p.leaf_len, 0, -p.vein_depth)
    return loft([diamond.face(), point]) + extrude(diamond, p.cut_overshoot)


def veins(p: Params) -> Sketch:
    """The vein of every leaf of both laurels: same locations as the leaves."""
    left = Pos(p.laurel_cx, p.laurel_cy) * (Sketch() + laurel_leaf_locations(p) * vein(p))
    return left + mirror(left, Plane.YZ)


# ---------------------------------------------------------------------------------- back
def heart(p: Params) -> Sketch:
    """Heart centred on the origin: two overlapping teardrops, each the hull of a lobe
    circle and the small circle that rounds the tip."""
    lobe_x = p.heart_w / 2 - p.heart_lobe_r
    lobe_y = p.heart_h / 2 - p.heart_lobe_r
    tip = Pos(0, -p.heart_h / 2 + p.heart_tip_r) * Circle(p.heart_tip_r)
    half = make_hull((Pos(lobe_x, lobe_y) * Circle(p.heart_lobe_r)).edges() + tip.edges())
    return Sketch() + [half, mirror(half, Plane.YZ)]


def back_art(p: Params) -> Sketch:
    """What is engraved in the back, as read when the medal is turned over: the outline
    of a heart and, inside it, the two names with a plus between them."""
    outline_ = heart(p) - offset(heart(p), amount=-p.heart_line)
    plus = Pos(0, p.plus_y) * (Rectangle(p.plus_size, p.plus_w) + Rectangle(p.plus_w, p.plus_size))
    words = [Pos(0, p.back_top_y) * lettering(p.back_top, p.back_cap_h),
             Pos(0, p.back_bottom_y) * lettering(p.back_bottom, p.back_cap_h)]
    return Pos(0, p.back_y) * (Sketch() + [*outline_.faces(), *plus.faces(),
                                           *[f for w in words for f in w.faces()]])


# ---------------------------------------------------------------------------- everything
def artwork_groups(p: Params) -> dict[str, Sketch]:
    """Every raised motif of the face, by name, scaled to this medal's field.

    The motif functions above take the artwork lengths as they are: call them with
    art_params(p) (the same as p at the default size)."""
    q = art_params(p)
    return {"letters": letters(q), **helix_groups(q), "wording": wording(q),
            "star": star(q), "year_row": year_row(q), "laurels": laurels(q)}


def front_elevation(p: Params) -> Sketch:
    """Everything that stands above the field: rim and artwork."""
    return Sketch() + [f for sk in (rim_band(p), *artwork_groups(p).values())
                       for f in sk.faces()]


def medal(p: Params) -> Part:
    """One medal, back on Z = 0, face up (as used on a table and as printed)."""
    art = artwork_groups(p)
    band = outline(p) - Circle(p.field_r)
    body = extrude(outline(p), p.field_thickness) + extrude(band, p.thickness)
    # chamfer the outer outline only (top face of the band, bottom face of the plate),
    # before the artwork adds hundreds of edges at the same heights
    top = body.faces().sort_by(Axis.Z)[-1]
    body = chamfer(top.outer_wire().edges(), p.edge_chamfer)
    bottom = body.faces().sort_by(Axis.Z)[0]
    body = chamfer(bottom.outer_wire().edges(), p.bed_chamfer)
    if p.edge_style == "helix":
        body -= edge_cutters(p)          # while the body is still a plain disc
    relief = Sketch() + [f for name in ("letters", "helix_back", "wording", "star", "year_row",
                                        "laurels")
                         for f in art[name].faces()]
    low = p.field_thickness + p.relief_height
    raised = [extrude(relief, low), extrude(art["helix_front"], low + p.helix_extra)]
    # every motif is extruded from Z = 0 through the plate, so it fuses without a seam
    part = body + raised
    # leaf veins: grooves cut into the top of the leaves
    q = art_params(p)
    left = Pos(q.laurel_cx, q.laurel_cy, low) * Compound(laurel_leaf_locations(q) * vein_cutter(q))
    # the back is the bed side: its engraving is cut mirrored, so it reads from behind
    engraving = Pos(0, 0, -p.cut_overshoot) * extrude(
        mirror(back_art(p), Plane.YZ), p.back_depth + p.cut_overshoot)
    return part - [left, mirror(left, Plane.YZ), engraving]


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return {"medal": medal(p)}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """1:1: `front`, everything raised above the field; `back`, the engraving in the
    back as read when the medal is turned over."""
    p = p or Params()
    return {"front": front_elevation(p), "back": back_art(p)}
