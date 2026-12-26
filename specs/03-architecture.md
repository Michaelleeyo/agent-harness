# 03 · Architecture

```mermaid
flowchart TB
    User["User (Natural Language)"] --> Client["Coding Agent Client\n(CLI / MCP / Hooks / Skills)"]

    subgraph ControlPlane["Deterministic Control Plane (agent_harness)"]
        Hooks["Lifecycle Hooks\nSessionStart · PreToolUse · Stop"]
        Clarify["Clarification Gate\nScope · Actors · Criteria"]
        Ledger["Task Ledger (SQLite)\nAppend-Only · Optimistic Lock · Handoff"]
        Accept["Acceptance & Impact Engine\n9 Dimensions · L1-L5 · SHA-256 Staleness"]
        Runner["Machine Verification Runner\nverify-suite · case_sha256 Anti-Spoofing"]
        Recheck["Blind Review Gate\nDigest Packet · Clause Coverage · Severity"]
        Exp["Knowledge & Experience Loop\nCard Search · Expiry/Supersede · Portable Promote"]
        Grants["Host Grants\nRead-Only File / Env Scope"]
    end

    subgraph Adapters["Pluggable Project Adapters"]
        Local["LocalAdapter (Default)"]
        Custom["Custom Platform Adapter"]
    end

    Client --> Hooks
    Client --> Ledger
    Ledger --> Clarify
    Ledger --> Accept
    Accept --> Runner
    Accept --> Recheck
    Ledger --> Exp
    Client --> Grants
    Accept --> Adapters
```

## Layer Responsibilities

1. **Discipline & Role Layer (`skills/`, `profiles/`, `agents/`)**: Provides workflow checklists, anti-rationalization tables, progressive profiles, and documentation-layer role specs; holds no state or permissions.
2. **Protocol & Hook Layer (`cli.py`, `server.py`, `hooks/`, `client_config.py`)**: Exposes CLI, least-privilege MCP stdio tools, lifecycle hooks, and client config generation.
3. **Deterministic Control Plane (`tasks.py`, `clarify.py`, `impact.py`, `acceptance.py`, `runner.py`, `recheck.py`, `grants.py`, `knowledge.py`, `experience.py`)**: Pure Python stdlib enforcement based on disk snapshots, hashes, and state transitions.
4. **Project Adapter Layer (`adapters/`)**: Decouples repository snapshotting, file fingerprinting, and optional static probes via `ProjectAdapter`.
