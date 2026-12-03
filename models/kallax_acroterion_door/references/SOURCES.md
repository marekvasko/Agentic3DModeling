# References

**Images are not committed** (the photo, figures and renders stay local; see
`../.gitignore`). To rebuild the tracing, download the photo from the Wikimedia
link below and crop it as described into `references/acroterion_photo.jpg`. The model
itself needs only `acroterion_outline.dxf`.

| File | What | Source / licence |
|---|---|---|
| `acroterion_photo.jpg` | Plaster reconstruction (1990) of the floral central akroterion of the Parthenon, with the original marble fragments set in (tinted). Acropolis Museum, Athens. Cropped to the akroterion at full resolution: x 1000–3010, y 180–3520 of the 3970 × 5225 px original (2010 × 3340 px) | [Wikimedia Commons: Marble Acroterion of the Parthenon, Acropolis Museum, Athens, Greece.jpg](https://commons.wikimedia.org/wiki/File:Marble_Acroterion_of_the_Parthenon,_Acropolis_Museum,_Athens,_Greece.jpg), CC0 |
| `trace_outline.py` | Masks the plaster out of the photo and writes the outline as a DXF in mm. The script documents each step | generated here |
| `acroterion_outline.dxf` | Traced silhouette, 300 mm tall: foot at y = −150, axis at x = 0. **This is the reference the model imports** | output of `trace_outline.py` |
| `trace_crown.py` → `crown_relief.json`, `crown_relief.png` | The crown's bands (centre lines, widths) and dark gaps, scanned in the photo along circles about the fan. Used to find the fan centre and the bands' direction for the hole lines | generated here |
| `crown_layout.py` → `crown_layout.json`, `../docs/crown_layout.png`, `../docs/crown_layout.md` | **The crown's measured layout**: fan centre, the 6 holes per half (angle, tip, width, top) and the curved line each lies on, which follows the bands, the crown and rim ellipses. The model's crown `Params` are these numbers; `test_r15_params_are_the_measured_layout` keeps them in step | generated here |

**Deviation from AGENTS.md §5a**, at the user's request. A raster reference is normally
traced by hand into code. Here the user asked for the shape to be taken exactly from
the photo ("simply mask out the shape out of the image… no need to guess the outer 2D
shape"). The photo is therefore vectorised by a reproducible script into a DXF, which
then serves as an ordinary vector reference. Check it with
`uv run python -m tools.sketch show models/kallax_acroterion_door/references/acroterion_outline.dxf`.

**Known weak spot:** the acanthus leaves at the bottom stand in front of a whitish city
skyline. Their mask has small holes and ragged edges, to be reworked later. A small
museum fixing bracket near the axis (y ≈ −3 mm) is also in the mask.

**Other views (local only).** `views/` holds photos the user collected for the 3D
relief: side, oblique and from-below views of the cast and close-ups of original
fragments (fluted crown bands, sheath leaves). Their licences are unknown, so they are
git-ignored and never committed. One of them, a frontal photo on a plain grey
background, would give a much cleaner mask of the acanthus leaves; switching the trace
to it needs a photo with a known licence.

## Background
- 437–432 BC, Pheidias' workshop. About 27 fragments of one or two central floral akroteria survive, in the Acropolis Museum and the British Museum. The estimated original height is 3.9–4.0 m (Danner 1988; Korres 1994).
- Reconstruction lineage: Praschniker 1910, then Gropengiesser 1961, then E. Mark and W. B. Dinsmoor Jr., "The Parthenon central akroterion", *Hesperia* 1977. The outer contour of the palmette is a reconstruction.
- The corner akroteria were probably flying Nikai (O. Palagia).
