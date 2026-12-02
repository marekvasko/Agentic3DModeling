# quiz_trophy

Trophy for the quiz organizers, a companion to the winner's medal (`quiz_medal`): a
revolved plinth with the JF + DNA logo and the names on a front plaque, a double helix
with base pairs that twists up from it, widening as it rises, and a cup that the two
strands climb to the rim.

![preview](docs/preview.png)

| Plaque | Helix and cup |
|---|---|
| ![plaque](docs/plaque.png) | ![helix](docs/helix.png) |

## Parts

| Part | Size (as printed) | Print |
|---|---|---|
| `base` | Ø 124 × 69 mm (with the peg) | standing as used, no supports |
| `trophy` | Ø 85 × 184 mm | standing on its collar; supports **only under the rungs** if your printer does not bridge 23 mm (see below) |

Assembled: 248 mm high. Glue the trophy's socket onto the base's peg (CA or epoxy); the
D-shaped peg only fits one way, with the front plaque under the helix as modelled.

## Print

- PLA, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, 10–15 % infill.
- **Trophy:** brim 5 mm (it is tall and stands on a Ø 30 collar). The strands climb at
  50° on the stem and ≥ 45.7° on the cup, the cup's outside is never more than 27° from
  vertical and the cone under the cup starts on a rung, so none of them need support. The rungs are horizontal rods
  through the axis, bridges of 7–23 mm between the strands: with good part cooling PLA
  bridges them; otherwise use tree supports *only* for the rungs (paint-on supports /
  support blockers). A slow bridge speed (≈ 25 mm/s) helps.
- **Base:** no supports. The lettering stands 1 mm proud of a plaque that leans back
  20°; the small ledges under the letters print fine.
- Colours: trophy in gold / silk PLA, base in a dark colour; the raised letters and logo
  on the plaque can be picked out with a paint pen.

## Change it

`Params` in `model.py`:

| Field | Default | What |
|---|---|---|
| `awarded_to`, `title` | "ORGANIZERS", "QUIZ 2026" | the two lines on the plaque (shrink to fit down to `min_cap_h` = 4 mm, else refused) |
| `awarded_cap_h`, `title_cap_h` | 6.5 / 5.0 | mm, capital heights |
| `logo_h`, `logo_v` | 28 / 37 | mm, logo height and its centre up the plaque |
| `plaque_tilt`, `plaque_depth` | 20° / 9 | the plaque's lean and how deep it cuts into the drum |
| `base_r`, `base_drum_r`, `base_h` | 62 / 58 / 64 | mm, the plinth |
| `helix_r0`, `helix_r1`, `stem_h` | 6 / 15 / 90 | mm, the helix widens from r0 to r1 over the stem |
| `helix_angle` | 50° | strands' slope on the stem; 50–55° work with this cup (lower: too flat where the cup leans out; 60°: too little twist, the sweep would fold) |
| `strand_d`, `ball_d` | 6 / 8 | mm |
| `rung_d`, `rung_flare_d`, `rung_taper`, `rung_min_rod`, `rung_pitch` | 3 / 5.2 / 2.5 / 1.5 / 7 | mm, the rungs |
| `cup_h`, `cup_rim_r`, `cup_neck_h`, `cup_neck_r`, `cup_bowl_slope`, `cup_rim_slope` | 75 / 40 / 18 / 19 / 0.5 / 0.1 | the cup's shape (a shape the strands cannot follow is refused with a message, see REQUIREMENTS Notes) |
| `cup_wall`, `cup_floor` | 2.8 / 20 | mm |
| `joint_clearance`, `socket_chamfer` | 0.2 / 0.4 | mm per side, socket over peg; lead-in at the socket's mouth |

## Files

- `model.py`: the model. Base, collar, cup, rungs and socket are revolves of (r, z)
  profiles; each strand is a circle swept along one path.
- `drawings.py`: `docs/plaque.png` and `docs/helix.png`
  (`uv run python -m models.quiz_trophy.drawings`).
- 2D: `sketches()` gives `plaque` (lettering and logo, 1:1), `base_profile` and
  `trophy_profile` (the revolved half-sections).
