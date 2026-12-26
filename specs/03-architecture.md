# 03 · Architecture

```mermaid
flowchart TB
    User["User (Natural Language)"] --> Client["Coding Agent Client\n(CLI / MCP / Hooks / Skills)"]

    subgraph ControlPlane["Deterministic Control Plane (agent_harness)"]
        Hooks["Lifecycle Hooks\nSessionStart · PreToolUse · Stop"]
        Ledger["Task Ledger (SQLite)\nAppend-only · Optimistic Lock"]
        Accept["Acceptance Engine\nL1-L5 Levels · SHA-256 Snapshots · Auto-Stale"]
        Recheck["Blind Review Gate\nDigest Packet · Clause Coverage · Severity"]
        Exp["Experience Loop\nCapture · Tiered Recall · Card Promotion"]
        Grants["Host Grants\nRead-only File / Env Scope"]
    end

    subgraph Adapters["Pluggable Project Adapters"]
        Local["LocalAdapter (Default)"]
        Custom["Custom Platform Adapter"]
    end

    Client --> Hooks
    Client --> Ledger
    Ledger --> Accept
    Accept --> Recheck
    Ledger --> Exp
    Client --> Grants
    Accept --> Adapters
```

## 分层职责

1. **交互与纪律层（`skills/`、`profiles/`、`agents/`）**：负责把标准工作流、反合理化表与场景规范按需注入上下文，不持有状态与权限。
2. **协议与钩子层（`cli.py`、`server.py`、`hooks/`）**：提供 CLI、MCP stdio 与生命周期钩子入口；MCP 默认只读，不暴露任意 Shell。
3. **确定性控制面（`tasks.py`、`acceptance.py`、`recheck.py`、`grants.py`、`experience.py`）**：纯 Python 标准库实现，所有结单与权限判断均基于磁盘快照、摘要与状态机，不信任模型口头声明。
4. **项目适配层（`adapters/`）**：通过 `ProjectAdapter` 协议隔离具体仓库或业务平台的文件快照、指纹与静态探针逻辑。
