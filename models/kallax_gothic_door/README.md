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
- Opal (milky) acrylic sheet 3 mm, **312 × 307 mm** — cutting outline
  `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`
- 4 × Ø3 mm pin, 20 mm long (steel/brass rod, or 3 mm dowel)
- 14 × 3 mm pan-head screws, ~8 mm (back frame → door)
- 6 × 3.5 × 12 mm wood screws (pivot & stop plates; double-sided tape also works)
- 1 × M4 × 30 screw + M4 nut (knob)
- CA glue or epoxy

## Assembly
1. Glue the four front quadrants on a flat surface with the pins in the seam holes
   (seams: central mullion and the horizontal seam 60 mm below the centre).
2. Lay the acrylic sheet on the back of the door, put the four back-frame pieces over it
   (pocket towards the door) — their seams are staggered so they bridge the front seams —
   and screw them on.
3. Fit the knob (M4 screw from the back through the back frame and the right stile).
4. Screw the pivot plates to the cell top and bottom boards, flush with the front edge and
   the left side wall; the stop plate goes on the bottom board at the right wall.
5. Tilt the door in, push it up onto the top pin, then lower it onto the bottom pin.
