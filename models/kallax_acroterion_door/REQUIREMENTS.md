# kallax_acroterion_door — requirements

Issue: #35. A decorative cover for one empty IKEA KALLAX cell. Its front is the
**floral central akroterion of the Parthenon** as an openwork silhouette inside a
**plain frame**, glazed from behind (opal acrylic, as `kallax_gothic_door`).

**Phase 1 (this PR): sketch-first.** Only the 2D `front_elevation` exists. It is the
concept for approval (AGENTS.md §5a). The 3D part, relief profile, split, mount and grip
come after approval and must reuse this sketch.

## References
- `references/acroterion_reconstruction_acropolis_museum.jpg`: the 1990 cast reconstruction in the Acropolis Museum (CC0; source and measurements in `references/SOURCES.md`). This is a raster, so it is traced by hand into code and never imported.
- The background research (motif boards, history) is in the session notes. It is not part of the repo.

## User decisions
1. Motif: the Parthenon floral acroterion, set in a plain frame. No special frame or other ornament for now; that can be fine-tuned later.
2. **Keep the original proportions.** The motif is not stretched or re-composed to fill the square ("otherwise we are making something else").
3. The empty side margins either stay empty or get filled later, in a separate decision.

## Design summary (defaults)
| Item | Value |
|---|---|
| Door | 332 × 332 mm: KALLAX 336 × 336 (IKEA customer service), with a 2 mm gap all round, as in `kallax_gothic_door` (#7) |
| Frame | plain square border, `frame_w` = 16 mm; field 300 × 300 mm |
| Motif | 181 × 300 mm (0.603 : 1; reference 0.594 : 1), scaled uniformly by `motif_h` (default = field height). Symmetric about the vertical axis. The apex touches the top rail and the acanthus stands on the bottom rail, which joins the openwork to the frame as one piece. About 60 mm of open field remains at each side |
| Elements (bottom → top) | acanthus base (front leaf + 2 side leaves) → 2 stems → calyx cups → per side: outer volute, mid tendril spiral, small inner volute, and a stem crossing the axis → sheath leaves closing into the heart-shaped loop → 2 half-palmettes of 9 double-curved flame petals; the innermost pair forms the pointed arch |
| Construction | strokes (variable-width bands along Bezier / Catmull-Rom / log-spiral centre-lines) in the right half, then mirrored. The crown is a fan of overlapping petals, cut apart by slits ≥ `min_slit` (3 mm) |

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Door envelope = KALLAX cell 336 × 336 minus a 2 mm gap per side → 332 × 332 mm | `test_r1_door_envelope` |
| R2 | Plain frame: an unbroken square border of `frame_w` on all four sides, with nothing else on it | `test_r2_plain_frame` |
| R3 | Motif keeps the original proportions: width : height = 0.594 ± 0.02 (measured on the reference). The height is `motif_h` (default: the field), and the motif is scaled uniformly | `test_r3_original_proportions`, `test_r3_uniform_scale` |
| R4 | Symmetric about the vertical axis | `test_r4_symmetric` |
| R5 | Openwork and frame are one connected piece (the motif touches both rails) | `test_r5_one_piece` |
| R6 | Minimum material width ≥ 3 mm everywhere (spiral ends 3.5 mm; printable / cuttable) | `test_r6_min_feature_width` |
| R7 | Slits between petals are ≥ `min_slit` (3 mm) wide and round-ended, so the gaps read as gaps and can be printed / glazed | `test_r7_slits_by_construction` (the slit profile) + render |
| R8 | Reads as the Parthenon akroterion (acanthus, crossing stems, volutes, heart loop, flame palmette) | render only: `docs/front_elevation.png` (with the outline over the reference) |
| R9 | Sketch-first: `sketches()` exports `front_elevation`; no printed parts before approval | `test_r9_sketch_first` |
| R10 | All dimensions are `Params` fields (motif coordinates in mm for a 300 mm motif) | review |

## Assumptions
- **A1** The door envelope and the 16 mm frame follow `kallax_gothic_door`, so the two doors look alike side by side and can later share its mount (hidden ledges + magnets) and opal acrylic backing.
- **A2** Where the cast reconstruction is uncertain (the outer contour of the palmette, Mark 1977), the outline follows the 1990 cast in the photo.
- **A3** Detail that only exists in relief (petal ribs, stem fluting, acanthus veins) is left out of the 2D outline. It belongs to the 3D relief profile of phase 2.

## Open questions
- [ ] Approve the front elevation (`docs/front_elevation.png`).
- [ ] Phase 2: the relief profile of the openwork (flat, or moulded like the gothic bars), and whether to reuse the gothic door's mount, split and grip. A grip is needed, since a lift-off door has nothing else to pull on.
- [ ] Later: whether to fill the side margins, and with what.
