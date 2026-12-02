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
| Envelope | Ø 90 mm disc, 4.6 mm thick; nothing sticks out (98 mm high with `hang = "lug"`) |
| Levels above the bed | field 3.0 · letters / laurels / wording / helix back strand and rungs 4.0 · helix front strand and its dot 4.4 · rim 4.6 mm |
| Parts | `medal`: one version, with the flat rim (user's choice; the grooved-rim variant was removed) |
| Rim | one plain flat band 4.0 mm wide, 1.6 mm above the field; the field is Ø 82 mm |
| Monogram | letters and strands traced from the reference image by `trace_reference.py` (brightness threshold → outline of every raised region, ≤ 0.04 mm from the image's contour) into `monogram_trace.json`: J (bar and stem), its hook, F (stem, foot, middle arm), F top arm; 38.6 mm high. Where the J shows between the strands in the lower lobe (the threshold missed it), the hook is continued along its own two arcs: two circles fitted to the traced hook. See `docs/trace.png` |
| Helix | strands as in the image: the **front strand** is one piece and passes over the rest; it stands 0.4 mm above everything else in the monogram. The **back strand** is two pieces, level with the top of J and F; it stops at the letters and does not cross the strip between their stems. **Rungs are parametric** (user): one bar 1.0 mm high, an even row at 2.0 mm pitch, cut to the two windows between the strands, so their ends follow the strands' curves at a 0.36 mm groove, and 0.5 mm from the J that shows in the lower lobe. **Keep-out** (user): the rungs end as if the back strand ran on between its two pieces, so they stay a strand's width away from the F and the strip between the letters is open. One dot beyond the top end of the front strand and one beyond the lower end of the back strand (the strand's cross-section); the image's other five dots are dropped (user) |
| Wording | "QUIZ" 6.6 mm and "WINNER" 7.0 mm capitals, TeX Gyre Heros Bold |
| Star row | "— 20 ★ 26 —": star Ø 5.4, year halves 5.6 mm high, rules 5 × 1 mm |
| Laurels | per side a stem arc with 5 outer + 5 inner leaves (alternating) and a tip leaf, 8.8 × 3.0 mm; right = mirror of left. Leaves are flat: the vein grooves that were tried were removed (user: they would look bad in print) |
| Edge | a **double helix around the outside wall** (user): two V-grooves, 0.8 mm wide and 0.4 mm deep, that wind around each other all the way round without a gap: 24 twists of 15° (11.8 mm of edge) each, swinging ± 1.1 mm about the middle of the wall. Each strand follows a cosine wrapped onto the cylinder; the grooves are smooth B-spline surfaces. With `hang = "lug"` the lug's stretch stays plain (22 twists). `edge_style = "plain"` turns it off. See `docs/edges.png` |
| Back | engraved 0.4 mm into the bed side, in the centre: the outline of a heart (44 × 40 mm, line 0.8 mm) and inside it **NCBR**, a **+**, **CEITEC**, one below the other (capitals 4.2 mm, TeX Gyre Heros Bold). Cut mirrored, so it reads when the medal is turned over. See `docs/back.png` |
| Hang point | (user) inset into the medal: an **arced slot** through the field just under the rim at the top, 3.5 mm wide, 18 mm long, round ends, 1 mm of field between it and the rim; its edges rounded R 0.8 on the face and on the back. `hang = "lug"` gives the earlier tab on top (22 mm wide, slot 16 × 4 mm), `"none"` a plain disc |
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
| R4 | JF monogram with the DNA helix as in the reference image (user: trace it): traced regions J, hook, F, F arm, front strand, two back-strand pieces, none overlapping; the front strand is one piece and 0.4 mm higher than letters and back strand; the back strand is in two pieces with nothing in the middle; one dot per strand end; **rungs even** (one height, one pitch, cut to the windows between the strands); the **J's own shape shows through the lower lobe** (hook continued on its arcs); **keep-out strip** between rungs and F; all below the rim | `test_r4_*`, `docs/trace.png` |
| R5 | Wording "QUIZ" over "WINNER", capitals ≥ 5 mm, centred, each on its baseline | `test_r5_wording` |
| R6 | Five-pointed star, centred; the year "2026" as "20" left and "26" right of it, a rule on each side; the year is a parameter | `test_r6_*` |
| R7 | Laurel left and right, mirror images, 11 leaves each; leaves flat at relief height, no groove | `test_r7_*` |
| R8 | Layout: every motif ≥ 1.0 mm inside the rim; motifs ≥ 0.8 mm apart (so they do not fuse in print); every sketch face looks up | `test_r8_*` |
| R9 | Hang point inset into the medal (user): an arced hole with round ends that follows the rim, centred at the top, through the whole plate, inside the field, ≥ 1.5 mm from the artwork, its edges rounded on both sides; nothing sticks out of the Ø 90. The lug stays selectable | `test_r9_*` |
| R10 | Printability: each part one valid watertight solid, flat back on Z = 0, fits the Ender 3 S1 (≤ 215 mm); no supports (only the back, the 45° bed chamfer and the narrow ceilings of the back engraving look down); field ≥ 2 mm, relief ≥ 0.6 mm high; no feature narrower than 0.8 mm, checked at Ø 90 and Ø 85 with 0.04 mm raster slack. **Exception, justified:** the monogram follows the image, whose serifs and strand ends taper to points; those tips may be under 0.8 mm for their last 3.5 mm (6 of them at Ø 90). The printer blunts them | `test_r10_*`, `test_thin_spots_finds_thin_features` |
| R16 | Edge (user; replaces the reeded / twisted / wavy trial): a double helix projected onto the outside wall as V-grooves, twisting all around with no gap (checked every 5°; with a lug, all but the lug's stretch); two strands that are apart, cross, and are apart again swapped; groove depth and V section as stated all around, also right beside the joints of two twists; solid wall between the strands; grooves stay between the edge chamfers (the swing shrinks on a thinner medal); smooth curve, not a polyline (B-spline faces); 45° V, prints without support; plain edge selectable | `test_r16_*`, `docs/edges.png` |
| R15 | Back (user): a small heart, inset into the surface the medal is printed on, holding the two institutions' short names below each other with a plus between them: NCBR + CEITEC. Heart outline with notch and point; three centred rows, clear of the line and of each other; ≤ half the diameter; mirrored in the part, 0.4 mm deep and no deeper; grooves ≥ 0.7 mm wide (do not close on the first layer) and all narrow lines (bridged without support) | `test_r15_*` |
| R11 | 2D deliverable `front` (DXF/SVG/PNG, 1:1) is exactly what stands above the field in the 3D part | `test_r11_front_elevation_is_the_relief` |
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
- **A4 Hang point.** The reference's lug was replaced by an inset arced slot at the
  user's request ("try a version"); it is now the default, the lug is `hang = "lug"`.
  3.5 mm wide: a split ring, a cord or a thin ribbon passes; a 15 mm ribbon has to be
  folded. `hang_slot_w`, `hang_slot_len`.
- **A5 Monogram** is traced from the raster reference by a script, at the user's
  request (third message: "take the screenshot of the J and F and outline it"), instead
  of being redrawn by hand; the user approved the traced regions and chose the dots.
  This goes beyond §5a (rasters are normally only a guide for a hand-drawn concept).
  `model.py` reads only the resulting JSON. Outlines are polygons, not arcs, because
  they follow the image point by point. The rungs are not traced (the image's are
  uneven) but laid out from `helix_rung_w` / `helix_rung_pitch` inside the traced
  windows. The helix is a flat relief on two levels; the earlier rounded "tube" strands
  were dropped with the hand-built helix.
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
