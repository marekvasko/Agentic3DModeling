# quiz_medal — requirements

Issue: #32. Reference: `references/medal_reference.jpg` (the user's concept image, a
raster: it is traced into the front elevation, never imported, AGENTS.md §5a).

**User request (summary):** a medal for the winner of a quiz contest that looks like the
reference. "JF needs to be there, quiz winner also needs to be there, star also, and the
leaves as well", plus the year 2026. Coaster-sized, size configurable, thickness of the
inner part configurable. Closely follow the icon and the wording. Two variants of the
outline style (with an inlay / groove, or flat all around).

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | Ø 90 mm disc, 98 mm high with the ribbon lug, 4.6 mm thick |
| Levels above the bed | field 3.0 · bead / letters / laurels / wording / helix back strand and rungs 4.0 · helix front strand and dots 4.4 · rim band 4.6 mm |
| Parts | `medal_grooved`, `medal_flat`: the same medal with the two rim styles |
| Rim, grooved | band 2.2 mm, groove 0.8 mm (open down to the field), bead 1.0 mm wide and 1.0 mm high |
| Rim, flat | one plain band 4.0 mm wide; the field is the same Ø 82 mm in both |
| Monogram | J (bar, stem, crescent hook) and F (serif foot, two arms), traced from the reference, 36.9 mm high; the helix goes through both |
| Helix | two strands Ø 1.6 mm (one sine period: two lobes) with tops rounded R 0.5 so they read as tubes. The **front strand** (left of the lower lobe, right of the upper one, on top at the crossing) stands 0.4 mm above everything, with a 0.5 mm channel in the letters around it. The **back strand** is level with the top of J and F and takes their place where it meets them. Rungs 1.0 mm at 2.1 mm pitch, level with the back strand. Three Ø 2.2 dots at each end, rounded like the strands (cut ends of the tube) |
| Wording | "QUIZ" 6.6 mm and "WINNER" 7.0 mm capitals, TeX Gyre Heros Bold |
| Star row | "— 20 ★ 26 —": star Ø 5.4, year halves 5.6 mm high, rules 5 × 1 mm |
| Laurels | per side a stem arc with 5 outer + 5 inner leaves (alternating) and a tip leaf, 8.8 × 3.0 mm; right = mirror of left |
| Ribbon loop | lug 22 mm wide, slot 16 × 4 mm, 3 mm wall; `loop=False` gives a plain disc |
| Print | face up, back on the bed, no supports; 22 cm³ ≈ 28 g PLA |

![preview](docs/preview.png)
![detail](docs/detail.png)
![front elevation](docs/front_elevation.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Coaster-sized: Ø 90 mm by default (80–110), diameter configurable; the artwork scales with the field and stays inside it; a plain disc without loop is possible | `test_r1_*` |
| R2 | Thickness of the inner part (field) configurable, default 3.0 mm; the plate is solid | `test_r2_field_thickness_is_configurable` |
| R3 | Two rim styles: **grooved** (raised band, groove down to the field, lower thin bead) and **flat** (one plain band); same field radius and identical artwork in both | `test_r3_*` |
| R4 | JF monogram: J and F as four pieces cut only by the helix; DNA helix (two strands, ≥ 10 rung gaps, 2 × 3 dots) going through them (user, 2nd message): the front strand passes over the back strand and stands 0.4 mm above the letters, with a 0.5 mm channel around it; the back strand is level with the top of J and F, no gap; strands and dots have a round (tube) cross-section; all below the rim | `test_r4_*` |
| R5 | Wording "QUIZ" over "WINNER", capitals ≥ 5 mm, centred, each on its baseline | `test_r5_wording` |
| R6 | Five-pointed star, centred; the year "2026" as "20" left and "26" right of it, a rule on each side; the year is a parameter | `test_r6_*` |
| R7 | Laurel left and right, mirror images, 11 leaves each | `test_r7_laurels` |
| R8 | Layout: every motif ≥ 1.0 mm inside the rim; motifs ≥ 0.8 mm apart (so they do not fuse in print); every sketch face looks up | `test_r8_*` |
| R9 | Ribbon loop: slot 16 × 4 mm right through, centred, clear of the disc, 3 mm wall | `test_r9_loop` |
| R10 | Printability: each part one valid watertight solid, flat back on Z = 0, fits the Ender 3 S1 (≤ 215 mm); no supports (only the back and the 45° bed chamfer look down); field ≥ 2 mm, relief ≥ 0.6 mm high, no feature narrower than 0.8 mm, checked at Ø 90 and Ø 80 with 0.04 mm raster slack | `test_r10_*`, `test_thin_spots_finds_thin_features` |
| R11 | 2D deliverables `front_grooved` / `front_flat` (DXF/SVG/PNG, 1:1) are exactly what stands above the field in the 3D parts | `test_r11_front_elevation_is_the_relief` |
| R12 | All dimensions are `Params` fields; every artwork length scales with the field | `test_r1_every_artwork_length_scales` + review |
| R13 | Looks like the reference: proportions and position of monogram, laurels, wording, star row; helix reads as a DNA strand | render only: `docs/preview.png`, `docs/detail.png` — a likeness to a raster image cannot be asserted |
| R14 | Relief legible on the real print (layer lines, stringing between letters), ribbon fits | **print only** |

## Assumptions
- **A1 Size.** "Coaster size … at least a few centimetre" is read as the diameter: 90 mm
  (drink coasters are 90–100 mm). Total thickness 4.6 mm. `diameter`, `field_thickness`.
- **A2 Outline style = rim style.** "Something that has some inlay … or just flat all
  around, or grooved" is read as two rims: grooved (the reference's band + inlaid groove
  + bead) and flat. `rim_style`; `build()` returns both.
- **A3 Year** sits in the star row, split around the star ("20 ★ 26"), where the
  reference has two rules; shorter rules are kept outside the digits. `year`, `bar_len`.
- **A4 Ribbon loop** as in the reference; sized for a 15 mm ribbon. `loop`, `loop_slot_w`.
- **A5 Monogram** is traced by hand from the raster reference (`GLYPH_*` tables in
  `model.py`). It is a concept until the user approves the front elevation (§5a).
  Simplifications: the helix is a regular sine double helix (two lobes), and the leaves have no centre vein (a 0.3 mm groove
  does not print with a 0.4 mm nozzle).
- **A6 Font.** The reference's lettering is a bold geometric sans; TeX Gyre Heros Bold
  (GUST Font License, free to redistribute) is committed in `fonts/`, because the model
  registry image has no system fonts. It is a data file, not a package dependency.
- **A7 One-sided.** The back is plain and lies on the bed.
- **A8 PLA**, 0.4 mm nozzle, 0.2 mm layers.
- **A9 Smallest size.** The artwork scales with the medal; below Ø 80 mm the year digits
  and rungs drop under 0.8 mm (0.4 mm nozzle).
- **A10 Process.** The user said to go ahead and design, so the front elevation and the
  3D parts come together in one draft PR instead of waiting for sketch approval.

## Open questions
1. Does "a few centimetre" mean the diameter (assumed) or should the medal be thicker?
2. Outline style: rim (assumed), or raised vs. engraved artwork?
3. Year as "20 ★ 26" (assumed) or one "2026" elsewhere?
4. Loop or plain disc? Ribbon width?
5. Is the traced monogram close enough to the icon?

## Notes
- `tools.checks.assert_min_feature_width` reports whole faces of this artwork as thin:
  OCCT cannot offset its spline / many-arc outlines. `test_model.py` therefore runs the
  same rule (opening with a Ø 0.8 disc) on a 0.05 mm raster (`thin_spots`), with a test
  that it does find thin features.
- The 0.5 mm channel between the front strand and the letters is narrower than a
  0.4 mm nozzle resolves and may close up in print; the strand then reads by its 0.4 mm
  step alone (`helix_gap`, `helix_extra`). The R 0.5 rounding is two or three 0.2 mm
  layers: print at 0.12 mm if the tube look matters. Part of R14.
- The back strand is deliberately flush with the letters; where it borders the J's and
  the F's stem only the groove of its rounded shoulder shows it.
- "The dots are the cross section of the helix" (user) is read as: the strands are
  tubes and the dots their cut ends, so both get the same rounded top. The dots stay
  Ø 2.2 (`helix_dot_d`), a little larger than the Ø 1.6 strand, as in the reference.
- Face-up as a coaster, a glass narrower than the field (Ø 82) stands on the relief
  (highest point: the helix, 0.2 mm below the rim), not on the rim.
- `Params` rejects a year that cannot be halved, a relief higher than the rim and
  chamfers larger than the rim band / field. Below about Ø 65 the lug no longer blends
  into the disc and the chamfer fails.
- `tools.render` shades by face direction, so a low relief seen from above is one flat
  colour. `drawings.py` tints by height instead (`docs/preview.png`).
