# filament_dry_box — requirements

Issue: #13. No photos or drawings were supplied; the request is a text description.

A sealed box for one Prusament spool that uses as little plastic as possible: the shell
follows the spool (half-round top, flat bottom, one constant wall), the spool turns on
four 608 bearings, the filament leaves through one PTFE port and a refillable silica gel
cartridge sits in the spool's hub.

## User decisions (#13)
1. Bearings: **608** (8 × 22 × 7).
2. Seal: **3 mm silicone cord**.
3. Closure: **press-fit cover + printed latches**.
4. Silica gel: a tray under the spool does not fit the bed (see below), so the user chose
   a **cartridge inside the spool hub**.

Why no tray: spool 200 + 2 × 3.5 padding + 2 × 1.6 wall + seal ribs = 214 mm in both
width and height, out of a 220 mm bed (215 recommended). Any tray under the spool adds
its full height on top of that.

## Requirements
| ID | Requirement | Verified by |
|---|---|---|
| R1 | Holds a Prusament spool (200 dia × 67 wide, 52 hole) with 3.5 mm radial and 1.5 mm axial padding; the spool can be put in past the front bearings | `test_r1_*` |
| R2 | Spool rests on 4 × 608 bearings (two per flange) that snap onto printed pins and turn freely; flanges stay on the bearings anywhere in the axial play | `test_r2_*`; snap force and free rotation: **print only** |
| R3 | Exactly one opening: a filament port taking an M6 heat-set insert (8.0 mm hole) for a PC4-M6 push-fit, with a 4.3 mm through passage | `test_r3_*` |
| R4 | Self-contained, removable silica gel cartridge with a full-bore pour opening and a press-in lid; ≥ 60 g of gel; vents too narrow for 2 mm beads | `test_r4_*` |
| R5 | Two-part box: tub = one face + all side walls; cover = plain plate (plus the seal ribs only) | `test_r5_*` |
| R6 | Continuous groove for a 3 mm silicone cord, squeezed 15–30 % when closed | `test_r6_*`; airtightness: **print only** |
| R7 | Cover is attached by pressing it on: the tub rim enters the cover groove ≥ 1.5 mm with a sliding fit | `test_r7_*` |
| R8 | Latches (≥ 4) pull the cover onto the seal with a defined preload; clips are springs within PETG's strain limit | `test_r8_*`; feel / holding force: **print only** |
| R9 | Minimum plastic: ≤ 210 cm³ in total, ≥ 80 % of the box is plain skin, one constant wall, padding ≤ 4 mm | `test_r9_*` |
| R10 | Round top following the spool, flat bottom ≥ 100 mm long; stands on it | `test_r10_*` |
| R11 | Every part: valid, watertight, one body, fits the Ender 3 S1 with ≤ 215 mm footprint, lies flat on the bed, prints without supports (overhangs ≤ 45° except short bridges / small horizontal holes) | `test_r11_*` |

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | 214 × 75 × 218 mm (W × D × H) assembled, clips included |
| Plastic | 207 cm³ ≈ 262 g PETG: tub 135, cover 55, cartridge + lid 14, 5 clips 2.4 cm³ |
| Shell | wall 1.6, back face 1.2, cover 1.2 mm; bottom corners R40 inside |
| Bearings | centres 111 mm from the hub at ±40° from straight down; back pair on pins from the back face, front pair on 45° brackets out of the corner walls |
| Seal | cord lies in the cover's 3.0 × 4.0 mm groove; the 1.6 mm tub rim is the tongue; 0.6 mm squeeze; 710 mm of cord |
| Port | horizontal, tangent to R85, top right (seen from the cover side), mid depth |
| Latches | 5 catches with a bridged hook face + 5 identical spring clips, 0.3 mm preload |
| Cartridge | 50 dia × 64 mm, ≈ 100 cm³ ≈ 70 g of gel, 48 slots 1.6 mm wide |

![front elevation](docs/front_elevation.png)
![exploded](docs/preview.png)

## Assumptions
- **A1** Flange thickness at the rim 4 mm (`flange_t`). Not published by Prusa; sets how far
  the flange overlaps the 7 mm bearing. To be measured by the user.
- **A2** M6 heat-set insert: 8.0 mm hole, up to 9.5 mm long (`insert_hole_d`, `insert_len`).
- **A3** Wall 1.6 mm and faces 1.2 mm, below the 2.0 mm "structural" default of AGENTS §6.
  Justification: minimum plastic is the user's main goal; the shell carries no load except
  through the bearing pins, which sit next to the wall / on brackets. `wall`, `back_t`,
  `cover_t` are parameters.
- **A4** Padding 3.5 mm radial, 1.5 mm axial (`pad_r`, `pad_ax`).
- **A5** Five latches (`latch_top_angles`, `latch_corners`).
- **A6** Spool dimensions 200 / 67 / 52 mm are from memory of Prusa's published spool data and
  were not re-checked against a spool or the web in this session.

## Open questions
- Port direction (now horizontal, top right)?
- The box is 75 mm deep and 218 mm tall and tips easily front-to-back: add clip-on feet?
- Hygrometer window?

## Not verified by test (print only)
- Snap force of the bearing pins and the clips (PETG, layer orientation).
- Airtightness of 1.2 mm faces and of the cord joint between latches (the bottom edge has
  a 127 mm span without a latch).
- Whether the flanges need a rubbing guard against the back face / cover.
