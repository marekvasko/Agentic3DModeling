# ring_stump — requirements

Ring holder (wedding ring and the like) that stands beside the sink, shaped as a tree
stump. Source: the user's description (no drawings or photos were given).

| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Stands on its ground face; about 90 mm across the roots, 32 mm tall | `test_envelope` |
| R2 | The body is **one loft** from a thicker ground section to a somewhat narrower top, narrowing gradually: fast at the roots, levelling out above; no section sticks out over the one below | `test_one_loft_from_thick_ground_to_narrower_top`, `test_loft_follows_the_flare_law`, `test_narrows_gradually_without_overhang` |
| R3 | The cross-section is that of a real, thick stump: lobed buttress roots at the ground, out-of-round trunk with bark ridges at the top, never a circle | `test_cross_section_is_an_irregular_stump`, `test_sections_sketches`; look: render |
| R4 | A cavity open from the top, shaped as a **funnel**: below a short wall the floor falls 24° to the centre hole. Mouth > 40 mm for fingers; a 23 mm ring comes to rest ≥ 10 mm below the rim | `test_bowl_is_open_from_the_top`, `test_bowl_takes_rings` |
| R5 | Walls ≥ 2 mm: rim wall 4.5 mm nominal, floor 3 mm above the sump; no slivers where cracks, sump and channels meet (each crack lies over a channel) | `test_bowl_wall`, `test_sections_sketches`, `test_floor_thickness`, `test_no_slivers_below_the_floor` |
| R6 | Drain holes that do not show: the floor falls to a centre "pith" hole with radial "drying cracks"; water drops into a sump under the floor and leaves through low channels on the ground face that come out in the valleys between roots. No opening is wide enough for a ring | `test_floor_falls_to_the_pith`, `test_water_path_from_bowl_to_outside`, `test_drains_are_hidden`, `test_cracks_lie_over_channels` |
| R7 | One valid watertight body, fits the Ender 3 S1 bed, prints as it stands without support (sump and channel roofs at 55°) | `test_printable`, `test_no_face_overhangs_more_than_45_degrees`, slice check (0 mm³ support; local, not run by CI) |
| R8 | Parametric: cutter overshoot does not change the solid; other sizes and 3–7 roots build with working drains; parameter sets whose drains cannot work are refused | `test_overshoot_does_not_change_the_solid`, `test_other_params_build`, `test_root_counts`, `test_unworkable_params_are_refused` |
| R9 | A second variant without the cracks (`stump_no_cracks`): identical, but the centre hole is the only opening in the bowl floor; it still drains through sump and channels | `test_variant_without_cracks` |

Render / print only: that it *reads* as a stump (R3) and that water really runs off
PETG through the 4 mm pith hole and 2 mm cracks (R6) can only be judged on the print.

## Assumptions (defaults used until the user says otherwise; all are `Params` fields)

| Assumption | Value | Why |
|---|---|---|
| Size | ground Ø84 mean (≈90 over the roots), top Ø61, height 32 | small enough for a sink edge, bowl takes 2–3 rings |
| Bowl | funnel: 18.5 mm deep at the centre, wall leaning 12°, floor falling 24° (user asked for "more of a funnel"; the angle is my choice) | rings slide to the middle and cannot be knocked out; water runs off |
| Roots | 5, unequal | reads as a stump without looking like a flower |
| Bark | low vertical ridges (≤ 0.55 mm) | part of the "realistic cross-section"; no heavier texture was asked for |
| Drains | pith Ø4 + 3 cracks 2 mm wide, 5 channels 3.2 × 3.9 mm | smaller openings hold water by surface tension; a ring does not pass any of them |
| Material | PETG, 0.4 nozzle, 0.2 layers | user's standing material; suits a wet place |
| No ring peg / cone in the bowl | — | not asked for |

## Open questions

- [ ] Size: is ≈90 mm across / 32 mm tall right for the spot beside the sink?
- [ ] Bowl depth: deeper (safer) or shallower (easier to pick a ring out)? At 32 mm height
      the bowl can go to about 19.5 mm with the 8.5 mm cracks (to about 22 mm with shorter
      cracks); deeper needs a taller stump, because the sump under the floor needs its height.
- [ ] "Stealth" drains were read as *disguised*: the pith hole and three cracks are visible
      in the bowl floor but look like part of a stump; the outlets are out of sight. Is that
      right, or should nothing show in the bowl at all?
- [ ] More texture wanted (annual rings on the floor, deeper bark, a sawn-off branch)?
- [ ] Small studs / earrings could fall through the 4 mm pith hole. Rings only?
