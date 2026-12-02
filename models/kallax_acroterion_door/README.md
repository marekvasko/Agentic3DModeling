# kallax_acroterion_door

A cover for one IKEA KALLAX cell (33.6 × 33.6 cm). Its front is the **floral central
akroterion of the Parthenon** (437–432 BC, Pheidias' workshop) as an openwork
silhouette in a plain square frame, glazed from behind with opal acrylic. The motif
keeps its original proportions (0.6 : 1). It stands 300 mm tall between the rails and
leaves the side margins open.

![front elevation](docs/front_elevation.png)

**Status: phase 1, sketch-first.** Only the 2D `front_elevation` exists (exported as
DXF/SVG/PNG by `uv run python -m tools.build kallax_acroterion_door`). It awaits approval.
The 3D relief, the split into bed-sized pieces, the mount and the grip come next. See
[REQUIREMENTS.md](REQUIREMENTS.md).

## How the motif is drawn
Every element of the right half is a *stroke*: a band of varying width (a `Profile` of
`(t, width)` pairs) along a centre-line. The centre-line is a Bezier given by its end
points and tangents, a Catmull-Rom spline through points, or a logarithmic spiral.
The half is then mirrored. The coordinates are millimetres for a motif 300 mm tall,
traced from `references/` at its original proportions, and the motif is scaled
uniformly by `motif_h`. The crown is a fan of overlapping petals, cut apart by slits at
least 3 mm wide.

Figures: `uv run python models/kallax_acroterion_door/docs/make_figures.py`.
