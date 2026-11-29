# example_bracket — requirements

| ID | Requirement | Verified by |
|----|-------------|-------------|
| R1 | Footprint 30 mm wide, legs 40 mm | `test_dimensions` |
| R2 | Wall ≥ 1.2 mm (3 perimeters @ 0.4 mm nozzle) | `test_wall_thickness` |
| R3 | Two M4 clearance holes (Ø4.5) | `test_holes` |
| R4 | Single watertight printable body, fits the Ender 3 S1 bed (220×220×270) | `test_printable` |
| R5 | Side profile matches reference drawing `references/side_profile.dxf` (IoU ≥ 0.98; only the inner fillet may differ) | `test_side_profile_matches_reference` |
| R6 | 1:1 drill template (DXF/SVG) for marking the mounting hole | `test_drill_template` |

`references/side_profile.dxf` is a stand-in for a user-supplied drawing (made with ezdxf).

Open questions: none (example).
