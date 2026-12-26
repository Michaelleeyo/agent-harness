# ADR-002: L1–L5 Evidence Levels and File-Snapshot Staleness

- **Status**: Accepted

## Context

Two frequent coding-agent failure modes are: (1) editing code after tests pass and finishing with stale test logs, and (2) marking criteria `passed` after only static inspection.

## Decision

1. **Evidence Levels (L1–L5)**: Automatically enforce minimum evidence levels by profile (`fix`, `release`, `visual`) and require SHA-256-verified proof artifacts for high-confidence checks.
2. **Automatic Staleness**: Record a project baseline snapshot at task creation and bind evidence to watched file hashes (or a full snapshot digest). Any subsequent modification to source files, proof files, or `cases.json` definitions automatically downgrades prior checks to `stale`.

## Consequences

- **Benefits**: Blocks post-edit unverified completions and detects tampered proof artifacts.
- **Boundary**: Guarantees freshness and integrity of evidence, while test assertion quality still depends on well-designed test suites.
