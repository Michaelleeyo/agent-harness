# 04 · Workflow

Every task progresses through four deterministic stages:

1. **Scoping & Pre-Code Clarification**: Preserve verbatim redacted requests; recall active knowledge cards and lessons; lock `--clarify-first` / `--question` until scope, actors, and criteria are confirmed.
2. **Task Creation & Baseline Snapshot**: `start` / `start_task` records `r1`, infers intent (locking read-only cues) and 9 impact dimensions, snapshots the project baseline, and loads matched `profiles/`.
3. **Implementation, Handoff & Machine Verification**: Edit within `--allow-file`; use `pause` / `handoff` / `resume` across sessions; execute registered `scenario/*` cases via `verify` / `verify-suite` (anti-spoofing) and submit remaining L1–L5 evidence. Any code edit automatically marks affected checks `stale`.
4. **Blind Review, Completion & Knowledge Lifecycle**: Export `recheck` packet for independent review (`critical`/`required` block; `optional`/`nit` non-blocking); `finish` freezes the delivery report and captures lessons; `promote --portable --supersedes` publishes redacted cards and retires outdated ones.
