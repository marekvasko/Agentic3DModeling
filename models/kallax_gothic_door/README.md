# kallax_gothic_door

Gothic tracery door for one IKEA KALLAX cell (33.6 × 33.6 cm): a big pointed arch with a
rose window, cusped lancets and moulded (roll-and-fillet) bars, glazed with an opal
acrylic sheet. See [REQUIREMENTS.md](REQUIREMENTS.md) for dimensions and assumptions.

![preview](docs/preview.png)

## Printed parts (`uv run python -m tools.build kallax_gothic_door`)
| Part | Qty | Notes |
|---|---|---|
| `front_tl`, `front_tr`, `front_bl`, `front_br` | 1 each | back face down, no supports; 0.2 mm layers, 3 perimeters, 15–20 % infill |
| `back_tl`, `back_tr`, `back_br`, `back_bl` | 1 each | lip down, pocket up |
| `pivot_plate_top`, `pivot_plate_bottom` | 1 each | pin up; 100 % infill for the pin, or replace the pin with a Ø6 steel rod |
| `stop_plate` | 1 | |
| `knob` | 1 | M4 nut pressed into the base |

Material: PLA (decorative) or PETG, any colour (stone grey / black / bronze look good
against the opal glass).

## Non-printed parts (BOM)
- Opal (milky) acrylic sheet 3 mm, **307 × 302 mm** — cutting outline
  `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`
- 4 × Ø3 mm pin, 20 mm long (steel/brass rod, or 3 mm dowel) + 2 × 20 mm of 1.75 mm filament (sub-mullion pins)
- 14 × 3 × 12 mm pan-head screws (back frame → door)
- 2 × Ø6 × 3 mm neodymium disc magnets (catch: stop block + back frame; mind the polarity)
- optional felt / foam tape strip if the sheet rattles
- 4 × 3.5 × 12 mm wood screws (pivot plates) + 2 for the stop plate (double-sided tape also works)
- 1 × M4 × 30 screw + M4 nut (knob)
- CA glue or epoxy

## Assembly
1. Glue the four front quadrants on a flat surface with the pins in the seam holes
   (seams: central mullion, and the horizontal seam just below the springing line).
2. Lay the acrylic sheet on the back of the door, put the four back-frame pieces over it
   (pocket towards the door) — their seams are staggered so they bridge the front seams —
   and screw them on with 12 mm screws. Glue one magnet into the back-frame pocket
   (bottom, free side).
3. Fit the knob (M4 screw from the back through the back frame and the stile boss).
4. Put both pivot plates on the door's pins (collar towards the door), slide door + plates
   into the cell as one stack, flush with the front edge and the hinge-side wall. Open the
   door 90° and screw the plates to the boards (the screw holes sit behind the door).
5. Glue the second magnet into the stop block (opposite pole), close the door, and screw
   the stop plate to the bottom board at the free-side wall with the block touching the
   door back.
