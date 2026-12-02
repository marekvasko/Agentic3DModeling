# kallax_gothic_door

A lift-off gothic tracery cover for one IKEA KALLAX cell (33.6 × 33.6 cm). It has a big pointed arch with a rose window, cusped lancets and moulded (roll-and-fillet) bars. The tracery is glued onto an opal acrylic sheet. The cover hangs on hidden ledges and magnets of four small holders taped inside the cell, with a 2 mm gap all round and nothing in the gap. See [REQUIREMENTS.md](REQUIREMENTS.md) for dimensions and decisions.

![preview](docs/preview.png)

## Printed parts (`uv run python -m tools.build kallax_gothic_door`)
Printer: Creality Ender 3 S1 (220 × 220 mm). Every part is ≤ 215 mm.

| Part | Qty | Notes |
|---|---|---|
| `front_tl`, `front_tr`, `front_bl`, `front_br` | 1 each | back face down, no supports; 0.2 mm layers, 3 perimeters, 15–20 % infill |
| `front_rose` | 1 | the rose window with its central boss (the grip); back face down |
| `holder_bl`, `holder_br` | 1 each | bottom holders, ledge + magnet (mirror pair); tape face down; the ledge underside is 45°, no supports. Print all holders in black or the cell colour (they show in the gaps) |
| `holder_tl`, `holder_tr` | 1 each | top holders, magnet only (mirror pair); tape face down |

Material: PLA (decorative) or PETG, in any colour. Stone grey, black or bronze look good against the opal glass.

## Non-printed parts (BOM)
- Opal (milky) acrylic sheet, 3 mm, **332 × 332 mm** (the door outline) with **two 13 × 13 mm corner notches at the bottom**. Drill a Ø3 relief hole at each notch's inner corner first, then make two saw cuts to the hole. The cutting outline is in `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`.
- 8 × Ø8 × 3 mm neodymium disc magnets (N35 or stronger): 4 in the door (top corners and bottom rail), 4 in the holders.
- Acrylic foam (VHB-type) double-sided tape, 19 mm wide and about 1 mm thick (`tape_t`), as 4 pads about 28 × 30 mm (two strips side by side, or one strip of at least 19 mm).
- 4 × Ø3 mm pins, 20 mm long (steel/brass rod, or 3 mm dowel).
- 1.75 mm filament pins: 6 × 7 mm and 2 × 4 mm (the two short ones go in the rose-ring halves on the horizontal seam).
- CA glue or epoxy for the PLA seams and magnets.
- Clear adhesive for PLA to acrylic: clear epoxy, or a transparent MS-polymer / acrylic-compatible adhesive. Don't use solvent cement, because it attacks PLA.

## Assembly
1. **Glue the front** on a flat surface, back face down, in this order. Every joint closes along a single axis.
   1. Join TL + TR, and BL + BR, sliding along x onto the Ø3 rail pins.
   2. Put the 1.75 mm filament pins into the bottom half (the seam bars and the two lower rose holes). Lower the rose onto it along y.
   3. Put the Ø3 stile pins and the remaining filament pins in place. Lower the top half onto both along y.
2. **Magnets in the door.** Glue one magnet into each of the two pockets in the **top** corners of the door back, flush with the back. **Mark the outward faces with the same pole, e.g. N.** Do the same with the two magnet pockets in the bottom rail, about 21 mm from the side edges. The two square pockets in the bottom corners are for the ledges; leave them empty.
3. **Glue on the acrylic.** Opal acrylic shows glue as darker patches, so apply thin beads only on the frame and on the bar centre-lines, kept 2 mm from the light edges. Clear double-sided acrylic tape on the frame also works. Lay the tracery face down against a square (two straight edges) and lay the sheet on flush, registered on its edges, with its notches over the two ledge pockets. Weigh it down flat. The sheet covers the top magnets.
4. **Magnets in the holders.** Glue one magnet into each holder's pocket with the pole facing out **opposite** to the door magnets (S if the door shows N). Check the polarity by letting it snap to a door magnet before the glue sets.
5. **Holders in the cell.** They sit 17 mm behind the cell front, i.e. right behind the door, and 1 mm off the side walls. Let the tape set before hanging the door.
   1. **Bottom holders, using the door as a jig.** Stick a tape pad on each bottom holder, liner on. Hook them onto the door's ledge pockets; their magnets snap to the bottom rail magnets. Peel the liners. Set the door into the cell flush with the front, with 2 mm shims at the sides and the top only, **never under the bottom edge**. Push the door down so its weight and your press go through the ledges into the tape. Tilt the door out and pull it off. Then press each bottom holder firmly by hand for 30 s.
   2. **Top holders, using the gauge.** Stick a tape pad on each top holder. Press it up under the top board in its corner with its block face 17 mm behind the cell front edge (measure from the front edge, or use a bottom holder already in place as a gauge: same depth) and 1 mm from the side wall. Hold it firmly for 30 s.
   3. Wait at least 1 hour (VHB reaches full strength in about 24 h) before hanging the door.
6. **Hang the door.** Lift it slightly (**at most 1 mm**). Push the bottom straight back so the ledges enter the pockets; the chamfered pocket mouths guide them. Lower the door onto the ledges, then tilt the top back until the top magnets snap. **To remove it**, pinch the rose boss and tilt the top forward a few centimetres, then pull the door straight forward off the ledges.

Figures in `docs/` are regenerated with `uv run python models/kallax_gothic_door/docs/make_figures.py`.

## How to add a variant
The model is built from five swappable components. Each one is a plain function in a registry in `model.py`, selected by name in `Params`:

| Params field | Registry | Signature | Default |
|---|---|---|---|
| `layout` | `TRACERY_LAYOUTS` | `f(Params) -> TraceryLayout(material: Sketch, features: dict)` | `"rose_two_lancets"` |
| `profile` | `PROFILES` | `f(Params) -> [(d, z), ...]` monotone half section | `"roll_fillet"` |
| `split` | `SPLITS` | `f(Params) -> Split(regions: {name: Sketch}, pins: [...])` | `"rose_and_quarters"` (also `"quarters"`) |
| `mount` | `MOUNTS` | `f(Params) -> Mount(door_cuts, parts, placed, door_z, sheet_cutouts)` | `"ledge_holders"` (also `"magnet_holders"` for gaps ≥ 2.8 mm) |
| `grip` | `GRIPS` | `f(Params) -> Grip(solid, footprint)` | `"rose_boss"` (also `"none"`) |

To add a variant (new issue, `model/kallax_gothic_door-<variant>` branch):
1. Write the new function. For a new tracery, return the bars and cusps inside the field as a `Sketch`: build each bar once at the origin with the helpers `_arch_band`, `_ring`, `_foils` (or a plain `Rectangle`), place it with `Pos` / `GridLocations` / `PolarLocations` / `Locations`, and fuse the whole list in one boolean (AGENTS.md §3a; `strokes()` and `cusps()` show the pattern). Put any features other components need (e.g. `"rose"`) in `features`. Add it to the registry and any new dimensions to `Params`.
2. Select it with `Params(layout="my_layout", ...)`. To make it the model's default, change the `Params` default. Components that need a feature (the rose split and the rose boss need `"rose"`) assert on it, so pair them with `split="quarters"` / `grip="none"` or provide an equivalent.
3. Render the `front_elevation` sketch first and get it approved (AGENTS.md §5a). Then run the tests and extend `REQUIREMENTS.md`. The tests use the default `Params`. `test_r16_variant_builds` shows how to smoke-test a variant: add a test like it for the new variant, or point `P` at the variant in its own test module.
4. Notes:
   - The mount magnets / ledge pockets and the frame pins assume a rectangular frame of width `frame_w`.
   - The mount decides where the door sits (`Mount.door_z`).
   - The split adds y-pins to every bar its horizontal seam cuts (`seam_crossings`).
