# 02 · Requirements

| ID | Requirement | Deterministic Mechanism |
| --- | --- | --- |
| R01 | Auditable task state without silent overwrites | Append-only SQLite snapshots + `revision` optimistic locking |
| R02 | Preserve multi-turn verbatim requests and block secrets | `raw_request` + `requests` history + `SECRET_PATTERN` filter |
| R03 | Prevent primary agent self-approval with omitted constraints | Mandatory blind review packet for `fix`/`release` (`digest`, clause coverage, severity gating) |
| R04 | Prevent reuse of stale or tampered verification evidence | Baseline snapshot + watched file & proof SHA-256 auto-`stale` detection |
| R05 | Distinguish static checks from real runtime verification | L1–L5 minimum evidence levels + mandatory proof artifacts |
| R06 | Auto-infer read-only intent and 9 business impact dimensions | `impact.py` + `acceptance.infer_intent()` + conflict checks |
| R07 | Block read-only edits, unresolved clarifications, and risky commands | Post-edit snapshot check + pre-execution `PreToolUse` hook + `grants.py` |
| R08 | Searchable knowledge cards with expiry, staleness, supersede, and portable promotion | `knowledge.py` + `experience.py` (`--portable`, `expires`, `supersede`) |
| R09 | Zero-friction client onboarding and pluggable project adapters | `server.py` (read-only default MCP) + `client_config.py` + `ProjectAdapter` |
| R10 | Pre-code clarification gate and documentation-layer role specs | `clarify.py` + `hooks.py` + 4 role specs in `agents/` |
| R11 | Anti-spoofing machine verification runner and cross-session handoff | `runner.py` (`verify`/`verify-suite`, `case_sha256`) + `pause`/`resume`/`handoff` |
