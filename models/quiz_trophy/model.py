"""Quiz organizers' trophy, one piece: a conical base with a flat top and the JF + DNA logo
and the names on a flat front plaque, a double helix that runs up the base's cone, leaves
it at the top edge, narrows to a waist, widens again and becomes a cup that the two
strands climb to the rim. The helix flows out of the base and into the cup alike.

Modelled as it stands and prints: Z up, the bed is Z = 0, the plaque faces -Y.

- Base and cup are **revolves** of (r, z) profiles (`base_profile()`, `cup_profile()`).
  The base is a foot band and a straight cone cut off flat, its top edge rounded by a
  fillet; the plaque starts right on the foot band and runs out through the top. The cup
  is a neck that continues the stem's cone and a rounded bowl, with a cone under it on a
  rung.
- Each helix strand is **one round section swept along one path** (`strand_path()`): a
  spline through points of a helix whose radius follows the base's cone, leaves it at
  the top edge and curves in to the waist (`lower_stem()`), widens along the stem's cone
  and then follows the cup's outside, from a ball low on the base to a ball under the
  rim. The second strand is the first turned half a turn. The strands keep clear of the
  plaque: strand A's angle at the plaque's top edge is `helix_phase` (0 = the side).
- The rungs (base pairs) are horizontal through the axis wherever the strands are close
  enough to bridge: a revolved rod whose ends flare out (a smooth S-curve) into them.
- The logo is the medal's monogram (`quiz_medal.monogram()`), the lettering uses the
  medal's font (`quiz_medal.lettering()`), so the two awards match.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType

from build123d import (
    Axis,
    Bezier,
    Box,
    Circle,
    Line,
    Part,
    Plane,
    PolarLocations,
    Polyline,
    Pos,
    Rot,
    Sketch,
    Sphere,
    Spline,
    ThreePointArc,
    Vector,
    extrude,
    fillet,
    make_face,
    revolve,
    sweep,
)

from tools.registry import load_model

PATH_STEP = 2.0   # mm of height between the points the strand path spline runs through
THETA_STEPS = 8   # integration steps per path step (for the strand's turn angle)


@dataclass(frozen=True)
class Params:
    # --- base: foot band, straight cone cut off flat ------------------------------------
    base_r: float = 56.0            # mm, radius of the foot band (Ø 112)
    base_foot_h: float = 8.0        # mm, height of the foot band
    bed_chamfer: float = 0.6        # mm, bottom outer edge (hides elephant foot)
    base_cone_r: float = 50.0       # mm, radius where the cone starts (a ledge in from the
    #                                 foot band)
    base_cone_angle: float = 24.0   # deg, cone surface from vertical (the strands climb it:
    #                                 tan(angle) < tan(max_overhang - climb_margin))
    base_top_z: float = 59.0        # mm, the base's flat top; the plaque runs up to it
    base_top_fillet: float = 6.0    # mm, radius rounding the top's edge all round: cone ->
    #                                 top (in the revolve) and plaque -> top (edge fillet)
    # front plaque: a flat cut into the cone; from the bottom up it carries the awardee
    # line, the title line and the logo. Heights (v) are measured up the face from its
    # bottom edge.
    plaque_depth: float = 8.0       # mm, cut into the cone (horizontally) at the bottom edge,
    #                                 which is on the foot band
    plaque_tilt: float = 24.0       # deg, plaque face leaning back from vertical (= the
    #                                 cone: the cut is equally deep all the way up)
    plaque_margin: float = 3.0      # mm, lettering / logo <-> plaque edge, at the least
    line_gap: float = 2.0           # mm, logo <-> the title line under it, at the least
    awarded_to: str = "ORGANIZERS"  # lower, bigger line: who the trophy goes to
    awarded_cap_h: float = 5.0      # mm, capital height (shrinks if the line is too long)
    min_cap_h: float = 4.0          # mm, a line may shrink to this, no further (strokes
    #                                 stay >= 0.8 mm); a longer name is refused
    awarded_v: float = 4.0          # mm, baseline
    title: str = "QUIZ 2026"        # the line above it, smaller
    title_cap_h: float = 4.5        # mm
    title_v: float = 12.0           # mm, baseline
    text_relief: float = 1.0        # mm, lettering and logo stand proud of the plaque
    logo_h: float = 26.0            # mm, monogram height (top of the J to the foot of the F)
    logo_v: float = 34.0            # mm, centre of the logo's bounding box
    logo_extra: float = 0.4         # mm, the front strand above the rest (as on the medal)
    # --- helix --------------------------------------------------------------------------
    strand_d: float = 10.0          # mm, round section of each strand
    strand_proud: float = 3.5       # mm, strand centre outside the base's / cup's surface
    strand_base_gap: float = 8.0    # mm, strands end (in a ball) this far above the foot
    strand_top_gap: float = 7.0     # mm, strands end (in a ball) this far below the rim
    ball_d: float = 12.0            # mm, the ball each strand ends in (the logo's dots)
    helix_r0: float = 15.0          # mm, strand centre radius at the waist (the thinnest)
    helix_r1: float = 18.0          # mm, at the top of the stem (it widens linearly)
    stem_low_h: float = 48.0        # mm, base top to the waist (the strands curve in from
    #                                 the base's top edge, slope continuous)
    stem_h: float = 50.0            # mm, waist to the cup's foot
    helix_angle: float = 50.0       # deg, strands' slope from horizontal on the stem; the
    #                                 horizontal twist rate is kept on base and cup unless
    #                                 their surface leans so far that the strand would
    #                                 climb flatter than 90 - max_overhang + climb_margin
    helix_phase: float = 9.0        # deg, strand A's angle at the plaque's top edge (0 =
    #                                 +X: both strands at the sides, clear of the plaque)
    plaque_clearance: float = 3.0   # mm, strand / ball <-> plaque edge, at the least
    climb_margin: float = 1.0       # deg, strands climb this much steeper than the limit
    fold_margin: float = 0.004      # 1/mm, the path's curvature towards the axis must stay
    #                                 above this everywhere (inward_curvature(); a sweep
    #                                 with 0.0031 in the cup's neck already began to fold)
    rung_d: float = 6.0             # mm, rod of a rung
    rung_flare_d: float = 9.0       # mm, a rung's end, at the strand's centre line
    rung_taper: float = 2.5         # mm, flare length outside the strand's surface
    rung_min_rod: float = 1.5       # mm, straight rod left between the two flares, at least
    rung_pitch: float = 10.0        # mm, height between rungs (one at the waist)
    rung_max_span: float = 46.0     # mm, longest allowed bridge between the strands
    rung_base_gap: float = 2.0      # mm, the lowest rung's underside above the base's top, at least
    # --- cup: a neck that continues the stem's cone and opens to bowl_slope, then a bowl
    # that rounds up to the rim (two cubic pieces, slope continuous)
    cup_h: float = 75.0             # mm, cup foot to the rim
    cup_neck_h: float = 26.0        # mm, height of the neck
    cup_neck_r: float = 21.0        # mm, outside radius at the top of the neck
    cup_bowl_slope: float = 0.45    # dr/dz where neck and bowl meet (its steepest)
    cup_rim_r: float = 40.0         # mm, outside radius at the rim
    cup_rim_slope: float = 0.1      # dr/dz of the outside at the rim
    cup_wall: float = 2.8           # mm, wall, measured horizontally
    cup_floor: float = 28.0         # mm, cavity floor above the cup's foot (above the neck)
    belly_max_angle: float = 45.0   # deg from vertical, cone under the cup (to a rung)
    # --- printing ---------------------------------------------------------------------
    max_overhang: float = 45.0      # deg from vertical, printable without support
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this
    fuse_overlap: float = 0.01      # mm, added features sink this far into their parent
    pole_flat: float = 0.05         # mm, a sphere's pole / a cone's tip is cut flat by this:
    #                                 OCCT meshes a point there as an open edge (STL not
    #                                 watertight)

    def __post_init__(self) -> None:
        if not 1 / self.max_run <= math.tan(math.radians(self.helix_angle)) < math.inf:
            raise ValueError("helix_angle must be >= 90 - max_overhang + climb_margin "
                             "(strands print without support) and < 90")
        if not self.helix_angle < 90:
            raise ValueError("helix_angle must be < 90")
        if self.rung_flare_d > self.strand_d or self.rung_d >= self.rung_flare_d:
            raise ValueError("need rung_d < rung_flare_d <= strand_d")
        if not 0 <= self.plaque_tilt < 60:
            raise ValueError("plaque_tilt must be 0..60 deg")
        if not self.base_cone_r < self.base_r:
            raise ValueError("need base_cone_r < base_r")
        if self.fillet_start[0] <= self.base_foot_h + self.base_top_fillet:
            raise ValueError("the top fillet is too big for the cone: lower base_top_fillet")
        if self.base_top_r <= self.helix_r0:
            raise ValueError("the cone is cut off too high: its top is narrower than the waist")
        if not self.cup_neck_h <= self.cup_floor < self.cup_h - self.cup_wall:
            raise ValueError("the cavity's floor must be above the neck and below the rim")
        if self.helix_r1 <= self.helix_r0:
            raise ValueError("the helix must widen: helix_r1 > helix_r0")
        if max(self.strand_d, self.ball_d) / 2 - self.strand_proud >= self.cup_wall:
            raise ValueError("strand / ball would break through the cup's wall")
        _check_layout(self)

    # derived layout -------------------------------------------------------------------
    @property
    def strand_r(self) -> float:
        return self.strand_d / 2

    @property
    def max_run(self) -> float:
        """Most horizontal run per mm of rise a strand may have (it then climbs at
        90 - max_overhang + climb_margin)."""
        return math.tan(math.radians(self.max_overhang - self.climb_margin))

    @property
    def cone_slope(self) -> float:
        """dr/dz of the base's cone (negative: it narrows going up)."""
        return -math.tan(math.radians(self.base_cone_angle))

    @property
    def base_top_r(self) -> float:
        """Radius of the base's flat top (where the cone is cut off)."""
        return self.base_cone_r + (self.base_top_z - self.base_foot_h) * self.cone_slope

    @property
    def plaque_z0(self) -> float:
        """The plaque's bottom edge: right on top of the foot band."""
        return self.base_foot_h

    @property
    def fillet_start(self) -> tuple[float, float]:
        """(z, r) where the cone turns into the top fillet (tangent)."""
        t = self.base_top_fillet * math.tan(math.radians(90 - self.base_cone_angle) / 2)
        a = math.radians(self.base_cone_angle)
        return self.base_top_z - t * math.cos(a), self.base_top_r + t * math.sin(a)

    @property
    def fillet_end_r(self) -> float:
        """Radius where the top fillet meets the flat top (tangent)."""
        return self.base_top_r - self.base_top_fillet * math.tan(
            math.radians(90 - self.base_cone_angle) / 2)

    @property
    def stem_z0(self) -> float:
        """The waist: the thinnest part of the helix."""
        return self.base_top_z + self.stem_low_h

    @property
    def cup_z0(self) -> float:
        """The cup's foot: top of the stem."""
        return self.stem_z0 + self.stem_h

    @property
    def rim_z(self) -> float:
        return self.cup_z0 + self.cup_h

    @property
    def cup_foot_r(self) -> float:
        """Cup outside radius at its foot: the strand there is strand_proud outside it."""
        return self.helix_r1 - self.strand_proud

    @property
    def stem_slope(self) -> float:
        """dr/dz of the stem's helix (a cone)."""
        return (self.helix_r1 - self.helix_r0) / self.stem_h


def _check_layout(p: Params) -> None:
    """Checks that need the derived layout (called by Params; the functions are below)."""
    if not rung_heights(p):
        raise ValueError("no rung fits between the strands: raise rung_max_span")
    if 2 * p.helix_r0 < 2 * (p.strand_r + p.rung_taper) + p.rung_min_rod:
        raise ValueError("the rung at the waist is too short for its flares: lower "
                         "rung_taper, or widen helix_r0")
    if max(rung_spans(p)) > p.rung_max_span:
        raise ValueError(f"rungs bridge more than rung_max_span ({max(rung_spans(p)):.1f} mm)")
    if not any(z <= belly_lowest(p) for z in rung_heights(p)):
        raise ValueError("no rung low enough to hold the tip of the cone under the cup")
    if max(abs(s) for s in path_slopes(p)) >= p.max_run:
        raise ValueError("base or cup leans so far that the strands could not climb at "
                         "90 - max_overhang + climb_margin: make base_cone_angle / the cup's "
                         "slopes smaller")
    if inward_curvature(p) < p.fold_margin:
        raise ValueError("a neck bends the strands outwards harder than the helix bends them "
                         "in (their Frenet sweep would fold): make the neck longer / gentler "
                         "(cup_neck_h, cup_neck_r, cup_bowl_slope; stem_low_h, helix_r0) "
                         "or lower helix_angle")
    if logo_room(p) < 0:
        raise ValueError("the logo does not fit the plaque: make logo_h smaller, move it "
                         "(logo_v), or make the plaque wider (plaque_depth) / longer "
                         "(base_top_z)")
    if plaque_gap(p) < p.plaque_clearance:
        raise ValueError("a strand runs over the plaque: change helix_phase, or make the "
                         "plaque narrower (plaque_depth)")


# ------------------------------------------------------------------- shared helpers
@cache
def medal():
    """The quiz_medal model module: the logo and the lettering come from it."""
    return load_model("quiz_medal")


def lettering(txt: str, cap_h: float) -> Sketch:
    """Text in the medal's font, capital height cap_h, centred in X, baseline on Y = 0."""
    return medal().lettering(txt, cap_h)


def _revolve_profile(pts_or_edges) -> Part:
    """Revolve a closed (r, z) profile (on Plane.XZ: r -> X, z -> Z) about the Z axis."""
    return revolve(Plane.XZ * make_face(pts_or_edges), Axis.Z)


# A piece of a revolved outline: a cubic Hermite r(z) between (z0, r0, slope0) and
# (z1, r1, slope1). It is linear in z, so it is exactly a cubic Bezier in (r, z).
Piece = tuple[float, float, float, float, float, float]   # z0, z1, r0, r1, s0, s1


def _hermite(piece: Piece, z: float) -> float:
    z0, z1, r0, r1, s0, s1 = piece
    h = z1 - z0
    t = (z - z0) / h
    return ((2 * t**3 - 3 * t**2 + 1) * r0 + (t**3 - 2 * t**2 + t) * h * s0
            + (-2 * t**3 + 3 * t**2) * r1 + (t**3 - t**2) * h * s1)


def _hermite_slope(piece: Piece, z: float) -> float:
    z0, z1, r0, r1, s0, s1 = piece
    h = z1 - z0
    t = (z - z0) / h
    return ((6 * t**2 - 6 * t) * r0 / h + (3 * t**2 - 4 * t + 1) * s0
            + (-6 * t**2 + 6 * t) * r1 / h + (3 * t**2 - 2 * t) * s1)


def _quintic(piece: Piece, z: float) -> float:
    """Like _hermite, but also with no curvature at either end (r'' = 0): it runs on
    from a straight cone into another straight cone with its curvature continuous too."""
    z0, z1, r0, r1, s0, s1 = piece
    h = z1 - z0
    t = (z - z0) / h
    return ((1 - 10 * t**3 + 15 * t**4 - 6 * t**5) * r0
            + (t - 6 * t**3 + 8 * t**4 - 3 * t**5) * h * s0
            + (10 * t**3 - 15 * t**4 + 6 * t**5) * r1
            + (-4 * t**3 + 7 * t**4 - 3 * t**5) * h * s1)


def _quintic_slope(piece: Piece, z: float) -> float:
    z0, z1, r0, r1, s0, s1 = piece
    h = z1 - z0
    t = (z - z0) / h
    return ((-30 * t**2 + 60 * t**3 - 30 * t**4) * r0 / h
            + (1 - 18 * t**2 + 32 * t**3 - 15 * t**4) * s0
            + (30 * t**2 - 60 * t**3 + 30 * t**4) * r1 / h
            + (-12 * t**2 + 28 * t**3 - 15 * t**4) * s1)


def _bezier(piece: Piece, z0: float, z1: float, dr: float = 0.0) -> Bezier:
    """The piece between z0 and z1 (moved dr outwards) as an exact Bezier in (r, z)."""
    d = (z1 - z0) / 3
    r0, r1 = _hermite(piece, z0) + dr, _hermite(piece, z1) + dr
    return Bezier((r0, z0), (r0 + d * _hermite_slope(piece, z0), z0 + d),
                  (r1 - d * _hermite_slope(piece, z1), z1 - d), (r1, z1))


# --------------------------------------------------------------------------- base
def base_r_at(p: Params, z: float) -> float:
    """Outside radius of the revolved base at height z (0 <= z <= base_top_z): foot band,
    cone, top fillet."""
    if z < p.base_foot_h:
        return p.base_r
    zf, _ = p.fillet_start
    if z <= zf:
        return p.base_cone_r + (z - p.base_foot_h) * p.cone_slope
    cz = p.base_top_z - p.base_top_fillet                 # fillet's centre (fillet_end_r, cz)
    return p.fillet_end_r + math.sqrt(max(p.base_top_fillet ** 2 - (min(z, p.base_top_z) - cz) ** 2, 0.0))


def base_profile(p: Params) -> list:
    """(r, z) edges of the base: bed chamfer, foot band, ledge, straight cone, a fillet
    (true arc, tangent to cone and top) and the flat top. Chamfer and fillet are drawn
    into the profile (AGENTS.md §3a rule 4: the revolve gives a true cone and torus;
    rounding the revolved edge afterwards would be a step for nothing)."""
    bc, rf = p.bed_chamfer, p.base_top_fillet
    zs, rs = p.fillet_start
    re, cz = p.fillet_end_r, p.base_top_z - rf
    # the arc's middle: from its centre towards the sharp corner it replaces
    mx, mz = p.base_top_r - re, p.base_top_z - cz
    k = rf / math.hypot(mx, mz)
    mid = (re + mx * k, cz + mz * k)
    pts = [(0, 0), (p.base_r - bc, 0), (p.base_r, bc), (p.base_r, p.base_foot_h),
           (p.base_cone_r, p.base_foot_h), (rs, zs)]
    return [*(Line(a, b) for a, b in itertools.pairwise(pts)),
            ThreePointArc((rs, zs), mid, (re, p.base_top_z)),
            Line((re, p.base_top_z), (0, p.base_top_z)), Line((0, p.base_top_z), (0, 0))]


def plaque_plane(p: Params) -> Plane:
    """The plaque's face: origin in the middle of its bottom edge, x along +X, y up the
    face (leaning back by plaque_tilt), z its outward normal (to the front, -Y, and up)."""
    t = math.radians(p.plaque_tilt)
    origin = (0, -(base_r_at(p, p.plaque_z0) - p.plaque_depth), p.plaque_z0)
    return Plane(origin=origin, x_dir=(1, 0, 0), z_dir=(0, -math.cos(t), math.sin(t)))


def plaque_h(p: Params) -> float:
    """Length of the plaque face, from its bottom edge up to the base's flat top."""
    return (p.base_top_z - p.plaque_z0) / math.cos(math.radians(p.plaque_tilt))


def plaque_flat_h(p: Params) -> float:
    """Length of the plaque's flat face: up to where the fillet along its top edge starts."""
    return plaque_h(p) - p.base_top_fillet * math.tan(math.radians(90 - p.plaque_tilt) / 2)


def plaque_top_z(p: Params) -> float:
    return p.base_top_z


def plaque_half_width(p: Params, v: float) -> float:
    """Half the plaque's width at distance v up the face (where it meets the revolve)."""
    pt = plaque_plane(p).from_local_coords((0, v))
    r = base_r_at(p, pt.Z)
    return math.sqrt(max(r * r - pt.Y * pt.Y, 0.0))


def plaque_cutter(p: Params) -> Part:
    """Everything in front of the plaque plane, from its bottom edge out through the
    base's flat top. A prism of the side outline (y, z), extruded across the base."""
    pl, o = plaque_plane(p), p.cut_overshoot
    b = pl.origin
    t = pl.from_local_coords((0, plaque_h(p) + o / math.cos(math.radians(p.plaque_tilt))))
    out = -p.base_r - o                                   # in front of everything
    side = [(b.Y, b.Z), (t.Y, t.Z), (out, t.Z), (out, b.Z)]
    return extrude(Plane.YZ * make_face(Polyline(*side, close=True)), p.base_r + o, both=True)


def _fit(txt: str, cap_h: float, width: float, min_cap_h: float) -> Sketch:
    """Lettering at cap_h, or smaller so that it is no wider than `width` (centred); a
    line that would need capitals under min_cap_h is refused."""
    def half(sk):             # centred by advance width: the ink is not quite symmetric
        bb = sk.bounding_box()
        return max(-bb.min.X, bb.max.X)

    sk = lettering(txt, cap_h)
    while half(sk) > width / 2:  # the width is not quite proportional to the size
        cap_h *= width / 2 / half(sk)
        if cap_h < min_cap_h:
            raise ValueError(f"{txt!r} does not fit the plaque with capitals of "
                             f"{min_cap_h} mm: shorten it or split it")
        sk = lettering(txt, cap_h)
    return sk


def _line_width(p: Params, v: float, cap_h: float) -> float:
    """Room for a line of text with its baseline at v: the narrowest plaque width over
    the line's height, less the margins."""
    return 2 * min(plaque_half_width(p, v), plaque_half_width(p, v + cap_h)) - 2 * p.plaque_margin


@cache
def plaque_text(p: Params) -> Sketch:
    """The plaque's two lines of lettering in its own frame (x across, y up the face,
    0 = the middle of its bottom edge)."""
    lines = ((p.title, p.title_cap_h, p.title_v), (p.awarded_to, p.awarded_cap_h, p.awarded_v))
    return Sketch() + [Pos(0, v) * _fit(txt, cap, _line_width(p, v, cap), p.min_cap_h)
                       for txt, cap, v in lines if txt]


@cache
def logo(p: Params) -> MappingProxyType:
    """The medal's monogram, logo_h high, centred on its bounding box: 'base' (letters,
    back strand, rungs) and 'raised' (front strand and its dot)."""
    m = medal().monogram(medal().Params(monogram_h=p.logo_h))
    c = m["all"].bounding_box().center()
    return MappingProxyType({k: Pos(-c.X, -c.Y) * m[k] for k in ("base", "raised", "all")})


def logo_room(p: Params) -> float:
    """Smallest room (mm) left around the logo's bounding box: to the plaque's edges less
    plaque_margin, to the title line under it less line_gap. Negative = it does not fit."""
    bb = logo(p)["all"].bounding_box()
    lo, hi = p.logo_v + bb.min.Y, p.logo_v + bb.max.Y
    side = min(plaque_half_width(p, v) - max(-bb.min.X, bb.max.X) for v in (lo, hi))
    under = lo - (p.title_v + p.title_cap_h) - p.line_gap if p.title else math.inf
    return min(min(side, plaque_flat_h(p) - hi, lo) - p.plaque_margin, under)


def plaque_art(p: Params) -> dict[str, Sketch]:
    """What stands on the plaque, in its frame: 'low' (lettering and the logo but its
    front strand) and 'high' (the logo's front strand and its dot, logo_extra higher)."""
    lg = logo(p)
    at = Pos(0, p.logo_v)
    return {"low": Sketch() + [*plaque_text(p).faces(), *(at * lg["base"]).faces()],
            "high": at * lg["raised"]}


def base(p: Params) -> Part:
    """The base, revolved, the plaque cut flat in front with the lettering and the logo
    standing on it (sunk fuse_overlap into it). The plaque's top edge (the one straight
    edge at the top's height) gets the same fillet as the rest of the top's rim."""
    body = _revolve_profile(base_profile(p)) - plaque_cutter(p)
    top_edge = [e for e in body.edges() if e.geom_type.name == "LINE"
                and abs(e.center().Z - p.base_top_z) < p.fuse_overlap]
    body = fillet(top_edge, p.base_top_fillet)
    ov = p.fuse_overlap
    face = plaque_plane(p).offset(-ov)
    art = plaque_art(p)
    return body + [extrude(face * art["low"], p.text_relief + ov),
                   extrude(face * art["high"], p.text_relief + p.logo_extra + ov)]


# ------------------------------------------------------------------------------- cup
def cup_pieces(p: Params) -> tuple[Piece, Piece]:
    """The cup's outside as two Hermite pieces: the neck continues the stem's cone (radius
    and slope) and opens to cup_bowl_slope; the bowl rounds up from there to the rim."""
    zn = p.cup_z0 + p.cup_neck_h
    return ((p.cup_z0, zn, p.cup_foot_r, p.cup_neck_r, p.stem_slope, p.cup_bowl_slope),
            (zn, p.rim_z, p.cup_neck_r, p.cup_rim_r, p.cup_bowl_slope, p.cup_rim_slope))


def _cup_piece(p: Params, z: float) -> Piece:
    neck, bowl = cup_pieces(p)
    return neck if z <= neck[1] else bowl


def cup_r_at(p: Params, z: float) -> float:
    """Cup outside radius at height z."""
    return _hermite(_cup_piece(p, z), z)


def cup_slope_at(p: Params, z: float) -> float:
    """dr/dz of the cup's outside at height z."""
    return _hermite_slope(_cup_piece(p, z), z)


def belly_lowest(p: Params) -> float:
    """Highest the tip of the cone under the cup may be (belly_max_angle from vertical)."""
    return p.cup_z0 - p.cup_foot_r / math.tan(math.radians(p.belly_max_angle))


def belly_apex(p: Params) -> float:
    """Height of the cone under the cup's floor: on the highest rung that keeps the
    cone within belly_max_angle of vertical (the rung holds its tip up)."""
    return max(z for z in rung_heights(p) if z <= belly_lowest(p))


def cup_profile(p: Params) -> list:
    """(r, z) edges of the cup: the cone under it (from its tip on a rung), the outside
    (two Beziers), the round rim, the inside (the outside moved in by cup_wall), the
    floor, the axis."""
    z0, zr = p.cup_z0, p.rim_z
    zf, w = p.cup_z0 + p.cup_floor, p.cup_wall
    neck, bowl = cup_pieces(p)
    apex, foot = (0, belly_apex(p)), (p.cup_foot_r, z0)
    ro, ri = cup_r_at(p, zr), cup_r_at(p, zr) - w
    return [Line(apex, foot), _bezier(neck, z0, neck[1]), _bezier(bowl, bowl[0], zr),
            ThreePointArc((ro, zr), ((ro + ri) / 2, zr + w / 2), (ri, zr)),
            _bezier(bowl, zr, zf, dr=-w), Line((cup_r_at(p, zf) - w, zf), (0, zf)),
            Line((0, zf), apex)]


# ----------------------------------------------------------------------------- helix
def lower_stem(p: Params) -> Piece:
    """The strands' radius from where the base's cone turns into its top fillet (still
    strand_proud outside the cone, with the cone's slope; the fillet falls away under
    them) in to the waist (helix_r0, with the stem's slope). A quintic (_quintic): both
    ends join straight cones, so it also starts and ends without curvature. With a
    cubic, the curvature jumped at the waist, the spline through the samples rang there
    and the Frenet sweep of a thick strand folded a thin flap."""
    zs, rs = p.fillet_start
    return (zs, p.stem_z0, rs + p.strand_proud, p.helix_r0, p.cone_slope, p.stem_slope)


def helix_r_at(p: Params, z: float) -> float:
    """Radius of the strands' centre line at height z: the base's cone + strand_proud,
    the lower stem in to the waist, the stem's cone, the cup's outside + strand_proud."""
    if z <= p.fillet_start[0]:
        return base_r_at(p, z) + p.strand_proud
    if z <= p.stem_z0:
        return _quintic(lower_stem(p), z)
    if z <= p.cup_z0:
        return p.helix_r0 + (z - p.stem_z0) * p.stem_slope
    return cup_r_at(p, z) + p.strand_proud


def helix_slope_at(p: Params, z: float) -> float:
    if z <= p.fillet_start[0]:
        return p.cone_slope
    if z <= p.stem_z0:
        return _quintic_slope(lower_stem(p), z)
    if z <= p.cup_z0:
        return p.stem_slope
    return cup_slope_at(p, z)


def strand_bottom(p: Params) -> float:
    return p.base_foot_h + p.strand_base_gap


def strand_top(p: Params) -> float:
    return p.rim_z - p.strand_top_gap


@cache
def path_slopes(p: Params) -> tuple[float, ...]:
    """dr/dz of the strands' centre line every 0.2 mm, bottom ball to top ball."""
    z0, z1 = strand_bottom(p), strand_top(p)
    n = int((z1 - z0) / 0.2)
    return tuple(helix_slope_at(p, z0 + (z1 - z0) * i / n) for i in range(n + 1))


@cache
def helix_samples(p: Params) -> tuple[tuple[float, float, float], ...]:
    """(z, r, theta) along strand A's centre line, every PATH_STEP mm of height, from the
    ball on the base to the ball under the rim.

    The strand goes round the axis at r dtheta/dz = cot(helix_angle), so on the stem (a
    narrow cone) it climbs at helix_angle. Where the base or the cup leans out (dr/dz =
    s), that would make it climb flatter; there it turns just slowly enough to keep a
    horizontal run of max_run per mm of rise: r dtheta/dz = sqrt(max_run^2 - s^2).
    Keeping as much twist as possible keeps the path's curvature pointing at the axis
    (see strands()). theta in radians; strand A is at helix_phase at the plaque's top."""
    z, z1 = strand_bottom(p), strand_top(p)
    cot = 1 / math.tan(math.radians(p.helix_angle))
    th = 0.0
    out = [(z, helix_r_at(p, z), th)]
    n = math.ceil((z1 - z) / PATH_STEP)
    dz = (z1 - z) / n / THETA_STEPS
    for i in range(n * THETA_STEPS):
        zm = z + (i + 0.5) * dz
        s = helix_slope_at(p, zm)
        run = min(cot, math.sqrt(max(p.max_run ** 2 - s * s, 0.0)))
        th += dz * run / helix_r_at(p, zm)
        if (i + 1) % THETA_STEPS == 0:
            zz = z + (i + 1) * dz
            out.append((zz, helix_r_at(p, zz), th))
    shift = math.radians(p.helix_phase) - _interp(out, plaque_top_z(p))
    return tuple((zz, r, t + shift) for zz, r, t in out)


def _interp(samples, z: float) -> float:
    i = min(max(int((z - samples[0][0]) / (samples[1][0] - samples[0][0])), 0), len(samples) - 2)
    (za, _, ta), (zb, _, tb) = samples[i], samples[i + 1]
    return ta + (tb - ta) * (z - za) / (zb - za)


def theta_at(p: Params, z: float) -> float:
    """Strand A's angle (radians) at height z, interpolated between the samples."""
    return _interp(helix_samples(p), z)


def strand_path(p: Params) -> Spline:
    """Strand A's centre line, bottom to top: one spline through the helix samples."""
    pts = [(r * math.cos(t), r * math.sin(t), z) for z, r, t in helix_samples(p)]
    return Spline(*pts)


def inward_curvature(p: Params) -> float:
    """Smallest component of strand A's curvature (1/mm) towards the axis. Positive: the
    Frenet frame of the sweep follows the helix and turns steadily. Where it is negative,
    a concave neck bends the path away from the axis harder than the helix bends it in,
    the frame spins half a turn there and the swept tube folds."""
    pts = [Vector(r * math.cos(t), r * math.sin(t), z) for z, r, t in helix_samples(p)]
    worst = math.inf
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        t0, t1 = (b - a).normalized(), (c - b).normalized()
        k = (t1 - t0) / (((c - b).length + (b - a).length) / 2)
        worst = min(worst, k.dot(Vector(-b.X, -b.Y, 0).normalized()))
    return worst


def plaque_gap(p: Params) -> float:
    """Smallest distance (mm) between a strand (or its bottom ball) and the plaque's side
    edges, over the plaque's height: horizontal, from the strand's outline to the edge
    point at the same height. A strand climbing at angle e is, in a horizontal slice, an
    ellipse strand_r / sin(e) long: that is the size used. The bottom balls are measured
    in 3D to the plaque's side edges over its whole height."""
    pl = plaque_plane(p)
    samples = helix_samples(p)
    worst = math.inf
    for (za, ra, ta), (z, r, t) in itertools.pairwise(samples):
        if not p.plaque_z0 <= z <= plaque_top_z(p) + p.ball_d:
            continue
        run = math.hypot(r - ra, (r + ra) / 2 * (t - ta))      # horizontal run of the step
        size = p.strand_r * math.hypot(run, z - za) / (z - za)  # strand_r / sin(e)
        v = min((z - p.plaque_z0) / math.cos(math.radians(p.plaque_tilt)), plaque_h(p))
        edge_y = pl.from_local_coords((0, v)).Y
        half = plaque_half_width(p, v)
        for a in (t, t + math.pi):                                    # strand A, strand B
            c = (r * math.cos(a), r * math.sin(a))
            worst = min(worst, min(math.dist(c, (x, edge_y)) for x in (-half, half)) - size)
            if c[1] < edge_y and abs(c[0]) < half:                    # in front of the plaque
                worst = -math.inf
    # the bottom balls reach lower than their centre, where the plaque is wider: their
    # distance to the plaque's side edges in 3D, over the plaque's whole height
    z0, r0, t0 = samples[0]
    vs = [i * plaque_h(p) / 60 for i in range(61)]
    edges = [pl.from_local_coords((sign * plaque_half_width(p, v), v))
             for v in vs for sign in (-1, 1)]
    for a in (t0, t0 + math.pi):
        c = Vector(r0 * math.cos(a), r0 * math.sin(a), z0)
        worst = min(worst, min((c - e).length for e in edges) - p.ball_d / 2)
    return worst


@cache
def strands(p: Params) -> tuple[Part, ...]:
    """Both strands: a round section swept (Frenet frame) along the path, ending in a ball
    at each end; strand B is strand A turned half a turn.

    The Frenet frame follows the path's curvature. Where a neck is concave, its curvature
    points away from the axis, against the helix's own curvature; on a short, steep neck
    the two cancel, the frame spins about the path and the tube's surface folds
    (test_r4_strand_surface_is_clean). Params refuses such a shape (inward_curvature()).
    The corrected-Frenet sweep does not fold, but its surface did not fuse reliably with
    the rungs and the ball."""
    path = strand_path(p)
    tube = sweep(Plane(origin=path @ 0, z_dir=path % 0) * Circle(p.strand_r), path,
                 is_frenet=True)
    r = p.ball_d / 2
    ball = Sphere(r) & Box(2 * r, 2 * r, 2 * (r - p.pole_flat))        # poles cut flat
    ends = [Plane(origin=path @ u, z_dir=path % u) * ball for u in (0, 1)]
    a = Part() + [tube, *ends]
    return tuple(PolarLocations(0, 2) * a)


def rung_heights(p: Params) -> list[float]:
    """Heights of the rungs: every rung_pitch, one at the waist, from just above the base's
    flat top (rung_base_gap under the lowest one) to at least one rung pitch below the
    cup's foot, wherever the strands are close enough to bridge (span <= rung_max_span)."""
    reach = p.rung_max_span / 2 + p.strand_r          # widest helix radius a rung may span
    lowest = next(z for z in (p.base_top_z + i * 0.1 for i in range(int(p.stem_low_h * 10) + 1))
                  if helix_r_at(p, z) <= reach)
    lowest = max(lowest, p.base_top_z + p.rung_base_gap + p.rung_flare_d / 2)
    top = p.cup_z0 - p.rung_pitch
    if helix_r_at(p, top) > reach:                    # the stem widens past it under the cup
        top = p.stem_z0 + (reach - p.helix_r0) / p.stem_slope
    below = int((p.stem_z0 - lowest) // p.rung_pitch)
    above = int((top - p.stem_z0) // p.rung_pitch)
    return [p.stem_z0 + i * p.rung_pitch for i in range(-below, above + 1)]


def rung(p: Params, length: float) -> Part:
    """One rung along X, centred on the origin, `length` between the strand centre lines:
    a rod of rung_d whose ends flare (S-curve, tangent at both ends) to rung_flare_d at
    the strand's centre line; the flare ends rung_taper outside the strand's surface
    (Params checks that even the shortest rung keeps rung_min_rod of straight rod).
    Revolved."""
    h, rf, rr = length / 2, p.rung_flare_d / 2, p.rung_d / 2
    a = p.strand_r + p.rung_taper
    # cubic Bezier with level end tangents: an S that never leaves rr..rf
    right = Bezier((h - a, rr), (h - a / 2, rr), (h - a / 2, rf), (h, rf))
    left = Bezier((-h, rf), (-h + a / 2, rf), (-h + a / 2, rr), (-h + a, rr))
    edges = [Line((-h, 0), (-h, rf)), left, Line((-h + a, rr), (h - a, rr)), right,
             Line((h, rf), (h, 0)), Line((h, 0), (-h, 0))]
    return revolve(make_face(edges), Axis.X)


def rung_spans(p: Params) -> list[float]:
    """Free length of each rung between the two strands' surfaces."""
    return [2 * (helix_r_at(p, z) - p.strand_r) for z in rung_heights(p)]


@cache
def rungs(p: Params) -> tuple[Part, ...]:
    """Every rung, through the axis at its height, along the strands' direction there.
    The rungs differ in length (the helix widens), so each is its own shape (AGENTS.md
    §3a rule 1, last point); they are fused in one boolean by the caller."""
    return tuple(Pos(0, 0, z) * Rot(0, 0, math.degrees(theta_at(p, z)))
                 * rung(p, 2 * helix_r_at(p, z)) for z in rung_heights(p))


# ---------------------------------------------------------------------------- entries
@cache
def trophy(p: Params) -> Part:
    """The whole trophy, one piece, standing on the bed: base with plaque, the double
    helix with its rungs, the cup."""
    cup = _revolve_profile(cup_profile(p))
    return base(p) + [cup, *strands(p), *rungs(p)]


def assembly(p: Params | None = None) -> dict[str, Part]:
    return {"trophy": trophy(p or Params())}


def build(p: Params | None = None) -> dict[str, Part]:
    """One part, modelled as it prints: standing on its base."""
    return {"trophy": trophy(p or Params())}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """1:1: `plaque` (lettering and logo as on the plaque face, origin in the middle of
    its bottom edge) and `profile` (the (r, z) half-sections that are revolved: base and
    cup; r along X, z up)."""
    p = p or Params()
    art = plaque_art(p)
    return {"plaque": Sketch() + [*art["low"].faces(), *art["high"].faces()],
            "profile": Sketch() + [make_face(base_profile(p)), make_face(cup_profile(p))]}
