# vented_fan_lid — requirements

Lid for an electronics box: carries a 40 mm fan on the left half, has a field of vent
slots on the right half, and locates in the box opening with two ribs and three pegs.

Source of every requirement: the user's written description (no drawings or photos were
supplied; `references/` is therefore absent).

## Generic checklist (AGENTS.md §5)

- **Function / use** — screwed-on lid; loads are the weight of a 40 mm fan and the four
  lid screws. No structural load.
- **Envelope** — 100 × 70 × 3 mm plate; 7 mm overall with ribs/pegs. The mating box was
  not specified (see open questions Q1, Q2).
- **Interfaces** — 40 mm fan (32 mm hole square, M3); 4 × M3 countersunk lid screws;
  box opening (ribs, pegs).
- **Aesthetics** — functional part; the top face is the visible one (chamfered edge,
  countersinks flush, indicator dimples).
- **Printer** — Creality Ender 3 S1 (220 × 220 × 270 mm), 0.4 mm nozzle, PETG,
  0.2 mm layers.
- **Split strategy** — not needed, the part is 100 × 70 mm.
- **Quantity / BOM** — 1 × lid. Not printed: 1 × 40 mm fan, 4 × M3 fan screws + nuts,
  4 × M3 countersunk (90°, ISO 10642 / DIN 7991) lid screws.
- **Acceptance** — lid drops into the box, screws sit flush, fan bolts on, template
  matches the printed plate 1:1.

## Requirements

| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Flat rectangular plate 100 × 70 mm, 3 mm thick | `test_plate_envelope` |
| R2 | Outer corners rounded, radius 4 mm (plan view) | `test_corner_radius` |
| R3 | Top outer edge chamfered 0.6 mm all round | `test_top_chamfer` |
| R4 | Round fan air opening Ø37 mm, centred 25 mm left of the plate centre | `test_fan_opening`, `test_template_openings` |
| R5 | Four M3 clearance holes Ø3.4 mm on the 32 mm square pattern around the fan centre | `test_fan_holes`, `test_template_openings` |
| R6 | Eight Ø2 mm indicator dimples, blind, 1 mm deep from the top face, evenly spaced on a Ø44 mm circle around the fan centre, first at 22.5° | `test_dimples` |
| R7 | Vent slots 2.4 mm wide × 30 mm long, long side along Y, 5 mm pitch along X, as many as fit in a 36 mm wide zone centred 25 mm right of the plate centre (= 7 slots) | `test_vent_count`, `test_vent_slots`, `test_vent_count_follows_zone` |
| R8 | Four lid screw holes for M3 countersunk screws: Ø3.4 mm through, countersink Ø6.5 mm at the top face, 5 mm in from each corner in X and Y | `test_lid_screw_holes`, `test_template_openings` |
| R9 | Two locating ribs under the plate, one along each long side: 60 mm long, 2 mm thick, 4 mm tall, set in 3 mm from the long edges | `test_ribs` |
| R10 | The ribs' free bottom edge has a small lead-in chamfer | `test_rib_lead_in` |
| R11 | Three Ø3 mm, 4 mm tall alignment pegs under the plate in a row at 15 mm pitch, 3 mm in from the right edge | `test_pegs` |
| R12 | 2D deliverable: 1:1 drilling/cutting template of the plate showing all through openings | `test_template_outline`, `test_template_openings`, `test_template_min_feature` |
| R13 | Template and printed plate agree: the plate's cross-section equals the template | `test_plate_section_matches_template` |
| R14 | One valid, watertight, single solid that fits the Ender 3 S1 bed in print orientation | `test_printable` |
| R15 | Printed flat and support-free: top face on the bed, no overhang steeper than 45°, bridges ≤ 10 mm | `test_print_orientation`, `test_no_unsupported_overhangs` |
| R16 | Printability minimums: walls/webs ≥ 1.2 mm, structural ≥ 2.0 mm | `test_template_min_feature`, `test_structural_minimums` |
| R17 | Material PETG, 0.4 mm nozzle | Print setting, not geometry: cannot be tested in code. Recorded here and to be set in the slicer. |

## Print orientation

`build()` returns the lid **upside down: top face on the bed (Z = 0), ribs and pegs
pointing up**. Reasons:

- The underside carries ribs and pegs. Printed top-up they would hang 4 mm below the
  plate and the whole plate would be a bridge over supports.
- Top-down, everything prints without supports: the ribs and pegs are plain vertical
  extrusions; the 0.6 mm top chamfer and the 90° countersinks become 45° overhangs
  starting at the bed (the allowed limit); each dimple is a Ø2 mm pocket closed by a
  2 mm bridge (limit 10 mm); the rib lead-in chamfer is at the very top.
- The visible top face takes the texture of the build plate, which is the best surface
  an FDM part can have.
- Cost: slight "elephant foot" on the first layer may narrow the chamfer and the
  countersink mouth — compensate in the slicer if the screws do not sit flush.

`assembly()` shows the lid as used (top face up).

## Assumptions (not stated by the user; each is a `Params` field)

| ID | Assumption | Rationale | Param |
|----|------------|-----------|-------|
| A1 | The fan and the vent zone are centred on the plate in Y. | "Centred on the left half" / zone "centred 25 mm right of the plate centre" give only X. | `fan_offset_x`, `vent_offset_x` |
| A2 | Vent slots have semicircular ends; 30 mm is the overall length. | Round ends print cleanly and avoid stress-raising sharp corners. Set `vent_round_ends=False` for square ends. | `vent_round_ends`, `vent_slot_l` |
| A3 | The slot row is centred in the 36 mm zone (7 slots span 32.4 mm, 1.8 mm margin each side). | "As many as fit" fixes the count, not the remainder. | `vent_zone_w`, `vent_pitch` |
| A4 | Ribs are centred on the plate in X. | Only their length was given. | `rib_length` |
| A5 | "Small lead-in chamfer" = 0.5 mm on all four edges of each rib's free face (leaves a 1.0 mm flat on the 2 mm rib). | Leads in both across the wall and at the rib ends. | `rib_lead_in` |
| A6 | Ribs "set in 3 mm" and pegs "3 mm in" are measured from the plate edge to the feature's **outer side** (rib face at 3 mm; peg centre at 4.5 mm). | Both sit inside the box walls, so the wall-side clearance is the functional dimension; a peg *centre* at 3 mm would put its side 1.5 mm from the edge, inside the wall the ribs clear. | `rib_edge_inset`, `peg_edge_inset` |
| A7 | The peg row is centred on the plate in Y (pegs at Y = −15, 0, +15). | Only pitch and count were given. | `peg_pitch`, `peg_count` |
| A8 | Countersink included angle 90°. | Metric countersunk M3 screws (ISO 10642 / DIN 7991, ISO 2009) have 90° heads; Ø6.5 mm clears the ≈ Ø6 mm head. | `screw_csk_angle` |
| A9 | Dimple angles are measured from +X, counter-clockwise, seen from the top. | Usual mathematical convention. With 8 dimples at 45° spacing and a 22.5° start the pattern is the same either way. | `dimple_start_deg` |
| A10 | Fan screw holes are plain through holes (no countersink, no nut traps). | Only "clearance holes" were asked for. | `fan_hole_d` |
| A11 | Pegs are plain cylinders, no lead-in. | Only a lead-in on the ribs was asked for. | — |

## Open questions (for the user)

- **Q1** Box wall thickness / inner opening size? Ribs and pegs clear a wall of up to
  3 mm (A6); the lid screws sit 5 mm in from the edges, so the box needs corner bosses.
- **Q2** Is "3 mm in from the right edge" for the pegs meant to the peg centre or its
  outer side (A6)?
- **Q3** Slot ends round or square (A2)?
- **Q4** Is the sketch-first approval step (AGENTS.md §5a) wanted for this model? The
  template was committed before the 3D part, but this was an unattended run, so nobody
  approved it in between.
