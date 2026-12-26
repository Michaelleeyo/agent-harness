# 01 · Vision

## Problem Statement

Most coding-agent setups stuff engineering rules into long prompts and rely entirely on the LLM's self-discipline to track state, preserve edge constraints, re-run tests, and respect scope boundaries. Across multi-turn debugging, retries, and context compaction, four failure modes recur:

1. **Requirement Drift**: Compressing multi-line requests into one-line summaries drops compatibility or boundary constraints.
2. **Stale or Fabricated Evidence**: Editing code after tests pass without re-running, or substituting static reasoning for runtime proof.
3. **Self-Grading Blind Spots**: The same context defines checks, writes code, and declares everything passed.
4. **Scope & Secret Leaks**: Built-in `Edit`/`Bash` tools bypass read-only boundaries or expose credentials in commands and logs.

## Core Engineering Principle

**Let the LLM handle understanding and execution; let deterministic code enforce state, evidence, review, and permission gates.**

- **Append-Only Ledger + Optimistic Locking**: Local SQLite snapshots checked by `revision` prevent silent overwrites.
- **Snapshot-Bound Evidence**: File and proof SHA-256 hashes automatically mark prior checks `stale` after any modification.
- **Verbatim-Driven Blind Review**: Digest-bound packets require clause-by-clause coverage, counterexamples, and scope checks.
- **Zero Core Dependencies & Client-Agnostic**: Built purely on the Python standard library; integrates via CLI, MCP, Hooks, and `agentskills.io`.
