# ADR-003: Independent Blind Review With Severity Gating

- **Status**: Accepted

## Context

When the same agent decomposes requirements, writes code, and self-verifies, omitting an implicit constraint (such as backward compatibility with legacy records) produces an all-green self-check that conventional test gates miss.

## Decision

Require an **independent blind review** before completing `fix` / `release` tasks:

1. The control plane builds a SHA-256 `digest`-bound review packet from verbatim multi-turn `requests` (split into clauses), file diffs, and recorded evidence.
2. An independent reviewer (`agents/requirement-reviewer.md`) inspects only the review packet, redacted diffs, and proof artifacts—never the primary agent's self-narrative.
3. Reviews must cover every clause, report `counterexample` and `scope_check`, and classify `findings`: only `critical` and `required` block completion, while `optional` and `nit` are preserved without false-positive blocks.

## Consequences

- **Benefits**: Catches omitted requirements and drive-by out-of-scope edits before delivery.
- **Known Boundary**: Code strictly enforces digest binding, clause coverage structure, and evidence state, while judging semantic truthfulness still relies on an isolated reviewer context.
