"""Ring holder for the sink side, shaped as a tree stump.

The body is one loft from a wide, lobed ground section (root flare) through
intermediate sections to a narrower, rounder top section. A funnel-shaped bowl is cut in from the top for rings.
Water leaves through the "pith" hole and radial "drying cracks" in the bowl floor into
a sump under the floor, and from there through low channels on the bed face that come
out in the valleys between the roots - nothing of it shows from the side or from above
except what a real stump has anyway.

Frame: X/Y = ground plane, Z = up, origin at the centre of the ground section. The
stump prints as it stands (ground section on the bed), so build() does not turn it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from build123d import (
    Align,
    Axis,
    Box,
    GeomType,
    Location,
    Locations,
    Part,
    Plane,
    Polygon,
    Pos,
    Rot,
    Sketch,
    Spline,
    extrude,
    fillet,
    loft,
    make_face,
    revolve,
)

Lobe = tuple[int, float, float]  # (waves per turn, amplitude as fraction of radius, phase deg)


@dataclass(frozen=True)
class Params:
    # --- stump body: one loft through loft_sections sections ------------------------
    height: float = 32.0            # mm, ground to the top rim
    base_d: float = 84.0            # mm, mean diameter of the ground section
    top_d: float = 61.0             # mm, mean diameter of the top section
    flare: float = 2.6              # exponent of the root flare: 1 = straight cone, more = roots
                                    # spread lower and the trunk above them is straighter
    loft_sections: int = 6          # sections of the loft, ground and top included
    section_crowding: float = 1.5   # > 1 puts the sections closer together near the ground
    # --- cross-section: r(angle) = R * (1 + lobes) + bark ---------------------------
    root_count: int = 5             # buttress roots around the stump
    root_amp: float = 0.11          # root lobe amplitude at the ground, fraction of radius
    root_phase: float = 25.0        # deg, turns the roots around the axis
    root_extra: tuple[Lobe, ...] = ((7, 0.025, 100.0),)   # makes the roots unequal
    root_top_share: float = 0.10    # how much of the root lobes is left at the top (0..1)
    trunk_lobes: tuple[Lobe, ...] = ((2, 0.035, 40.0), (3, 0.04, 200.0))  # out-of-round, all heights
    bark_ridges: tuple[tuple[int, float], ...] = ((31, 0.30), (19, 0.25))  # (ridges per turn, mm)
    outline_points: int = 186       # spline points per section (6 per finest bark ridge)
    # --- bowl -----------------------------------------------------------------------
    wall: float = 4.5               # mm, rim wall between bark valleys and the bowl mouth
    bowl_depth: float = 18.5        # mm, rim to the bowl floor at its lowest point (the pith)
    bowl_taper: float = 12.0        # deg, bowl wall leans inward going down
    bowl_floor_r: float = 2.5       # mm, fillet between bowl wall and floor
    rim_r: float = 1.1              # mm, fillet of the rim on the bowl side
    floor_slope: float = 24.0       # deg, funnel: the floor falls this steeply to the pith hole
    floor_thickness: float = 3.0    # mm, floor above the sump, at the pith hole
    # --- drains ---------------------------------------------------------------------
    pith_d: float = 4.0             # mm, centre drain hole
    crack_w: float = 2.0            # mm, width of a radial crack (drain slot)
    crack_r0: float = 1.0           # mm, crack starts here (inside the pith hole)
    crack_r1: float = 8.5           # mm, crack ends here (over the sump)
    crack_valleys: tuple[int, ...] = (0, 2, 3)  # cracks point at these valleys (index into
                                    # valley_angles): each lies over a channel, and the
                                    # unequal roots make them irregular like real checks
    roof_angle: float = 55.0        # deg from horizontal: sump and channel roofs print unsupported
    channel_w: float = 3.2          # mm, width of a drain channel on the bed face
    channel_wall_h: float = 1.6     # mm, vertical part of the channel side, below its roof
    valley_steps: int = 720         # angles tried when looking for the valleys between roots
    cut_overshoot: float = 1.0      # mm, cutters stick out of the faces they cut by this

    def __post_init__(self) -> None:
        """Refuse parameter sets whose drains cannot work, instead of building them."""
        if self.floor_slope <= 0:
            raise ValueError("floor_slope must be > 0: the floor has to fall to the pith")
        if self.sump_h <= self.channel_h:
            raise ValueError("bowl too deep: the sump under the floor is lower than the "
                             "channels (reduce bowl_depth or raise height)")
        if self.crack_r1 >= self.sump_r:
            raise ValueError("cracks reach past the sump: shorten crack_r1, or make the "
                             "sump taller (less bowl_depth, more height)")
        if self.base_d <= self.top_d:
            raise ValueError("base_d must exceed top_d: the stump narrows upward")

    @property
    def roof_tan(self) -> float:
        return math.tan(math.radians(self.roof_angle))

    @property
    def floor_z(self) -> float:
        """Z of the bowl floor at its lowest point, the rim of the pith hole."""
        return self.height - self.bowl_depth

    @property
    def sump_h(self) -> float:
        return self.floor_z - self.floor_thickness

    @property
    def sump_r(self) -> float:
        """Sump radius on the bed face; its roof rises at roof_angle to the pith hole."""
        return self.pith_d / 2 + self.sump_h / self.roof_tan

    @property
    def channel_h(self) -> float:
        return self.channel_wall_h + self.channel_w / 2 * self.roof_tan


# ------------------------------------------------------------------ cross-sections
def _lobes(lobes: tuple[Lobe, ...], a: float) -> float:
    return sum(amp * math.cos(k * a + math.radians(ph)) for k, amp, ph in lobes)


def end_radius(p: Params, mean_r: float, root_share: float, angle: float, bark: bool = True) -> float:
    """Radius of the ground or top section at `angle` (rad): root lobes (scaled by
    `root_share`), the trunk's out-of-roundness and the bark ridges."""
    roots = ((p.root_count, p.root_amp, p.root_phase), *p.root_extra)
    r = mean_r * (1 + root_share * _lobes(roots, angle) + _lobes(p.trunk_lobes, angle))
    if bark:
        r += sum(amp * math.cos(k * angle) for k, amp in p.bark_ridges)
    return r


def spread(p: Params, z: float) -> float:
    """Share of the ground section at height z: 1 on the ground, 0 at the top, falling
    as (1 - z/height) ** flare - fast at first (root flare), then levelling out."""
    return (1 - z / p.height) ** p.flare


def radius_at(p: Params, z: float, angle: float, bark: bool = True) -> float:
    """Radius of the stump at height z and `angle` (rad): the top section's radius plus
    spread(z) of what the ground section has more. So at every angle the radius only
    shrinks going up, as long as the ground section contains the top one."""
    top = end_radius(p, p.top_d / 2, p.root_top_share, angle, bark)
    ground = end_radius(p, p.base_d / 2, 1.0, angle, bark)
    return top + (ground - top) * spread(p, z)


def _outline(p: Params, radius) -> Sketch:
    """A closed outline: a periodic spline through points at equal angles. Every
    section uses the same angles, so the loft does not twist."""
    n = p.outline_points
    angles = [2 * math.pi * i / n for i in range(n)]
    pts = [(radius(a) * math.cos(a), radius(a) * math.sin(a)) for a in angles]
    return Sketch() + make_face(Spline(*pts, periodic=True))


def section(p: Params, z: float) -> Sketch:
    """The stump's cross-section at height z (on XY)."""
    return _outline(p, lambda a: radius_at(p, z, a))


def section_heights(p: Params) -> list[float]:
    """Z of the loft sections, closer together near the ground where the flare bends."""
    n = p.loft_sections - 1
    return [p.height * (i / n) ** p.section_crowding for i in range(n + 1)]


def bowl_mouth(p: Params) -> Sketch:
    """Bowl outline at the rim: the top section without bark, `wall` further in, so the
    bowl follows the out-of-round trunk and the rim keeps an even width."""
    bark = sum(amp for _, amp in p.bark_ridges)
    return _outline(p, lambda a: end_radius(p, p.top_d / 2 - p.wall - bark,
                                            p.root_top_share, a, bark=False))


# ------------------------------------------------------------------ solids
def stump_body(p: Params) -> Part:
    # A loft, not extrude(taper=): the sections differ in shape (lobed root flare at the
    # ground, nearly round at the top), not only in size, and the flare is concave.
    # The sections differ in shape, so they are made in a loop (section 3a rule 1).
    return loft([Pos(0, 0, z) * section(p, z) for z in section_heights(p)])


def bowl_cutter(p: Params) -> Part:
    """The bowl: wall tapered from the rim down, floor a shallow cone falling to the pith."""
    top = Plane.XY.offset(p.height)
    mouth = bowl_mouth(p)
    well = extrude(top * mouth, p.bowl_depth, dir=(0, 0, -1), taper=p.bowl_taper)
    # everything above the floor cone, as one revolved solid; its tip is cut flat at the
    # pith radius (a cone's point does not mesh watertight)
    r0, r1 = p.pith_d / 2, p.top_d / 2
    rise = (r1 - r0) * math.tan(math.radians(p.floor_slope))
    above_floor = revolve(Plane.XZ * Polygon(
        (0, p.floor_z), (r0, p.floor_z), (r1, p.floor_z + rise), (r1, p.height), (0, p.height),
        align=None), Axis.Z)
    bowl = well & above_floor
    # round the wall/floor corner on the cutter, where it is one closed edge; on the
    # finished part the cracks cross it
    floor = bowl.faces().filter_by(GeomType.CONE)[0]
    bowl = fillet(floor.outer_wire().edges(), p.bowl_floor_r)
    return bowl + extrude(top * mouth, p.cut_overshoot)


def valley_angles(p: Params) -> list[float]:
    """deg, where the ground section is locally narrowest: the valleys between roots
    (bark ridges left out, they would add a valley each)."""
    n = p.valley_steps
    r = [radius_at(p, 0.0, 2 * math.pi * i / n, bark=False) for i in range(n)]
    dips = [i for i in range(n) if r[i - 1] > r[i] <= r[(i + 1) % n]]
    # the trunk's out-of-roundness can add shallow dips on a root's flank: keep the
    # root_count deepest
    deepest = sorted(dips, key=lambda i: r[i])[:p.root_count]
    return [360 * i / n for i in sorted(deepest)]


def ground_reach(p: Params) -> float:
    """mm, radius no point of the ground section lies beyond."""
    lobes = ((0, p.root_amp, 0.0), *p.root_extra, *p.trunk_lobes)
    return p.base_d / 2 * (1 + sum(amp for _, amp, _ in lobes)) + sum(a for _, a in p.bark_ridges)


def crack_locations(p: Params) -> list[Location]:
    """Radial cracks in the bowl floor, each over a drain channel: crack and channel
    merge, so no thin wall is left between them. An index past the last valley wraps."""
    valleys = valley_angles(p)
    return [Rot(0, 0, valleys[i % len(valleys)]) for i in p.crack_valleys]


def channel_locations(p: Params) -> list[Location]:
    """One drain channel per valley between two roots, running out along the valley."""
    return [Rot(0, 0, a) for a in valley_angles(p)]


def sump_cutters(p: Params) -> list[Part]:
    """Pith hole with the sump under it, and the channels on the bed face.

    The cutters overlap but share no face: pith and sump are one revolved solid that
    reaches twice the overshoot below the bed where the channels reach once, and the
    channels start off the axis."""
    ov, r_pith = p.cut_overshoot, p.pith_d / 2
    core = revolve(Plane.XZ * Polygon(
        (0, -2 * ov), (p.sump_r, -2 * ov), (p.sump_r, 0), (r_pith, p.sump_h),
        (r_pith, p.floor_z + ov), (0, p.floor_z + ov), align=None), Axis.Z)
    # channel section in its own XZ: straight sides, then a roof_angle gable
    w, hw, h = p.channel_w / 2, p.channel_wall_h, p.channel_h
    gable = Polygon((-w, -ov), (w, -ov), (w, hw), (0, h), (-w, hw), align=None)
    start = r_pith / 2  # inside the sump
    # shifted along its own radial axis before it is turned
    channel = Pos(start, 0, 0) * extrude(Plane.YZ * gable, ground_reach(p) + ov - start)
    return [core, *(Locations(*channel_locations(p)) * channel)]


def crack_cutters(p: Params) -> list[Part]:
    """The cracks: slots from inside the channel below each (the channel is wider) to
    above the floor."""
    z0 = p.channel_wall_h / 2
    top = p.floor_z + p.crack_r1 * math.tan(math.radians(p.floor_slope))  # floor at the crack's end
    crack = Box(p.crack_r1 - p.crack_r0, p.crack_w, top + p.cut_overshoot - z0,
                align=(Align.MIN, Align.CENTER, Align.MIN))
    # shifted along its own radial axis before it is turned
    return Locations(*crack_locations(p)) * (Pos(p.crack_r0, 0, z0) * crack)


def stump(p: Params) -> Part:
    part = stump_body(p) - bowl_cutter(p)
    # Two cuts, not one: with the cracks in the same boolean as the channels they lie
    # over, OCCT left material behind for some root counts (4).
    part -= sump_cutters(p)
    if p.crack_valleys:  # none: the pith hole alone drains the bowl
        part -= crack_cutters(p)
    # soften the rim on the bowl side (the bark side stays crisp, like a sawn stump)
    rim = part.faces().sort_by(Axis.Z)[-1].inner_wires()[0].edges()
    return fillet(rim, p.rim_r)


def build(p: Params | None = None) -> dict[str, Part]:
    """Two alternatives, print one: `stump` with the cracks in the bowl floor, and
    `stump_no_cracks` with the pith hole as the only opening in the bowl."""
    p = p or Params()
    return {"stump": stump(p), "stump_no_cracks": stump(replace(p, crack_valleys=()))}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """The two alternatives side by side (for the renders; they are not used together)."""
    p = p or Params()
    parts = build(p)
    aside = Pos(2 * ground_reach(p) + p.wall, 0, 0)
    return {"stump": parts["stump"], "stump_no_cracks": aside * parts["stump_no_cracks"]}


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    """The two end sections of the loft; the top one with the bowl mouth cut out."""
    p = p or Params()
    return {"section_ground": section(p, 0.0),
            "section_top": section(p, p.height) - bowl_mouth(p)}
