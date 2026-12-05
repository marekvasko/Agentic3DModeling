"""Quiz winner medal: coaster-sized disc with a raised JF + DNA-helix monogram, laurels,
"QUIZ WINNER", a star and the year, inside a plain flat rim.

The medal is modelled as it lies when used as a coaster and as it is printed: back on
Z = 0, face up, centre of the disc on the Z axis, +Y towards the ribbon loop. Everything
on the face is a 2D sketch (`artwork`, `rim_band`, ...) extruded upwards, so the 2D
front elevations of `sketches()` and the 3D parts cannot drift apart.

The JF + DNA monogram is drawn from curves (lines, arcs and splines) whose control
points were measured on `references/medal_reference.jpg` (see `GLYPH_*` below; the trace
in `monogram_trace.json` is only the tests' reference now); the lettering uses the font committed next to this file (TeX Gyre Heros Bold, GUST Font
License), so the model builds the same on every machine, with no system fonts.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path

from build123d import (
    Axis,
    CenterArc,
    Circle,
    Face,
    GridLocations,
    Line,
    Part,
    Plane,
    PolarLocations,
    Polygon,
    Pos,
    PositionMode,
    RadiusArc,
    Rectangle,
    RectangleRounded,
    Rot,
    Sketch,
    SlotArc,
    Spline,
    Text,
    TextAlign,
    ThreePointArc,
    Vertex,
    Wire,
    chamfer,
    extrude,
    fillet,
    loft,
    make_face,
    make_hull,
    mirror,
    offset,
    trace,
)

FONT = Path(__file__).parent / "fonts" / "texgyreheros-bold.otf"

EDGE_STYLES = ("helix", "plain")
HANG_STYLES = ("slot", "lug", "none")
EDGE_SAMPLES = 12   # cross-sections per twist of an edge strand (the loft is smooth between)
RIBBON_SAMPLES = 40  # points per side of a helix strand (a spline runs through them)

# --- JF + DNA monogram glyph data --------------------------------------------------------
# Measured on references/medal_reference.jpg (trace_reference.py fits them to the traced
# outlines). Units: the letter height (top of the J to the foot of the F); origin: the
# centre of the letters; Y up. Shape data like a font's control points: _g() scales them
# by Params.monogram_h. Straight runs are lines, bowls are arcs, the rest splines.
GLYPH_J_BAR = (-0.273, 0.100, 0.500, 0.495)          # left, right, top, serif foot
GLYPH_J_STEM = (-0.170, -0.003)                      # left, right edge of the stem
GLYPH_J_BRACKET_L = ((-0.273, 0.495), (-0.233, 0.484), (-0.205, 0.465), (-0.186, 0.443),
                     (-0.175, 0.411), (-0.170, 0.375))
GLYPH_J_BRACKET_R = ((-0.003, 0.375), (0.003, 0.420), (0.014, 0.445), (0.037, 0.469),
                     (0.061, 0.483), (0.082, 0.490), (0.100, 0.495))
GLYPH_J_HOOK_OUTER = (-0.34344, -0.04248, 0.28420)   # circle: centre x, y, radius
GLYPH_J_HOOK_INNER = (-0.29198, 0.08708, 0.31975)
GLYPH_J_JOIN = (0.05, -80.0, -40.0)   # stem edges turn at this y into the inner circle
#                                       at -80 deg and come from the outer one at -40 deg
GLYPH_F_STEM = (0.036, 0.200, 0.347)                 # left, right edge, top
GLYPH_F_FOOT_UPPER = ((0.036, -0.268), (0.029, -0.305), (0.015, -0.349), (-0.007, -0.391),
                      (-0.045, -0.432), (-0.104, -0.471), (-0.163, -0.490), (-0.198, -0.497))
GLYPH_F_FOOT_LOWER = ((-0.198, -0.497), (-0.067, -0.500), (0.012, -0.489), (0.080, -0.462),
                      (0.139, -0.414), (0.180, -0.348), (0.198, -0.285), (0.200, -0.254))
GLYPH_F_MID_UNDER = ((0.340, -0.036), (0.384, -0.039), (0.416, -0.045), (0.447, -0.058),
                     (0.467, -0.071), (0.492, -0.099), (0.514, -0.137))
GLYPH_F_MID = (-0.037, 0.028, 0.518)                 # underside, top side, serif x
GLYPH_F_MID_TOP = ((0.518, 0.096), (0.491, 0.066), (0.474, 0.051), (0.449, 0.038),
                   (0.427, 0.032), (0.405, 0.029), (0.380, 0.027))
GLYPH_F_TOP_UNDER = ((0.429, 0.275), (0.455, 0.273), (0.490, 0.268), (0.524, 0.258),
                     (0.558, 0.240), (0.583, 0.218), (0.611, 0.182), (0.624, 0.150))
GLYPH_F_TOP = (0.275, 0.627)                         # underside y, right edge x
# Helix strands: knots (x, y, width) of each part's centre line, from one end to the
# other; each part is one spline centre line with its two sides. A width of 0 is a
# pointed end. A part that ends at a dot runs to the dot's centre and is cut there
# concentrically with the dot (Params.helix_dot_gap away): the dot is its cross-section.
# The front strand passes over everything; it ends at its dot at the top and in a wedge
# at the bottom, whose point lies just past the J's hook, so that its padding cuts right
# through the hook.
GLYPH_FRONT = ((-0.190, -0.290, 0.0), (-0.256, -0.128, 0.0265), (-0.209, 0.003, 0.0442),
               (-0.102, 0.096, 0.0573), (0.023, 0.163, 0.0607), (0.152, 0.224, 0.0558),
               (0.274, 0.296, 0.0444), (0.359, 0.407, 0.0353), (0.367, 0.480, 0.034),
               (0.336, 0.561, 0.032))
# The back strand is two parts that line up with the letters: the lower one from its dot
# up to the gap between the J's and the F's stem, the upper one from that gap up under the
# front strand. Each tapers to a point where it meets the letters. In between, the rungs
# end on a straight band up the gap between the two stems (see back_link).
GLYPH_BACK_LOWER = ((-0.376, -0.415, 0.064), (-0.296, -0.402, 0.066),
                    (-0.224, -0.360, 0.0625), (-0.167, -0.323, 0.0578),
                    (-0.116, -0.280, 0.0505), (-0.072, -0.229, 0.0423),
                    (-0.036, -0.172, 0.0312), (-0.013, -0.109, 0.0188), (-0.001, -0.044, 0.0))
GLYPH_BACK_UPPER = ((0.042, 0.222, 0.0), (0.048, 0.266, 0.030), (0.056, 0.318, 0.037),
                    (0.082, 0.363, 0.0325), (0.120, 0.400, 0.0298), (0.163, 0.429, 0.0269),
                    (0.209, 0.455, 0.0212), (0.254, 0.483, 0.0142), (0.294, 0.515, 0.0))
# the dots: x, y, radius; at the end of the front strand and of the lower back part
GLYPH_DOTS = {"front": (0.336, 0.561, 0.0245), "back": (-0.376, -0.415, 0.032)}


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
    # --- hang point ---
    hang: str = "lug"               # "lug": a tab with a slot on top of the disc (for an
    #                                 external hanger); "slot": an arced hole inside the
    #                                 medal, just under the rim; "none": plain disc
    hang_slot_w: float = 3.5        # mm, width of the arced slot (its ends are round)
    hang_slot_len: float = 18.0     # mm, overall length along its middle
    hang_slot_gap: float = 1.0      # mm, field left between the slot and the rim
    hang_slot_fillet: float = 0.8   # mm, rounding of the slot's edges, face and back
    # the lug (hang = "lug"):
    ribbon_w: float = 20.0          # mm, the ribbon that goes through the lug's slot
    loop_slot_w: float = 21.0       # mm, slot for the ribbon: ribbon_w + 0.5 mm per side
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
    helix_gap: float = 0.5          # mm, field around strands and dots, and around rungs
    helix_dot_gap: float = 0.6      # mm, a dot <-> the concave end of its strand
    min_island: float = 1.0         # mm2, letter fragments left smaller than this go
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
        if self.hang == "lug" and self.loop_slot_w < self.ribbon_w + 0.6:
            raise ValueError("loop_slot_w must be at least ribbon_w + 0.3 mm per side")
        if self.hang not in HANG_STYLES:
            raise ValueError(f"hang must be one of {HANG_STYLES}, got {self.hang!r}")
        if self.hang_slot_fillet >= min(self.hang_slot_w / 2, self.field_thickness / 2):
            raise ValueError("hang_slot_fillet must be under half the slot width / field thickness")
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
        """Top of the lug above the disc's edge (0 without a lug)."""
        if self.hang != "lug":
            return 0.0
        return self.loop_gap + self.loop_slot_h + self.loop_wall

    @property
    def hang_slot_r(self) -> float:
        """Radius of the arced slot's middle line."""
        return self.field_r - self.hang_slot_gap - self.hang_slot_w / 2


# Every artwork length of Params: the fields art_params() scales with the field radius.
ART_LENGTHS = (
    "art_margin", "monogram_h", "monogram_x", "monogram_y", "helix_rung_w",
    "helix_rung_pitch", "helix_rung_shift", "helix_rung_min", "helix_gap", "helix_dot_gap",
    "quiz_cap_h", "quiz_y",
    "winner_cap_h", "winner_y", "year_cap_h", "star_y", "star_r", "star_gap", "bar_len",
    "bar_w", "laurel_r", "laurel_cx", "laurel_cy", "leaf_len", "leaf_w", "stem_w")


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


def hang_slot(p: Params) -> Sketch:
    """The arced hole to hang the medal by: it follows the rim at the top of the field,
    with round ends."""
    half = math.degrees((p.hang_slot_len - p.hang_slot_w) / p.hang_slot_r) / 2
    return Sketch() + SlotArc(CenterArc((0, 0), p.hang_slot_r, 90 - half, 2 * half), p.hang_slot_w)


def outline(p: Params) -> Sketch:
    """Silhouette: the disc with its hang point (arced slot, or lug with its slot)."""
    disc = Sketch() + Circle(p.radius)
    if p.hang == "slot":
        return disc - hang_slot(p)
    if p.hang == "none":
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
    skip = 2 * math.degrees(math.asin(lug / p.radius)) if p.hang == "lug" else 0.0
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
# Built in the order the monogram is drawn: (1) the whole J and F, (2) the helix strands,
# (3) padding around the strands and dots cut out of the letters, (4) the windows between
# the strands cut out, with even rungs laid into them. Everything in the monogram's own
# frame (_g), placed on the medal at the end (_place).
def _g(p: Params, pt: tuple[float, float]) -> tuple[float, float]:
    return pt[0] * p.monogram_h, pt[1] * p.monogram_h


def _place(p: Params, sk: Sketch) -> Sketch:
    return Pos(p.monogram_x, p.monogram_y) * sk


def _face_up(edges) -> Face:
    """Face of a closed chain of edges, turned to look up (+Z) whichever way it runs."""
    for a, b in zip(edges, edges[1:] + edges[:1]):
        if ((a @ 1) - (b @ 0)).length > 1e-6:
            raise ValueError(f"open chain: {a @ 1} -> {b @ 0}")
    face = make_face(edges).face()
    return face if face.normal_at().Z > 0 else make_face(
        [e.reversed() for e in edges[::-1]]).face()


def _spline(p: Params, pts, start=None, end=None) -> Spline:
    """Spline through glyph points, optionally with its end directions given."""
    tangents = None if start is None else (start, end)
    return Spline(*[_g(p, q) for q in pts], tangents=tangents)


def _circle(p: Params, circle) -> tuple[tuple[float, float], float]:
    x, y, r = circle
    return _g(p, (x, y)), r * p.monogram_h


def _on_circle(c, r, deg) -> tuple[float, float]:
    return c[0] + r * math.cos(math.radians(deg)), c[1] + r * math.sin(math.radians(deg))


def _crescent_tip(p: Params) -> tuple[float, float]:
    """Upper-left intersection of the hook's two circles: the point of the crescent."""
    (c0, r0), (c1, r1) = _circle(p, GLYPH_J_HOOK_OUTER), _circle(p, GLYPH_J_HOOK_INNER)
    dx, dy = c1[0] - c0[0], c1[1] - c0[1]
    d = math.hypot(dx, dy)
    a = (r0 ** 2 - r1 ** 2 + d ** 2) / (2 * d)
    h = math.sqrt(r0 ** 2 - a ** 2)
    mx, my = c0[0] + a * dx / d, c0[1] + a * dy / d
    return min(((mx + h * dy / d, my - h * dx / d), (mx - h * dy / d, my + h * dx / d)))


def letter_j(p: Params) -> Face:
    """The whole J: bar with bracketed serifs, stem, and the crescent hook between two
    circles (the stem's edges run into them by splines)."""
    left, right, top, foot = GLYPH_J_BAR
    sl, sr = GLYPH_J_STEM
    join_y, inner_deg, outer_deg = GLYPH_J_JOIN
    (co, ro), (ci, ri) = _circle(p, GLYPH_J_HOOK_OUTER), _circle(p, GLYPH_J_HOOK_INNER)
    tip = _crescent_tip(p)
    tip_o = math.degrees(math.atan2(tip[1] - co[1], tip[0] - co[0]))
    tip_i = math.degrees(math.atan2(tip[1] - ci[1], tip[0] - ci[0]))
    a_in, a_out = _on_circle(ci, ri, inner_deg), _on_circle(co, ro, outer_deg)
    # directions along the circles where the stem's splines meet them
    in_dir = (math.sin(math.radians(inner_deg)), -math.cos(math.radians(inner_deg)))
    out_dir = (-math.sin(math.radians(outer_deg)), math.cos(math.radians(outer_deg)))
    g = lambda x, y: _g(p, (x, y))
    edges = [
        Line(g(right, top), g(left, top)),
        Line(g(left, top), g(left, foot)),
        _spline(p, GLYPH_J_BRACKET_L, start=(1, -0.3), end=(0, -1)),
        Line(g(sl, GLYPH_J_BRACKET_L[-1][1]), g(sl, join_y)),
        Spline(g(sl, join_y), a_in, tangents=((0, -1), in_dir)),
        CenterArc(ci, ri, inner_deg, (tip_i - inner_deg) % 360 - 360),   # clockwise
        CenterArc(co, ro, tip_o, (outer_deg - tip_o) % 360),             # counter-cw
        Spline(a_out, g(sr, join_y), tangents=(out_dir, (0, 1))),
        Line(g(sr, join_y), g(sr, GLYPH_J_BRACKET_R[0][1])),
        _spline(p, GLYPH_J_BRACKET_R, start=(0, 1), end=(1, 0.2)),
        Line(g(right, foot), g(right, top)),
    ]
    return _face_up(edges)


def letter_f(p: Params) -> Face:
    """The whole F: stem curving into a swept foot, middle arm and top arm with curved
    serifs."""
    sl, sr, top = GLYPH_F_STEM
    under, over, mid_x = GLYPH_F_MID
    top_under, top_x = GLYPH_F_TOP
    foot_up, foot_low = GLYPH_F_FOOT_UPPER, GLYPH_F_FOOT_LOWER
    g = lambda x, y: _g(p, (x, y))
    edges = [
        Line(g(sl, top), g(sl, foot_up[0][1])),
        _spline(p, foot_up, start=(0, -1), end=(-1, -0.15)),
        _spline(p, foot_low, start=(1, 0), end=(0, 1)),
        Line(g(sr, foot_low[-1][1]), g(sr, under)),
        Line(g(sr, under), _g(p, GLYPH_F_MID_UNDER[0])),
        _spline(p, GLYPH_F_MID_UNDER, start=(1, 0), end=(0.5, -1)),
        Line(_g(p, GLYPH_F_MID_UNDER[-1]), g(mid_x, GLYPH_F_MID_TOP[0][1])),
        _spline(p, GLYPH_F_MID_TOP, start=(-0.6, -1), end=(-1, 0)),
        Line(_g(p, GLYPH_F_MID_TOP[-1]), g(sr, over)),
        Line(g(sr, over), g(sr, top_under)),
        Line(g(sr, top_under), _g(p, GLYPH_F_TOP_UNDER[0])),
        _spline(p, GLYPH_F_TOP_UNDER, start=(1, 0), end=(0.3, -1)),
        Line(_g(p, GLYPH_F_TOP_UNDER[-1]), g(top_x, top)),
        Line(g(top_x, top), g(sl, top)),
    ]
    return _face_up(edges)


def _centre(p: Params, knots) -> Spline:
    return Spline(*[_g(p, (x, y)) for x, y, _ in knots])


def _knot_s(knots) -> list[float]:
    """Where the knots sit along their curve, as shares of its length (chord lengths)."""
    d = [0.0]
    for (x0, y0, _), (x1, y1, _) in itertools.pairwise(knots):
        d.append(d[-1] + math.hypot(x1 - x0, y1 - y0))
    return [x / d[-1] for x in d]


def ribbon(p: Params, centre: Spline, s0: float, s1: float, width, grow: float = 0.0) -> Face:
    """A strand: the centre line from share s0 to s1 of its length, `width(s)` wide (mm)
    and `grow` wider on each side. Its sides are splines through exact offset points of
    the centre line; a pointed end stays pointed, a blunt (or grown) end gets a round cap."""
    length = centre.length
    ss = [s0 + (s1 - s0) * i / (RIBBON_SAMPLES - 1) for i in range(RIBBON_SAMPLES)]
    right, left, ends = [], [], []
    for s in ss:
        c = centre.position_at(s * length, PositionMode.LENGTH)
        t = centre.tangent_at(s * length, PositionMode.LENGTH)
        h = width(s) / 2 + grow
        right.append((c.X + t.Y * h, c.Y - t.X * h))
        left.append((c.X - t.Y * h, c.Y + t.X * h))
        ends.append((c, t, h))
    edges = [Spline(*right)]
    (c, t, h) = ends[-1]
    if h > 1e-9:
        edges.append(ThreePointArc(right[-1], (c.X + t.X * h, c.Y + t.Y * h), left[-1]))
    edges.append(Spline(*left[::-1]))
    (c, t, h) = ends[0]
    if h > 1e-9:
        edges.append(ThreePointArc(left[0], (c.X - t.X * h, c.Y - t.Y * h), right[0]))
    return _face_up(edges)


def _width(p: Params, knots, s_knots):
    """Width (mm) along a strand: a smooth curve through the knots' widths (monotone
    cubic, so it never overshoots between two knots and a pointed end stays clean)."""
    ws = [w * p.monogram_h for _, _, w in knots]
    n = len(ws)
    dk = [(ws[i + 1] - ws[i]) / (s_knots[i + 1] - s_knots[i]) for i in range(n - 1)]
    m = [dk[0], *[0.0 if dk[i - 1] * dk[i] <= 0 else 2 / (1 / dk[i - 1] + 1 / dk[i])
                  for i in range(1, n - 1)], dk[-1]]

    def width(s: float) -> float:
        i = next((k for k in range(n - 1) if s <= s_knots[k + 1] + 1e-12), n - 2)
        h = s_knots[i + 1] - s_knots[i]
        u = min(max((s - s_knots[i]) / h, 0.0), 1.0)
        h00, h10 = 2 * u ** 3 - 3 * u ** 2 + 1, u ** 3 - 2 * u ** 2 + u
        h01, h11 = -2 * u ** 3 + 3 * u ** 2, u ** 3 - u ** 2
        return max(0.0, h00 * ws[i] + h10 * h * m[i] + h01 * ws[i + 1] + h11 * h * m[i + 1])
    return width


def _strand(p: Params, knots, grow: float, width=None) -> Face:
    """One strand part along its own spline centre line (width from its knots)."""
    centre = _centre(p, knots)
    return ribbon(p, centre, 0, 1, width or _width(p, knots, _knot_s(knots)), grow)


def back_link(p: Params, grow: float = 0.0) -> Sketch:
    """The straight connection of the two back parts: a band up the gap between the J's
    and the F's stem, from the tip of the lower part to the tip of the upper one. Nothing
    is raised there; the rungs end on it, so they line up with the letters."""
    x0, x1 = _g(p, (GLYPH_J_STEM[1], 0))[0], _g(p, (GLYPH_F_STEM[0], 0))[0]
    y0, y1 = _g(p, GLYPH_BACK_LOWER[-1][:2])[1], _g(p, GLYPH_BACK_UPPER[0][:2])[1]
    return Pos((x0 + x1) / 2, (y0 + y1) / 2) * Rectangle(x1 - x0 + 2 * grow, y1 - y0 + 2 * grow)


def strands(p: Params, grow: float = 0.0) -> dict[str, Sketch]:
    """The helix in the monogram's frame, `grow` wider on every side: "front" (passes
    over everything), "back_lower" and "back_upper" (the two parts of the back strand),
    and "back_link" (the band up the gap between the stems that joins the two back parts:
    where the rungs end in between)."""
    gap = p.helix_dot_gap - grow

    def dot_cut(name: str) -> Sketch:
        x, y, r = GLYPH_DOTS[name]
        return Pos(*_g(p, (x, y))) * Circle(r * p.monogram_h + gap)

    return {"front": Sketch() + _strand(p, GLYPH_FRONT, grow) - dot_cut("front"),
            "back_lower": Sketch() + _strand(p, GLYPH_BACK_LOWER, grow) - dot_cut("back"),
            "back_upper": Sketch() + _strand(p, GLYPH_BACK_UPPER, grow),
            "back_link": back_link(p, grow)}


def dots(p: Params, grow: float = 0.0) -> dict[str, Sketch]:
    """One dot at the end of the front strand and of the lower back part: the strand's
    cross-section (its end is cut concentrically with the dot)."""
    return {k: Pos(*_g(p, (x, y))) * Circle(r * p.monogram_h + grow)
            for k, (x, y, r) in GLYPH_DOTS.items()}


def _crossing(a, b, n: int = 400) -> tuple[float, float]:
    """Shares of length along a and b where the two centre lines cross (closest approach
    near the middle, refined by sampling)."""
    pa = [a.position_at(i / n * a.length, PositionMode.LENGTH) for i in range(n + 1)]
    pb = [b.position_at(i / n * b.length, PositionMode.LENGTH) for i in range(n + 1)]
    _, i, j = min(((u - v).length, i, j) for i, u in enumerate(pa[n // 5: 4 * n // 5], n // 5)
                  for j, v in enumerate(pb[n // 5: 4 * n // 5], n // 5))
    return i / n, j / n


def _sub_curve(curve, s0: float, s1: float, n: int = 24) -> Spline:
    """Spline through exact points of `curve` from share s0 to s1 of its length."""
    return Spline(*[curve.position_at((s0 + (s1 - s0) * i / n) * curve.length,
                                      PositionMode.LENGTH) for i in range(n + 1)])


def _closed(edges) -> list:
    """The edges, with a straight line wherever one does not end where the next begins."""
    out = []
    for a, b in zip(edges, edges[1:] + edges[:1]):
        out.append(a)
        if ((a @ 1) - (b @ 0)).length > 1e-6:
            out.append(Line(a @ 1, b @ 0))
    return out


def windows(p: Params, pad: float | None = None) -> dict[str, Face]:
    """The two openings between the strands where the rungs go: each lobe between the
    front strand's centre line and the back strand's (its two parts, joined by a straight
    line), less the strands, the link band, the dots and `pad` around them (default
    helix_gap)."""
    pad = p.helix_gap if pad is None else pad
    front = _centre(p, GLYPH_FRONT)
    lower, upper = _centre(p, GLYPH_BACK_LOWER), _centre(p, GLYPH_BACK_UPPER)
    back = Wire([lower, Line(lower @ 1, upper @ 0), upper])
    sf, sb = _crossing(front, back)
    # lower lobe: the front strand from its foot up to the crossing, the back strand from
    # there down to the point nearest the front's foot, closed by a straight line
    foot = front.position_at(0)
    n = 200
    s_low = min(range(n + 1), key=lambda i: (back.position_at(
        i / n * sb * back.length, PositionMode.LENGTH) - foot).length) / n * sb
    # (the two centre lines pass within microns at the crossing: a short line joins them)
    lower_edges = _closed([_sub_curve(front, 0, sf), _sub_curve(back, sb, s_low)])
    upper_edges = _closed([_sub_curve(front, sf, 1), _sub_curve(back, 1, sb)])
    cut = [*strands(p, grow=pad).values(), *dots(p, grow=pad).values()]
    return {name: max((Sketch() + _face_up(e) - cut).faces(), key=lambda f: f.area)
            for name, e in (("lower", lower_edges), ("upper", upper_edges))}


def hook_band(p: Params, grow: float = 0.0) -> Sketch:
    """The crescent between the hook's two circles (the part of the J that passes in front
    of the rungs in the lower window), `grow` wider on both sides."""
    (co, ro), (ci, ri) = _circle(p, GLYPH_J_HOOK_OUTER), _circle(p, GLYPH_J_HOOK_INNER)
    return Pos(*co) * Circle(ro + grow) - Pos(*ci) * Circle(ri - grow)


def _monogram(p: Params) -> dict[str, Sketch]:
    """The monogram in its own frame, in drawing order (see the section's comment)."""
    j, f = Sketch() + letter_j(p), Sketch() + letter_f(p)                       # (1)
    st = strands(p)                                                            # (2)
    pad = strands(p, grow=p.helix_gap)
    pads = [pad["front"], pad["back_lower"], pad["back_upper"],                # (3)
            *dots(p, grow=p.helix_gap).values()]
    holes = Sketch() + list(windows(p).values())                              # (4)
    # the letters are hidden behind the rungs: they keep helix_gap from the windows too
    # (the windows grown by helix_gap = the lobes less the bare strands)
    behind = Sketch() + list(windows(p, pad=0).values())
    # depth: in the windows the letters are behind the rungs, except the J's hook, which
    # passes in front of them in the lower window
    j_cut = j - pads - (behind - hook_band(p))
    f_cut = f - pads - behind
    n = int(p.monogram_h // p.helix_rung_pitch) + 1
    bars = (Pos(0, p.helix_rung_shift)
            * GridLocations(0, p.helix_rung_pitch, 1, n) * Rectangle(p.monogram_h, p.helix_rung_w))
    # the rungs run across the whole window; the J's hook, where it shows in the lower
    # window, cuts them with helix_gap on both sides of it (arcs around the hook's circles)
    rung = holes - hook_band(p, grow=p.helix_gap) & (Sketch() + bars)
    # a stub in a lobe tip (shorter than helix_rung_min at full width) is left out
    rung = Sketch() + [r for r in rung.faces() if r.area >= p.helix_rung_min * p.helix_rung_w]
    d = dots(p)
    letters = Sketch() + [x for x in (j_cut + f_cut).faces() if x.area >= p.min_island]
    return {"letters": letters,
            "helix_front": Sketch() + [*st["front"].faces(), *d["front"].faces()],
            "helix_back": Sketch() + [*st["back_lower"].faces(), *st["back_upper"].faces(),
                                      *d["back"].faces(), *rung.faces()],
            "rungs": rung, "windows": holes}


def monogram(p: Params | None = None) -> dict[str, Sketch]:
    """The JF + DNA monogram on its own, for use in other models: centred on the centre of
    the letters (not placed on the medal), monogram_h high. "all": everything that shows,
    one flat sketch; "raised": the front strand and its dot, which stand helix_extra
    higher on the medal; "base": the rest (letters, back strand, rungs, its dot).
    From another model: load_model("quiz_medal").monogram(Params(monogram_h=...))."""
    p = p or Params()
    m = _monogram(p)
    base = Sketch() + [*m["letters"].faces(), *m["helix_back"].faces()]
    return {"all": Sketch() + [*base.faces(), *m["helix_front"].faces()],
            "raised": m["helix_front"], "base": base}


@cache
def _monogram_cached(p: Params) -> dict[str, Sketch]:
    return {k: _place(p, v) for k, v in _monogram(p).items()}


def letters(p: Params) -> Sketch:
    """J and F as they show: cut by the padding around the strands and by the windows."""
    return _monogram_cached(p)["letters"]


def rungs(p: Params) -> Sketch:
    """The rungs: one bar, an even row of them, cut to the windows between the strands."""
    return _monogram_cached(p)["rungs"]


def helix_groups(p: Params) -> dict[str, Sketch]:
    """The DNA helix by height. `helix_front`: the strand that passes over the other and
    the dot at its end; it stands helix_extra above the rest. `helix_back`: the two
    pieces of the back strand, the rungs and its dot, level with the letters."""
    m = _monogram_cached(p)
    return {"helix_front": m["helix_front"], "helix_back": m["helix_back"]}


def helix(p: Params) -> Sketch:
    """The whole DNA double helix, as it shows."""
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
    if p.hang == "slot":
        # round the slot's rim on the face and on the back: the edges of its wall
        # of the slot (the horizontal edges that lie on its outline; picked by position,
        # since the plate's top and bottom faces have several other holes' edges)
        rim = hang_slot(p).face().outer_wire()
        edges = [e for e in body.edges()
                 if e.bounding_box().size.Z < p.hang_slot_fillet / 100
                 and rim.distance_to(Vertex((e @ 0.5).X, (e @ 0.5).Y, 0)) < p.hang_slot_fillet / 100]
        body = fillet(edges, p.hang_slot_fillet)
    if p.edge_style == "helix":
        body -= edge_cutters(p)          # while the body is still a plain disc
    relief = Sketch() + [f for name in ("letters", "helix_back", "wording", "star", "year_row",
                                        "laurels")
                         for f in art[name].faces()]
    low = p.field_thickness + p.relief_height
    raised = [extrude(relief, low), extrude(art["helix_front"], low + p.helix_extra)]
    # every motif is extruded from Z = 0 through the plate, so it fuses without a seam
    part = body + raised
    # the back is the bed side: its engraving is cut mirrored, so it reads from behind
    engraving = Pos(0, 0, -p.cut_overshoot) * extrude(
        mirror(back_art(p), Plane.YZ), p.back_depth + p.cut_overshoot)
    return part - engraving


def build(p: Params | None = None) -> dict[str, Part]:
    p = p or Params()
    return {"medal": medal(p)}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """1:1: `front`, everything raised above the field; `back`, the engraving in the
    back as read when the medal is turned over; `monogram` (all of it) and
    `monogram_raised` (only the higher front strand): the JF + DNA monogram on its own,
    centred on the letters, to import into other models."""
    p = p or Params()
    m = monogram(p)
    return {"front": front_elevation(p), "back": back_art(p), "monogram": m["all"],
            "monogram_raised": m["raised"]}
