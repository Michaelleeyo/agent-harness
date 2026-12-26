# 03 · Architecture

```mermaid
flowchart TB
    User["用户（自然语言原话）"] --> Client["编码 Agent 客户端\n（CLI / MCP / Hooks / Skills）"]

    subgraph ControlPlane["确定性控制面（agent_harness）"]
        Hooks["生命周期钩子\nSessionStart · PreToolUse · Stop"]
        Ledger["SQLite 任务账本\n追加式快照 · 乐观锁"]
        Accept["验收门禁引擎\nL1–L5 证据 · SHA-256 快照 · 自动过期"]
        Recheck["独立盲审门禁\nDigest 复核包 · 分句覆盖 · 严重度分级"]
        Exp["经验沉淀闭环\n自动捕获 · 分层召回 · 候选卡晋升"]
        Grants["宿主机授权校验\n只读授权文件 / 环境白名单"]
    end

    subgraph Adapters["可插拔项目适配层"]
        Local["LocalAdapter（默认本地适配器）"]
        Custom["自定义平台适配器"]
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
