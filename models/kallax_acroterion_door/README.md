# kallax_acroterion_door

A cover for one IKEA KALLAX cell (33.6 × 33.6 cm). Its front is the **floral central
akroterion of the Parthenon** (437–432 BC, Pheidias' workshop) as an openwork relief in
a plain square frame, glazed from behind with opal acrylic. The motif keeps the photo's
proportions (0.594 : 1). It stands 300 mm tall between the rails and leaves the side
margins open.

![front elevation](docs/front_elevation.png)
![front pieces](docs/front_pieces_iso.png)
![crown](docs/crown.png)

**Status:** the 3D door is built from the traced outline. The motif is a flat relief,
10 mm tall, with vertical walls, set back 4 mm in the 14 mm frame. The **crown** is
carved by a measured rule: per half, 7 rounded ribs with a lower ridge between each
pair, and a hole above each ridge, under a raised rim. The ribs are 11 mm tall, the
ridges about 8.4 mm and the rim 12.5 mm. The other carving (channelled scrolls, fluted
stems, acanthus veins) is the next step. See [REQUIREMENTS.md](REQUIREMENTS.md).

## Printed parts
| Part | Size (mm) | Notes |
|---|---|---|
| `front_tl`, `front_tr` | 166 × 178 × 14 | top quarters: crown, upper scrolls |
| `front_bl`, `front_br` | 166 × 154 × 14 | bottom quarters: stems, acanthus |
| `holder_tl`, `holder_tr`, `holder_bl`, `holder_br` | about 28 × 30–38 × 16 | the gothic door's hidden-ledge / magnet holders |

All parts print back face down, without supports. PLA, 0.4 mm nozzle, 0.2 mm layers.
Some openings in the crown and the acanthus are small (the trace keeps everything above
0.5 mm); check them in the slicer preview.

## Non-printed parts (BOM)
- Opal (milky) acrylic sheet, 3 mm, **332 × 332 mm**, with the mount's two bottom corner notches and a **finger hole behind the heart-shaped loop** (about 21 × 40 mm). The cutting outline is in `exports/kallax_acroterion_door/sketches/plexi_sheet.dxf`.
- 8 × Ø8 × 3 mm neodymium disc magnets (N35 or stronger): 4 in the door, 4 in the holders.
- Acrylic foam (VHB-type) double-sided tape, 19 mm wide, about 1 mm thick, as 4 pads.
- 4 × Ø3 mm pins, 20 mm long (steel/brass rod, or 3 mm dowel) for the frame.
- 1.75 mm filament pins for the motif bars on the horizontal seam: 2 × 7 mm (stems) and 2 × 4 mm (tendrils).
- CA glue or epoxy for the PLA seams and magnets; clear epoxy or an acrylic-compatible clear adhesive for PLA to acrylic (no solvent cement).

## Assembly
1. **Glue the front** back face down on a flat surface:
   1. Join TL + TR, and BL + BR, along x onto the Ø3 rail pins. The vertical seam also runs down the motif's axis, so glue the whole butt face.
   2. Put the filament pins into the bottom half and the Ø3 stile pins in place. Lower the top half onto it along y.
2. **Magnets, acrylic, holders, hanging:** exactly as for `kallax_gothic_door` (its README, Assembly steps 2–6).
3. **To open the door,** hook a finger through the heart loop (the acrylic is cut out behind it) and tilt the top forward.

## How the motif is made
The silhouette is masked out of the CC0 photo of the cast reconstruction
(`references/trace_outline.py`), vectorised to a DXF in mm, and imported by the model,
then scaled uniformly into the field. The apex runs 3 mm into the top rail
(`apex_overlap`), so the crown is joined to the frame; otherwise the top quarters would
fall apart into frame and motif. To re-trace after changing the threshold or the
clean-up: `uv run python models/kallax_acroterion_door/references/trace_outline.py`.

## How the crown is made
The crown is not traced band by band. It is laid out by the user's rule (7 ribs and
6 ridges per half, a hole above each ridge), with the numbers measured in the photo by
`references/crown_layout.py`: the fan centre the bands radiate from and, per hole, its
angle, tip, widest point and top, and the curve it lies on. That curve follows the
bands' bend in the photo (out of the calyx at a shallow angle, up, then in towards the
apex) and is kept as its angle at radii 5 mm apart. The table is
[docs/crown_layout.md](docs/crown_layout.md) and the figure is `docs/crown_layout.png`. To
fine-tune the crown, change the measurement (or the `Params` and say why) and keep the
table as the record of the proportions.

In 3D, the crown is the traced outline extruded to the rim height. Inside the rim
ellipse it is cut down to the rib tops. Two grooves are swept along each hole line, and
the crest left between them is the ridge. The holes are cut through above the ridge
tips.

Figures: `uv run python models/kallax_acroterion_door/docs/make_figures.py`.
