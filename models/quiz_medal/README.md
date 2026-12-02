# quiz_medal

Coaster-sized (Ø 90 mm) medal for a quiz winner: JF monogram crossed by a DNA helix,
laurels with veined leaves, "QUIZ WINNER", a star and the year, inside a flat rim.

![preview](docs/preview.png)

## Part

`medal`: 90 × 98 × 4.6 mm, about 22 cm³ (≈ 28 g PLA).

## Print

- PLA, 0.4 mm nozzle, 0.2 mm layers (0.12 mm gives a crisper relief), 3 perimeters,
  15 % infill. No supports, no brim.
- Orientation as exported: back on the bed, face up. The heart with NCBR + CEITEC is
  engraved in the back, mirrored in the model so that it reads on the finished medal.
  Turn on elephant-foot compensation (≈ 0.15 mm) so the first layer does not close it.
- Two colours with one extruder: change filament at **Z = 3.0 mm** (top of the field).
  Everything above it, rim and relief, prints in the second colour.
- Ironing the top surfaces makes rim and letters smoother.

## Change it

`Params` in `model.py`:

| Field | Default | What |
|---|---|---|
| `diameter` | 90 | mm; the artwork scales with it (not below 85 with a 0.4 mm nozzle) |
| `field_thickness` | 3.0 | mm, the inner part |
| `rim_height`, `relief_height`, `helix_extra` | 1.6 / 1.0 / 0.4 | mm: rim and relief above the field, front helix strand above the relief |
| `vein_w`, `vein_depth` | 0.9 / 0.5 | mm, widest and deepest point of the V-groove along each leaf |
| `back_top`, `back_bottom` | "NCBR" / "CEITEC" | the two names in the heart on the back |
| `heart_w`, `heart_h`, `back_depth` | 44 / 40 / 0.4 | mm, heart size and engraving depth |
| `edge_style` | "reeded" | pattern around the outside edge: "reeded", "twisted", "wavy" or "plain" (`docs/edges.png`) |
| `edge_depth`, `edge_pitch`, `edge_twist` | 0.6 / 2.4 / 35 | mm, mm, deg: flutes of the reeded and twisted edge |
| `wave_depth`, `wave_pitch` | 0.9 / 9 | mm, scallops of the wavy edge |
| `year` | "2026" | split in two halves around the star |
| `loop` | True | False = plain disc |
| `loop_slot_w` | 16 | mm, for a 15 mm ribbon |

## 2D deliverables

`back` (the engraving, as read from behind) and `front` (DXF / SVG / PNG, 1:1): everything that stands above the
field. The 3D part is extruded from the same sketch functions.

## Files

- `references/medal_reference.jpg` — the user's concept image.
- `fonts/texgyreheros-bold.otf` — TeX Gyre Heros Bold, GUST Font License
  (`fonts/GUST-FONT-LICENSE.txt`); committed so that every machine builds the same letters.
- `trace_reference.py` → `monogram_trace.json` (+ `docs/trace.png`): the JF + DNA monogram
  outlined from the reference image; `model.py` reads the JSON.
- `drawings.py` — `uv run python -m models.quiz_medal.drawings` → `docs/*.png`.

Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).
