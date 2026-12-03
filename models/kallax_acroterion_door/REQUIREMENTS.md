# kallax_acroterion_door — requirements

Issue: #35. A decorative cover for one empty IKEA KALLAX cell. Its front is the
**floral central akroterion of the Parthenon** as an openwork silhouette inside a
**plain frame**, glazed from behind (opal acrylic, as `kallax_gothic_door`).

**Phase 1** was sketch-first: the 2D `front_elevation`, traced from the photo.
**Phase 2 (now):** the 3D door built from that sketch. The motif is a flat relief with
vertical walls, except the crown, which is carved by a measured rule (R15). The door is
split into four pinned pieces and hangs on the gothic door's mount, with the acrylic
glued to its back. **Next:** the rest of the carved relief.

## References
- `references/acroterion_photo.jpg`: the 1990 cast reconstruction in the Acropolis Museum (CC0).
- `references/acroterion_outline.dxf`: the silhouette **traced from that photo** by `references/trace_outline.py` (warmth mask, 0.5 mm denoise, sub-pixel contour). The model imports it. See `references/SOURCES.md`, including the noted deviation from AGENTS.md §5a, which the user asked for.

## User decisions
1. Motif: the Parthenon floral acroterion, set in a plain frame. No special frame or other ornament for now; that can be fine-tuned later.
2. **Keep the original proportions.** The motif is not stretched or re-composed to fill the square ("otherwise we are making something else").
3. The empty side margins either stay empty or get filled later, in a separate decision.
4. **Take the shape from the photo**, masked out of the image, not redrawn by hand (the first, hand-drawn crown was wrong). The bottom acanthus leaves are the hard part and will be dealt with later.
5. The crown keeps the openings the image shows ("there are holes on top and clear relief"). The 3D crown may be guessed from other views; the user collected side, oblique and from-below photos (`references/views/`, local only).
6. Go ahead with the 3D model before the repository is available; the push and PR come later.
7. **The crown follows a rule, with measured proportions:** per half, 7 ribs and 6 ridges between them, with a hole above each ridge. The proportions are measured in the photo and kept as a reference layout (`docs/crown_layout.md`), so fine-tuning starts from known numbers instead of trial and error.

## Design summary (defaults)
| Item | Value |
|---|---|
| Door | 332 × 332 mm: KALLAX 336 × 336 (IKEA customer service), with a 2 mm gap all round, as in `kallax_gothic_door` (#7) |
| Frame | plain square border, `frame_w` = 16 mm; field 300 × 300 mm |
| Motif | the traced silhouette, 180 × 303 mm (0.594 : 1, as in the photo), scaled uniformly by `motif_h` (default = field height + `apex_overlap` 3 mm). The acanthus stands on the bottom rail; the apex runs 3 mm into the top rail and is clipped there, so it joins the rail along about 21 mm. About 60 mm of open field remains at each side. The motif is not mirrored: the photo's slight asymmetry stays |
| Openings | as seen through the cast: the lancet under the apex, the heart loop, the gaps between scrolls and stems, and the slots in the crown. Openings under 4 mm² are filled |
| 3D | back flat on Z = 0. Frame `frame_h` 14 mm with a 3 mm front chamfer and a 45° inner chamfer. Motif `relief_h` 10 mm, flat top, vertical walls |
| Crown | per half 7 ribs (tops `rib_h` 11 mm, shoulders 1.5 mm below), 6 ridges (crest about 8.4 mm) between grooves down to `crown_floor_h` 6 mm, 6 holes through, and a rim (`rim_h` 12.5 mm) outside the ellipse through the hole tops. Layout as measured: `docs/crown_layout.md` |
| Split | four quarters at x = 0 and y = `split_y` (−12 mm). The horizontal seam crosses only the two stems and the two tendrils. Ø3 pins in the frame, 1.75 mm filament pins in the four motif bars |
| Mount | `kallax_gothic_door`'s hidden-ledge holders and magnets, reused through `load_model` |
| Grip | finger hole: the acrylic is cut out behind the heart loop, inset 1 mm |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Door envelope = KALLAX cell 336 × 336 minus a 2 mm gap per side → 332 × 332 mm | `test_r1_door_envelope` |
| R2 | Plain frame: an unbroken square border of `frame_w` on all four sides, with nothing else on it | `test_r2_plain_frame` |
| R3 | Motif = the outline traced from the photo, scaled uniformly; width : height = 0.594 ± 0.02 (the photo's proportions); height `motif_h` (default: the field) | `test_r3_traced_from_the_photo`, `test_r3_original_proportions`, `test_r3_uniform_scale` |
| R5 | Openwork and frame are one connected piece: the acanthus stands on the bottom rail and the apex joins the top rail on both sides of the x = 0 seam | `test_r5_one_piece` |
| R6 | Minimum material width ≥ 0.5 mm (trace denoise). The printable target is an open question | `test_r6_min_feature_width` |
| R8 | Matches the reference silhouette | render: `docs/front_elevation.png`, outline over the photo |
| R9 | `sketches()` exports `front_elevation` and the acrylic `plexi_sheet` | `test_r9_sketches` |
| R10 | All dimensions are `Params` fields (motif coordinates in mm for a 300 mm motif) | review |
| R11 | The 3D front is the approved sketch: its section below the relief top and the crown's groove floor equals `front_elevation`; above the crown's rim only the frame remains; every opening is open through; heights in order (groove floor < shoulders < ribs < rim < frame); cutter overshoot does not change the solid | `test_r11_3d_front_is_the_sketch_extruded`, `test_r11_relief_heights`, `test_r11_lights_face_up`, `test_r11_heights_in_order`, `test_r11_overshoot_does_not_change_the_solid` |
| R12 | Four pieces tile the front; each is one body; every bar on the horizontal seam and both stiles are pinned | `test_r12_segments_tile_the_door`, `test_r12_every_bar_cut_by_the_seam_is_pinned` |
| R13 | Every printed part is one valid, watertight solid lying on Z = 0 and fits the Ender 3 S1 with a 5 mm margin (≤ 215 mm) | `test_r13_expected_parts`, `test_r13_every_part_printable` |
| R15 | Crown by the user's rule, with the measured proportions: per half 7 ribs, 6 ridges between them (lower than the ribs, a groove on each side), and a hole above each ridge, open through; holes and ridges on the measured hole lines, which bend as the photo's bands do; holes as measured (tip, widest width, top); at least `rim_min` 1.2 mm of material between every hole and the crown's edge, so none breaks through it (a hole is shortened, by less than 1 mm, where the trace comes closer); the rim stands above the ribs; the `Params` equal `crown_layout.json` | `test_r15_params_are_the_measured_layout`, `test_r15_hole_lines_follow_the_measured_curve`, `test_r15_seven_ribs_per_half`, `test_r15_six_ridges_with_a_hole_above`, `test_r15_hole_shape`, `test_r15_the_rim_covers_every_hole`, `test_r15_rim_stands_above_the_ribs`; look against the photo: `docs/crown.png` |
| R14 | The door carries the gothic door's mount; the acrylic has a finger hole (≥ 18 mm) lying inside the heart loop | `test_r14_mount_parts_and_pockets`, `test_r14_plexi_sheet_and_finger_hole`; the mount itself is tested in `kallax_gothic_door` |

## Assumptions
- **A1** The door envelope and the 16 mm frame follow `kallax_gothic_door`, so the two doors look alike side by side and can later share its mount (hidden ledges + magnets) and opal acrylic backing.
- **A2** The silhouette is what the camera sees (the 1990 cast, nearly frontal). Where bands overlap in depth, the crown reads as solid, and only the slots that see through to the background are openings.
- **A3** Relief detail (petal bands, stem fluting, acanthus veins) is not in the 2D outline. It is the next step, added as features on top of the flat relief.
- **A4** The motif walls are vertical. OCCT cannot offset the traced polyline (its 2D offset fails at the cusps), so a draft or a rounded edge cannot be grown from the outline itself.
- **A5** Grip: a finger hole in the acrylic behind the heart loop, instead of the gothic door's rose boss (there is no rose here).
- **A6** Crown, read from the photo:
  - The ribs radiate from one fan centre per half, mirrored. The fan centre is where the bands' root tangents meet.
  - Each hole line follows the bands' bend: it is the curve along the direction of the traced bands (both halves averaged) through the hole's centre, from the calyx to the hole top. The ridge and its grooves lie on the same curve, so the ribs between them bend with it.
  - The rim's inner edge is the ellipse through the hole tops (2.0 mm inside the crown ellipse at the sides, 3.5 mm at the top), but each hole ends at its own measured top: the traced outline wanders ±3 mm about any ellipse, so holes ended by the ellipse would break through the edge. Where the trace comes within 1.2 mm of a mirrored hole, that hole is shortened (4 of 12, by 0.2–0.7 mm), so the two halves differ slightly, as the trace does.
  - Hole 4 was found only in the left half of the photo; the right half's band there was read as one.
  - Heights, groove width (0.8 mm), flank angles (25°, 60° shoulders) and the 1.5 mm ridge offset are design choices, not measurements.

## Open questions
- [ ] Approve the front elevation (`docs/front_elevation.png`) and the 3D base (`docs/front_pieces_iso.png`).
- [ ] Approve the crown (`docs/crown.png` beside the photo; layout `docs/crown_layout.md`). The ribs' rounding is approximated by 60° shoulders (OCCT cannot fillet the rib tops here). Are the depths right (ribs 11, ridges about 8.4, groove floor 6, rim 12.5 mm)?
- [ ] Rest of the carved relief: channelled scrolls with raised rims, fluted stems, veined acanthus. Modelled from the collected views.
- [ ] Bottom acanthus leaves: clean up the trace (holes, ragged edges). A frontal photo on a plain background with a known licence would fix most of it.
- [ ] Printability: the smallest slots and bridges are under 3 mm. Fill or widen them, or accept them for the opal glazing?
- [ ] Later: fill the side margins, or leave them open?
