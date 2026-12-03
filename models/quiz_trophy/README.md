# quiz_trophy

Trophy for the quiz organizers, a companion to the winner's medal (`quiz_medal`): a
conical base with a rounded flat top and the JF + DNA logo and the names on a flat front plaque,
a double helix with base pairs that runs up the base, leaves its top edge, narrows to a
waist and widens again into a cup that the two strands climb to the rim.

![preview](docs/preview.png)

| Plaque | Front |
|---|---|
| ![plaque](docs/plaque.png) | ![helix](docs/helix.png) |

## Part

| Part | Size (as printed) | Print |
|---|---|---|
| `trophy` | Ø 112 × 233 mm, one piece | standing on its base; supports **only under the lowest rungs** if they sag (see below) |

## Print

- **PETG**, 0.4 mm nozzle, 0.2 mm layers, 3 perimeters, 10–15 % infill (Generic PETG
  profile: ≈ 240 °C nozzle, 70–80 °C bed).
- **Print time: about 14 h 44 min, 173 g of PETG** (OrcaSlicer 2.5.3 estimate for the Ender 3 S1,
  no supports, `uv run python -m tools.slice_check quiz_trophy`). Orca reports no floating
  regions without supports. Turning on auto supports everywhere would add towers up to
  the rungs and the rim balls: 21 h 59 min, 220 g, and support to break out of the helix,
  so leave them off.
- It is tall (233 mm) on a helix of two Ø 10 mm strands: print the helix and cup a bit slower
  (outer walls ≈ 60 mm/s) to avoid shaking the strands, and keep the default minimum
  layer time (the strand layers are small).
- The base and its plaque need no support. The strands climb at 50° on the stem and
  ≥ 46° everywhere else (also where they leave the base's top edge); the cup's outside is
  never more than 25° from vertical and the cone under the cup ends on a rung, so none
  of them need support.
- The rungs are horizontal rods through the axis, bridges between the strands: 20–25 mm
  on the stem, 33 and 44 mm for the two lowest, where the strands spread out over the
  base. PETG bridges less cleanly than PLA: run the part fan at full for bridges (Orca's
  bridge fan setting) and bridge slowly (≈ 25 mm/s). The two lowest rungs will likely
  sag: paint support under them (the lowest is only 3.5 mm above the base's flat top,
  so its support is tiny and stands on the top).
- PETG strings: the two strands and the rungs are many small islands per layer. Keep
  retraction on (the Generic PETG profile's) and wipe before travel; a heat gun pass
  removes leftover hairs.
- The lettering and logo stand 1 mm proud of a plaque that leans back 24°; the small
  ledges under the letters print fine. Pick them out with a paint pen.

## Change it

`Params` in `model.py`. Combinations that do not work are refused with a message that
names the knobs.

| Field | Default | What |
|---|---|---|
| `awarded_to`, `title` | "ORGANIZERS", "QUIZ 2026" | the two lines on the plaque (shrink to fit down to `min_cap_h` = 4 mm, else refused) |
| `awarded_cap_h`, `title_cap_h` | 5 / 4.5 | mm, capital heights (the names line fits about 12 capitals at 4 mm) |
| `logo_h`, `logo_v` | 26 / 34 | mm, logo height and its centre up the plaque |
| `plaque_depth`, `plaque_tilt` | 8 / 24° | how deep the plaque cuts into the cone, its lean (it runs from the foot band up to the base's top) |
| `base_r`, `base_cone_r`, `base_cone_angle`, `base_top_z`, `base_top_fillet` | 56 / 50 / 24° / 59 / 6 | mm, the foot band, the cone's bottom radius, its angle, the flat top's height, the rounding of the top's rim all round |
| `helix_r0`, `stem_low_h` | 15 / 48 | mm, the waist's radius (strand centres) and its height above the base's top |
| `helix_r1`, `stem_h` | 18 / 50 | mm, the helix widens from the waist to r1 at the cup over the stem |
| `helix_angle`, `helix_phase` | 50° / 9° | strands' slope on the stem (46–52°); strand A's angle at the plaque's top |
| `strand_d`, `ball_d`, `strand_proud` | 10 / 12 / 3.5 | mm: the strands' diameter, the end balls, how far the strand's centre stands off base and cup |
| `rung_d`, `rung_flare_d`, `rung_taper`, `rung_min_rod`, `rung_pitch`, `rung_max_span` | 6 / 9 / 2.5 / 1.5 / 10 / 46 | mm, the rungs (one at the waist, from `rung_base_gap` = 2 mm above the base's top, wherever the strands are ≤ rung_max_span apart) |
| `cup_h`, `cup_rim_r`, `cup_neck_h`, `cup_neck_r`, `cup_bowl_slope`, `cup_rim_slope` | 75 / 40 / 26 / 21 / 0.45 / 0.1 | the cup's shape |
| `cup_wall`, `cup_floor` | 2.8 / 28 | mm |

## Files

- `model.py`: the model. Base, cup and rungs are revolves of (r, z) profiles; each strand
  is a circle swept along one path.
- `drawings.py`: `docs/plaque.png` and `docs/helix.png`
  (`uv run python -m models.quiz_trophy.drawings`).
- 2D: `sketches()` gives `plaque` (lettering and logo, 1:1) and `profile` (the revolved
  half-sections of base and cup).
