# quiz_trophy — requirements

Issue: #37. Companion to `quiz_medal` (#32, #33): the medal is for the quiz winner, the
trophy for the organizers. No image reference: the logo is the medal's approved JF + DNA
monogram, loaded from that model (`quiz_medal.monogram()`), and the lettering uses the
medal's font (`quiz_medal.lettering()`), so the two stay alike.

**User request (summary):** a trophy for the organizers that uses the logo. A **base**
with the **logo** and **who the award goes to**; a **double helix with connecting base
pairs** twists up, **wider and wider**, and becomes a **cup with the double helix
integrated in it**. Everything parametric; **revolves** where possible;
**path-following** for the helix; the rungs **easy to print**: "a cylinder with tapered
edges, so they smoothly transition into the double helix".
**Change (user, after the first draft):** "make the double helix continue down into the
base. Make the base conical, with a flat surface where the plaque is. The helix should
go into the base the same way it goes into the cup."
**Change 2 (user):** "the thinnest part of the helix is really thin, make it a bit
thicker, keeping the overall look; for the base, don't run the cone up to the top,
instead have a flat surface around the level of the plaque's top."
**Change 3 (user):** "make the base narrower."
**Change 4 (user):** "keep the bottom foot and start the plaque right on it, not part way
up the cone; move it all down and leave a bit more space on top. Round the edge around
the flat top with a fillet, so it is smooth and has no sharp edge."
**Change 5 (user):** "make the rod 1 cm and the gap a bit bigger to match how it looks":
strands Ø 10 mm (were 6), the waist's gap 14 mm (was 10); rungs, balls and the strands'
offset from base and cup grown with them.
**Change 6 (user):** "space out the helix a bit more (strands further apart) and make the
ribs a bit thicker": waist gap 20 mm (was 14), rungs Ø 6 (were 4.5).
**Change 7 (user):** "space the ribs out more": a rung every 10 mm (was 7), 4 mm clear
between them.
**Change 8 (user):** "the rungs can start lower, just above the flat top where the helix
leaves the base": two more rungs, the lowest 3.5 mm above the top.

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | Ø 112 × 233 mm, **one piece**, printed standing on its base |
| Base | a **revolve**: foot band Ø 112 × 8 mm, a ledge in to a **straight cone** (Ø 100 at the bottom, 24° from vertical), cut off by a **flat top** at 59 mm, the level of the plaque's top edge. The top's rim is **rounded all round** (R 6 mm): towards the cone in the revolve, towards the plaque by an edge fillet |
| Plaque | a flat cut into the cone's front, leaning back with the cone (24°), 8 mm deep, **starting right on the foot band** (8 mm) and running up to the base's flat top (56 mm up the face, 52 mm of it flat below the rounded rim). Bottom up: **"ORGANIZERS"** (who it goes to, `awarded_to`, capitals 5 mm), **"QUIZ 2026"** (`title`, 4.5 mm), the **JF + DNA logo** (26 mm, the medal's monogram, ≥ 2 mm above the title); all 1.0 mm proud, the logo's front strand and its dot 0.4 mm higher, as on the medal. A line too long for the plaque shrinks, down to 4 mm capitals (`min_cap_h`); a longer one is refused (about 12 capitals fit). The user keeps "ORGANIZERS" |
| Helix | two round strands, **Ø 10 mm** (user: 1 cm; 78.5 mm² each), each **one circle swept along one path** (`strand_path()`, Frenet frame); the second is the first turned 180°. The path starts in a Ø 12 ball low on the base cone, runs **up the cone 3.5 mm proud of it**, leaves it where the cone turns into the top's fillet (55 mm; the fillet falls away under it) and curves in (48 mm, a quintic: radius, slope and curvature continuous) to the **waist at 107 mm: strand centres 30 mm apart, a 20 mm gap, 40 mm across** (horizontal section 205 mm²), **widens along the stem** (15 → 18 mm radius over 50 mm) and runs **up the cup 3.5 mm proud of it** to a Ø 12 ball 7 mm under the rim. The strand turns at the stem's rate (r·dθ/dz = cot 50°) except where base or cup lean so far that it would climb flatter than 46°; there it turns just slowly enough to keep 46°. ≈ 0.48 turns from the base to the waist, 0.41 on the stem, 0.34 on the cup. At the plaque's top edge strand A is at +9° (the sides), so both strands and the bottom balls stay ≥ 5 mm clear of the plaque |
| Rungs | 9, horizontal through the axis every 10 mm (one at the waist; 4 mm clear between them), from just above the base's flat top (the lowest at 67 mm, its underside 3.5 mm above the top: `rung_base_gap` ≥ 2 mm) up to 147 mm, as in DNA: a revolved **Ø 6** rod whose ends **flare smoothly** (S-curve, tangent at both ends) to Ø 9 at the strand's centre line; the flare ends 2.5 mm outside the strand's surface on every rung, leaving ≥ 1.5 mm of straight rod on the shortest. Free spans 20–44 mm (the two lowest, where the strands spread over the base: 44 and 33 mm) |
| Cup | a **revolve**: a 26 mm neck that continues the stem's cone (same radius and slope) and opens out, then a rounded (convex) bowl up to the rim (Ø 80, slightly flared); slope continuous, at most 25° from vertical. Wall 2.8 mm (≥ 2.0 mm normal to the surface), round rim, floor 28 mm above its foot. Under it a cone (36°) from its foot down to its tip on a rung |
| Print | **PETG** (user), 0.2 mm layers, standing on the base, no supports except under the rungs if they do not bridge (R5). 419 cm³; with 15 % infill ≈ 173 g, about 14 h 44 min (slice check) |

![preview](docs/preview.png)
![plaque](docs/plaque.png)
![helix](docs/helix.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | One printable part, one valid watertight solid, standing on Z = 0; fits the Ender 3 S1: ≤ 215 mm across (brim margin), ≤ 265 mm high (Z is 270) | `test_r1_*` |
| R2 | Base: a foot band and a revolved straight cone with a flat plaque in front, leaning back with the cone and starting right on the foot band, cut off by a flat top at the plaque's top edge (the plaque runs out through it), the top's rim rounded all round by `base_top_fillet` (no sharp edge left, the fillet tangent to the cone); going up it only steps in (foot, ledge, cone, top), so it needs no support. Nothing on the part faces down steeper than 45° except the undersides of the plaque's relief (**exception, justified:** ≤ 1.4 mm ledges print as short overhangs), the rungs (R5), the bottom of the balls, and < 2 mm² of 40–42° facets where the strands cross the corner under the cup | `test_r2_*` |
| R3 | Plaque: the JF + DNA logo (exactly the medal's monogram, at `logo_h`) and two centred lines, the awardee (`awarded_to`) and a title, each on its baseline at its capital height (≥ 4 mm); everything ≥ `plaque_margin` inside the plaque's flat face (below the rim's fillet); long names shrink to fit (not below `min_cap_h`, else refused), a logo that does not fit is refused; the relief in the part is the `plaque` sketch; lettering ≥ 0.8 mm everywhere, the logo too except its tapering serif / strand tips (≤ 4.5 mm long, as on the medal) | `test_r3_*` |
| R4 | Double helix: two strands, each a round section swept along one path (round and centred on the path every 2 mm, surface not folded, mesh watertight); half a turn apart, on the helix radius at every height. It **runs up the base's cone** (strand_proud outside it, from a ball above the foot), **leaves it at the top edge** and narrows to the waist, then widens **up into the cup** (strand_proud outside its wall, to a ball below the rim): widening away from the waist both ways, radius and slope continuous at the base's edge, the waist and the cup's foot; it turns on base, stem and cup; it climbs at `helix_angle` on the stem and ≥ 90° − `max_overhang` + `climb_margin` everywhere (no support); strands and balls keep `plaque_clearance` from the plaque and never cross it. Shapes the sweep cannot follow are refused (fold guard, see Notes), the usual single changes are accepted | `test_r4_*` |
| R5 | Rungs: ≥ 6 horizontal rods through the axis, at an even pitch (one at the waist), from just above the base's top (`rung_base_gap`) wherever the strands are ≤ `rung_max_span` apart, reaching into both strands; a rod of `rung_d` that flares smoothly to `rung_flare_d` at the strands, visibly, on every rung, ending `rung_taper` outside the strand (revolved). **Exception, justified:** they are bridges of up to 44 mm (rule ≤ 10 mm; the user wants the ladder down to the base); every span ≤ `rung_max_span` (46 mm). The two lowest (44, 33 mm) may sag in PETG: a support under them is short (the lowest is 3.5 mm above the flat top) | `test_r5_*` |
| R6 | Cup: outside ≤ 45° from vertical everywhere (no support); the cone under it ≤ 45° and its tip on a rung; wall `cup_wall` thick (measured on the solid between the strands), ≥ 2.0 mm normal to the surface; hollow, solid floor | `test_r6_*` |
| R7 | Parametric: every dimension is a `Params` field; overshoot / overlap do not change the solid; invalid combinations are rejected with a message naming the knobs; 2D deliverables `plaque` and `profile` (the revolved half-sections of base and cup) | `test_r7_*` + review |
| R8 | Revolves where possible (base, cup, rungs), path-following for the strands | review of `model.py` (construction method, not geometry) |
| R9 | Looks like a trophy: a double helix rising out of a flat-topped conical base, narrowing, and widening into the cup | render only: `docs/preview.png`, `docs/helix.png` |
| R10 | Rungs bridge cleanly, relief legible | **print only** |

## Assumptions
- **A1 One piece** (since the helix runs from the base into the cup, a split would cut
  the strands). The base can no longer be another colour; paint the relief (paint pen).
- **A2 Helix angle 50°** (`helix_angle`): the strands print without support. 46–52° work
  with these shapes (lower: refused, too flat where base and cup lean; above 52° the
  swept surface's facets twist at the waist).
- **A3 Wording** "QUIZ 2026" / "ORGANIZERS" (`title`, `awarded_to`): the user decided to
  keep it so, without names.
- **A4 Logo on the plaque**, above the names.
- **A5 Size**: 233 mm high, base Ø 112 mm (user: narrower than the Ø 132 before), cup
  Ø 80 mm; strands Ø 10 (user), waist 30 mm between strand centres (20 mm gap, user). The narrowest base that still holds the 26 mm logo and the names on its
  plaque, keeps the strands clear of it and passes the fold guard: a narrower cone
  wraps the plaque further round, into the strands' way, and shortens the names that
  fit; the strands' curve
  from the base's edge in to the waist (`stem_low_h`, 40 mm) is as short as the fold
  guard allows (35 mm is refused).
- **A6 Rungs as bridges**, between the strands wherever they are ≤ 22 mm apart (not
  low over the base, where they spread wider).
- **A7 PETG** (user's material), 0.4 mm nozzle, 0.2 mm layers.

## Notes
- **Fold guard.** The strands are Frenet sweeps: the round section follows the path's
  curvature. On the stem that curvature points at the axis (the helix). Where the path's
  side view is concave (the curve in to the waist, the cup's neck) it bends outwards;
  where that outweighs the helix, the frame spins half a turn and the tube folds (bad
  mesh, stray overhangs). The strands therefore keep as much twist as the 46° climb
  allows, and `Params` refuses a path whose curvature towards the axis drops under
  `fold_margin` (0.004 1/mm; swept, 0.0031 in the cup's neck already began to fold). The
  corrected-Frenet sweep does not fold, but its surface did not fuse reliably with the
  rungs and the balls; splitting the sweep in pieces broke the fuse at the joints.
- **Plaque vs strands.** The plaque is widest (as an angle around the axis) at its top
  edge, where the cone is narrowest; `helix_phase` sets strand A's angle there, and
  `plaque_gap()` checks the clearance over the plaque's whole height (and the bottom
  balls). `Params` refuses a layout where a strand would run over the plaque.
- **Slice check** (`uv run python -m tools.slice_check quiz_trophy`, OrcaSlicer 2.5.3,
  Ender 3 S1, PETG, 0.20 mm, `slice.json`):
  `PASS quiz_trophy/trophy`. Without supports (as designed): **14 h 44 min, 173 g**,
  1177 layers, no Orca warnings (no floating cantilevers or regions). With Orca's auto
  supports at 45° everywhere: 21 h 59 min, 220 g, 38 cm³ of support, mostly towers up to
  the rungs and to the two balls under the rim; not needed, see README "Print".
  Overhang walls (small, 112 mm³): the undersides of the plaque's relief and the bottom
  balls (Z 10–48), each rung (Z 64–144, the bridges of R5) and the top balls (Z 220).
- The balls' poles and the cone tips are cut flat by 0.05 mm (`pole_flat`): OCCT meshes a
  point there as an open edge, and the STL would not be watertight.
- Above `helix_angle` ≈ 52° the swept strand stays round (sections checked) and
  watertight, but the waist's tessellation gets a few mm² of steeply tilted facets: the
  frame turns fast there. Not a geometric overhang, but outside what the tests accept.

## Open questions
1. ~~Who is it awarded to?~~ The user keeps "ORGANIZERS" / "QUIZ 2026", no names.
2. Size OK (233 mm high, base Ø 112, strands Ø 10)?
3. Rungs as bridges (up to 44 mm for the lowest two) OK, or support them / a central spindle?
4. ~~Two parts or one piece?~~ One piece, now that the helix runs into the base.
5. The base's shape (Ø 112, 24° cone, flat top at the plaque's top) OK?
