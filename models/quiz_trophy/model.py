"""Quiz organizers' trophy, one piece: a conical base with the JF + DNA logo and the names
on a flat front plaque, a double helix that runs down the base's cone, narrows to a
waist, rises as the stem and widens again, and a cup that the two strands climb to the
rim. Base and cup mirror each other: the helix flows into both.

Modelled as it stands and prints: Z up, the bed is Z = 0, the plaque faces -Y.

- Base and cup are **revolves** of (r, z) profiles (`base_profile()`, `cup_profile()`).
  The base is a foot band, a straight cone and a concave neck that narrows into the
  helix's waist, ending in a small cone tip on the lowest rung; the cup is a neck that
  continues the stem's cone and a rounded bowl, with a cone under it on a rung.
- Each helix strand is **one round section swept along one path** (`strand_path()`): a
  spline through points of a helix whose radius follows the base's outside, then the
  stem's cone, then the cup's outside, from a ball low on the base to a ball under the
  rim. The second strand is the first turned half a turn. The strands keep clear of the
  plaque: strand A's angle at the plaque's top edge is `helix_phase` (0 = the side).
- The rungs (base pairs) are horizontal through the axis on the stem: a revolved rod
  whose ends flare out (a smooth S-curve) into the strands.
- The logo is the medal's monogram (`quiz_medal.monogram()`), the lettering uses the
  medal's font (`quiz_medal.lettering()`), so the two awards match.
"""
from __future__ import annotations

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
    make_face,
    revolve,
    sweep,
)

from tools.registry import load_model

PATH_STEP = 2.0   # mm of height between the points the strand path spline runs through
THETA_STEPS = 8   # integration steps per path step (for the strand's turn angle)


@dataclass(frozen=True)
class Params:
    # --- base: foot band, straight cone, concave neck into the helix's waist -----------
    base_r: float = 66.0            # mm, radius of the foot band (Ø 132)
    base_foot_h: float = 8.0        # mm, height of the foot band
    bed_chamfer: float = 0.6        # mm, bottom outer edge (hides elephant foot)
    base_cone_r: float = 60.0       # mm, radius where the cone starts (a ledge in from the
    #                                 foot band)
    base_cone_angle: float = 33.0   # deg, cone surface from vertical (the strands climb it:
    #                                 tan(angle) < tan(max_overhang - climb_margin))
    base_neck_r: float = 18.0       # mm, radius where the cone turns into the neck
    base_neck_h: float = 28.0       # mm, height of the neck (cone -> waist, slope continuous)
    # front plaque: a flat cut into the cone; from the bottom up it carries the awardee
    # line, the title line and the logo. Heights (v) are measured up the face from its
    # bottom edge.
    plaque_z0: float = 12.0         # mm, height of the plaque's bottom edge above the bed
    plaque_depth: float = 10.0      # mm, cut into the cone (horizontally) at the bottom edge
    plaque_tilt: float = 33.0       # deg, plaque face leaning back from vertical (= the
    #                                 cone: the cut is equally deep all the way up)
    plaque_h: float = 56.0          # mm, length of the plaque face, bottom to top edge
    plaque_margin: float = 3.0      # mm, lettering / logo <-> plaque edge, at the least
    awarded_to: str = "ORGANIZERS"  # lower, bigger line: who the trophy goes to
    awarded_cap_h: float = 6.0      # mm, capital height (shrinks if the line is too long)
    min_cap_h: float = 4.0          # mm, a line may shrink to this, no further (strokes
    #                                 stay >= 0.8 mm); a longer name is refused
    awarded_v: float = 4.0          # mm, baseline
    title: str = "QUIZ 2026"        # the line above it, smaller
    title_cap_h: float = 5.0        # mm
    title_v: float = 15.0           # mm, baseline
    text_relief: float = 1.0        # mm, lettering and logo stand proud of the plaque
    logo_h: float = 28.0            # mm, monogram height (top of the J to the foot of the F)
    logo_v: float = 37.0            # mm, centre of the logo's bounding box
    logo_extra: float = 0.4         # mm, the front strand above the rest (as on the medal)
    # --- helix --------------------------------------------------------------------------
    strand_d: float = 6.0           # mm, round section of each strand
    strand_proud: float = 1.8       # mm, strand centre outside the base's / cup's surface
    strand_base_gap: float = 6.0    # mm, strands end (in a ball) this far above the foot
    strand_top_gap: float = 7.0     # mm, strands end (in a ball) this far below the rim
    ball_d: float = 8.0             # mm, the ball each strand ends in (the logo's dots)
    helix_r0: float = 6.0           # mm, strand centre radius at the waist (base's top)
    helix_r1: float = 15.0          # mm, at the top of the stem (it widens linearly)
    stem_h: float = 60.0            # mm, waist to the cup's foot
    helix_angle: float = 50.0       # deg, strands' slope from horizontal on the stem; the
    #                                 horizontal twist rate is kept on base and cup unless
    #                                 their surface leans so far that the strand would
    #                                 climb flatter than 90 - max_overhang + climb_margin
    helix_phase: float = 6.0        # deg, strand A's angle at the plaque's top edge (0 =
    #                                 +X: both strands at the sides, clear of the plaque)
    plaque_clearance: float = 3.0   # mm, strand / ball <-> plaque edge, at the least
    climb_margin: float = 1.0       # deg, strands climb this much steeper than the limit
    fold_margin: float = 0.004      # 1/mm, the path's curvature towards the axis must stay
    #                                 above this everywhere (inward_curvature(); a sweep
    #                                 with 0.0031 in the cup's neck already began to fold)
    rung_d: float = 3.0             # mm, rod of a rung
    rung_flare_d: float = 5.2       # mm, a rung's end, at the strand's centre line
    rung_taper: float = 2.5         # mm, flare length outside the strand's surface
    rung_min_rod: float = 1.5       # mm, straight rod left between the two flares, at least
    rung_pitch: float = 7.0         # mm, height between rungs
    rung_first: float = 6.0         # mm, lowest rung above the waist (the base's tip ends on it)
    rung_max_span: float = 25.0     # mm, longest allowed bridge between the strands
    # --- cup: a neck that continues the stem's cone and opens to bowl_slope, then a bowl
    # that rounds up to the rim (two cubic pieces, slope continuous)
    cup_h: float = 75.0             # mm, cup foot to the rim
    cup_neck_h: float = 18.0        # mm, height of the neck
    cup_neck_r: float = 19.0        # mm, outside radius at the top of the neck
    cup_bowl_slope: float = 0.45    # dr/dz where neck and bowl meet (its steepest)
    cup_rim_r: float = 40.0         # mm, outside radius at the rim
    cup_rim_slope: float = 0.1      # dr/dz of the outside at the rim
    cup_wall: float = 2.8           # mm, wall, measured horizontally
    cup_floor: float = 20.0         # mm, cavity floor above the cup's foot (above the neck)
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
        if not self.base_neck_r < self.base_cone_r < self.base_r:
            raise ValueError("need base_neck_r < base_cone_r < base_r")
        if self.base_neck_r <= self.waist_r or self.waist_r <= 0:
            raise ValueError("the neck must narrow to the waist (helix_r0 - strand_proud > 0)")
        if not self.base_foot_h < self.plaque_z0 < self.cone_top_z:
            raise ValueError("the plaque's bottom edge must be on the cone")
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
    def cone_top_z(self) -> float:
        """Where the base's straight cone turns into its neck."""
        return self.base_foot_h + (self.base_cone_r - self.base_neck_r) / -self.cone_slope

    @property
    def base_h(self) -> float:
        """Top of the base's neck: the helix's waist."""
        return self.cone_top_z + self.base_neck_h

    @property
    def waist_r(self) -> float:
        """The base's radius at the waist: the strand there is strand_proud outside it."""
        return self.helix_r0 - self.strand_proud

    @property
    def stem_z0(self) -> float:
        return self.base_h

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
        raise ValueError("no rung fits on the stem: lower rung_first / rung_pitch")
    if 2 * helix_r_at(p, rung_heights(p)[0]) < 2 * (p.strand_r + p.rung_taper) + p.rung_min_rod:
        raise ValueError("the lowest rung is too short for its flares: lower rung_taper, "
                         "or widen helix_r0")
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
                         "(cup_neck_h, cup_neck_r, cup_bowl_slope; base_neck_h, base_neck_r) "
                         "or lower helix_angle")
    if logo_room(p) < 0:
        raise ValueError("the logo does not fit the plaque: make logo_h smaller, or the "
                         "plaque wider (plaque_depth) / longer (plaque_h)")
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


def _bezier(piece: Piece, z0: float, z1: float, dr: float = 0.0) -> Bezier:
    """The piece between z0 and z1 (moved dr outwards) as an exact Bezier in (r, z)."""
    d = (z1 - z0) / 3
    r0, r1 = _hermite(piece, z0) + dr, _hermite(piece, z1) + dr
    return Bezier((r0, z0), (r0 + d * _hermite_slope(piece, z0), z0 + d),
                  (r1 - d * _hermite_slope(piece, z1), z1 - d), (r1, z1))


# --------------------------------------------------------------------------- base
def base_neck(p: Params) -> Piece:
    """The base's neck: from the cone (same slope) to the waist (the stem's slope)."""
    return (p.cone_top_z, p.base_h, p.base_neck_r, p.waist_r, p.cone_slope, p.stem_slope)


def base_r_at(p: Params, z: float) -> float:
    """Outside radius of the revolved base at height z (0 <= z <= base_h)."""
    if z < p.base_foot_h:
        return p.base_r
    if z < p.cone_top_z:
        return p.base_cone_r + (z - p.base_foot_h) * p.cone_slope
    return _hermite(base_neck(p), min(z, p.base_h))


def base_slope_at(p: Params, z: float) -> float:
    """dr/dz of the base's outside at height z (on the cone and the neck)."""
    if z < p.cone_top_z:
        return p.cone_slope
    return _hermite_slope(base_neck(p), min(z, p.base_h))


def base_tip(p: Params) -> float:
    """Height of the small cone the base ends in above the waist: on the lowest rung."""
    return rung_heights(p)[0]


def base_profile(p: Params) -> list:
    """(r, z) edges of the base: bed chamfer, foot band, ledge, straight cone, neck
    (Bezier), a cone tip up to the lowest rung (cut flat by pole_flat), the axis. The
    bed chamfer is drawn into the profile (AGENTS.md §3a rule 4: the revolve gives a
    true cone; chamfering the revolved edge would add a step for nothing)."""
    bc, f, tip = p.bed_chamfer, p.pole_flat, base_tip(p)
    neck = base_neck(p)
    return [Line((0, 0), (p.base_r - bc, 0)), Line((p.base_r - bc, 0), (p.base_r, bc)),
            Line((p.base_r, bc), (p.base_r, p.base_foot_h)),
            Line((p.base_r, p.base_foot_h), (p.base_cone_r, p.base_foot_h)),
            Line((p.base_cone_r, p.base_foot_h), (p.base_neck_r, p.cone_top_z)),
            _bezier(neck, p.cone_top_z, p.base_h),
            Line((p.waist_r, p.base_h), (f, tip - f)), Line((f, tip - f), (0, tip - f)),
            Line((0, tip - f), (0, 0))]


def plaque_plane(p: Params) -> Plane:
    """The plaque's face: origin in the middle of its bottom edge, x along +X, y up the
    face (leaning back by plaque_tilt), z its outward normal (to the front, -Y, and up)."""
    t = math.radians(p.plaque_tilt)
    origin = (0, -(base_r_at(p, p.plaque_z0) - p.plaque_depth), p.plaque_z0)
    return Plane(origin=origin, x_dir=(1, 0, 0), z_dir=(0, -math.cos(t), math.sin(t)))


def plaque_top_z(p: Params) -> float:
    return plaque_plane(p).from_local_coords((0, p.plaque_h)).Z


def plaque_half_width(p: Params, v: float) -> float:
    """Half the plaque's width at distance v up the face (where it meets the revolve)."""
    pt = plaque_plane(p).from_local_coords((0, v))
    r = base_r_at(p, pt.Z)
    return math.sqrt(max(r * r - pt.Y * pt.Y, 0.0))


def plaque_cutter(p: Params) -> Part:
    """Everything in front of the plaque plane, from its bottom edge to its top edge; above
    the top edge the cut rises outwards at 45 deg (no flat ceiling to print). A prism of
    the side outline (y, z), extruded across the base."""
    pl, o = plaque_plane(p), p.cut_overshoot
    b, t = pl.origin, pl.from_local_coords((0, p.plaque_h))
    out = -p.base_r - o                                   # in front of everything
    rise = t.Y - out                                      # 45 deg: as far up as out
    side = [(b.Y, b.Z), (t.Y, t.Z), (out, t.Z + rise), (out, b.Z)]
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
    """Smallest room (mm) between the logo's bounding box and the plaque's edges, less
    plaque_margin: negative = it does not fit."""
    bb = logo(p)["all"].bounding_box()
    lo, hi = p.logo_v + bb.min.Y, p.logo_v + bb.max.Y
    side = min(plaque_half_width(p, v) - max(-bb.min.X, bb.max.X) for v in (lo, hi))
    return min(side, p.plaque_h - hi, lo) - p.plaque_margin


def plaque_art(p: Params) -> dict[str, Sketch]:
    """What stands on the plaque, in its frame: 'low' (lettering and the logo but its
    front strand) and 'high' (the logo's front strand and its dot, logo_extra higher)."""
    lg = logo(p)
    at = Pos(0, p.logo_v)
    return {"low": Sketch() + [*plaque_text(p).faces(), *(at * lg["base"]).faces()],
            "high": at * lg["raised"]}


def base(p: Params) -> Part:
    """The base, revolved, the plaque cut flat in front with the lettering and the logo
    standing on it (sunk fuse_overlap into it)."""
    body = _revolve_profile(base_profile(p)) - plaque_cutter(p)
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
def helix_r_at(p: Params, z: float) -> float:
    """Radius of the strands' centre line at height z: the base's outside + strand_proud,
    the stem's cone, the cup's outside + strand_proud."""
    if z <= p.base_h:
        return base_r_at(p, z) + p.strand_proud
    if z <= p.cup_z0:
        return p.helix_r0 + (z - p.stem_z0) * p.stem_slope
    return cup_r_at(p, z) + p.strand_proud


def helix_slope_at(p: Params, z: float) -> float:
    if z <= p.base_h:
        return base_slope_at(p, z)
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
    point at the same height."""
    pl = plaque_plane(p)
    worst = math.inf
    for z, r, t in helix_samples(p):
        if not p.plaque_z0 <= z <= plaque_top_z(p) + p.ball_d:
            continue
        v = min((z - p.plaque_z0) / math.cos(math.radians(p.plaque_tilt)), p.plaque_h)
        edge_y = pl.from_local_coords((0, v)).Y
        half = plaque_half_width(p, v)
        size = p.ball_d / 2 if z <= strand_bottom(p) + p.ball_d / 2 else p.strand_r
        for a in (t, t + math.pi):                                    # strand A, strand B
            c = (r * math.cos(a), r * math.sin(a))
            worst = min(worst, min(math.dist(c, (x, edge_y)) for x in (-half, half)) - size)
            if c[1] < edge_y and abs(c[0]) < half:                    # in front of the plaque
                worst = -math.inf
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
    """Heights of the rungs: every rung_pitch from rung_first above the waist, up to one
    rung pitch below the cup's foot."""
    z0 = p.stem_z0 + p.rung_first
    n = int((p.cup_z0 - p.rung_pitch - z0) // p.rung_pitch) + 1
    return [z0 + i * p.rung_pitch for i in range(max(n, 0))]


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
