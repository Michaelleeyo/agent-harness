# agent-harness

[![CI](https://github.com/Michaelleeyo/agent-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/Michaelleeyo/agent-harness/actions/workflows/ci.yml)

**English** | [简体中文](README.zh-CN.md)

**Deterministic engineering harness for coding agents.**

> Let the LLM handle understanding and execution; let deterministic code enforce state, evidence, independent review, permissions, and knowledge capture.

`agent-harness` is a zero-core-dependency (Python standard library), client-agnostic workflow control plane for coding agents. Instead of relying on long prompts and model self-discipline alone, it wraps your agent with verifiable guardrails against the five most common failure modes in long sessions: **requirement drift, stale post-edit evidence, blind-spot self-approval, out-of-scope file edits, and lost operational lessons**.

---

## Architecture

```mermaid
flowchart LR
    U["User Request\n(Verbatim)"] --> A["Coding Agent\n(Skills + Profiles)"]
    A -->|PreToolUse / Stop| H["Lifecycle Hooks\nBlock Secrets & Scope Violations"]
    A -->|CLI / MCP| L["SQLite Task Ledger\nAppend-Only + Optimistic Lock"]
    L --> E["Acceptance Engine\nL1-L5 Evidence + SHA-256 Staleness"]
    E --> R["Independent Blind Review\nDigest Packet + Severity Gate"]
    R -->|Passed| F["Frozen Delivery Report"]
    F --> K["Experience Loop\nTiered Recall + Card Promotion"]
    E --> P["ProjectAdapter\n(LocalAdapter / Custom)"]
```

---

## Key Capabilities

- **Specialist Role Specs (Documentation Layer)** ([agents/](agents/)): Defines 4 role specifications—[requirement-analyst.md](agents/requirement-analyst.md), [bug-investigator.md](agents/bug-investigator.md), [ui-auditor.md](agents/ui-auditor.md), and [requirement-reviewer.md](agents/requirement-reviewer.md)—for prompt-level division of labor (no built-in subagent scheduler; isolated context delegation relies on the host client).
- **Pre-Code Clarification Gate** ([clarify.py](agent_harness/clarify.py), [hooks.py](agent_harness/hooks.py)): Locks editing (via `PreToolUse`) and task completion whenever scope, roles/actors, acceptance criteria, or open questions remain unresolved.
- **Machine-Executed Verification Runner** ([runner.py](agent_harness/runner.py)): Executes registered `.agent-harness/cases.json` scenarios (`verify` / `verify-suite`) with tamper-evident SHA-256 proofs; `scenario/*` checks cannot be self-reported and automatically turn `stale` if the case definition changes.
- **Pause, Resume & Handoff Continuity** ([tasks.py](agent_harness/tasks.py)): First-class `pause` / `block` / `resume` / `handoff` commands and MCP tools preserve checkpoints, detect offline file edits on resume, and generate machine-verified handoff briefs for fresh sessions or other models.
- **Impact Dimension Engine & Auto Intent Inference** ([impact.py](agent_harness/impact.py), [acceptance.py](agent_harness/acceptance.py)): Automatically infers intent (`diagnosis` / `fix` / `release`—locking read-only scope on read-only cues) and derives pre-implementation decisions + business checks across 9 cross-application dimensions (`time`, `people`, `identity`, `form`, `write`, `external`, `lifecycle`, `ui`, `no_send`).
- **Optimistic-Locked Task Ledger** ([tasks.py](agent_harness/tasks.py)): Append-only SQLite snapshots with `revision` conflict checks, verbatim multi-turn request retention (`requests`), and automatic credential redaction blocking.
- **L1–L5 Evidence Levels & Auto-Staleness** ([acceptance.py](agent_harness/acceptance.py)): Captures a SHA-256 project baseline at task creation and binds evidence to watched source files and proof artifacts. Any subsequent source or proof modification automatically downgrades prior checks to `stale`.
- **Independent Blind Review Gate** ([recheck.py](agent_harness/recheck.py), [requirement-reviewer.md](agents/requirement-reviewer.md)): Generates a digest-bound review packet for `fix` / `release` tasks enforcing clause-by-clause coverage, counterexamples, and scope checks. Only `critical` / `required` findings block completion; `optional` / `nit` notes are preserved without false-positive blocks.
- **Tiered Lifecycle Hooks** ([hooks/](hooks/README.md)): `SessionStart` surfaces open tasks to prevent duplicates, `PreToolUse` blocks read-only scope violations, secret leaks, and destructive shell commands (`exit 2`), and `Stop` flags unfinished gates.
- **Least-Privilege MCP Server & Client Setup Generator** ([server.py](agent_harness/server.py), [client_config.py](agent_harness/client_config.py)): Read-only by default (`AGENT_HARNESS_TASKS=1` enables local task lifecycle tools); `agent-harness setup-clients` generates ready-to-use local MCP, Hooks, and Skill configs for Claude Code, Codex, Gemini, and OpenCode.
- **Progressive Profile Disclosure & Anti-Rationalization** ([skills/dev-workflow/](skills/dev-workflow/SKILL.md), [profiles/](profiles/)): Dynamically injects scenario guidance (`debugging`, `frontend`, `sql`, `visual`) only when matched, paired with an anti-rationalization table.
- **Knowledge Cards, Expiry/Supersede & Portable Promotion** ([knowledge.py](agent_harness/knowledge.py), [experience.py](agent_harness/experience.py)): Automatically searches active knowledge cards and tiered lessons at task start and via `knowledge` / `recall_lessons`; automatically filters out `expired`, file-hash `stale`, and `superseded` cards; `promote --portable --supersedes OLD_ID` strips workspace/project/file-hash/task-ID metadata before cross-project sharing and retires outdated cards.

---

## 30-Second Proof-by-Failure Walkthrough

The repository ships with a self-contained, zero-dependency sample project ([examples/demo-app/](examples/demo-app/), an order attachment service) that demonstrates how the deterministic gates catch a shortcutting agent even when every self-declared check is marked `passed`:

```sh
python3 examples/demo-app/run_demo.py
```

The walkthrough runs 6 real steps in a temporary directory:

1. **Start & Baseline**: Records the verbatim requirement (*support multi-attachment saving while preserving legacy single-attachment compatibility*) and locks the file baseline.
2. **Incomplete Self-Check**: The primary agent only implements multi-attachment saving, marks all listed criteria `passed`, and tries to finish → **blocked (missing independent blind review)**.
3. **Blind Review Rejection**: An independent reviewer submits a `required` finding for missing legacy compatibility → **blocked**.
4. **Edit Triggers Staleness**: After fixing legacy compatibility, the harness detects changed file hashes and **automatically marks prior evidence `stale`**.
5. **Re-Verify & Finish**: Re-running tests and submitting a fresh review (with a non-blocking `nit` note) satisfies all gates → **task finishes with a frozen delivery report**.
6. **Lesson Capture & Promotion**: Automatically stores the counterexample lesson and previews a redacted candidate knowledge card via `promote --dry-run`.

---

## Quick Start

Requires Python 3.9+ (zero third-party core dependencies):

```sh
# 1. Editable install
pip install -e .

# 2. Run unit test suite
python3 -m unittest discover -s tests -v

# 3. Run the 30-second proof-by-failure walkthrough
python3 examples/demo-app/run_demo.py
```

### Common CLI Commands

```sh
agent-harness init
agent-harness start TASK-01 /path/to/repo "Support multi-attachment saving; preserve legacy single-attachment compatibility" --scenario unit_tests --clarify-first --allow-file app.py
agent-harness clarify TASK-01 1 --confirm-scope --actors order-editor --confirm-criteria
agent-harness verify-suite TASK-01
agent-harness pause TASK-01 3 --note "Handing off" --next "Run blind review"
agent-harness handoff TASK-01 --markdown
agent-harness resume TASK-01 4 --scope "Scoped modification"
agent-harness recheck TASK-01
agent-harness finish TASK-01 6
agent-harness promote TASK-01 --dry-run
agent-harness setup-clients --enable-tasks
```

### Optional MCP Server

```sh
pip install -e '.[mcp]'
# Read-only by default
python3 -m agent_harness.server
# Enable local task lifecycle tools
AGENT_HARNESS_TASKS=1 python3 -m agent_harness.server
```

---

## Repository Layout

| Path | Description |
| --- | --- |
| [agent_harness/](agent_harness/) | Deterministic control-plane package (ledger, acceptance, blind review, hooks, experience, MCP, adapters) |
| [agents/](agents/) | 4 specialist role definitions ([analyst](agents/requirement-analyst.md), [investigator](agents/bug-investigator.md), [ui-auditor](agents/ui-auditor.md), [reviewer](agents/requirement-reviewer.md)) |
| [hooks/](hooks/README.md) | Client-agnostic `SessionStart`, `PreToolUse`, and `Stop` hooks |
| [profiles/](profiles/) | On-demand engineering profiles (`debugging`, `frontend`, `sql`, `visual`) |
| [skills/](skills/dev-workflow/SKILL.md) | Unified `agentskills.io`-structured development workflow skill |
| [examples/demo-app/](examples/demo-app/) | Zero-dependency sample project and proof-by-failure walkthrough |
| [specs/](specs/01-vision.md) | Vision, requirements, architecture, 4-stage workflow, and [traceability matrix](specs/05-traceability.md) |
| [docs/standards/](docs/standards/business-acceptance.md) | Platform-agnostic [business acceptance](docs/standards/business-acceptance.md) and [UI/visual acceptance](docs/standards/ui-acceptance.md) standards |
| [docs/adr/](docs/adr/) | Architecture Decision Records (ADR-001 ~ ADR-003) |
| [tests/](tests/) | Isolated unit test suite (locks, staleness, blind review gate, hooks, experience loop) |

---

## Known Limitations & Non-Goals

- **Structural Gate ≠ Semantic Ground Truth**: Deterministic code strictly verifies verbatim retention, clause coverage structure, file-snapshot integrity, and evidence freshness, but cannot replace an isolated-context reviewer for judging whether a review rationale is semantically sound.
- **No Built-in Subagent Scheduler**: The 4 specialist definitions under `agents/` are documentation-layer role contracts and prompt orchestration guides; spawning truly isolated reviewer/specialist contexts is delegated to the host coding client.
- **Local Control Plane**: Designed as a lightweight local SQLite harness rather than a multi-tenant remote orchestrator or LLM API wrapper, keeping it neutral across coding clients and model providers.
