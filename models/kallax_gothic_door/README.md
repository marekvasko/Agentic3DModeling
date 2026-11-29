# kallax_gothic_door

A lift-off gothic tracery cover for one IKEA KALLAX cell (33.6 × 33.6 cm). It has a big pointed arch with a rose window, cusped lancets and moulded (roll-and-fillet) bars. The tracery is glued onto an opal acrylic sheet, and magnets hold the cover on four small holders taped inside the cell. See [REQUIREMENTS.md](REQUIREMENTS.md) for dimensions and decisions.

![preview](docs/preview.png)

## Printed parts (`uv run python -m tools.build kallax_gothic_door`)
Printer: Creality Ender 3 S1 (220 × 220 mm). Every part is ≤ 215 mm.

| Part | Qty | Notes |
|---|---|---|
| `front_tl`, `front_tr`, `front_bl`, `front_br` | 1 each | back face down, no supports; 0.2 mm layers, 3 perimeters, 15–20 % infill |
| `front_rose` | 1 | the rose window with its central boss (the grip); back face down |
| `holder_bl`, `holder_br` | 1 each | bottom holders (mirror pair); tape face down |
| `holder_tl`, `holder_tr` | 1 each | top holders (mirror pair, magnet 1.5 mm higher); tape face down. **Keep top and bottom apart** |

Material: PLA (decorative) or PETG, in any colour. Stone grey, black or bronze look good against the opal glass.

## Non-printed parts (BOM)
- Opal (milky) acrylic sheet, 3 mm, **332 × 327 mm** (the door outline). The cutting outline is in `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`.
- 8 × Ø8 × 3 mm neodymium disc magnets (N35 or stronger).
- Acrylic foam (VHB-type) double-sided tape, 19 mm wide and about 1 mm thick (`tape_t`), as 4 pads of 19 × 26 mm.
- 4 × Ø3 mm pins, 20 mm long (steel/brass rod, or 3 mm dowel).
- 8 × 7 mm lengths of 1.75 mm filament (seam pins in the bars and around the rose).
- CA glue or epoxy for the PLA seams and magnets.
- Clear adhesive for PLA to acrylic: clear epoxy, or a transparent MS-polymer / acrylic-compatible adhesive. Don't use solvent cement, because it attacks PLA.

## Assembly
1. **Glue the front** on a flat surface, back face down, in this order. Every joint closes along a single axis.
   1. Join TL + TR, and BL + BR, sliding along x onto the Ø3 rail pins.
   2. Put the 1.75 mm filament pins into the bottom half (the seam bars and the two lower rose holes). Lower the rose onto it along y.
   3. Put the Ø3 stile pins and the remaining filament pins in place. Lower the top half onto both along y.
2. **Magnets in the door.** Glue one magnet into each of the four corner pockets on the back of the door, flush with the back. **Mark the outward face of all door magnets with the same pole, e.g. N.**
3. **Glue on the acrylic.** Opal acrylic shows glue as darker patches, so apply thin beads only on the frame and on the bar centre-lines, kept 2 mm from the light edges. Clear double-sided acrylic tape on the frame also works. Lay the tracery face down against a square (two straight edges), lay the sheet on flush, and weigh it down flat. The sheet covers the magnets.
4. **Magnets in the holders.** Glue one magnet into each holder's pocket with the pole facing out **opposite** to the door magnets (S if the door shows N). Check the polarity by letting each holder magnet snap to a door magnet before the glue sets.
5. **Holders in the cell.** Stick a tape pad under each holder. Place them in the four corners: the bottom holders on the bottom board, and the top holders (the ones with the higher magnet) upside down under the top board. Each holder's side lip goes against the side wall, and its tongue front sits 1 mm behind the cell front edge. The included assembly render shows the positions.
6. **Hang the door.** Set the bottom edge on the two lower tongues, then tilt the top back until the magnets snap. To remove it, pinch the rose boss and pull the top forward, then lift the door off the tongues.

## How to add a variant
The model is built from five swappable components. Each one is a plain function in a registry in `model.py`, selected by name in `Params`:

| Params field | Registry | Signature | Default |
|---|---|---|---|
| `layout` | `TRACERY_LAYOUTS` | `f(Params) -> TraceryLayout(material: Sketch, features: dict)` | `"rose_two_lancets"` |
| `profile` | `PROFILES` | `f(Params) -> [(d, z), ...]` monotone half section | `"roll_fillet"` |
| `split` | `SPLITS` | `f(Params) -> Split(regions: {name: Sketch}, pins: [...])` | `"rose_and_quarters"` (also `"quarters"`) |
| `mount` | `MOUNTS` | `f(Params) -> Mount(door_cuts, parts, placed, door_z)` | `"magnet_holders"` |
| `grip` | `GRIPS` | `f(Params) -> Grip(solid, footprint)` | `"rose_boss"` (also `"none"`) |

To add a variant (new issue, `model/kallax_gothic_door-<variant>` branch):
1. Write the new function. For a new tracery, return the bars and cusps inside the field as a `Sketch` built from the helpers `_arch_band`, `_ring`, `_line_stroke` and `_foils`. Put any features other components need (e.g. `"rose"`) in `features`. Add it to the registry and any new dimensions to `Params`.
2. Select it with `Params(layout="my_layout", ...)`. To make it the model's default, change the `Params` default. Components that need a feature (the rose split and the rose boss need `"rose"`) assert on it, so pair them with `split="quarters"` / `grip="none"` or provide an equivalent.
3. Render the `front_elevation` sketch first and get it approved (AGENTS.md §5a). Then run the tests and extend `REQUIREMENTS.md`. The tests use the default `Params`. `test_r16_variant_builds` shows how to smoke-test a variant: add a test like it for the new variant, or point `P` at the variant in its own test module.
4. Notes:
   - `door_magnets` and the frame pins assume a rectangular frame of width `frame_w`.
   - The mount decides where the door sits (`Mount.door_z`).
   - The split adds y-pins to every bar its horizontal seam cuts (`seam_crossings`).
