# ADR-001: Deterministic Control Plane Over Prompt-Only Discipline

- **Status**: Accepted

## Context

Pure Markdown skill/prompt setups are easy to distribute, but across long sessions, retries, or context compaction, LLMs still skip verification steps, compress away edge constraints, or overwrite prior state.

## Decision

Move task state, concurrency control, file-change tracking, and completion gates into a zero-dependency Python control plane:

- Task revisions are stored as append-only JSON snapshots in local SQLite, guarded by `revision` optimistic locking.
- Prompts and skills guide workflow discipline and anti-rationalization, but never serve as the final completion gate.

## Consequences

- **Benefits**: Full revision auditability, safe cross-session handoff, no silent overwrites, and no verbal self-approval.
- **Trade-offs**: State transitions require explicit CLI or MCP calls and maintaining a lightweight Python state machine.
