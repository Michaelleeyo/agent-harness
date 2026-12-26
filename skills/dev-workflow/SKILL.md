---
name: dev-workflow
description: Unified engineering workflow entry point for diagnosis, bug fixes, feature development, refactoring, and release acceptance. Orchestrates task creation, clarification gates, baseline snapshots, progressive profile guidance, machine verification, blind review, and knowledge promotion.
---

# Deterministic Development Workflow

The LLM handles understanding and execution; deterministic code (`agent-harness`) enforces the task state machine, optimistic locking, pre-code clarification gate, file snapshots, machine verification runner, L1–L5 evidence gates, and independent blind review.

## Role Specifications (Documentation Layer)

`agents/` provides four phase-specific role specs for prompt orchestration or host-client subagent delegation (the control plane itself does not include a built-in subagent scheduler):

- **Requirement Analyst** (`agents/requirement-analyst.md`): decomposes verbatim requests, clarifies scope/actors/criteria, builds decision tables and counterexamples.
- **Bug Investigator** (`agents/bug-investigator.md`): 5-step debugging, `file:line` root cause, two-round stop-loss, minimal fix.
- **UI & Visual Auditor** (`agents/ui-auditor.md`): before/after multi-viewport baselines, masking, and 5-axis L5 visual review.
- **Independent Blind Reviewer** (`agents/requirement-reviewer.md`): inspects only review packet, diffs, and proof artifacts; blocks only on `critical`/`required`.

## 1. Scoping & Pre-Code Clarification Gate

- Preserve verbatim redacted user requests including line breaks; never replace them with a compressed summary.
- **Hard Clarification Gate**: Whenever scope, roles/actors, acceptance criteria, or critical ambiguities remain unconfirmed, start the task with `--clarify-first` / `--question`. While pending, `PreToolUse` blocks file edits and completion is blocked until `agent-harness clarify` (or `resolve_clarification`) resolves it.
- Recall active knowledge cards and lessons (`knowledge` / `recall_lessons`) as clues—never as proof for the current task.

## 2. Task Creation, Impact Dimensions & Handoff

- Before editing, call `start_task` or `agent-harness start`. Intent (`diagnosis` / `fix` / `release`, auto-locking read-only cues) and the 9 cross-application impact dimensions (`time`, `people`, `identity`, `form`, `write`, `external`, `lifecycle`, `ui`, `no_send`) are inferred automatically along with a baseline file snapshot.
- Follow `docs/standards/business-acceptance.md` to supplement `--impact`, `--scenario` (machine-executable cases), `--allow-file`, and `--require`; follow `docs/standards/ui-acceptance.md` for visual changes.
- Use `revise` with the current `revision` when requirements change. Across sessions, use `pause` / `block` to checkpoint, `handoff` to generate a verified brief, and `resume` to detect offline file changes.

## 3. Implementation & Machine Verification

- Follow dynamically injected scenario profiles (`profiles/`: `debugging`, `frontend`, `sql`, `visual`).
- Registered `scenario/*` checks **cannot be self-reported**; run them via `agent-harness verify` / `verify-suite` (or MCP `run_verification`) to attach tamper-evident `case_sha256` proofs.
- Stay within authorized boundaries; never leak credentials or bypass `PreToolUse` hooks.

## 4. Evidence, Blind Review & Completion

- Submit remaining criteria via `submit_evidence` / `agent-harness evidence` with `--watch`, `--level`, and `--proof`. Any subsequent source edit automatically downgrades affected evidence to `stale`.
- For non-readonly tasks (`fix` / `release`), export `agent-harness recheck TASK_ID` and run an independent blind review per `agents/requirement-reviewer.md`.
- Fix any `critical` / `required` findings and re-verify before calling `finish_task` / `agent-harness finish`.

## Anti-Rationalization Table

| Common Excuse | Mandatory Rule |
| --- | --- |
| The request is long/multi-line; I will summarize it into one sentence | Pass the verbatim redacted request; never drop edge constraints |
| Requirements are slightly ambiguous; I will implement the common case first | Lock the clarification gate and ask with options + consequences before editing |
| The diff is only a few lines; skip blind review or counterexamples | All non-readonly tasks require blind review and counterexample verification |
| Legacy code was not touched, so it cannot be affected | Audit shared callers and verify legacy counterexamples; mark `unverified` if untested |
| It failed again; let me tweak another line and retry | Stop after two failed rounds and re-check reproduction baseline and call chain |
| Static review or mental trace looks good; mark `passed` | Meet the minimum evidence level with real proof artifacts; never fabricate passes |

References: [references/rationalizations.md](references/rationalizations.md) · [references/review-protocol.md](references/review-protocol.md)
