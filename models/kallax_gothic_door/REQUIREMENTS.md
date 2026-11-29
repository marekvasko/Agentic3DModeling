# kallax_gothic_door — requirements

Issue: #1. A decorative lift-off cover for one empty IKEA KALLAX cell, styled as a gothic
church window. Open tracery is glued onto an opal (milky) acrylic sheet, and magnets
hold the cover on printed holders.

**References:** the user's request mentions references, but **no reference files were
provided**. The design draws on general knowledge of 13th–14th c. Geometric /
Rayonnant bar tracery and roll-and-fillet mullion mouldings. The 2D layout
(`docs/front_elevation.png`) was **approved by the user** in #1.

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

## Design summary (defaults)
| Item | Value |
|---|---|
| Door (front) | 332 × 327 × 14 mm. Gaps: 2 mm at the sides, 4.5 mm top/bottom. The holder tongues sit in the top/bottom gaps: 1 mm tape + 2.75 mm tongue, which leaves 1.5 mm of top clearance. The 332 × 327 size keeps the approved layout. |
| Acrylic sheet | 3 mm opal, **332 × 327 mm**: the door outline, glued flush. Align it against a square: lay the sheet and tracery face down, two edges against two straight edges. Total depth 17 mm, flush with the cell front. |
| Composition (`rose_two_lancets`) | Pointed main arch with radius 0.85 × span. It springs at y ≈ −85 mm and its apex is on the top rail. 2 lancets, each split into 2 trefoil-cusped sub-lancets with a quatrefoil oculus. 8-spoke rose window, Ø ≈ 141 mm on the centre-line. 2 trefoil spandrel roundels. |
| Bar section (`roll_fillet`) | Vertical 3 mm glass reveal, then a convex roll R2 ("half arch"), a hollow R1.2 and the secondary fillet. Primary bars add a quirk step and a roll R1 up to a raised central fillet. Flat back. |
| Split (`rose_and_quarters`) | The rose is one round piece, Ø141 mm, cut on its ring centre-line so the hub is never split. The rest is cut into quarters at x = 0 and y = +40 mm. The +40 mm seam is above the lancets and oculi. On each side it cuts the stile, the main arch and the outer half of the rose ring. Pieces measure 166 × 204, 166 × 124 and Ø141 mm. Pins: Ø3 in the frame (rails along x, stiles along y). Ø1.75 filament pins along **y** in every tracery bar the seam cuts (found from the sketch) and at 4 petal tips on the rose seam. Assembly order: join TL+TR and BL+BR along x, drop the rose onto the bottom half along y, then the top half along y. Holes have 0.5 mm end clearance per side. |
| Mount (`magnet_holders`) | 4 corner holders, each with a 19 × 26 mm pad for 1 mm acrylic foam (VHB-type) tape. Each holder has a 2.75 mm tongue the door rests on, a 1.7 mm side lip with a lead-in chamfer that centres the door, and a stop block with a Ø8 × 3 magnet facing a door magnet. The door magnets sit in frame corner pockets, under the acrylic. The top holders are a variant whose magnet is shifted by the 1.5 mm top clearance, so all 4 magnet pairs are coaxial. |
| Grip (`rose_boss`) | Octagonal boss in the rose hub, Ø26 across corners, on a moulded collar. It stands 17.8 mm proud of the frame front. A 45° necking groove under a pointed pyramidal finial gives the fingers a hold. |
| Hardware | 8 × Ø8 × 3 mm N35+ disc magnets; 19 mm acrylic foam (VHB-type) tape, about 1 mm thick; 4 × Ø3 × 20 mm pins; 8 × 7 mm lengths of 1.75 mm filament; clear epoxy / MS polymer for PLA to acrylic; CA for the PLA seams. |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R0 | Sketch-first: the 3D front is built from the approved 2D `front_elevation` sketch, plus only the grip footprint | `test_r0_3d_front_is_built_from_the_approved_sketch` (IoU ≥ 0.99) |
| R1 | Door envelope = KALLAX opening (336 × 336, IKEA) minus the clearances | `test_r1_door_envelope_matches_kallax_opening` |
| R2 | In the cell, with the foam tape modelled: 2 mm side gaps; the door rests on the bottom tongues; ≥ 1.2 mm top clearance, which exceeds the corner rise when tipping out by > 0.5 mm; front flush with the cell | `test_r2_door_sits_in_the_cell` (measured on the assembly) |
| R3 | Gothic composition: pointed main arch reaching the top rail; rose window centred and tangent to the arches; radial spokes; symmetric | `test_r3_*` + render |
| R4 | Transparent: ≥ 55 % of the field and ≥ 45 % of the door is open; spandrels are glazed | `test_r4_*` |
| R5 | Tracery is one connected body | `test_r5_*`, `test_r10_*` |
| R6 | Gothic bar section: two convex rolls ("half arches") flanking a raised central fillet (≥ 0.8 mm wide, ≥ 0.6 mm above the rolls); the built geometry follows it | `test_r6_*` |
| R7 | Reads as a gothic church window from the front | render only (`docs/preview.png`) |
| R8 | Minimum features: no bar in the sketch is narrower than 7.5 mm; bars ≥ 2 mm; holder lip ≥ 1.2 mm | `test_r8_*` |
| R9 | Opal acrylic glued flush on the flat back. The sheet covers every light and every door magnet pocket. Cutting outline is exported as DXF/SVG (`plexi_sheet`) | `test_r9_*` |
| R10 | Every printed part is a valid, single, watertight solid on Z = 0, and fits the Ender 3 S1 bed (220 × 220 × 270) with ≤ 215 mm in X/Y | `test_r10_*` (`assert_fits_bed(bed=P.bed)` + margin) |
| R11 | Support-free. The moulded front (back down) is a height field. The grip has no overhang steeper than 45° (its neck groove). The holder only shrinks upwards. The only bridges are the horizontal pin holes (≤ 3.3 mm) and the holder magnet pocket (8.2 mm ≤ 10 mm) | `test_r11_*` |
| R12 | Split: pieces tile the door; the rose hub is not split; every bar the seam cuts is pinned; every pin hole has a matching half in the neighbouring piece; the pins admit an assembly order (only the 2 rail pins along x, all others along y) | `test_r12_*` |
| R13 | Mount: holder tape pad ≥ 19 × 20 mm and flat; magnet pockets = magnet + 0.2 mm; all 4 holder magnets coaxial with the door magnets; holder lips centre the door with 0.3 mm clearance (measured); nothing collides (holders / tape / door / sheet / cell) | `test_r13_*` |
| R15 | Grip present: stands ≥ 15 mm proud, ≥ 20 mm wide, with a finger groove (narrower neck); part of the rose design (hub boss) | `test_r15_*` + render |
| R16 | Modularity: layout, profile, split, mount and grip are registered components selected by `Params`; a non-default variant (`split="quarters", grip="none"`) builds printable parts | `test_r16_*` |
| R14 | All dimensions are `Params` fields | review |

## Assumptions
- **A1** PLA, 0.4 mm nozzle, 0.2 mm layers.
- **A2** Magnets Ø8 × 3 mm. Holding force through the 3 mm acrylic is modest. If the door feels loose, use Ø10 × 3 (`magnet_d = 10`). The bottom tongues carry the door's weight, not the magnets. The door's centre of mass sits behind the tongue edge, so it leans into the holders.
- **A3** Foam tape about 1 mm thick (`tape_t`). For a different tape, set `tape_t` and the tongues adapt. The top holders hang upside down and are loaded in peel when the door comes off, so use acrylic foam (VHB-type) tape.
- **A4** The vertical seam on x = 0 still splits the central mullion and the apex below and above the rose. These are glue faces; the acrylic sheet glued across them stiffens them.
- **A5** Glue on opal acrylic shows through as darker patches. Use thin beads only on the frame and the bar centre-lines, at least 2 mm from the light edges, or clear double-sided acrylic tape on the frame.

## Open questions
None. All of the questions in #1 have been answered.
