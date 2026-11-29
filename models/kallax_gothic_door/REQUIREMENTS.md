# kallax_gothic_door — requirements

Issue: #1. Decorative inset door for one empty IKEA KALLAX cell, styled as a gothic
church window, glazed with an opal (milky) acrylic sheet behind open tracery.

**References:** the user's request mentions references, but **no reference files were
provided**. The design is based on general knowledge of 13th–14th c. Geometric /
Rayonnant bar tracery (e.g. the two-light-plus-oculus pattern of Reims / Westminster /
Sainte-Chapelle style windows, cusped heads, wheel-type rose windows) and of
roll-and-fillet mullion mouldings. Replace with the real references when available.

## Sources
- KALLAX compartment size **33.6 × 33.6 cm** — IKEA customer service:
  <https://www.ikea.com/nl/en/customer-service/knowledge/articles/5b03f162-g5f0-445g-893c-fb4g736c4563.html>
  ("The compartments of a KALLAX cabinet always have the same size (33.6 by 33.6 cm)").
  KALLAX depth 39 cm (product pages, e.g. <https://www.ikea.com/gb/en/p/kallax-shelving-unit-with-4-inserts-white-s59425916>).

## Design summary (defaults)
| Item | Value |
|---|---|
| Door (front) | 332 × 327 × 14 mm (cell 336 × 336 − 2 mm side gaps − 2 × (3 mm pivot plate + 1.5 mm gap)); rests on 1 mm collars → 1 mm vertical play |
| Back frame | 332 × 327 × 5.4 mm, 3.4 mm deep rebate for the 3 mm sheet, 2 mm lip |
| Total depth | 19.4 mm, front flush with the cell front |
| Acrylic sheet | 3 mm opal, 307 × 302 mm (3.5 mm overlap behind the frame) |
| Composition | main pointed arch (radius 0.85 × span) springing at y ≈ −85 mm (≈63 mm of straight jamb), apex on the top rail; 2 lancets each with 2 trefoil-cusped sub-lancets and a quatrefoil oculus; rose window Ø≈141 mm (centre-line) with 8 spokes, hub and 8 pointed petals; 2 spandrel roundels with trefoils |
| Bars | primary 12 mm, secondary 8 mm (front-view width), 7.8 mm relief, frame 16 mm wide × 14 mm |
| Bar section | vertical glass reveal 3 mm → convex roll R2 ("half arch") → hollow R1.2 → secondary fillet; primary bars add a quirk step + roll R1 up to a raised central fillet (1.6 mm wide). Flat back. |
| Segments | 4 front quadrants (seams on the central mullion x=0 and at y=−85.5 mm, just below the springing, where only straight stiles/mullions are cut; Ø3 pins in the frame, Ø1.75 filament pins in the two sub-mullions), 4 back-frame L-pieces with pinwheel seams staggered ≥20 mm from the front seams |
| Hardware | 4 × Ø3 mm pins (20 mm), 2 × Ø1.75 mm filament pins (20 mm), 14 × 3 × 12 mm pan-head screws (back frame), 6 × 3.5 mm wood screws (plates, heads behind the door), 2 × Ø6 × 3 mm magnets (catch), 1 × M4 × 30 screw + nut (knob) |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Door envelope = KALLAX opening (336 × 336, IKEA) minus clearances | `test_r1_door_envelope_matches_kallax_opening` |
| R2 | Clearance 1–3 mm per side, ≥ 0.5 mm below the top collar (measured on the assembly); total door depth 15–25 mm | `test_r2_clearances` |
| R3 | Gothic composition: one big **pointed** centre arch reaching the top rail; large rose window centred on the axis and tangent to the main arch and both lancets; radial, evenly spaced spokes (none on the glue seam); left/right symmetric lights | `test_r3_*` + render |
| R0 | Sketch-first: the tracery layout is the 2D `front_elevation` sketch (posted for approval, `docs/front_elevation.png`); the 3D front is built from that same sketch | `test_r4_3d_front_is_built_from_the_approved_sketch` (IoU ≥ 0.99 of the back-face section vs the sketch) |
| R4 | Surface is transparent: everything between bars is open — open area ≥ 55 % of the glazed field (≥ 45 % of the whole door incl. frame), measured from a section of the built solid; spandrels are glazed too | `test_r4_open_area_fraction`, `test_r4_spandrels_are_glazed` |
| R5 | Tracery is one connected body (no floating islands) | `test_r5_tracery_is_one_connected_body`, `test_r10_every_part_printable` |
| R6 | Bar ("wein") cross-section follows gothic mouldings: two convex rolls ("half arches") flanking a raised central fillet (≥ 0.8 mm wide, ≥ 0.6 mm above the rolls); documented `mullion_profile()` / `bar_section()`; the built geometry follows it | `test_r6_*` + zoom renders |
| R7 | Style reads as a gothic church window from the front | render only (visual; `docs/preview.png`) |
| R8 | Minimum features: no bar of the tracery sketch narrower than the secondary bar (8 mm, checked at 7.5 mm), bars ≥ 2 mm (structural), lip ≥ 1.2 mm, plates ≥ 2 mm; acute light corners rounded to r = 0.6 mm | `test_r8_front_elevation_min_feature_width` (`assert_min_feature_width`), `test_r8_bar_widths`; cusp tips taper to a point by design (short chips, ignored by the check; print as ~0.4 mm tips) |
| R9 | Opal acrylic sheet behind all lights, cutting outline delivered as DXF/SVG (`plexi_sheet` sketch → `exports/kallax_gothic_door/sketches/plexi_sheet.dxf`), located in a rebate ≥ sheet + 0.3 mm deep with ≥ 0.3 mm side clearance, retained by a lip that does not shade the lights | `test_r9_*` |
| R10 | Every printed part: valid, single, watertight solid, on Z=0, fits 250 × 210 × 220 bed in its print orientation | `test_r10_*` |
| R11 | Support-free: front printed back-down is a height field (every section contained in the one below); only overhangs are the horizontal pin / pivot holes (bridges ≤ 6.4 mm). The test samples 6 Z levels (one per profile region) — a smoke test, backed by the construction (monotone profile) | `test_r11_front_is_a_height_field`, `test_r13_hinge_side_swing_clearance` |
| R12 | Door split into bed-sized segments; pins align across every front seam; back frame bridges every front seam with screws on both sides | `test_r12_*` |
| R13 | Mounting: pivot pins (printed plates) on a vertical axis; pivot holes fully in material; door edge clears the cell wall while swinging; door + plates (on the pins) slide into the cell as one stack and the plates are screwed with the door open (screw heads behind the door); no hardware collides with the door, sheet or cell; stop + magnetic catch aligned; knob on a flat boss, clear of the sheet; assembly shows door, `ref_plexi`, `ref_kallax_cell` | `test_r13_*` + render |
| R14 | All dimensions are `Params` fields | review |

## Assumptions (until the open questions in #1 are answered)
- **A1** Bed 250 × 210 × 220 (Prusa MK4 class), 0.4 mm nozzle, PLA, 0.2 mm layers → 2×2 split (the 332 mm door does not fit even diagonally). With a ≥ 340 mm bed the split could be dropped (`split_y`, quadrants).
- **A2** Inset door, flush with the cell front; 2 mm side gap; 3 mm pivot plates with 1 mm collars (0.5 mm top/bottom when centred).
- **A3** Hinge: pivot pins on printed plates screwed (or taped) to the cell top/bottom boards, left side; free-side stop plate with a Ø6×3 magnet catch; Ø11 octagonal finial knob on a flat boss on the right stile. KALLAX boards are not drilled.
- **A4** 3 mm opal acrylic, cut to 307 × 302 mm. The pocket is 0.4 mm deeper than the sheet (§6); add a strip of felt / foam tape if it rattles.
- **A5** Composition: 2 lancets × 2 sub-lancets, 8-spoke rose, arch radius 0.85 × span (slightly blunter than equilateral so the lights keep ≈63 mm of straight jamb in a near-square door; equilateral (1.0) would leave only ≈35 mm).
- **A6** Parts are glued (CA / epoxy) along the seams; the back frame and the acrylic stiffen the glued front. The vertical seam splits the rose hub and the top/bottom petal tips (glue faces only).

## Open questions
See issue #1 (bed size, hinge style & side, sheet thickness, colour, depth, lancet / spoke count, split acceptable, gap, references).
