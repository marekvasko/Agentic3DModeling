# acroterion_parts

The middle of the Parthenon floral acroterion (for `kallax_acroterion_door`), divided
into simple parametric parts that are modelled alone and then stitched together:

| Part | Shape |
|---|---|
| `lower_stem` | band, from the acanthus up to the ring under the sheath |
| `sheath` | stem-like band where the side stems branch off: it continues the lower stem into the diagonal in their directions and widths, so the stem looks seamless |
| `diagonal` | band, both halves, crossing at the X |
| `top_arc` | band across the axis, the loop's top arc |
| `upper_volute` | volute with a run-in from under the calyx, and the stalk |
| `outer_volute` | volute, growing sideways out of the sheath's flank |
| `inner_volute` | the inner arm, out of the sheath's flank, and the volute that branches off it |
| `arch` | band, the small arch over the sheath |

A **band** has a U section on a flat back: vertical sides up to 5.5 mm, a rounded top
up to 10 mm. A **volute** is a log spiral, its width shrinking with the radius, and its
end rounded off as the eye. The few numbers of each part are fitted to the door's traced
outline by `references/fit_parts.py`; the table is [docs/parts_fit.md](docs/parts_fit.md).

`build()` returns each part (left half) on its own, back on the bed, for a test print.
`assembly()` places all of them, both halves. Figures:
`uv run python models/acroterion_parts/docs/make_figures.py` and
`uv run python -m tools.render acroterion_parts`. See [REQUIREMENTS.md](REQUIREMENTS.md).

Print: PLA, 0.4 mm nozzle, 0.2 mm layers, back down, no supports.
