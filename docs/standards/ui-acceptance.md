# UI & Visual Acceptance Standard

Applicable to tasks involving page layout, color themes, typography, control placement, or interactive redesigns. Visual acceptance requires capturing pre-change baselines and performing structured before/after inspection under identical conditions.

## 1. When Required

- Enable `visual` profile (`--profile fix --profile visual`) whenever layout, theme, styling, or interaction changes.
- `visual` criteria require target-environment **L5** evidence (real rendered page + masked before/after screenshots + written visual review).
- Design-only discussions stay read-only without expanding into source changes.

## 2. Paired Baseline & Assertion Configuration

Capture `before` and `after` baselines using **identical role, filters, dataset, and CSS viewports**:

```json
{
  "phase": "before",
  "scenario": "editor-role-fixed-dataset-theme-only",
  "sizes": [[1366, 768], [1920, 1080], [2560, 1440]],
  "mask": [".user-avatar", ".account-id"],
  "allow": [".page-header-title"],
  "rules": [
    {"selector": ".toolbar button", "count": 2, "align": "top", "fit": true},
    {"selector": ".page-header-title", "css": {"font-size": "16px"}}
  ],
  "threshold": 8,
  "max_pixels": 0
}
```

### Key Rules

- **Mask Before Capture (`mask`)**: Redact names, account IDs, and sensitive data before taking screenshots; abort capture if a mask selector fails to match.
- **Viewports & Zoom (`sizes`)**: `sizes` are CSS viewports, not physical monitors; non-100% browser zoom requires a dedicated scenario (device pixel ratio is not zoom).
- **Minimal Allowed Regions (`allow`)**: Whitelist only narrow expected change regions—never whole-page containers; element structure, alignment (`align`), overflow (`fit`), and computed styles (`css`) remain independently asserted.
- **Counterexample States**: Cover empty lists, dense rows, long-text truncation, pagination, permission differences, create/edit/prefill/reopen form flows, and small-screen modal actions.

## 3. Execution, Review & Completion

1. Capture `before` baselines prior to edits (pre-change captures never count as passed acceptance and never overwrite existing baselines for the same configuration).
2. After edits and verifying the target runtime serves the updated build, capture `after` baselines and inspect console errors, uncaught exceptions, and failed HTTP requests.
3. Inspect raw screenshots and diffs across viewports along five axes: **readability, visual hierarchy, UX consistency, zero unintended drift, and uncovered scope**. Keep `unverified` if visual inspection is unavailable; never claim full visual acceptance from CSS inspection or pixel diffing alone.
4. Submit the redacted visual review via `agent-harness evidence --level 5 --proof <report>` and complete blind review before `finish`.
