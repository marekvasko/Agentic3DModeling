Closes #

## Summary

## Preview
<!-- ![preview](models/<name>/docs/preview.png) -->

## Requirements traceability
| ID | Status | Test / evidence |
|----|--------|-----------------|

## Checklist
- [ ] Renders generated **and visually inspected** (`uv run python -m tools.render <name>`)
- [ ] All requirements have a test or a documented render/print-only reason
- [ ] `uv run pytest` passes; CI green
- [ ] Every part fits the bed, single watertight solid
- [ ] All dimensions live in `Params`
- [ ] Modeling idioms followed (AGENTS.md §3a): repeated features use location patterns, one boolean per feature set, no bare overshoot / overlap literals
- [ ] Open questions answered or listed as assumptions
- [ ] Independent review done
