"""KALLAX acroterion door: the Parthenon floral acroterion as openwork in a plain frame.

A cover for one empty IKEA KALLAX cell (33.6 x 33.6 cm). The front is the silhouette of
the floral central akroterion of the Parthenon (Pheidias' workshop, 437-432 BC), from
the 1990 cast reconstruction in the Acropolis Museum. It sits in a plain square frame
and is glazed from behind.

The silhouette is taken from the photo, not redrawn. The user asked for that.
``references/trace_outline.py`` masks the plaster out of
``references/acroterion_photo.jpg``, scales it and writes
``references/acroterion_outline.dxf``. That DXF is the reference drawing this model
imports (AGENTS.md 5a). The motif keeps the photo's proportions (about 0.59 : 1). It
is scaled uniformly to ``motif_h``, by default the height of the field plus
``apex_overlap``: the acanthus stands on the bottom rail and the apex runs into the top
rail.

3D: the front is a height field over ``front_elevation``, with its back flat on the bed.
- The motif is a flat-topped relief ``relief_h`` tall with vertical walls (see
  :func:`front_body` for why); the carved relief is the next step.
- The plain frame stands ``frame_h`` tall, chamfered down to the relief on its inside.
- The front is cut into four pinned pieces at x = 0 and y = ``split_y``.
- The door hangs on the gothic door's hidden-ledge holders, with the opal acrylic glued
  to its back. The grip is a finger hole: the acrylic is cut out behind the heart-shaped
  loop.

Coordinates: front view, X right, Y up, origin = door centre, millimetres.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from build123d import (
    Align,
    Axis,
    Box,
    Face,
    Kind,
    Part,
    Pos,
    Rectangle,
    Sketch,
    chamfer,
    extrude,
    offset,
    scale,
)

from tools.checks import BED
from tools.registry import load_model
from tools.sketch import import_reference

#: kallax_gothic_door supplies the shared door hardware: the hidden-ledge mount (holders,
#: pockets, magnets, acrylic notches), frame pins, bed placement and the cell reference.
#: Its functions are called with :func:`gothic_params` (same cell, gap, frame, depth).
G = load_model("kallax_gothic_door")

OUTLINE = Path(__file__).resolve().parent / "references" / "acroterion_outline.dxf"
OUTLINE_H = 300.0   # mm, motif height the traced outline is written for (foot at -150)


@dataclass(frozen=True)
class Params:
    # --- KALLAX cell (IKEA customer service: compartments are 33.6 x 33.6 cm) ---
    cell_w: float = 336.0          # mm, inner width of the cell opening
    cell_h: float = 336.0          # mm, inner height of the cell opening
    gap_side: float = 2.0          # mm, door edge <-> cell side walls (as kallax_gothic_door)
    gap_tb: float = 2.0            # mm, door edge <-> cell top / bottom boards
    # --- plain frame ---
    frame_w: float = 16.0          # mm, frame (stile / rail) width in the front view
    # --- motif ---
    motif_h: float | None = None   # mm, motif height; None = field height + apex_overlap
    apex_overlap: float = 3.0      # mm, the apex runs into the top rail (clipped there), so
    # the crown is joined to the frame along ~21 mm, not at a point: the upper halves of
    # the front would otherwise float free of their frame pieces
    min_light_area: float = 4.0    # mm2, smaller openings are filled solid
    # --- 3D: heights above the back plane (print Z) ---
    frame_h: float = 14.0          # mm, frame height (as kallax_gothic_door)
    edge_chamfer: float = 3.0      # mm, 45 deg chamfer on the outer front edges
    frame_chamfer_angle: float = 45.0  # deg from vertical, frame inside down to the relief
    relief_h: float = 10.0         # mm, top of the motif (flat for now)
    sheet_t: float = 3.0           # mm, opal acrylic glued to the back
    # --- split into bed-sized pieces ---
    bed: tuple[float, float, float] = BED
    bed_margin: float = 5.0        # mm, every part must fit (bed - margin) in X and Y
    split_y: float = -12.0         # mm, horizontal seam: crosses only the two stems and
    # the two tendrils (pieces 166 x 178 and 166 x 154 mm)
    cut_overshoot: float = 1.0     # mm, cutters overshoot the faces they cut
    # --- grip: finger hole through the acrylic behind the heart loop ---
    grip_probe: tuple[float, float] = (0.0, 50.0)   # mm, a point inside the loop opening
    grip_inset: float = 1.0        # mm, acrylic cut-out inset from the loop's edges

    # ---- derived ----
    @property
    def door_w(self) -> float:
        return self.cell_w - 2 * self.gap_side

    @property
    def door_h(self) -> float:
        return self.cell_h - 2 * self.gap_tb

    @property
    def inner_w(self) -> float:
        return self.door_w - 2 * self.frame_w

    @property
    def inner_h(self) -> float:
        return self.door_h - 2 * self.frame_w

    @property
    def door_depth(self) -> float:
        return self.frame_h + self.sheet_t


def gothic_params(p: Params):
    """kallax_gothic_door Params for the shared hardware: same cell, gaps, frame and
    depth, its 'quarters' split pins and 'ledge_holders' mount."""
    return G.Params(cell_w=p.cell_w, cell_h=p.cell_h, gap_side=p.gap_side,
                    gap_tb=p.gap_tb, frame_w=p.frame_w, frame_h=p.frame_h,
                    sheet_t=p.sheet_t, edge_chamfer=p.edge_chamfer, bed=p.bed,
                    bed_margin=p.bed_margin, split="quarters", split_y=p.split_y,
                    grip="none", mount="ledge_holders", cut_overshoot=p.cut_overshoot)


@lru_cache(maxsize=1)
def outline() -> Sketch:
    """The traced silhouette, OUTLINE_H tall, foot at y = -OUTLINE_H / 2, axis x = 0."""
    return import_reference(OUTLINE)


@lru_cache(maxsize=4)
def motif(p: Params | None = None) -> Sketch:
    """The acroterion material, scaled to motif_h, standing on the bottom rail and
    clipped to the field inside the frame."""
    p = p or Params()
    k = (p.motif_h or p.inner_h + p.apex_overlap) / OUTLINE_H
    placed = Pos(0, -p.inner_h / 2 + k * OUTLINE_H / 2) * scale(outline(), k)
    return placed & Rectangle(p.inner_w, p.inner_h)


@lru_cache(maxsize=4)
def front_elevation(p: Params | None = None) -> Sketch:
    """THE layout for approval: front view of the door material (plain frame + motif).
    Its holes are the openings, glazed from behind."""
    p = p or Params()
    open_ = Rectangle(p.inner_w, p.inner_h) - motif(p)
    lights = [g for g in open_.faces() if g.area >= p.min_light_area]
    return Sketch() + Rectangle(p.door_w, p.door_h) - lights


@lru_cache(maxsize=4)
def lights(p: Params) -> tuple[Face, ...]:
    """The openings = the holes of :func:`front_elevation`, all facing +Z (a face made
    from a hole wire can come out facing -Z and would then extrude downwards)."""
    (mat,) = front_elevation(p).faces()
    faces = (Face(w) for w in mat.inner_wires())
    return tuple(f if f.normal_at().Z > 0 else -f for f in faces)


def grip_hole(p: Params) -> Sketch:
    """The heart-loop opening, inset: cut out of the acrylic so a finger can hook the
    motif from behind to tilt the door out."""
    x, y = p.grip_probe
    (loop,) = [f for f in lights(p) if f.is_inside((x, y, 0))]
    return Sketch() + offset(loop, -p.grip_inset, kind=Kind.ARC)


def plexi_sheet(p: Params | None = None) -> Sketch:
    """Cutting outline of the opal acrylic: the door outline, the mount's notches and
    the finger hole behind the heart loop."""
    p = p or Params()
    sheet = Sketch() + Rectangle(p.door_w, p.door_h) - grip_hole(p)
    cut = G.mount(gothic_params(p)).sheet_cutouts
    return sheet if cut is None else sheet - cut


def sketches(p: Params | None = None) -> dict[str, Sketch]:
    p = p or Params()
    return {"front_elevation": front_elevation(p), "plexi_sheet": plexi_sheet(p)}


# --------------------------------------------------------------------------------------
# 3D front (back on Z = 0)
# --------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def front_body(p: Params) -> Part:
    """Frame + flat-topped relief, back on Z = 0.

    The motif walls are vertical for now. OCCT cannot offset the traced outline (its
    2D offset fails on the polyline's cusps), so neither a draft nor a rounded edge can
    be grown from it. The carved relief (fluted crown bands, channelled scrolls) is the
    next step and will be modelled as separate features on top of this body.
    """
    o = p.cut_overshoot
    env = Box(p.door_w, p.door_h, p.frame_h, align=(Align.CENTER, Align.CENTER, Align.MIN))
    env = chamfer(env.faces().sort_by(Axis.Z)[-1].edges(), p.edge_chamfer)
    openings = Pos(0, 0, -o) * extrude(Sketch() + list(lights(p)), p.frame_h + 2 * o)
    # above the relief the field is open up to the frame, whose inside is chamfered
    # outwards (no overhang when printed back down)
    above = Pos(0, 0, p.relief_h) * extrude(
        Rectangle(p.inner_w, p.inner_h), p.frame_h - p.relief_h + o,
        taper=-p.frame_chamfer_angle)
    return env.cut(openings, above)


def pins(p: Params) -> list:
    """(axis, centre, diameter, depth per side): Ø3 frame pins (rails along x, stiles
    along y) and 1.75 mm filament pins in the motif bars the horizontal seam cuts."""
    gp = gothic_params(p)
    return G._frame_pins(gp, p.split_y) + G._seam_pins(gp, front_elevation(p), p.split_y)


@lru_cache(maxsize=4)
def front(p: Params) -> Part:
    """The complete front with pin holes, ledge pockets and magnet pockets."""
    gp = gothic_params(p)
    holes = [G._cyl_along(a, c, d + gp.pin_hole_clear, 2 * (depth + gp.pin_end_clear))
             for a, c, d, depth in pins(p)]
    return front_body(p).cut(*holes, *G.mount(gp).door_cuts)


def split_regions(p: Params) -> dict[str, Sketch]:
    return G._quarter_regions(gothic_params(p))


@lru_cache(maxsize=4)
def front_segments(p: Params) -> dict[str, Part]:
    """The front cut into four glued pieces (door print coordinates)."""
    f = front(p)
    o = p.cut_overshoot
    zt = p.frame_h + 2 * o
    return {k: f & Pos(0, 0, -o) * extrude(r, zt) for k, r in split_regions(p).items()}


def build(p: Params | None = None) -> dict[str, Part]:
    """Printable parts on the bed: four front pieces (back face down) and the four
    ledge / magnet holders of the gothic door's mount."""
    p = p or Params()
    gp = gothic_params(p)
    parts = dict(front_segments(p))
    extra = G.mount(gp).parts
    assert not set(extra) & set(parts), "mount part names collide with front pieces"
    parts.update(extra)
    bed = G.usable_bed(gp)
    return {k: G._on_bed(v, bed) for k, v in parts.items()}


def assembly(p: Params | None = None) -> dict[str, Part]:
    """Door in the cell: front pieces, acrylic, holders, cell boards (ref_*)."""
    p = p or Params()
    gp = gothic_params(p)
    out = {k: G.to_assembly(gp, v) for k, v in front_segments(p).items()}
    sheet = Pos(0, 0, -p.sheet_t) * extrude(plexi_sheet(p), p.sheet_t)
    out["ref_plexi"] = G.to_assembly(gp, sheet)
    out.update(G.mount(gp).placed)
    out["ref_kallax_cell"] = G._ref_cell(gp)
    return out
