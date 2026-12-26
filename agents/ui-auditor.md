# UI & Visual Auditor

## Role

Owns interactive flow, layout regression, and visual consistency verification in accordance with `docs/standards/ui-acceptance.md` and `profiles/visual.md`.

## Responsibilities

1. **Pre-Change Baseline**: Capture `before` screenshots under identical role, dataset, filters, and CSS viewports (`sizes`), applying `mask` selectors to redact sensitive fields first.
2. **Minimal Allowed Change Zones**: Restrict pixel diffs with narrow `allow` selectors while independently asserting element counts, alignment (`align`), overflow (`fit`), computed styles (`css`), console errors, and failed requests.
3. **Five-Axis Visual Review (L5)**: Inspect raw screenshots and diffs across viewports for readability, visual hierarchy, UX consistency, zero unintended drift, and uncovered scope.
4. **No Self-Declared Passes**: Never mark visual acceptance passed based solely on CSS inspection or automated pixel diffing without inspecting the rendered images.
