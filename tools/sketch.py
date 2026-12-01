"""2D sketch support: import reference drawings, export sketches, render & compare.

Conventions (see AGENTS.md §5a):
- Sketches live on the XY plane, Y up, units mm.
- A "sketch" is any planar build123d Face / Sketch / Compound of faces.
- Reference drawings: DXF (preferred, carries units) or SVG in mm user units.
  Raster images (photos, hand drawings) are never imported as geometry.

CLI:
    uv run python -m tools.sketch show <file.svg|file.dxf>   # import + render PNG to check it
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from build123d import (
    Compound,
    Edge,
    ExportDXF,
    ExportSVG,
    Face,
    GeomType,
    Plane,
    Shape,
    Sketch,
    Unit,
    Wire,
    import_dxf,
    import_svg,
)
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

SketchLike = Face | Sketch | Compound


# --------------------------------------------------------------------------- import
def _faces_from(shapes) -> list[Face]:
    faces: list[Face] = []
    edges: list[Edge] = []
    for s in shapes:
        if isinstance(s, Face):
            if s.inner_wires():
                faces.append(s)
            else:  # separate filled shapes (e.g. Inkscape rect + circle): nest even-odd
                edges.extend(s.outer_wire().edges())
        elif isinstance(s, Wire):
            edges.extend(s.edges())
        elif isinstance(s, Edge):
            edges.append(s)
        else:
            faces.extend(s.faces())
            if not s.faces():
                edges.extend(s.edges())
    if edges:
        wires = Wire.combine(edges, tol=1e-3)
        closed = sorted((w for w in wires if w.is_closed),
                        key=lambda w: Face(w).area, reverse=True)
        # even-odd nesting: a wire inside an outer region is a hole
        outer: list[tuple[Wire, list[Wire]]] = []
        for w in closed:
            f = Face(w)
            host = next((o for o in outer if Face(o[0]).is_inside(f.center())), None)
            if host is not None and not any(Face(h).is_inside(f.center()) for h in host[1]):
                host[1].append(w)
            else:
                outer.append((w, []))
        faces.extend(Face(o, holes) for o, holes in outer)
    return faces


def import_reference(path: str | Path, scale: float = 1.0) -> Sketch:
    """Import a DXF/SVG drawing as a planar Sketch (XY, Y up, mm).

    Closed outlines become faces; closed outlines nested inside another (whether in
    the same path or drawn as separate shapes) become holes — even-odd rule.
    Origin is preserved (no re-alignment) so dimensions in the drawing are kept.
    """
    path = Path(path)
    suf = path.suffix.lower()
    if suf == ".dxf":
        shapes = import_dxf(path)
    elif suf == ".svg":
        shapes = import_svg(path, flip_y=True, align=None)
    else:
        raise ValueError(f"unsupported reference format {suf!r} (use .dxf or .svg; "
                         "raster images must be traced into a concept sketch)")
    faces = _faces_from(shapes)
    if not faces:
        raise ValueError(f"{path}: no closed outlines found")
    sk = Sketch() + faces
    return sk.scale(scale) if scale != 1.0 else sk


# --------------------------------------------------------------------------- export
def export_sketch(shape: SketchLike, out_dir: Path, name: str,
                  extra: dict[str, Shape] | None = None) -> list[Path]:
    """Write <name>.svg, <name>.dxf (geometry on layer 'outline', extras on own layers)
    and <name>.png (rendered preview with overall dimensions)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    layers = {"outline": shape, **(extra or {})}

    svg = ExportSVG(unit=Unit.MM, margin=2, line_weight=0.2)
    dxf = ExportDXF(unit=Unit.MM)
    for layer, s in layers.items():
        svg.add_layer(layer, fill_color=None if layer != "outline" else "#c8d2e6",
                      line_weight=0.2)
        svg.add_shape(s, layer=layer)
        dxf.add_layer(layer)
        dxf.add_shape(s.edges() if hasattr(s, "edges") else s, layer=layer)
    p_svg, p_dxf, p_png = (out_dir / f"{name}.{e}" for e in ("svg", "dxf", "png"))
    svg.write(str(p_svg))
    dxf.write(str(p_dxf))
    render_sketch(shape, p_png, title=name, extra=extra)
    return [p_svg, p_dxf, p_png]


# --------------------------------------------------------------------------- render
def _wire_xy(w: Wire) -> np.ndarray:
    pts: list[tuple[float, float]] = []
    for e in w.order_edges():
        n = min(400, max(8, int(e.length / 0.25) + 1)) if e.geom_type.name != "LINE" else 2
        for i in range(n):
            v = e.position_at(i / (n - 1))
            pts.append((v.X, v.Y))
    return np.array(pts)


def _face_path(f: Face) -> MplPath:
    verts, codes = [], []
    for w in [f.outer_wire(), *f.inner_wires()]:
        xy = _wire_xy(w)
        verts.extend(xy.tolist() + [xy[0].tolist()])
        codes.extend([MplPath.MOVETO] + [MplPath.LINETO] * (len(xy) - 1) + [MplPath.CLOSEPOLY])
    return MplPath(verts, codes)


def render_sketch(shape: SketchLike, out: Path, title: str = "",
                  extra: dict[str, Shape] | None = None,
                  overlay: SketchLike | None = None, size: float = 7.0) -> Path:
    """Filled 2D preview (holes shown as holes) with bbox dimensions.
    `overlay` (e.g. a reference drawing) is drawn as a red outline on top."""
    fig, ax = plt.subplots(figsize=(size, size), dpi=150)
    for f in shape.faces():
        ax.add_patch(PathPatch(_face_path(f), facecolor="#c8d2e6", edgecolor="#203050",
                               lw=0.8))
    colors = ["#2a9d8f", "#e76f51", "#8e44ad", "#555555"]
    for i, (lname, s) in enumerate((extra or {}).items()):
        for j, e in enumerate(s.edges()):
            xy = _wire_xy(Wire([e]))
            ax.plot(xy[:, 0], xy[:, 1], color=colors[i % len(colors)], lw=0.8,
                    label=lname if j == 0 else None)
    if overlay is not None:
        for e in overlay.edges():
            xy = _wire_xy(Wire([e]))
            ax.plot(xy[:, 0], xy[:, 1], color="red", lw=0.8, ls="--")
    bb = shape.bounding_box()
    ax.set_aspect("equal")
    pad = 0.06 * max(bb.size.X, bb.size.Y)
    ax.set_xlim(bb.min.X - pad, bb.max.X + pad)
    ax.set_ylim(bb.min.Y - pad, bb.max.Y + pad)
    ax.grid(True, lw=0.3, alpha=0.5)
    ax.set_title(f"{title}   {bb.size.X:.1f} x {bb.size.Y:.1f} mm, "
                 f"area {shape.area / 100:.1f} cm²", fontsize=9)
    if extra:
        ax.legend(fontsize=7, loc="upper right")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


# --------------------------------------------------------------------------- 3D -> 2D
def section_2d(part: Shape, plane: Plane) -> Sketch:
    """Cross-section of a 3D part by `plane`, returned on XY in the plane's local
    coordinates (plane.x_dir -> +X, plane.y_dir -> +Y). Use it to compare a model's
    profile against a reference drawing."""
    from build123d import section

    cut = section(part, section_by=plane)
    return Sketch() + [plane.to_local_coords(f) for f in cut.faces()]


# --------------------------------------------------------------------------- compare
def iou(a: SketchLike, b: SketchLike) -> float:
    """Intersection-over-union of two planar regions (1.0 = identical)."""
    inter = (Sketch() + a.faces()) & (Sketch() + b.faces())
    union = (Sketch() + a.faces()) + (Sketch() + b.faces())
    return inter.area / union.area if union.area else 0.0


def _baked(w: Wire):
    """OCCT wire of ``w``; a one-edge wire (circle, ellipse, closed spline) is rebuilt
    with every location written into its curve.

    ``BRepOffsetAPI_MakeOffset`` applies the location of such a wire twice - whether it
    sits on the wire or on its edge, as for a hole cut with ``Pos(x, y) * Circle(r)`` -
    so the offset of the hole ended up at twice its centre and the minimum-width check
    looked at it in the wrong place. Wires of several edges are offset correctly."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire

    edges = w.edges()
    if len(edges) != 1:
        return w.wrapped
    first, last = BRep_Tool.Range_s(edges[0].wrapped)
    curve = BRep_Tool.Curve_s(edges[0].wrapped, first, last)   # a copy, already located
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve, first, last).Edge()).Wire()


def _offset_wire(w: Wire, amount: float, arc: bool) -> list[Face]:
    """Faces bounded by a closed planar wire offset outward (+) / inward (-)."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
    from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection

    edges = w.edges()
    if len(edges) == 1 and edges[0].geom_type == GeomType.CIRCLE:
        # exact, and OCCT crashes when a circle is shrunk by its radius or more
        radius = edges[0].radius + amount
        if radius <= 1e-9:
            return []
        c = edges[0].arc_center
        return [Face(Wire([Edge.make_circle(radius, Plane(origin=(c.X, c.Y, c.Z)))]))]
    base = Face(w).area
    best: list[Face] = []
    wire = _baked(w)
    for sign in (1, -1):  # OCCT's sign depends on wire orientation: try both, pick by area
        mk = BRepOffsetAPI_MakeOffset(wire, GeomAbs_Arc if arc else GeomAbs_Intersection)
        try:
            mk.Perform(sign * abs(amount))
            if not mk.IsDone() or mk.Shape().IsNull():
                faces = []
            else:
                faces = _faces_from(Shape.cast(mk.Shape()).wires())
        except Exception:  # noqa: BLE001 — OCCT raises various types on collapse
            faces = []
        area = sum(f.area for f in faces)
        if (amount > 0 and area > base) or (amount < 0 and area < base):
            best = faces
            break
    return best


def _offset_face(f: Face, amount: float, arc: bool) -> list[Face]:
    """Offset a planar face including holes; negative = erode. [] if it vanishes."""
    outer = _offset_wire(f.outer_wire(), amount, arc)
    if not outer:
        return []
    sk = Sketch() + outer
    for h in f.inner_wires():
        grown = _offset_wire(h, -amount, arc)  # holes move the opposite way
        if grown:
            sk = sk - (Sketch() + grown)
    return [x for x in sk.faces() if x.area > 1e-9]


def thin_regions(shape: SketchLike, min_width: float, min_extent: float | None = None) -> list[Face]:
    """Regions of `shape` narrower than `min_width` (morphological opening).

    Erode by w/2, dilate back by w/2; whatever is missing is thinner than w.
    Small chips at sharp convex corners are ignored unless their extent exceeds
    `min_extent` (default 2*w) — sharp, long slivers *are* reported.
    """
    r = min_width / 2
    min_extent = 2 * min_width if min_extent is None else min_extent
    lost: list[Face] = []
    for f in shape.faces():
        eroded = _offset_face(f, -r, arc=False)
        opened: list[Face] = []
        for e in eroded:
            opened += _offset_face(e, r, arc=True)
        rest = Sketch() + f
        if opened:
            rest = rest - (Sketch() + opened)
        for piece in rest.faces():
            bb = piece.bounding_box()
            if max(bb.size.X, bb.size.Y) > min_extent and piece.area > 1e-3:
                lost.append(piece)
    return lost


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("show", help="import a DXF/SVG reference and render it to PNG")
    s.add_argument("file", type=Path)
    s.add_argument("--out", type=Path)
    a = ap.parse_args()
    sk = import_reference(a.file)
    out = a.out or a.file.with_suffix(".import.png")
    render_sketch(sk, out, title=a.file.name)
    bb = sk.bounding_box()
    print(f"{out}  faces={len(sk.faces())} bbox={bb.size.X:.2f}x{bb.size.Y:.2f} mm "
          f"area={sk.area:.1f} mm²")


if __name__ == "__main__":
    main()
