"""Quiz winner medal: coaster-sized disc with a raised JF + DNA-helix monogram, laurels,
"QUIZ WINNER", a star and the year, in two rim styles (grooved / flat).

The medal is modelled as it lies when used as a coaster and as it is printed: back on
Z = 0, face up, centre of the disc on the Z axis, +Y towards the ribbon loop. Everything
on the face is a 2D sketch (`artwork`, `rim_band`, ...) extruded upwards, so the 2D
front elevations of `sketches()` and the 3D parts cannot drift apart.

The monogram is traced from `references/medal_reference.jpg` (see `GLYPH_*` below); the
lettering uses the font committed next to this file (TeX Gyre Heros Bold, GUST Font
License), so the model builds the same on every machine, with no system fonts.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

from build123d import (
    Axis,
    CenterArc,
    Circle,
    GridLocations,
    Line,
    Locations,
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
    Spline,
    Text,
    TextAlign,
    ThreePointArc,
    chamfer,
    extrude,
    fillet,
    make_face,
    mirror,
    trace,
)

FONT = Path(__file__).parent / "fonts" / "texgyreheros-bold.otf"
RIM_STYLES = ("grooved", "flat")

# --- monogram glyph data ---------------------------------------------------------------
# Outlines traced from references/medal_reference.jpg: the crop (480, 180)-(1020, 640)
# enlarged 2x, in pixels of that enlargement, x to the right, y DOWN. They are shape
# data (like the outlines inside a font file), not dimensions: `_g()` turns them into
# millimetres from Params.monogram_h. The J's top bar is at y = 95, the F's foot at 855.
GLYPH_TOP, GLYPH_BOTTOM = 95.0, 855.0
GLYPH_CENTRE = (540.0, 475.0)
GLYPH_J = ((335, 95), (620, 95), (620, 123), (545, 123), (545, 520), (410, 520),
           (410, 123), (335, 123))                      # top bar + stem
GLYPH_J_BRACKETS = ((545, 123), (410, 123))             # bar-to-stem corners, rounded
GLYPH_HOOK_OUTER = ((60, 455), (150, 672), (430, 700))  # crescent: tip, bottom, end
GLYPH_HOOK_INNER = ((82, 447), (175, 618), (410, 640))
GLYPH_F = ((565, 215), (1015, 215), (1015, 370), (995, 370), (950, 290), (880, 268),
           (695, 268), (695, 455), (880, 455), (915, 400), (935, 400), (935, 585),
           (915, 585), (880, 500), (695, 500), (695, 829), (760, 829), (760, 855),
           (390, 855), (390, 829), (565, 829))
GLYPH_F_BRACKETS = ((695, 829), (565, 829))             # stem-to-foot corners, rounded
GLYPH_HELIX_ENDS = ((330, 745), (785, 60))              # lower-left, upper-right
GLYPH_HELIX_AMPLITUDE = 95.0                            # strand swing off the axis
GLYPH_DOTS = ((262, 772), (196, 790), (238, 842),       # at the lower-left end
              (852, 42), (790, -2), (858, -18))         # at the upper-right end
HELIX_SAMPLES = 24                                      # spline points per strand


@dataclass(frozen=True)
class Params:
    # --- overall ---
    diameter: float = 90.0          # mm, medal disc (coaster size)
    field_thickness: float = 3.0    # mm, the "inner part": back to the flat field
    rim_height: float = 1.6         # mm, rim band above the field
    relief_height: float = 1.0      # mm, letters / laurels / star above the field
    helix_extra: float = 0.4        # mm, front strand of the helix above letters / back strand
    # --- rim (outline style) ---
    rim_style: str = "grooved"      # "grooved" (band, groove, bead) or "flat" (one band)
    rim_band_w: float = 2.2         # mm, raised outer band of the grooved rim
    rim_groove_w: float = 0.8       # mm, groove at field level between band and bead
    rim_bead_w: float = 1.0         # mm, thin inner ring of the grooved rim
    rim_bead_height: float = 1.0    # mm, bead above the field (lower than the band)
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
    display_gap: float = 6.0        # mm, between the two variants in assembly()
    # --- artwork: sizes in mm, positions from the medal centre, all drawn for a field of
    # radius art_field_r. On another diameter or rim width every length below is scaled by
    # field_r / art_field_r (see art_params), so it always fills the field the same way.
    art_field_r: float = 41.0       # mm, field radius the numbers below are drawn for
    art_margin: float = 1.0         # mm, min. distance artwork <-> rim (at art_field_r)
    monogram_h: float = 36.9        # mm, top of the J to the foot of the F
    monogram_x: float = -1.2        # mm, centre of the monogram
    monogram_y: float = 11.1        # mm
    serif_r: float = 2.4            # mm, rounded bar/stem and stem/foot corners
    helix_strand_w: float = 1.6     # mm, diameter of the strand "tube"
    helix_round_r: float = 0.5      # mm, rounding of strand and dot tops (tube look)
    helix_rung_w: float = 1.0       # mm
    helix_rung_pitch: float = 2.1   # mm
    helix_dot_d: float = 2.2        # mm
    helix_gap: float = 0.5          # mm, channel between the helix and the letters
    min_island: float = 1.0         # mm2, letter fragments smaller than this are dropped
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

    def __post_init__(self) -> None:
        if self.rim_style not in RIM_STYLES:
            raise ValueError(f"rim_style must be one of {RIM_STYLES}, got {self.rim_style!r}")
        if not self.year or len(self.year) % 2:
            raise ValueError(f"year needs an even number of characters, got {self.year!r}")
        if self.laurel_leaves < 2:
            raise ValueError("laurel_leaves must be at least 2")
        if self.relief_height + self.helix_extra >= self.rim_height:
            raise ValueError("the relief (relief_height + helix_extra) must stay below the rim")
        if self.edge_chamfer >= self.rim_band_w or self.bed_chamfer >= self.field_thickness:
            raise ValueError("chamfers must be smaller than the rim band / the field thickness")

    @property
    def radius(self) -> float:
        return self.diameter / 2

    @property
    def rim_w(self) -> float:
        """Total rim width: the same for both styles, so the artwork does not move."""
        return self.rim_band_w + self.rim_groove_w + self.rim_bead_w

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

    @property
    def glyph_scale(self) -> float:
        """mm per traced pixel."""
        return self.monogram_h / (GLYPH_BOTTOM - GLYPH_TOP)


# Every artwork length of Params: the fields art_params() scales with the field radius.
ART_LENGTHS = (
    "art_margin", "monogram_h", "monogram_x", "monogram_y", "serif_r", "helix_strand_w",
    "helix_round_r", "helix_rung_w", "helix_rung_pitch", "helix_dot_d", "helix_gap", "quiz_cap_h", "quiz_y",
    "winner_cap_h", "winner_y", "year_cap_h", "star_y", "star_r", "star_gap", "bar_len",
    "bar_w", "laurel_r", "laurel_cx", "laurel_cy", "leaf_len", "leaf_w", "stem_w")
ART_AREAS = ("min_island",)


def art_params(p: Params) -> Params:
    """`p` with the artwork lengths scaled to this medal's field (art_scale becomes 1).

    The parameters are scaled, not the finished sketch: `Sketch.scale()` misplaces
    patterned children (the helix dots moved), and scaled input keeps true arcs.
    """
    s = p.art_scale
    scaled = {name: getattr(p, name) * s for name in ART_LENGTHS}
    scaled |= {name: getattr(p, name) * s * s for name in ART_AREAS}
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
    # the lug starts inside the outer band, so its lower corners vanish in the disc
    lug_w = p.loop_slot_w + 2 * p.loop_wall
    lug_h = p.loop_rise + p.rim_band_w
    lug = Pos(0, p.radius + p.loop_rise - lug_h / 2) * RectangleRounded(lug_w, lug_h, p.loop_r)
    return disc + lug - loop_slot(p)


def rim_band(p: Params) -> Sketch:
    """Raised outer band: narrow for the grooved rim, the whole rim width for the flat."""
    w = p.rim_band_w if p.rim_style == "grooved" else p.rim_w
    return outline(p) - Circle(p.radius - w)


def rim_bead(p: Params) -> Sketch:
    """Thin inner ring of the grooved rim (nothing for the flat rim)."""
    if p.rim_style != "grooved":
        return Sketch()
    return Sketch() + Circle(p.field_r + p.rim_bead_w) - Circle(p.field_r)


# ------------------------------------------------------------------------------ monogram
def _g(p: Params, pt: tuple[float, float]) -> tuple[float, float]:
    """Traced pixel -> mm in the monogram's own frame (origin at its centre, Y up)."""
    return ((pt[0] - GLYPH_CENTRE[0]) * p.glyph_scale, (GLYPH_CENTRE[1] - pt[1]) * p.glyph_scale)


def _polygon(p: Params, pts, brackets) -> Sketch:
    """Traced polygon; the vertices listed in `brackets` are rounded with serif_r."""
    # the tables run clockwise on the medal; reversed, the face looks up (+Z) like the rest
    sk = Sketch() + Polygon(*[_g(p, pt) for pt in reversed(pts)], align=None)
    corners = [min(sk.vertices(), key=lambda v: abs(v.X - x) + abs(v.Y - y))
               for x, y in (_g(p, b) for b in brackets)]
    return fillet(corners, p.serif_r)


def letter_j(p: Params) -> Sketch:
    """Bar and stem, plus the crescent hook (its join to the stem is under the helix)."""
    (o0, o1, o2), (i0, i1, i2) = ([_g(p, pt) for pt in arc]
                                  for arc in (GLYPH_HOOK_OUTER, GLYPH_HOOK_INNER))
    hook = make_face([ThreePointArc(o0, o1, o2), Line(o2, i2),
                      ThreePointArc(i2, i1, i0), Line(i0, o0)])
    return _polygon(p, GLYPH_J, GLYPH_J_BRACKETS) + hook


def letter_f(p: Params) -> Sketch:
    return _polygon(p, GLYPH_F, GLYPH_F_BRACKETS)


def _helix_frame(p: Params):
    """(length, angle in degrees, location) of the helix axis in the monogram frame."""
    (x0, y0), (x1, y1) = (_g(p, e) for e in GLYPH_HELIX_ENDS)
    length = math.hypot(x1 - x0, y1 - y0)
    angle = math.degrees(math.atan2(y1 - y0, x1 - x0))
    return length, angle, Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rot(0, 0, angle)


def _strand(p: Params, t0: float, t1: float, sign: float = 1.0) -> Spline:
    """Part t0..t1 of one strand, axis along X, centred: one sine period over the length."""
    length, _, _ = _helix_frame(p)
    a = sign * GLYPH_HELIX_AMPLITUDE * p.glyph_scale
    n = max(2, round(HELIX_SAMPLES * abs(t1 - t0)))
    ts = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    return Spline(*[((t - 0.5) * length, a * math.sin(2 * math.pi * t)) for t in ts])


def strand_point(p: Params, t: float, front: bool, off: float = 0.0) -> tuple[float, float]:
    """Point of a strand's centre line on the medal, at t = 0..1 along the axis; `off`
    shifts it sideways (across the axis). The tests probe the solid there."""
    length, _, place = _helix_frame(p)
    a = (1 if front else -1) * GLYPH_HELIX_AMPLITUDE * p.glyph_scale
    at = Pos(p.monogram_x, p.monogram_y) * place * Pos(
        (t - 0.5) * length, a * math.sin(2 * math.pi * t) + off)
    return at.position.X, at.position.Y


def helix_parts(p: Params, grow: float = 0.0) -> dict[str, Sketch]:
    """The helix in the monogram frame: front strand, back strand, the two lobes between
    them, rungs, dots.

    The front strand is the one that passes over the other at the crossing (in the
    reference: left of the lower lobe, right of the upper one). `grow` widens the front
    strand and the dots on every side (used for the channel in the letters).
    """
    length, angle, place = _helix_frame(p)
    ends = Locations(*[_g(p, e) for e in GLYPH_HELIX_ENDS])

    def band(sign: float, w: float) -> Sketch:
        # a strand with round ends: its outline is then smooth all the way round
        return place * trace(_strand(p, 0, 1, sign), w) + ends * Circle(w / 2)

    lobe = make_face([_strand(p, 0, 0.5), _strand(p, 0.5, 0, sign=-1)])
    lobes = Sketch() + [lobe, Rot(0, 0, 180) * lobe]      # the curve is point-symmetric
    # rungs are horizontal on the medal, i.e. turned back by the axis angle
    n = int(length // p.helix_rung_pitch) + 1
    bars = Rot(0, 0, -angle) * GridLocations(0, p.helix_rung_pitch, 1, n) * Rectangle(
        length, p.helix_rung_w)
    dots = Locations(*[_g(p, d) for d in GLYPH_DOTS]) * Circle(p.helix_dot_d / 2 + grow)
    return {"front": band(1, p.helix_strand_w + 2 * grow), "back": band(-1, p.helix_strand_w),
            "lobes": place * lobes, "rungs": place * (lobes & (Sketch() + bars)),
            "dots": Sketch() + dots}


def helix_groups(p: Params) -> dict[str, Sketch]:
    """The helix on the medal, by height: `helix_front` (front strand and dots) stands
    helix_extra above `helix_back` (back strand and rungs), which is level with the
    letters."""
    h = helix_parts(p)
    at = Pos(p.monogram_x, p.monogram_y)
    return {"helix_front": at * (h["front"] + h["dots"]),
            "helix_back": at * (h["back"] + h["rungs"] - h["front"])}


def helix(p: Params) -> Sketch:
    """The whole DNA double helix as one outline."""
    g = helix_groups(p)
    return g["helix_front"] + g["helix_back"]


def letters(p: Params) -> Sketch:
    """J and F, cut where the helix goes through them: a channel of helix_gap around the
    front strand and the dots, open lobes, and the back strand's own footprint (the back
    strand is as high as the letters, so there it simply takes their place)."""
    h = helix_parts(p, grow=p.helix_gap)
    cut = (letter_j(p) + letter_f(p)) - (h["front"] + h["back"] + h["lobes"] + h["dots"])
    kept = [f for f in cut.faces() if f.area >= p.min_island]
    return Pos(p.monogram_x, p.monogram_y) * (Sketch() + kept)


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
    return Sketch() + [f for sk in (rim_band(p), rim_bead(p), *artwork_groups(p).values())
                       for f in sk.faces()]


def helix_strand(p: Params, front: bool) -> Sketch:
    return Pos(p.monogram_x, p.monogram_y) * helix_parts(p)["front" if front else "back"]


def helix_rungs(p: Params) -> Sketch:
    return Pos(p.monogram_x, p.monogram_y) * helix_parts(p)["rungs"]


def tube(sk: Sketch, height: float, r: float) -> Part:
    """`sk` raised to `height` with its top edges rounded: strands read as round tubes,
    dots as their cut ends. Convex and upward only, so it prints without support."""
    solid = extrude(sk, height)
    tops = solid.faces().filter_by(Axis.Z).group_by(Axis.Z)[-1]
    return fillet([e for f in tops for e in f.edges()], r)


def medal(p: Params) -> Part:
    """One medal, back on Z = 0, face up (as used on a table and as printed)."""
    art = artwork_groups(p)
    body = extrude(outline(p), p.field_thickness) + extrude(rim_band(p), p.thickness)
    # chamfer the outer outline only (top face of the band, bottom face of the plate),
    # before the artwork adds hundreds of edges at the same heights
    top = body.faces().sort_by(Axis.Z)[-1]
    body = chamfer(top.outer_wire().edges(), p.edge_chamfer)
    bottom = body.faces().sort_by(Axis.Z)[0]
    body = chamfer(bottom.outer_wire().edges(), p.bed_chamfer)
    relief = Sketch() + [f for name in ("letters", "wording", "star", "year_row", "laurels")
                         for f in art[name].faces()]
    low = p.field_thickness + p.relief_height
    q = art_params(p)
    raised = [extrude(relief, low), extrude(helix_rungs(q), low),
              tube(helix_strand(q, front=False), low, q.helix_round_r),
              tube(art["helix_front"], low + p.helix_extra, q.helix_round_r)]
    if p.rim_style == "grooved":
        raised.append(extrude(rim_bead(p), p.field_thickness + p.rim_bead_height))
    # every motif is extruded from Z = 0 through the plate, so it fuses without a seam
    return body + raised


def variant(p: Params, rim_style: str) -> Params:
    return replace(p, rim_style=rim_style)


def build(p: Params | None = None) -> dict[str, Part]:
    """Both rim styles of the same medal (p.rim_style is overridden per part)."""
    p = p or Params()
    return {f"medal_{style}": medal(variant(p, style)) for style in RIM_STYLES}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """The two variants side by side, face up."""
    p = p or Params()
    parts = build(p)
    shift = (p.diameter + p.display_gap) / 2
    return {"medal_grooved": Pos(-shift, 0, 0) * parts["medal_grooved"],
            "medal_flat": Pos(shift, 0, 0) * parts["medal_flat"]}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """Front elevations 1:1 (everything raised above the field), one per rim style."""
    p = p or Params()
    return {f"front_{style}": front_elevation(variant(p, style)) for style in RIM_STYLES}
