# filament_dry_box — requirements

Issue: #13. No photos or drawings were supplied; the request is a text description.

A sealed box for one Prusament spool that uses as little plastic as possible: the shell
follows the spool (half-round top, flat bottom, one constant wall), the spool turns on
four 608 bearings, the filament leaves through one PTFE port and a refillable silica gel
cartridge sits in the spool's hub.

## User decisions (#13)
1. Bearings: **608** (8 × 22 × 7).
2. Seal: **3 mm silicone cord** (the design needs the soft *sponge* kind, see A7).
3. Closure: **press-fit cover + printed latches**.
4. Silica gel: a tray under the spool does not fit the bed (see below), so the user chose
   a **cartridge inside the spool hub**.

Why no tray: spool 200 + 2 × 3.5 padding + 2 × 1.6 wall + seal ribs = 214.4 mm in both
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
| R6 | Continuous groove for a 3 mm silicone cord, squeezed 15–30 % when closed, closed gland ≤ 90 % full | `test_r6_*`; airtightness: **print only** |
| R7 | Cover is attached by pressing it on: the tub rim enters the cover groove ≥ 1.5 mm with a sliding fit | `test_r7_*` |
| R8 | Latches (≥ 4) pull the cover onto the seal with a defined preload; together they give more force than the cord needs at the design squeeze; clips are springs within PETG's strain limit | `test_r8_*`; feel / holding force: **print only** |
| R9 | Minimum plastic: ≤ 215 cm³ in total, ≥ 80 % of the box is plain skin, one constant wall, padding ≤ 4 mm | `test_r9_*` |
| R10 | Round top following the spool, flat bottom ≥ 100 mm long; the box stands on the tub (two skids), nothing else touches the table | `test_r10_*` |
| R11 | Every part: valid, watertight, one body, fits the Ender 3 S1 with ≤ 215 mm footprint, lies flat on the bed, prints without supports (overhangs ≤ 45° except short bridges / small horizontal holes) | `test_r11_*` |

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | 214 × 75 × 215 mm (W × D × H) assembled, clips included |
| Plastic | 212 cm³ ≈ 269 g PETG: tub 138, cover 55, cartridge + lid 14, 6 clips 4 cm³ |
| Shell | wall 1.6, back face 1.2, cover 1.2 mm; bottom corners R40 inside; two 3 mm skids under the flat bottom keep the cover edge (2.1 mm proud of the tub) off the table |
| Bearings | centres 111 mm from the hub at ±40° from straight down; back pair on pins from the back face, front pair on 45° brackets out of the corner walls. Split pins with a 0.25 mm bead on the two flanks only (`docs/snap_pin.png`) |
| Seal | sponge cord lies in the cover's 3.4 × 4.0 mm groove; the 1.6 mm tub rim is the tongue; 0.6 mm squeeze (gland 87 % full); 710 mm of cord, ≈ 106 N to compress |
| Port | horizontal, tangent to R85, top right (seen from the cover side), mid depth |
| Latches | 6 catches with a bridged hook face + 6 identical spring clips, 0.3 mm preload, ≈ 26 N each (156 N total, estimate) |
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
- **A5** Six latches: four on the round top, one in each bottom corner (`latch_top_angles`,
  `latch_corners`). None on the flat bottom (127 mm span).
- **A6** Spool dimensions 200 / 67 / 52 mm are from memory of Prusa's published spool data and
  were not re-checked against a spool or the web in this session.

- **A7** The cord is **silicone sponge (foam) cord**, taken as 0.15 N per mm of length at 20 %
  squeeze (`cord_force`, ~50 kPa). A *solid* 3 mm silicone cord needs roughly 0.6–1.2 N/mm
  (420–880 N in total), far more than printed clips and a 1.2 mm cover can give — with solid
  cord the box would not close onto the seal. Both figures are handbook estimates.
- **A8** Clip force uses E = 2000 MPa for PETG and bending of the spine only.

## Open questions
- Is sponge cord acceptable (A7)? If only solid cord is at hand the seal has to be redesigned
  (smaller squeeze, screws instead of clips).
- Port direction (now horizontal, top right)?
- The box is 75 mm deep and 215 mm tall and tips easily front-to-back: add wider clip-on feet?
- Hygrometer window?

## Not verified by test (print only)
- Snap force of the bearing pins and the clips (PETG, layer orientation). The clips are held
  by friction only (no detent).
- Fitting the back bearings: they go in sideways under the front brackets, deep in the corner.
- Airtightness of 1.2 mm faces and of the cord joint between latches (the bottom edge has
  a 127 mm span without a latch).
- Whether the flanges need a rubbing guard against the back face / cover.
