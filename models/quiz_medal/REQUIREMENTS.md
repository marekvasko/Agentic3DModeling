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
| Levels above the bed | field 3.0 · letters / laurels / wording / helix back strand and rungs 4.0 · helix front strand and its dot 4.4 · rim 4.6 mm |
| Parts | `medal`: one version, with the flat rim (user's choice; the grooved-rim variant was removed) |
| Rim | one plain flat band 4.0 mm wide, 1.6 mm above the field; the field is Ø 82 mm |
| Monogram | drawn from curves (user): lines where a letter is straight, circle arcs for the J's hook, B-splines for everything else; control points measured on the reference image (`GLYPH_*` in `model.py`), 38.6 mm high. Built in drawing order: (1) the whole J and the whole F, (2) the helix strands, (3) helix_gap of padding around strands and dots cut out of the letters, (4) the windows between the strands cut out and even rungs laid in. `monogram_trace.json` (the traced image) is now only the tests' reference. See `docs/trace.png`, `docs/detail.png` |
| Helix | each strand part is one spline centre line with one spline per side and a width that tapers smoothly. **Front strand**: one piece over everything, 0.4 mm higher; a wedge at the bottom whose point lies just past the J's hook, so its padding cuts straight through the hook; at the top it ends at its dot. **Back strand**: two parts that line up with the letters (lower: from its dot to the gap between the stems; upper: from that gap up under the front strand), joined only by a straight band up the gap between the J's and the F's stem, where nothing is raised and the rungs end. A strand that ends at a dot is cut concentrically with it, 0.6 mm away, so the dot reads as its cross-section (user). **Rungs**: 1.0 mm high, 2.0 mm pitch, across the whole window, cut by the strands' padding and, in the lower window, by the J's hook (arcs concentric with the hook) |
| Wording | "QUIZ" 6.6 mm and "WINNER" 7.0 mm capitals, TeX Gyre Heros Bold |
| Star row | "— 20 ★ 26 —": star Ø 5.4, year halves 5.6 mm high, rules 5 × 1 mm |
| Laurels | per side a stem arc with 5 outer + 5 inner leaves (alternating) and a tip leaf, 8.8 × 3.0 mm; right = mirror of left. Leaves are flat: the vein grooves that were tried were removed (user: they would look bad in print) |
| Edge | a **double helix around the outside wall** (user): two V-grooves, 0.8 mm wide and 0.4 mm deep, that wind around each other all the way round without a gap: 24 twists of 15° (11.8 mm of edge) each, swinging ± 1.1 mm about the middle of the wall. Each strand follows a cosine wrapped onto the cylinder; the grooves are smooth B-spline surfaces. With `hang = "lug"` the lug's stretch stays plain (22 twists). `edge_style = "plain"` turns it off. See `docs/edges.png` |
| Back | engraved 0.4 mm into the bed side, in the centre: the outline of a heart (44 × 40 mm, line 0.8 mm) and inside it **NCBR**, a **+**, **CEITEC**, one below the other (capitals 4.2 mm, TeX Gyre Heros Bold). Cut mirrored, so it reads when the medal is turned over. See `docs/back.png` |
| Hang point | (user) **outside** the medal, for the user's external hanger: a tab on top, 27 mm wide, with a 21 × 4 mm slot for the user's **20 mm ribbon** (#45), 3 mm wall (`hang = "lug"`, default). The inset arced slot that was tried is `hang = "slot"`; `"none"` gives a plain disc. The edge helix leaves the lug's stretch plain |
| Print | face up, back on the bed, no supports; 22 cm³ ≈ 28 g PLA |

![preview](docs/preview.png)
![detail](docs/detail.png)
![laurel](docs/laurel.png)
![front elevation](docs/front_elevation.png)
![back](docs/back.png)
![edge styles](docs/edges.png)
![trace over the reference](docs/trace.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Coaster-sized: Ø 90 mm by default (80–110), diameter configurable; the artwork scales with the field and stays inside it; a plain disc without hang point is possible | `test_r1_*` |
| R2 | Thickness of the inner part (field) configurable, default 3.0 mm; the plate is solid | `test_r2_field_thickness_is_configurable` |
| R3 | One version with a **flat rim**: a single plain band all around, no groove (user chose it over the grooved rim) | `test_r3_flat_rim` |
| R4 | JF monogram after the reference, from curves (user): whole J and F (lines only where straight, arcs, splines); strands as spline ribbons; front strand one piece, 0.4 mm higher, cuts through the J's hook; back strand two parts lined up with the letters and a straight link band in the gap between the stems; concave strand ends around the dots; padding of helix_gap around strands and dots; rungs even, cleanly cut; the J's hook shows in the lower window; visible result within IoU 0.90 (letters) / 0.75 (front) / 0.80 (back) of the traced image | `test_r4_*`, `docs/trace.png` |
| R5 | Wording "QUIZ" over "WINNER", capitals ≥ 5 mm, centred, each on its baseline | `test_r5_wording` |
| R6 | Five-pointed star, centred; the year "2026" as "20" left and "26" right of it, a rule on each side; the year is a parameter | `test_r6_*` |
| R7 | Laurel left and right, mirror images, 11 leaves each; leaves flat at relief height, no groove | `test_r7_*` |
| R8 | Layout: every motif ≥ 1.0 mm inside the rim; motifs ≥ 0.8 mm apart (so they do not fuse in print); every sketch face looks up | `test_r8_*` |
| R9 | Hang point outside the medal (user, for an external hanger): lug on top with a slot right through, clear of the disc, 1 mm wider than the 20 mm ribbon (#45); the inset arced slot stays selectable (round ends, follows the rim, edges rounded both sides, clear of the artwork) | `test_r9_*` |
| R10 | Printability: each part one valid watertight solid, flat back on Z = 0, fits the Ender 3 S1 (≤ 215 mm); no supports (only the back, the 45° bed chamfer and the narrow ceilings of the back engraving look down); field ≥ 2 mm, relief ≥ 0.6 mm high; no feature narrower than 0.8 mm, checked at Ø 90 and Ø 85 with 0.04 mm raster slack. **Exception, justified:** the monogram follows the image, whose serifs and strand ends taper to points; those tips may be under 0.8 mm for their last 4 mm (6 of them at Ø 90). The printer blunts them | `test_r10_*`, `test_thin_spots_finds_thin_features` |
| R16 | Edge (user; replaces the reeded / twisted / wavy trial): a double helix projected onto the outside wall as V-grooves, twisting all around with no gap (checked every 5°; with a lug, all but the lug's stretch); two strands that are apart, cross, and are apart again swapped; groove depth and V section as stated all around, also right beside the joints of two twists; solid wall between the strands; grooves stay between the edge chamfers (the swing shrinks on a thinner medal); smooth curve, not a polyline (B-spline faces); 45° V, prints without support; plain edge selectable | `test_r16_*`, `docs/edges.png` |
| R15 | Back (user): a small heart, inset into the surface the medal is printed on, holding the two institutions' short names below each other with a plus between them: NCBR + CEITEC. Heart outline with notch and point; three centred rows, clear of the line and of each other; ≤ half the diameter; mirrored in the part, 0.4 mm deep and no deeper; grooves ≥ 0.7 mm wide (do not close on the first layer) and all narrow lines (bridged without support) | `test_r15_*` |
| R11 | 2D deliverables `front` and `back` (DXF/SVG/PNG, 1:1): `front` is exactly what stands above the field in the 3D part | `test_r11_front_elevation_is_the_relief` |
| R17 | The monogram as its own sketch (user: to import into other models): `monogram` (all of it) and `monogram_raised` (the higher front strand), centred on the letters, the same as on the medal; scalable by `monogram_h` (`monogram(Params(...))` from code); survives a DXF export / import | `test_r17_monogram_sketch` |
| R12 | All dimensions are `Params` fields; every artwork length scales with the field | `test_r1_every_artwork_length_scales` + review |
| R13 | Looks like the reference: proportions and position of monogram, laurels, wording, star row; helix reads as a DNA strand | render only: `docs/preview.png`, `docs/detail.png` — a likeness to a raster image cannot be asserted |
| R14 | Relief legible on the real print (layer lines, stringing between letters), ribbon fits | **print only** |

## Assumptions
- **A1 Size.** "Coaster size … at least a few centimetre" is read as the diameter: 90 mm
  (drink coasters are 90–100 mm). Total thickness 4.6 mm. `diameter`, `field_thickness`.
- **A2 Rim.** The first draft had two rims (grooved and flat); the user kept the flat
  one, so there is one part and no `rim_style`.
- **A3 Year** sits in the star row, split around the star ("20 ★ 26"), where the
  reference has two rules; shorter rules are kept outside the digits. `year`, `bar_len`.
- **A4 Hang point.** The lug on top is the default again: the user has an external
  hanger with a 20 mm ribbon (#45). Its slot is 21 × 4 mm (`ribbon_w` + 0.5 mm per side,
  `loop_slot_w`, `loop_slot_h`); `Params` refuses less than 0.3 mm per side. The inset
  arced slot that was tried in between stays as `hang = "slot"`.
- **A5 Monogram.** First traced from the raster reference by a script (at the user's
  request), then, also at the user's request, rebuilt from curves: the control points
  of lines, arcs and splines were measured on that trace. Departures from the image the
  user asked for: the back strand as two parts plus a straight link, concave strand ends
  at the dots, one dot per strand end, the front strand cutting through the J's hook, even
  rungs. Leaves have no vein (tried and removed).
- **A6 Font.** The reference's lettering is a bold geometric sans; TeX Gyre Heros Bold
  (GUST Font License, free to redistribute) is committed in `fonts/`, because the model
  registry image has no system fonts. It is a data file, not a package dependency.
- **A7 Back.** The back lies on the bed and carries the engraved heart (R15). Heart as
  an outline, not a sunken area, so only narrow grooves have to be bridged. Size and
  position (centre of the back) are assumptions: `heart_w`, `heart_h`, `back_y`.
- **A8 PLA**, 0.4 mm nozzle, 0.2 mm layers.
- **A9 Smallest size.** The artwork scales with the medal; checked down to Ø 85 mm. Below
  that the rungs and year digits drop under 0.8 mm (0.4 mm nozzle).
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
- The hang slot's back edge is rounded like its front edge, as asked. On the bed side
  that is an overhang of 0.8 mm that starts flat: the first two or three layers there
  will sag a little. A 45° chamfer would print cleaner; `hang_slot_fillet` sets the size.
- OCCT's point-in-solid test gives a wrong answer for an occasional single point beside
  the edge grooves (2 of 576 probes). The tests therefore vote over three points, and the
  check that the helix runs all around looks at the mesh: groove-bottom points in every
  5° of the edge, on both strands, all within 0.03 mm of the intended curve.
- The edge helix was asked for as a curve swept by a profile. It is built from the same
  parametric curve, but as a **loft** through the V's cross-sections at 13 exact
  positions per twist, one twist of each strand repeated around: OCCT's pipe sweep
  failed on the full-length path, and twist-by-twist sweeps gave solids that made the
  cut invalid. The loft's walls are B-spline surfaces through the curve (smooth, no
  facets); between two cross-sections they deviate from the exact cosine by microns.
- The edge grooves are 0.4 mm deep on a vertical wall: at 0.2 mm layers the V is four
  layers high. They show as two fine wavy lines; `edge_groove_w` / `edge_groove_depth`
  (kept at 2 : 1 for the 45° sides) and a thicker medal (`field_thickness`) make them
  bolder. Part of R14.
- The back engraving is on the first two layers: too much first-layer squish
  (elephant foot) narrows the 0.8 mm grooves. Use the slicer's elephant-foot
  compensation (about 0.15 mm); a textured bed hides the bridged ceilings less well
  than a smooth one. Part of R14.
- The grooves between the helix pieces and the letters are as narrow as in the image
  (0.2-0.5 mm) and will partly close up in print: the back strand then merges into the
  letters, which is how the image reads too. The front strand stays readable by its
  0.4 mm step. Part of R14.
- Face-up as a coaster, a glass narrower than the field (Ø 82) stands on the relief
  (highest point: the front strand, 0.2 mm below the rim), not on the rim.
- `Params` rejects a year that cannot be halved, a relief higher than the rim and
  chamfers larger than the rim band / field. Below about Ø 65 the lug no longer blends
  into the disc and the chamfer fails.
- `tools.render` shades by face direction, so a low relief seen from above is one flat
  colour. `drawings.py` tints by height instead (`docs/preview.png`).
