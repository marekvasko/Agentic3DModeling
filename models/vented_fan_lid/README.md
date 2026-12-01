# vented_fan_lid

Lid (100 × 70 × 3 mm) for an electronics box: 40 mm fan on the left, vent slots on the
right, two locating ribs and three alignment pegs underneath.

![preview](docs/preview.png)

## Print

- PETG, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters. No supports, no brim needed.
- Orientation as exported: **top face on the bed**, ribs and pegs upwards. The visible
  face takes the bed texture; chamfer and countersinks print as 45° overhangs.
- If the lid screws sit proud, reduce elephant-foot (first-layer) compensation.

## Hardware (not printed)

- 1 × 40 mm fan (32 mm hole pattern), 4 × M3 screws + nuts
- 4 × M3 countersunk screws, 90° head (ISO 10642 / DIN 7991)

## 2D deliverable

`drill_template` (DXF / SVG / PNG, 1:1, seen from the top face): plate outline and all
through openings. The 3D plate is extruded from this sketch.

Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).
