# ring_stump — requirements

Ring holder (wedding ring and the like) that stands beside the sink, shaped as a tree
stump. Source: the user's description (no drawings or photos were given).

| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Stands on its ground face; about 90 mm across the roots, 32 mm tall | `test_envelope` |
| R2 | The body is **one loft** from a thicker ground section to a somewhat narrower top, narrowing gradually: fast at the roots, levelling out above; no section sticks out over the one below | `test_one_loft_from_thick_ground_to_narrower_top`, `test_loft_follows_the_flare_law`, `test_narrows_gradually_without_overhang` |
| R3 | The cross-section is that of a real, thick stump: lobed buttress roots at the ground, out-of-round trunk with bark ridges at the top, never a circle | `test_cross_section_is_an_irregular_stump`, `test_sections_sketches`; look: render |
| R4 | A cavity open from the top, shaped as a **funnel**: below the wall the floor falls 24° to the centre hole, and the bowl goes as deep as the stump allows (27.4 mm at the centre). Mouth > 40 mm for fingers; a 23 mm ring comes to rest ≥ 10 mm below the rim (about 21 mm) | `test_bowl_is_open_from_the_top`, `test_bowl_takes_rings` |
| R5 | Walls: rim wall 4.5 mm nominal (≥ 2 mm everywhere); the bowl floor over the channels is a **minimal bridged wall**, 1.6 mm at the centre hole; no slivers where cracks and channels meet (each crack lies over a channel) | `test_bowl_wall`, `test_sections_sketches`, `test_floor_is_a_minimal_bridge_over_the_channels`, `test_no_slivers_below_the_floor` |
| R6 | Drain holes that do not show: the floor falls to a centre "pith" hole (variant `stump` also has radial "drying cracks"); the hole goes straight down to low channels on the ground face that meet under it and come out in the valleys between roots. **No chamber under the floor** - only the hole and the channels. No opening is wide enough for a ring | `test_floor_falls_to_the_pith`, `test_water_path_from_bowl_to_outside`, `test_drains_are_hidden`, `test_cracks_lie_over_channels`, `test_underside_is_only_hole_and_channels` |
| R7 | One valid watertight body, fits the Ender 3 S1 bed, prints as it stands **with supports off**: the only overhangs are the flat channel roofs, bridged across 3.2 mm (5.4 mm where the channels meet) | `test_printable`, `test_only_overhangs_are_short_flat_bridges`, slice check without supports (local, not run by CI) |
| R8 | Parametric: cutter overshoot does not change the solid; other sizes and 3–7 roots build with working drains; parameter sets whose drains cannot work are refused | `test_overshoot_does_not_change_the_solid`, `test_other_params_build`, `test_root_counts`, `test_unworkable_params_are_refused` |
| R9 | A second variant without the cracks (`stump_no_cracks`): identical, but the centre hole is the only opening in the bowl floor; it still drains through the channels | `test_variant_without_cracks` |

Render / print only: that it *reads* as a stump (R3) and that water really runs off
PETG through the 4 mm pith hole and 2 mm cracks (R6) can only be judged on the print.

## Assumptions (defaults used until the user says otherwise; all are `Params` fields)

| Assumption | Value | Why |
|---|---|---|
| Size | ground Ø84 mean (≈90 over the roots), top Ø61, height 32 | small enough for a sink edge, bowl takes 2–3 rings |
| Bowl | funnel: wall leaning 12°, floor falling 24° (the angle is my choice); depth is not a free choice any more - the bowl goes down to the floor thickness above the channels | user: "more of a funnel", "bring the bowl down to a minimal wall" |
| Floor over the channels | 1.6 mm at the centre hole (8 layers at 0.2) | user asked for a minimal wall, bridged; 1.2 mm is the repo minimum, 1.6 leaves a few solid layers over the bridge |
| Roots | 5, unequal | reads as a stump without looking like a flower |
| Bark | low vertical ridges (≤ 0.55 mm) | part of the "realistic cross-section"; no heavier texture was asked for |
| Drains | pith Ø4 (+ 3 cracks 2 mm wide in `stump`), 5 flat-roofed channels 3.2 × 3.0 mm | smaller openings hold water by surface tension; a ring does not pass any of them |
| Material | PETG, 0.4 nozzle, 0.2 layers | user's standing material; suits a wet place |
| No ring peg / cone in the bowl | — | not asked for |

## Open questions

- [ ] Size: is ≈90 mm across / 32 mm tall right for the spot beside the sink?
- [ ] The bowl is now 27.4 mm deep at the centre (a ring rests about 21 mm below the rim).
      Still comfortable to pick a ring out? If not: taller channels or a thicker floor raise it.
- [ ] "Stealth" drains were read as *disguised*: the pith hole and three cracks are visible
      in the bowl floor but look like part of a stump; the outlets are out of sight. Is that
      right, or should nothing show in the bowl at all?
- [ ] More texture wanted (annual rings on the floor, deeper bark, a sawn-off branch)?
- [ ] Small studs / earrings could fall through the 4 mm pith hole. Rings only?
