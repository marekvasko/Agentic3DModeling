# quiz_medal

Coaster-sized (Ø 90 mm) medal for a quiz winner: JF monogram crossed by a DNA helix,
laurels, "QUIZ WINNER", a star and the year, in two rim styles.

![preview](docs/preview.png)

## Parts

| Part | Rim |
|---|---|
| `medal_grooved` | raised band, groove, thin bead (as in the reference) |
| `medal_flat` | one plain flat band |

Print one of them. Both are 90 × 98 × 4.6 mm, about 22 cm³ (≈ 28 g PLA).

## Print

- PLA, 0.4 mm nozzle, 0.2 mm layers (0.12 mm gives a crisper relief), 3 perimeters,
  15 % infill. No supports, no brim.
- Orientation as exported: back on the bed, face up.
- Two colours with one extruder: change filament at **Z = 3.0 mm** (top of the field).
  Everything above it, rim and relief, prints in the second colour.
- Ironing the top surfaces makes rim and letters smoother.

## Change it

`Params` in `model.py`:

| Field | Default | What |
|---|---|---|
| `diameter` | 90 | mm; the artwork scales with it (not below 85 with a 0.4 mm nozzle) |
| `field_thickness` | 3.0 | mm, the inner part |
| `rim_style` | — | `build()` makes both; `medal(Params(rim_style="flat"))` makes one |
| `rim_height`, `relief_height`, `helix_extra` | 1.6 / 1.0 / 0.4 | mm: rim and relief above the field, front helix strand above the relief |
| `year` | "2026" | split in two halves around the star |
| `loop` | True | False = plain disc |
| `loop_slot_w` | 16 | mm, for a 15 mm ribbon |

## 2D deliverables

`front_grooved`, `front_flat` (DXF / SVG / PNG, 1:1): everything that stands above the
field. The 3D parts are extruded from the same sketch functions.

## Files

- `references/medal_reference.jpg` — the user's concept image.
- `fonts/texgyreheros-bold.otf` — TeX Gyre Heros Bold, GUST Font License
  (`fonts/GUST-FONT-LICENSE.txt`); committed so that every machine builds the same letters.
- `trace_reference.py` → `monogram_trace.json` (+ `docs/trace.png`): the JF + DNA monogram
  outlined from the reference image; `model.py` reads the JSON.
- `drawings.py` — `uv run python -m models.quiz_medal.drawings` → `docs/*.png`.

Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).
