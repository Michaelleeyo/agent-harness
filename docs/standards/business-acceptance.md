# Business Acceptance Standard

Applicable to all software projects regardless of domain or stack. Select checks according to the current requirement, existing business rules, and authorized scope.

## 1. Before Implementation: Decomposition, Decision Tables & Bidirectional Tracing

1. **Read Verbatim Requests & Corrections**: List goals, prohibitions, preserved behaviors, and open conditions. Express every observable behavior as an independent expectation: **who, in what state, from which entry point, performs what action**, and what should happen in the UI, storage, and downstream systems.
2. **Separate Identity Concepts**: Never conflate login principal, execution credential, business owner, and notification recipient.
3. **Verify From Source Before Asking**: Resolve questions from source code, contracts, and historical data first. When ambiguities impact permissions, irreversible actions, real outbound notifications, or mutually exclusive outcomes, lock the clarification gate and ask once with options and consequences.
4. **Bidirectional Tracing & Decision Tables**: Trace forward from entry points to services, models, and downstream systems, then trace backward from modified fields to all callers (create, edit, view, batch, import, background jobs). Build decision tables for combined time, state, set, and role boundaries.

## 2. Task Creation & Impact Dimensions

Natural-language inference is only a starting point. Calling `agent-harness start` (or MCP `start_task`) automatically infers intent (locking read-only cues to `diagnosis`) and derives pre-implementation decisions and business checks across 9 dimensions. Supplement hidden dimensions discovered in source via `--impact`, custom rules via `--require 'label=expected'`, and machine-executed cases via `--scenario`.

| Dimension | Pre-Implementation Decisions & Verification Scope |
| --- | --- |
| `time` | Precedence, timezone, precision, nulls, inclusive/exclusive boundaries, inverted ranges |
| `people` | Set source, exclusions, deduplication key, multi-role precedence, invalid IDs, empty sets |
| `identity` | Separate actor, credential, owner, and target scope; test both allowed and denied paths |
| `form` | All entry points, per-mode defaults, conditional required fields, error preservation |
| `write` | Success signal, transaction boundary, unique key, independent re-read, rollback, idempotency |
| `external` | Contract version, outbound identity, target-side re-read, timeout/rejection & compensation |
| `lifecycle` | Create, update, and remove correlation keys, stale-value invalidation, downstream consistency |
| `ui` | Allowed change regions and protected entry points, interactions, prompts, and permissions |
| `no_send` | Prove zero outbound side effects via isolated call counters or redacted audit logs |

## 3. Execution: Positive Cases, Counterexamples & Independent Re-Read

- Prepare minimal authorized test data, record redacted business keys, execute from real entry points, and **independently re-read** persisted and downstream state.
- Test positive paths first, then negative counterexamples, invalid inputs, and recovery paths.
- Never trigger real notifications, charges, deletes, or production copies just to test; mocked runs never count as real `delivery`.
- Mark unverified gaps honestly as `unverified` when permissions or environments are unavailable.

## 4. Failure Recovery & Delivery

1. Inspect `failed` / `stale` items and `recovery` guidance from `agent-harness accept TASK_ID`.
2. Trace the first deviation across user action -> request -> response -> logs -> persisted data -> downstream; check existing state before retrying writes.
3. Stop after two failed rounds without new evidence and switch diagnostic hypotheses.
4. Run registered scenarios via `agent-harness verify-suite` (never self-reported) and record remaining checks via `agent-harness evidence` with `--watch` and `--proof`.
5. Complete independent blind review (`agents/requirement-reviewer.md`) before `agent-harness finish`. Never equate "compiled" or "HTTP 200" with "business requirement satisfied".
