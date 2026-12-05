# quiz_medal

Coaster-sized (Ø 90 mm) medal for a quiz winner: JF monogram crossed by a DNA helix,
laurels, "QUIZ WINNER", a star and the year, inside a flat rim.

![preview](docs/preview.png)

## Part

`medal`: 90 × 98 × 4.6 mm (Ø 90 disc and the hanging lug), about 22 cm³ (≈ 28 g PLA).
It hangs by the slot in the lug on top (21 × 4 mm), made for a 20 mm ribbon.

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
| `helix_gap`, `helix_dot_gap` | 0.5 / 0.6 | mm: field around the helix strands, dots and rungs; dot to the concave end of its strand |
| `helix_rung_w`, `helix_rung_pitch` | 1.0 / 2.0 | mm: the rungs |
| `back_top`, `back_bottom` | "NCBR" / "CEITEC" | the two names in the heart on the back |
| `heart_w`, `heart_h`, `back_depth` | 44 / 40 / 0.4 | mm, heart size and engraving depth |
| `edge_style` | "helix" | double helix grooved around the outside wall; "plain" for none (`docs/edges.png`) |
| `edge_period`, `edge_amplitude` | 12 / 1.1 | mm, length of one twist along the edge and swing of each strand |
| `edge_groove_w`, `edge_groove_depth` | 0.8 / 0.4 | mm, the V-groove |
| `year` | "2026" | split in two halves around the star |
| `hang` | "lug" | "lug": tab with a slot on top; "slot": arced hole inside the medal; "none": plain disc |
| `ribbon_w` | 20 | mm, the ribbon through the lug |
| `loop_slot_w`, `loop_slot_h` | 21 / 4 | mm, the lug's slot (ribbon + 0.5 mm per side) |
| `hang_slot_w`, `hang_slot_len`, `hang_slot_fillet` | 3.5 / 18 / 0.8 | mm, the arced slot and the rounding of its edges |

## 2D deliverables

DXF / SVG / PNG, 1:1:

- `front`: everything that stands above the field. The 3D part is extruded from the same
  sketch functions.
- `back`: the engraving, as read from behind.
- `monogram`: the JF + DNA monogram on its own, centred on the letters, 38.6 mm high, to
  import into other models; `monogram_raised`: only its front strand and dot (they stand
  0.4 mm higher on the medal). From another model's code:
  `load_model("quiz_medal").monogram(Params(monogram_h=...))` gives the same sketches at
  any size.

## Files

- `references/medal_reference.jpg` — the user's concept image.
- `fonts/texgyreheros-bold.otf` — TeX Gyre Heros Bold, GUST Font License
  (`fonts/GUST-FONT-LICENSE.txt`); committed so that every machine builds the same letters.
- `trace_reference.py` → `monogram_trace.json` (+ `docs/trace.png`): the JF + DNA monogram
  outlined from the reference image. `model.py` draws the monogram from lines, arcs and
  splines whose control points (`GLYPH_*`) were measured on it; the JSON is only the
  tests' reference.
- `drawings.py` — `uv run python -m models.quiz_medal.drawings` → `docs/*.png`.

Requirements, assumptions and open questions: [REQUIREMENTS.md](REQUIREMENTS.md).
