# quiz_trophy — requirements

Issue: #37. Companion to `quiz_medal` (#32, #33): the medal is for the quiz winner, the
trophy for the organizers. No image reference: the logo is the medal's approved JF + DNA
monogram, loaded from that model (`quiz_medal.monogram()`), and the lettering uses the
medal's font (`quiz_medal.lettering()`), so the two stay alike.

**User request (summary):** a trophy for the organizers that uses the logo. A **base**
with the **logo** and **who the award goes to**; from the base a **double helix with
connecting base pairs** twists up, **wider and wider**, and becomes a **cup with the
double helix integrated in it**. Everything parametric; **revolves** where possible;
**path-following** for the helix; the rungs **easy to print**: "a cylinder with tapered
edges, so they smoothly transition into the double helix".

## Design summary (defaults)
| Item | Value |
|---|---|
| Envelope | 124 × 124 × 248 mm assembled: base Ø 124 × 64 mm (+ 5 mm peg), trophy 184 mm high, cup rim Ø 80 mm (Ø 85 over the strands) |
| Parts | `base` (prints standing, as used) and `trophy` (collar + helix stem + cup, one piece, prints standing on its collar). Joined by a D-shaped peg (Ø 12 × 5 mm, flat at the back) in a socket with 0.2 mm clearance and a 0.4 mm lead-in, glued |
| Base | a **revolve** of a stepped plinth profile: foot band Ø 124 × 8, 45° step in, drum Ø 116 up to 61 mm, 45° step in to the top face (Ø 110 at 64 mm). The front is cut flat to a **plaque** leaning back 20° (9 mm into the drum at its bottom edge, 12 mm above the bed) |
| Plaque | bottom up: **"ORGANIZERS"** (who it goes to, `awarded_to`, capitals 6.5 mm), **"QUIZ 2026"** (`title`, 5 mm) and the **JF + DNA logo** (28 mm, the medal's monogram), all 1.0 mm proud; the logo's front strand and its dot 0.4 mm higher, as on the medal. A line too long for the plaque shrinks to fit, down to 4 mm capitals (`min_cap_h`); a longer one is refused |
| Helix | two round strands (Ø 6), each **one circle swept along one path** (`strand_path()`, Frenet frame); the second is the first turned 180°. The path's radius grows linearly from 6 mm at the collar to 15 mm at the top of the 90 mm stem (a cone), then follows the cup's outside 1.8 mm proud of it up to 7 mm below the rim, where each strand ends in a Ø 8 ball (the logo's dots). The strand goes round the axis at a constant rate (r·dθ/dz = cot 50°): it climbs at **50° on the stem** and, where the cup's wall also leans out, never flatter than **45.7°**, so the strands print without support. ≈ 1.2 turns on the stem, 1.6 from the collar to the end. Cup shapes the sweep cannot follow are refused (see Notes) |
| Rungs | 12, horizontal through the axis every 7 mm, as in DNA: a revolved Ø 3 rod whose ends **flare smoothly** (S-curve, tangent at both ends) to Ø 5.2 at the strand's centre line; the flare ends 2.5 mm outside the strand's surface, on every rung, leaving ≥ 1.5 mm of straight rod on the shortest. Free spans 7–23 mm |
| Cup | a **revolve**: an 18 mm neck that continues the stem's cone (same radius and slope) and opens out, then a rounded (convex) bowl up to the rim (Ø 80, slightly flared); slope continuous, at most 27° from vertical. Wall 2.8 mm (≥ 2.0 mm normal to the surface), round rim, floor 20 mm above its foot, holds ≈ 150 ml. Under it a cone (43°) from its foot down to its tip on a rung, which holds the tip up in print |
| Collar | the knop the helix rises from: revolved, Ø 30 × 18, 45° top edge; the socket has a 45° lead-in at its mouth and a 45° cone roof (no bridge) |
| Print | PLA, 0.2 mm layers. Base: no supports (only the undersides of the 1 mm relief letters look down, see R2). Trophy: no supports except for the rungs, which are bridges (R5). Colours: trophy in gold / silk, base dark; the plaque's relief is on a near-vertical face, so a filament change cannot colour it (paint pen) |

![preview](docs/preview.png)
![plaque](docs/plaque.png)
![helix](docs/helix.png)

## Requirements
| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Two printable parts (base, trophy), each one valid watertight solid, standing on Z = 0, ≤ 215 mm in every direction (Ender 3 S1); stacked they do not clash and the trophy stands on the base's top face | `test_r1_*` |
| R2 | Base: a revolved plinth that steps in going up (no overhang), a flat front plaque leaning back; a keyed peg (D flat at the back) in a socket 0.2 mm larger per side; it prints without support: the only faces looking down steeper than 45° are the undersides of the relief on the plaque, ≤ 1.4 mm deep (**exception, justified:** a 1 mm ledge prints as a short overhang) | `test_r2_*` |
| R3 | Plaque: the JF + DNA logo (exactly the medal's monogram, at `logo_h`) and two centred lines, the awardee (`awarded_to`) and a title, each on its baseline at its capital height (≥ 4 mm); everything ≥ `plaque_margin` inside the plaque's outline, long names shrink to fit (not below `min_cap_h`, else refused); the relief in the part is the `plaque` sketch; lettering ≥ 0.8 mm everywhere, the logo too except its tapering serif / strand tips (≤ 4.5 mm long, as on the medal) | `test_r3_*` |
| R4 | Double helix: two strands, each a round section swept along one path (round and centred on the path every 2 mm, surface not folded, mesh watertight); half a turn apart, on the helix radius at every height; radius grows with height (stem: ×2.5 from bottom to top), continuous in radius and slope into the cup; ≥ 1 turn on the stem, then up the cup 1.8 mm proud of its wall, ending below the rim; the centre line climbs at `helix_angle` on the stem and ≥ 90° − `max_overhang` everywhere (no support); a cup shape that would fold the sweep is refused, the usual single changes (helix angle 55°, cup height, neck, rim, stem) are accepted | `test_r4_*` |
| R5 | Rungs: ≥ 10 horizontal rods through the axis, at an even pitch, reaching into both strands; a rod of `rung_d` that flares smoothly to `rung_flare_d` at the strands, visibly, on every rung, ending `rung_taper` outside the strand (revolved). **Exception, justified:** they are bridges of up to 23 mm (rule ≤ 10 mm); every span ≤ `rung_max_span` (25 mm). Apart from the rungs (within their flare's radius of their axis) and the bottom of the two end balls (≤ 50 mm²), nothing on the trophy looks down steeper than 45° (< 2 mm² of 40–42° facets where the strands cross the corner under the cup) | `test_r5_*` |
| R6 | Cup: outside ≤ 45° from vertical everywhere (no support); the cone under it ≤ 45° and its tip on a rung; wall `cup_wall` thick (measured on the solid between the strands), ≥ 2.0 mm normal to the surface; hollow, solid floor | `test_r6_*` |
| R7 | Parametric: every dimension is a `Params` field; overshoot / overlap do not change the solid; invalid combinations are rejected; 2D deliverables `plaque`, `base_profile` and `trophy_profile` (the revolved half-sections) | `test_r7_*` + review |
| R8 | Revolves where possible (base, collar, cup, rungs, socket), path-following for the strands | review of `model.py` (construction method, not geometry) |
| R9 | Looks like a trophy: a double helix rising from the base and widening into the cup | render only: `docs/preview.png`, `docs/helix.png` |
| R10 | Rungs bridge cleanly, relief legible, peg fits | **print only** |

## Assumptions
- **A1 Two parts**, glued peg: each part on a clean bed face, the base can be another
  colour. One piece would be 248 mm tall and would fit the bed's height, too.
- **A2 Helix angle 50°** (`helix_angle`): the strands print without support. A lower
  angle twists more but needs supports under the strands (`max_overhang` refuses it).
- **A3 Wording** "QUIZ 2026" / "ORGANIZERS" (`title`, `awarded_to`) until the names are
  known.
- **A4 Logo on the plaque**, above the names: on the base's top face it would be hidden
  under the cup.
- **A5 Size**: 248 mm high, cup Ø 80 mm, base Ø 124 mm.
- **A6 Rungs as bridges** (horizontal, as in DNA). A central spindle would halve the
  spans but changes the look; not modelled.
- **A7 PLA**, 0.4 mm nozzle, 0.2 mm layers.

## Notes
- **Why the strands keep their twist on the cup, and what is refused.** The strands
  are Frenet sweeps: the round section follows the path's curvature. On the stem that
  curvature points at the axis (the helix). Where the cup's neck is concave it bends the
  path outwards; where that outweighs the helix, the frame spins half a turn and the
  tube folds (bad mesh, stray overhangs; with a 14 mm neck, tried first). The strands
  therefore keep turning at the stem's rate up the cup (r·dθ/dz constant), which keeps
  the helix's pull strong, and the cup may open at most `tan(max_overhang)` minus that
  run (27° here), so the strands still climb at ≥ 45°. `Params` checks both
  (`inward_curvature()`, `_check_layout()`) and refuses the rest with a message naming
  the knobs; a helix angle of 60° (too little twist) is refused. The corrected-Frenet
  sweep does not fold, but its surface did not fuse reliably with the rungs and the
  ball; splitting the sweep in pieces left joints that broke the fuse with the cup.
- The end balls' poles and the socket's cone tip are cut flat by 0.05 mm (`pole_flat`):
  OCCT meshes a point there as an open edge, and the STL would not be watertight.
- The base is solid (634 cm³); with 15 % infill and 3 perimeters it is ≈ 230 g PLA and
  makes the trophy stable. The trophy part is 73 cm³ (≈ 95 g).

## Open questions
1. Who is it awarded to (names)? Is "QUIZ 2026" the right title line?
2. Size OK (248 mm high)?
3. Rungs as bridges (up to 23 mm) OK, or a central spindle?
4. Two parts (default) or one piece?
5. The cup's shape (rounded bowl on an 18 mm neck, Ø 80) OK?
