# kallax_gothic_door — requirements

Issues: #1 (original), #7 (2 mm gap all round). A decorative lift-off cover for one empty
IKEA KALLAX cell, styled as a gothic church window. Open tracery is glued onto an opal (milky)
acrylic sheet; it hangs on hidden ledges and magnets on printed holders.

**References:** the user's request mentions references, but **no reference files were
provided**. The design draws on general knowledge of 13th–14th c. Geometric /
Rayonnant bar tracery and roll-and-fillet mullion mouldings. The 2D layout
(`docs/front_elevation.png`) was **approved by the user** in #1; the 2 mm-gap re-fit (#7, `docs/front_elevation_comparison.png`) **awaits re-approval**.

## Sources
- KALLAX compartment size **33.6 × 33.6 cm**, from IKEA customer service:
  <https://www.ikea.com/nl/en/customer-service/knowledge/articles/5b03f162-g5f0-445g-893c-fb4g736c4563.html>.
- Printer: Creality Ender 3 S1, 220 × 220 × 270 mm bed (user, #1). The repo default is `tools.checks.BED`. Target is ≤ 215 mm in X/Y.

## User decisions (#1)
1. 2D layout approved and kept unchanged.
2. Printer is an Ender 3 S1, so every part must fit 220 × 220 with margin (≤ 215 mm).
3. Mounting is a **lift-off cover with no hinges**. Separate printed holders are stuck in the cell with double-sided foam tape, and the cover is held by magnets.
4. A grip must exist without breaking the gothic look. Chosen: a **carved octagonal boss with a pyramidal finial in the rose-window hub**, the classic central boss of a wheel window.
5. Assembly: glue the printed pieces together, then glue the tracery onto the acrylic. No screwed back frame.
6. Make variants cheap to add. Layout, profile, split, mount and grip are swappable components selected by name in `Params` (see README "How to add a variant").

## User decisions (#7)
1. **2 mm gap on all four sides** (the user notes 2 mm is tight; accepted). The door grows to 332 × 332 mm, and the layout is re-fitted from `Params`.
2. Nothing may sit in the gap, so the door is carried from behind (hidden ledges, see Mount).

## Design summary (defaults)
| Item | Value |
|---|---|
| Door (front) | **332 × 332 × 14 mm**: KALLAX 336 − 2 × 2 mm, with a 2 mm gap on all four sides (`gap_side` = `gap_tb` = 2.0). |
| Acrylic sheet | 3 mm opal, **332 × 332 mm**: the door outline, glued flush and aligned on its edges. It has two 13 × 13 mm notches at the bottom corners for the ledges, each with a Ø3 relief hole at its inner corner. The notches are behind the opaque frame border. Total depth 17 mm, flush with the cell front. |
| Composition (`rose_two_lancets`) | Pointed main arch with radius 0.85 × span. It springs at y ≈ −82 mm and its apex is on the top rail. 2 lancets, each split into 2 trefoil-cusped sub-lancets with a quatrefoil oculus. 8-spoke rose window, Ø ≈ 141 mm centre-line. 2 trefoil spandrel roundels. Same composition as approved in #1; the lights are 2.5 mm taller. |
| Bar section (`roll_fillet`) | Vertical 3 mm glass reveal, then a convex roll R2 ("half arch"), a hollow R1.2 and the secondary fillet. Primary bars add a quirk step and a roll R1 up to a raised central fillet. Flat back. |
| Split (`rose_and_quarters`) | The rose is one round piece, Ø141 mm, so the hub is never split. The rest is cut into quarters at x = 0 and y = +44 mm. The +44 mm seam is clear above the lancet tips; per side it cuts the stile, the main arch and the rose-ring half. Pieces measure 166 × 210, 166 × 122 and Ø141 mm. Pins: Ø3 along x in the rails and along y in the stiles; Ø1.75 filament along y in every bar the seam cuts and at 4 rose petal tips. Assembly order: TL+TR and BL+BR along x, then the rose and the top half along y. |
| Mount (`ledge_holders`) | 4 corner holders, all behind the door (Y ≥ 17 mm), each stopping 1 mm short of the side wall so that the door, not the wall, locates it. Each has a 28 × 30 mm pad for 1 mm acrylic foam (VHB-type) tape (≥ 19 mm tape width). **Bottom holders:** a ledge (7.4 × 8 mm section, 45° underside) reaches through the acrylic notch into an 8 × 8 × 5.5 mm pocket in the back of the frame border. The pocket has a 0.75 mm 45° lead-in at its mouth. The ledge reaches 4.5 mm past the frame back plane, with 1 mm tip clearance. The pocket top rests on the ledge, and 0.3 mm side clearance self-centres the door. The bottom holder also carries an Ø8 × 3 magnet facing a magnet in the bottom rail, which stops the bottom sliding forward. **Top holders:** an Ø8 × 3 magnet facing a magnet in each top frame corner. All door magnets sit under the acrylic. **Hang:** lift ≤ 1 mm, push back, lower, tilt the top in. **Remove:** tilt the top out with the boss, then pull forward. |
| Grip (`rose_boss`) | Octagonal boss in the rose hub, Ø26 across corners, on a moulded collar. It stands 17.8 mm proud of the frame front. A 45° necking groove under a pointed pyramidal finial gives the fingers a hold. |
| Hardware | 8 × Ø8 × 3 mm N35+ disc magnets (4 door, 4 holder); 19 mm acrylic foam (VHB-type) tape, about 1 mm thick; 4 × Ø3 × 20 mm pins; 8 short pieces of 1.75 mm filament (7 mm, 2 × 4 mm); clear epoxy / MS polymer for PLA to acrylic; CA for the PLA seams. |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R0 | Sketch-first: the 3D front is built from the `front_elevation` sketch (approved in #1; 2 mm-gap re-fit awaiting re-approval in #7), plus only the grip footprint | `test_r0_3d_front_is_built_from_the_approved_sketch` (IoU ≥ 0.99) |
| R1 | Door envelope = KALLAX opening (336 × 336, IKEA) minus the clearances | `test_r1_door_envelope_matches_kallax_opening` |
| R2 | **2 mm gap all round (#7):** all four gaps are 2.0 ± 0.1 mm, measured on the assembly against the 336 × 336 cell. Nothing (holders, tape) inside the gap ring over the door depth. Front flush | `test_r2_gap_is_2mm_all_round`, `test_r2_nothing_in_the_gap` |
| R3 | Gothic composition: pointed main arch reaching the top rail; rose window centred and tangent to the arches; radial spokes; symmetric | `test_r3_*` + render |
| R4 | Transparent: ≥ 55 % of the field and ≥ 45 % of the door is open; spandrels are glazed | `test_r4_*` |
| R5 | Tracery is one connected body | `test_r5_*`, `test_r10_*` |
| R6 | Gothic bar section: two convex rolls ("half arches") flanking a raised central fillet (≥ 0.8 mm wide, ≥ 0.6 mm above the rolls); the built geometry follows it | `test_r6_*` |
| R7 | Reads as a gothic church window from the front | render only (`docs/preview.png`) |
| R8 | Minimum features: no bar in the sketch is narrower than 7.5 mm; bars ≥ 2 mm; ledge tip ≥ 1.2 mm | `test_r8_*` |
| R9 | Opal acrylic glued flush on the flat back. It is notched (13 mm plus a relief hole) only behind the frame border at the bottom corners, and the ledge passes through the notch even when lifted. It covers every light and all door magnet pockets. Cutting outline exported as DXF/SVG (`plexi_sheet`) | `test_r9_*` |
| R10 | Every printed part is a valid, single, watertight solid on Z = 0, and fits the Ender 3 S1 bed (220 × 220 × 270) with ≤ 215 mm in X/Y | `test_r10_*` (`assert_fits_bed(bed=P.bed)` + margin) |
| R11 | Support-free. The moulded front (back down) is a height field. The grip and both holders have no overhang steeper than 45°: the grip neck groove and the 45° ledge underside. The only bridges are the horizontal pin holes (≤ 3.3 mm), the ledge pockets (8 mm, with 45° mouth chamfers) and the magnet pockets (8.2 mm), all ≤ 10 mm | `test_r11_*` |
| R12 | Split: pieces tile the door; the rose hub is not split; every bar the seam cuts is pinned (short pins in narrow bars) and no seam leaves a sliver (< 3.75 mm); every pin hole has a matching half and ≥ 1.2 mm of wall all round; the pins admit an assembly order (only the 2 rail pins along x, all others along y) | `test_r12_*` |
| R13 | Mount: tape pad ≥ 19 × 20 mm and flat. Each ledge reaches ≥ 4 mm into the frame pocket with a ≥ 2.0 mm tip, carries the door (pocket top on ledge top), is centred with 0.3 mm per side, and keeps ≥ 2 mm of wall around the pocket. Magnet pockets = magnet + 0.2 mm, and all 4 magnet pairs are coaxial. No collisions (holders / tape / door / sheet / cell). Hook-on is free for every lift 0…1 mm and every push-back position, and collides when too low (the test is live). Lift-off straight forward and a 5° tilt-out after a 1 mm slide are free | `test_r13_*` |
| R15 | Grip present: stands ≥ 15 mm proud, ≥ 20 mm wide, with a finger groove (narrower neck); part of the rose design (hub boss) | `test_r15_*` + render |
| R16 | Modularity: layout, profile, split, mount and grip are registered components selected by `Params`; a non-default variant (`split="quarters", grip="none"`) builds printable parts | `test_r16_*` |
| R14 | All dimensions are `Params` fields | review |

## Assumptions
- **A1** PLA, 0.4 mm nozzle, 0.2 mm layers.
- **A2** Magnets Ø8 × 3 mm, 4 pairs, all through the 3 mm acrylic. The bottom ledges carry the door's weight and stop it moving down, sideways and backwards. The bottom magnets stop it sliding forward off the ledges, and the top magnets stop it tipping. The door's centre of gravity (about 11.5 mm behind the front) is behind the ledge tip, so it leans in. If the hold feels weak, use Ø10 × 3 (`magnet_d = 10`).
- **A3** Foam tape about 1 mm thick (`tape_t`). For a different tape, set `tape_t` and the ledge heights adapt. The top holders hang upside down and are loaded in peel when the door comes off, so use acrylic foam (VHB-type) tape.
- **A4** The vertical seam on x = 0 still splits the central mullion and the apex below and above the rose. These are glue faces; the acrylic sheet glued across them stiffens them.
- **A5** Glue on opal acrylic shows through as darker patches. Use thin beads only on the frame and the bar centre-lines, at least 2 mm from the light edges, or clear double-sided acrylic tape on the frame.

- **A6** 2 mm is tight against real KALLAX tolerances (boards are not perfectly square). The user accepted it in #7. If the door rubs, set `gap_side`/`gap_tb` to 2.5; everything re-derives, but the sketch changes again.
- **A8** The holders show through the 2 mm gaps at the corners. Print them in black or the cell colour.
- **A7** The default mount is `ledge_holders`. The old `magnet_holders` (tongues in the gap) stays registered for gaps > 2.75 mm (tongue_clear + tape_t + 1 mm).

## Open questions
- [ ] Re-approval of the 2 mm-gap front elevation (#7).
