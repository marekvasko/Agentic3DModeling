# kallax_gothic_door

A lift-off gothic tracery cover for one IKEA KALLAX cell (33.6 × 33.6 cm). It has a big pointed arch with a rose window, cusped lancets and moulded (roll-and-fillet) bars. The tracery is glued onto an opal acrylic sheet. The cover hangs on hidden ledges and magnets of four small holders taped inside the cell, with a 2 mm gap all round and nothing in the gap. See [REQUIREMENTS.md](REQUIREMENTS.md) for dimensions and decisions.

![preview](docs/preview.png)

## Printed parts (`uv run python -m tools.build kallax_gothic_door`)
Printer: Creality Ender 3 S1 (220 × 220 mm). Every part is ≤ 215 mm.

| Part | Qty | Notes |
|---|---|---|
| `front_tl`, `front_tr`, `front_bl`, `front_br` | 1 each | back face down, no supports; 0.2 mm layers, 3 perimeters, 15–20 % infill |
| `front_rose` | 1 | the rose window with its central boss (the grip); back face down |
| `holder_bl`, `holder_br` | 1 each | bottom holders with the ledge (mirror pair); tape face down; the ledge underside is 45°, no supports |
| `holder_tl`, `holder_tr` | 1 each | top holders with the magnet (mirror pair); tape face down |

Material: PLA (decorative) or PETG, in any colour. Stone grey, black or bronze look good against the opal glass.

## Non-printed parts (BOM)
- Opal (milky) acrylic sheet, 3 mm, **332 × 332 mm** (the door outline) with **two 16 × 16 mm corner notches at the bottom** (two saw cuts each). The cutting outline is in `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`.
- 4 × Ø8 × 3 mm neodymium disc magnets (N35 or stronger): 2 in the door top corners, 2 in the top holders.
- Acrylic foam (VHB-type) double-sided tape, 19 mm wide and about 1 mm thick (`tape_t`), as 4 pads of 19 × 30 mm.
- 4 × Ø3 mm pins, 20 mm long (steel/brass rod, or 3 mm dowel).
- 8 × 7 mm lengths of 1.75 mm filament (seam pins in the bars and around the rose).
- CA glue or epoxy for the PLA seams and magnets.
- Clear adhesive for PLA to acrylic: clear epoxy, or a transparent MS-polymer / acrylic-compatible adhesive. Don't use solvent cement, because it attacks PLA.

## Assembly
1. **Glue the front** on a flat surface, back face down, in this order. Every joint closes along a single axis.
   1. Join TL + TR, and BL + BR, sliding along x onto the Ø3 rail pins.
   2. Put the 1.75 mm filament pins into the bottom half (the seam bars and the two lower rose holes). Lower the rose onto it along y.
   3. Put the Ø3 stile pins and the remaining filament pins in place. Lower the top half onto both along y.
2. **Magnets in the door.** Glue one magnet into each of the two pockets in the **top** corners of the door back, flush with the back. **Mark the outward faces with the same pole, e.g. N.** The two pockets in the bottom corners are for the ledges; leave them empty.
3. **Glue on the acrylic.** Opal acrylic shows glue as darker patches, so apply thin beads only on the frame and on the bar centre-lines, kept 2 mm from the light edges. Clear double-sided acrylic tape on the frame also works. Lay the tracery face down against a square (two straight edges) and lay the sheet on flush, with its notches over the two ledge pockets. Weigh it down flat. The sheet covers the top magnets.
4. **Magnets in the top holders.** Glue one magnet into each top holder's pocket with the pole facing out **opposite** to the door magnets (S if the door shows N). Check the polarity by letting it snap to a door magnet before the glue sets.
5. **Holders in the cell, positioned by the door itself.**
   1. Stick a tape pad on each holder's base, liner still on.
   2. Hook the two bottom holders onto the door: their ledges go into the bottom pockets.
   3. Let the two top holders snap onto the top magnets, each with its block flat against the door back. Every holder reaches 2 mm past the door's side edge, so it touches the side wall in the cell.
   4. Peel the liners and put the door with all four holders into the cell. Hold it flush with the front, with an even 2 mm gap on every side; a few 2 mm shims (cards) help. Press it against the boards so the tape grabs.
   5. Tilt the door out and pull it off. The holders stay in place.
6. **Hang the door.** Lift it about 1 mm, push the bottom straight back so the ledges enter the pockets, and lower it so it sits on the ledges. Then tilt the top back until the magnets snap. **To remove it**, pinch the rose boss, tilt the top forward, then pull the door straight forward off the ledges.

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
   - The mount magnets / ledge pockets and the frame pins assume a rectangular frame of width `frame_w`.
   - The mount decides where the door sits (`Mount.door_z`).
   - The split adds y-pins to every bar its horizontal seam cuts (`seam_crossings`).
