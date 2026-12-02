# kallax_acroterion_door — requirements

Issue: #35. A decorative cover for one empty IKEA KALLAX cell. Its front is the
**floral central akroterion of the Parthenon** as an openwork silhouette inside a
**plain frame**, glazed from behind (opal acrylic, as `kallax_gothic_door`).

**Phase 1 (this PR): sketch-first.** Only the 2D `front_elevation` exists. It is the
concept for approval (AGENTS.md §5a). The 3D part, relief profile, split, mount and grip
come after approval and must reuse this sketch.

## References
- `references/acroterion_photo.jpg`: the 1990 cast reconstruction in the Acropolis Museum (CC0).
- `references/acroterion_outline.dxf`: the silhouette **traced from that photo** by `references/trace_outline.py` (warmth mask, 1.2 mm denoise, sub-pixel contour). The model imports it. See `references/SOURCES.md`, including the noted deviation from AGENTS.md §5a, which the user asked for.

## User decisions
1. Motif: the Parthenon floral acroterion, set in a plain frame. No special frame or other ornament for now; that can be fine-tuned later.
2. **Keep the original proportions.** The motif is not stretched or re-composed to fill the square ("otherwise we are making something else").
3. The empty side margins either stay empty or get filled later, in a separate decision.
4. **Take the shape from the photo**, masked out of the image, not redrawn by hand (the first, hand-drawn crown was wrong). The bottom acanthus leaves are the hard part and will be dealt with later.

## Design summary (defaults)
| Item | Value |
|---|---|
| Door | 332 × 332 mm: KALLAX 336 × 336 (IKEA customer service), with a 2 mm gap all round, as in `kallax_gothic_door` (#7) |
| Frame | plain square border, `frame_w` = 16 mm; field 300 × 300 mm |
| Motif | the traced silhouette, 178 × 300 mm (0.594 : 1, as in the photo), scaled uniformly by `motif_h` (default = field height). The apex touches the top rail and the acanthus stands on the bottom rail, so motif and frame are one piece. About 60 mm of open field remains at each side. The motif is not mirrored: the photo's slight asymmetry stays |
| Openings | as seen through the cast: the lancet under the apex, the heart loop, the gaps between scrolls and stems, and small slots in the crown. Openings under 4 mm² are filled |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Door envelope = KALLAX cell 336 × 336 minus a 2 mm gap per side → 332 × 332 mm | `test_r1_door_envelope` |
| R2 | Plain frame: an unbroken square border of `frame_w` on all four sides, with nothing else on it | `test_r2_plain_frame` |
| R3 | Motif = the outline traced from the photo, scaled uniformly; width : height = 0.594 ± 0.02 (the photo's proportions); height `motif_h` (default: the field) | `test_r3_traced_from_the_photo`, `test_r3_original_proportions`, `test_r3_uniform_scale` |
| R5 | Openwork and frame are one connected piece (the motif touches both rails) | `test_r5_one_piece` |
| R6 | Minimum material width ≥ 1.2 mm (trace denoise). The printable target of ≥ 3 mm is an open question | `test_r6_min_feature_width` |
| R8 | Matches the reference silhouette | render: `docs/front_elevation.png`, outline over the photo |
| R9 | Sketch-first: `sketches()` exports `front_elevation`; no printed parts before approval | `test_r9_sketch_first` |
| R10 | All dimensions are `Params` fields (motif coordinates in mm for a 300 mm motif) | review |

## Assumptions
- **A1** The door envelope and the 16 mm frame follow `kallax_gothic_door`, so the two doors look alike side by side and can later share its mount (hidden ledges + magnets) and opal acrylic backing.
- **A2** The silhouette is what the camera sees (the 1990 cast, nearly frontal). Where bands overlap in depth, the crown reads as solid, and only the slots that see through to the background are openings.
- **A3** Relief detail (petal bands, stem fluting, acanthus veins) is not in the 2D outline. It belongs to the 3D relief of phase 2.

## Open questions
- [ ] Approve the front elevation (`docs/front_elevation.png`).
- [ ] Crown: keep the true silhouette (mostly solid, small slots), or open the gaps between the bands so the fan reads in backlight?
- [ ] Bottom acanthus leaves: clean up the trace (holes, ragged edges); later.
- [ ] Printability: the smallest slots and bridges are under 3 mm. Fill or widen them, or accept them for the opal glazing?
- [ ] Phase 2: relief profile and mount / split / grip (reuse the gothic door's?).
- [ ] Later: fill the side margins, or leave them open?
