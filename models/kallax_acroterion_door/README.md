# kallax_acroterion_door

A cover for one IKEA KALLAX cell (33.6 × 33.6 cm). Its front is the **floral central
akroterion of the Parthenon** (437–432 BC, Pheidias' workshop) as an openwork
silhouette in a plain square frame, glazed from behind with opal acrylic. The motif
keeps the photo's proportions (0.594 : 1). It stands 300 mm tall between the rails and
leaves the side margins open.

![front elevation](docs/front_elevation.png)

**Status: phase 1, sketch-first.** Only the 2D `front_elevation` exists (exported as
DXF/SVG/PNG by `uv run python -m tools.build kallax_acroterion_door`). It awaits approval.
The 3D relief, the split into bed-sized pieces, the mount and the grip come next. See
[REQUIREMENTS.md](REQUIREMENTS.md).

## How the motif is made
The silhouette is masked out of the CC0 photo of the cast reconstruction
(`references/trace_outline.py`), vectorised to a DXF in mm, and imported by the model,
then scaled uniformly into the field. To re-trace after changing the threshold or the
clean-up: `uv run python models/kallax_acroterion_door/references/trace_outline.py`.

Figures: `uv run python models/kallax_acroterion_door/docs/make_figures.py`.
