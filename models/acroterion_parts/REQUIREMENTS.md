# acroterion_parts — requirements

Part of issue #35 (`kallax_acroterion_door`). The user asked to divide the acroterion
into simple parts that can be modelled easily (the lower stem before the branching,
the upper stem, the side stems...), model them alone, and stitch them together. This
model is those parts. The door loads it (`load_model("acroterion_parts")`) and stitches
the parts into its front; that step is in the door's REQUIREMENTS.

User decisions (in conversation):
- The split: lower stem, sheath, diagonal (crossing at the X), the loop's top arc,
  stalk + upper volute, outer volute, inner arm + inner volute, the small arch, calyx +
  crown (in the door), acanthus (in the door, traced, flat for now).
- The sheath is a stem-like piece, not a round one: the stem looks seamless. The parts
  stay separate; the sheath continues the lower stem into the diagonal.
- Each part is a clean parametric shape (a volute is a true spiral), its few numbers
  fitted to the measured trace.
- The parts live in a library model of their own (this one).
- Bands are rounded with a U section, as the back is flat.

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | The parts are fitted to the source: the `Params` equal `references/parts_fit.json`; the volutes are log spirals within 0.5 mm rms (2 mm max) of the measured centre lines, the bands within 3 mm; at least 90 % of every part's footprint lies on the traced silhouette (either half, mirrored) | `test_r1_params_are_the_fit`, `test_r1_the_fit_is_close`, `test_r1_footprint_inside_the_trace`; look: `docs/parts_over_photo.png`, table `docs/parts_fit.md` |
| R2 | Every part is one valid solid on a flat back (Z = 0), its crest at `top_h`; a band's section is a U: vertical sides up to `wall_h`, a half-ellipse top, the crest on the centre line | `test_r2_each_part_one_valid_body_on_a_flat_back`, `test_r2_sides_vertical_up_to_the_wall`, `test_r2_u_profile_of_the_bands` |
| R3 | Printable: every band at least 1.2 mm wide (to a volute's eye); each part prints alone as a test piece (watertight, fits the Ender 3 S1); `assembly()` mirrors the half parts | `test_r3_bands_wide_enough`, `test_r3_test_prints`, `test_r3_assembly_mirrors_the_halves` |

## Assumptions
- **A1** Each part is fitted to both halves of the trace and averaged (the right half mirrored), so it is symmetric. The trace is not: the upper volutes' eye centres differ by 3 mm between the halves, probably the photo's perspective. So the footprint test checks against the trace and its mirror image.
- **A2** The sheath piece is not fitted: in the trace this zone merges with the side stems' roots. It is the curve from the lower stem's top to the diagonal's foot that leaves and arrives in their directions, and its width goes from the stem's 15.8 mm to the diagonal's 11.7 mm. So its ends meet its neighbours' ends exactly, and the joins are seamless.
- **A3** A band has one width, the median over the middle half of its length. At its ends it runs into other elements, which inflate the measured width, and a slope fitted on the middle alone was noise. The model can taper a band.
- **A4** A volute's eye is the coil's rounded end (a dome as wide as the band), not a boss at the spiral's centre. The centre is open in the trace.
- **A5** The U section (sides 5.5 mm, crest 10 mm) is a design choice, as in the door.
- **A6** A branch starts on its parent's flank, 0.6 × the parent's half-width out, so their crests cross instead of touching: the outer volute and the inner arm on the sheath, the inner volute on the inner arm.

## Modelling notes (OCCT)
- Bands are lofted through U sections placed along the curve, not swept. OCCT's multisection sweep ignores the sections between its ends, or fails, when the width varies.
- Domes are lofted through stacked ellipses up to a tiny flat top, not revolved. A revolved surface's pole (even a plain `Sphere`) does not mesh watertight.
- Where two crests meet level (the X crossing, an eye on its band), the fuse uses a fuzzy tolerance of 0.01 mm. OCCT's exact fuse loses tangent contacts.

## Open questions
- [ ] Approve the parts against the photo (`docs/parts_over_photo.png`).
- [ ] Still to add: the bridge between the inner arms across the axis (about y −45), the small leaves at the stalks' foot, and the calyx leaves above the X.
- [ ] Stitching into the door: the parts replace the traced relief between the acanthus and the calyx.
