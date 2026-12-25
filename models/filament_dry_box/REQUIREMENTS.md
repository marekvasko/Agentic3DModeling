# filament_dry_box — requirements

Issue: #13. No photos or drawings were supplied; the request is a text description.

A sealed box for one filament spool (default: Prusament) that uses as little plastic as
possible: the shell follows the spool (half-round top, flat bottom, one constant wall), the
spool turns on two rollers, the filament leaves through one PTFE port and a refillable
silica gel cartridge lies in the spool's hub.

## User decisions (#13)
1. Bearings: **608** (8 × 22 × 7).
2. Seal: **3 mm silicone cord**; sponge cord accepted "if it is airtight" → it must be
   **closed-cell** sponge cord (open-cell foam lets air through).
3. Closure: **press-fit cover + printed latches**; clips must be **sturdy and reusable**:
   thickest at the top outer corner (wedge – rounded corner – wedge), and the upper jaw must
   **click into a notch** in the cover's outer (print-bed) face instead of relying on the seal.
4. Silica gel: a tray under the spool does not fit the bed (see below) → **cartridge in the
   spool hub**. It must **not lie loose**: fixed to the box (back face), in the **middle** of
   the hub, with more clearance round it. The spin-lock lid is accepted, but its lock
   must not hang on thin tabs: slots as insets in a thick, fully connected ring.
5. Port: horizontal, M6 insert — accepted.
6. Tipping front-to-back is not a concern (boxes stand side by side).
7. **Box depth configurable** for other spool widths; the spool sits on **printed rollers
   running on the bearings** instead of bearings fixed under each flange.

Why no tray: spool 200 + 2 × 3.5 padding + 2 × 1.6 wall + seal ribs = 214.4 mm in both
width and height, out of a 220 mm bed (215 recommended).

## Requirements
| ID | Requirement | Verified by |
|---|---|---|
| R1 | Holds a Prusament spool (200 dia × 67 wide, 52 hole) with 3.5 mm radial and 1.5 mm axial padding; the spool can be slid in past the rollers | `test_r1_*` |
| R2 | Spool rests on two rollers, each a printed tube on 2 × 608 bearings (4 in total) on an axle; rollers run free; flanges stay on the rollers anywhere in the axial play; **any spool width** by changing `spool_w` (tested 45 and 90 mm) | `test_r2_*`; press fit of the bearings and free rotation: **print only** |
| R3 | Exactly one opening: a filament port taking an M6 heat-set insert (8.0 mm hole) for a PC4-M6 push-fit, with a 4.3 mm through passage | `test_r3_*` |
| R4 | Self-contained, removable silica gel cartridge with a full-bore pour opening. **Fixed to the back face of the tub on the spool axis** by a spin lock (3 foot lugs into a mount ring, click detent): lowers in and lifts out freely when unlocked, cannot be pulled off when locked, also with the spool in place. ≥ 3.5 mm air to the hub bore all round (the 4 mm high mount ring: ≥ 1.5 mm). Lid held by the same kind of spin lock. In both locks the J-slots are **blind grooves** in a ring that stays a closed band behind them over its full height. ≥ 50 g of gel; vents too narrow for 2 mm beads | `test_r4_*`; feel of the clicks: **print only** |
| R5 | Two-part box: tub = one face + all side walls; cover = plain plate (plus the seal ribs and two small axle sockets only) | `test_r5_*` |
| R6 | Continuous groove for a 3 mm silicone cord, squeezed 15–30 % when closed, closed gland ≤ 90 % full | `test_r6_*`; airtightness: **print only** |
| R7 | Cover is attached by pressing it on: the tub rim enters the cover groove ≥ 1.5 mm with a sliding fit | `test_r7_*` |
| R8 | Latches (≥ 4) pull the cover onto the seal with a defined preload and more total force than the cord needs; clips are sturdy (spine 4.5 mm growing to 6.5 mm and jaw 3.5 → 6 mm towards a rounded top corner), the upper jaw's nub clicks into a V-notch running round the cover, the lower jaw sits in an undercut, pull tab, < 2 % strain when fitted | `test_r8_*`; feel / fatigue: **print only** |
| R9 | Minimum plastic: ≤ 240 cm³ in total, ≥ 80 % of the box is plain skin, one constant wall, padding ≤ 4 mm | `test_r9_*` |
| R10 | Round top following the spool, flat bottom ≥ 100 mm long; the box stands on the tub (two skids), nothing else touches the table | `test_r10_*` |
| R11 | Every part: valid, watertight, one body, fits the Ender 3 S1 with ≤ 215 mm footprint, lies flat on the bed, prints without supports (overhangs ≤ 45° except short bridges / small horizontal holes) | `test_r11_*` |

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | 221 × 78 × 215 mm (W × D × H) assembled, clips included (box alone 214 × 75) |
| Plastic | 235 cm³ ≈ 298 g PETG: tub 139, cover 55, 2 rollers 12, 6 clips 15, cartridge + lid 14 cm³ |
| Shell | wall 1.6, back face 1.2, cover 1.2 mm; bottom corners R40 inside; two 3 mm skids |
| Rollers | 24.4 mm tube, 67.7 mm long, a 608 pressed into each end against a stop ring; axis 112.2 mm from the hub at ±42° from straight down; 4.8 mm to the corner wall |
| Axles | 7.9 mm, printed upright with the tub; ≈ 6 MPa at the root with the cover off (estimate); the tip is steadied by a socket ring on the cover |
| Depth | cavity = `spool_w` + 3 mm; rollers, axles, port height, catches, skids and cartridge length all follow `spool_w` |
| Seal | closed-cell sponge cord in the cover's 3.4 × 4.0 mm groove; the 1.6 mm tub rim is the tongue; 0.6 mm squeeze (gland 87 % full); 710 mm of cord, ≈ 106 N to compress |
| Port | horizontal, tangent to R85, top right (seen from the cover side), mid depth |
| Latches | 6 catches (4 mm proud, hook face rising 0.4 mm towards the wall) + 6 identical clips, 9 mm wide, 28 mm span. Spine 4.5 mm at the bottom → 6.5 mm at the top, upper jaw 3.5 mm at the tip → 6 mm at the corner, outer corner R4, inner corner R1.5. A 0.4 mm nub under the upper jaw sits in a 0.6 mm V-notch that runs all round the cover's outer face above the inner rib. 0.2 mm preload ≈ 33 N each (196 N total); ≈ 98 N peak while the nub rides over the cover (estimates). 6 mm pull tab |
| Cartridge | 43 dia × 68 mm, centred in the 52 mm bore: 4.5 mm of air all round, the spool turns round it without touching. ≈ 54 g of gel. Stands on the back face in a 4 mm high, 2.5 mm thick mount ring (1.85 mm from the bore): three foot lugs drop into three J-grooves, turn clockwise 23° until they click over a 0.4 mm bump. The lid locks onto the body the same way; its plug ring is 3 mm thick and 6.5 mm high, the grooves are 1.3 mm deep, leaving a closed 1.7 mm band behind them and 2.5 mm of ring above each lug. See `docs/cartridge.png` |

![sections](docs/sections.png)
![cartridge](docs/cartridge.png)
![cartridge renders](docs/cartridge_renders.png)
![front elevation](docs/front_elevation.png)
![exploded](docs/preview.png)
![open](docs/open.png)

## Assumptions
- **A1** Flange thickness at the rim 4 mm (`flange_t`); only affects the reference spool now.
- **A2** M6 heat-set insert: 8.0 mm hole, up to 9.5 mm long (`insert_hole_d`, `insert_len`).
- **A3** Wall 1.6 mm and faces 1.2 mm, below the 2.0 mm "structural" default of AGENTS §6.
  Justification: minimum plastic is the user's main goal. `wall`, `back_t`, `cover_t`.
- **A4** Padding 3.5 mm radial, 1.5 mm axial (`pad_r`, `pad_ax`).
- **A5** Six latches: four on the round top, one in each bottom corner. None on the flat
  bottom (127 mm span).
- **A6** Spool dimensions 200 / 67 / 52 mm are from memory of Prusa's published spool data and
  were not re-checked against a spool. The cartridge assumes the 52 mm hole runs the
  full width of the spool and that the spool, resting on the rollers, is centred on the
  box axis within 2 mm (a spool smaller than 200 mm sits lower by half the difference).
- **A7** Cord = closed-cell silicone sponge, taken as 0.15 N per mm of length at 20 % squeeze
  (`cord_force`). A solid 3 mm cord needs roughly 0.6–1.2 N/mm and would not close.
  Handbook estimates.
- **A8** Clip force and axle stress use E = 2000 MPa for PETG, a 1.3 kg spool, simple beam
  formulas.
- **A9** The cover is no longer perfectly plain: two 11 mm socket rings (3.8 mm high, lower
  than the seal ribs) steady the axle tips. Without them the axles are 70 mm cantilevers.

## Open questions
- Hygrometer window?
- Is the cover socket (A9) acceptable, or should the axles be thicker steel rods instead?

## Not verified by test (print only)
- Press fit of the bearings in the rollers (`bearing_fit`), axle fit in the bearing bore.
- Clip fitting force (the jaws open 0.6 mm, roughly 98 N at the peak by the beam estimate;
  thicker clips are stiffer) and fatigue. If too stiff: lower `nub_h` or raise `clip_span`.
- Airtightness of 1.2 mm faces and of the cord joint between latches.
- Whether the flanges need a rubbing guard against the back face / cover.
- Narrowest usable spool: about 45 mm (below that the roller has no room for two bearings).
