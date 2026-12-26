UI and visual changes require verifiable before/after evidence (L5); see `docs/standards/ui-acceptance.md` for the full standard:
1. Capture `before` baselines under identical role, filters, and CSS viewports (`sizes`) after masking sensitive fields (`mask`).
2. Keep allowed change zones (`allow`) minimal and independently verify alignment, overflow truncation, console errors, and failed requests; never infer layout correctness from CSS alone.
3. Inspect raw screenshots and diffs across viewports and record a redacted visual review; theme/copy-only changes must preserve existing layout structure and entry points.
