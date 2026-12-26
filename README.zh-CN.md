# agent-harness

[English](README.md) | **简体中文**

**面向编码 Agent 的确定性工程护栏（Deterministic engineering harness for coding agents）。**

> 让大模型负责理解与执行，让确定性代码负责状态、证据、独立复核、权限与知识沉淀。

`agent-harness` 是一个零核心依赖（Python 标准库）、客户端无关的研发工作流底座。它不替代大模型或编码客户端，而是给编码 Agent 套上一层可验证的确定性护栏，解决长对话与复杂改动中的 **原话丢失、改后未重测、自查漏项、越权改文件、经验流失** 五类高频工程失效。

---

## 核心架构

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

## 核心特性

- **乐观锁任务账本**（[tasks.py](agent_harness/tasks.py)）：SQLite 追加式快照 + `revision` 并发冲突拦截 + 多轮完整原话留存（`requests`）+ 凭据自动拦截。
- **L1–L5 证据等级与自动过期**（[acceptance.py](agent_harness/acceptance.py)）：建单锁定项目文件基线；证据绑定跟踪文件与附件 SHA-256；源码或证据文件一旦变动，旧结论自动降级为 `stale`。
- **独立盲审与严重度分级门禁**（[recheck.py](agent_harness/recheck.py)、[requirement-reviewer.md](agents/requirement-reviewer.md)）：对 `fix` / `release` 任务生成带 `digest` 的盲审数据包，校验原话逐句覆盖、反例与改动边界；仅 `critical` / `required` 阻断结单，`optional` / `nit` 留档不误杀。
- **分级生命周期钩子**（[hooks/](hooks/README.md)）：`SessionStart` 防重复建单、`PreToolUse` 事前拦截只读越权/凭据泄露/高危命令、`Stop` 提醒未过门禁任务。
- **最小权限 MCP 服务**（[server.py](agent_harness/server.py)）：默认纯只读；显式开启 `AGENT_HARNESS_TASKS=1` 后暴露结构化任务生命周期工具；拒绝未声明参数。
- **渐进式场景规范与反合理化纪律**（[skills/dev-workflow/](skills/dev-workflow/SKILL.md)、[profiles/](profiles/)）：命中 `fix` / `release` / `sql` / `visual` 时按需注入对应规范，配合反合理化表减少跳步。
- **知识沉淀与候选卡晋升闭环**（[experience.py](agent_harness/experience.py)）：结单自动捕获复核反例与文件线索，支持同环境 → 跨环境 → 跨项目脱敏三层召回，并可一键 `promote` 为候选知识卡。

---

## 30 秒反例演练（Proof by Failure）

仓库内置了一个零依赖的迷你示例项目 [examples/demo-app/](examples/demo-app/)（订单附件服务），直接演示“主 Agent 全部自查通过，却被确定性门禁精准拦下”的完整闭环：

```sh
python3 examples/demo-app/run_demo.py
```

脚本会在临时目录中真实执行以下 6 步：

1. **建单锁定**：登记需求「支持多附件保存，同时兼容历史单附件数据」，锁定源码基线快照。
2. **主 Agent 偷懒自查**：仅实现并验证多附件保存，所有已列检查项标记 `passed`，尝试结单 → **门禁拒绝（缺少独立盲审）**。
3. **独立盲审拦截**：Reviewer 提交 `required` 级问题「未覆盖历史单附件兼容」→ **结单阻断**。
4. **修复触发证据失效**：补修单附件兼容代码 → **系统检测到文件哈希变化，先前通过的证据自动降级为 `stale`**。
5. **重验与复核通过**：重跑测试生成新证据，提交包含 `nit` 建议的通过复核 → **允许结单并冻结交付报告**。
6. **自动沉淀经验**：自动写入经验库并演示 `promote --dry-run` 生成脱敏候选知识卡。

---

## 快速开始

需要 Python 3.9+（核心功能零第三方依赖）：

```sh
# 1. 可编辑安装
pip install -e .

# 2. 运行全部单元测试
python3 -m unittest discover -s tests -v

# 3. 运行 30 秒反例演示
python3 examples/demo-app/run_demo.py
```

### 常用 CLI 命令

```sh
agent-harness init
agent-harness start TASK-01 /path/to/repo "支持多附件保存，同时兼容历史单附件数据" --intent fix --allow-file app.py
agent-harness evidence TASK-01 1 regression passed "pytest 12 passed" "pytest" --level 3 --proof /tmp/test.log --watch app.py
agent-harness recheck TASK-01
agent-harness recheck TASK-01 --revision 2 --file review.json
agent-harness finish TASK-01 3
agent-harness accept TASK-01 --markdown --at-finish
agent-harness lessons default my-repo --related
agent-harness promote TASK-01 --dry-run
```

### 可选 MCP 服务

```sh
pip install -e '.[mcp]'
# 默认只读
python3 -m agent_harness.server
# 开启本地任务生命周期写入工具
AGENT_HARNESS_TASKS=1 python3 -m agent_harness.server
```

---

## 目录导航

| 目录 | 说明 |
| --- | --- |
| [agent_harness/](agent_harness/) | 确定性控制面核心包（任务账本、证据门禁、盲审、钩子、经验、MCP、适配器） |
| [agents/](agents/) | 独立盲审角色规范（[requirement-reviewer.md](agents/requirement-reviewer.md)） |
| [hooks/](hooks/README.md) | 客户端无关的 `SessionStart` / `PreToolUse` / `Stop` 钩子 |
| [profiles/](profiles/) | 按命中场景动态注入的工程规范（`debugging` / `frontend` / `sql` / `visual`） |
| [skills/](skills/dev-workflow/SKILL.md) | 遵循 `agentskills.io` 结构的统一研发工作流 Skill |
| [examples/demo-app/](examples/demo-app/) | 零依赖迷你示例项目与端到端反例演练脚本 |
| [specs/](specs/01-vision.md) | 愿景、需求矩阵、架构与四阶段工作流规格 |
| [docs/adr/](docs/adr/) | 核心架构决策记录（ADR-001 ~ ADR-003） |
| [tests/](tests/) | 隔离单元测试套件（乐观锁、自动过期、盲审门禁、钩子、经验闭环） |

---

## 已知边界（Limitations & Non-Goals）

- **结构门禁 ≠ 语义真值**：确定性代码能强校验原话留存、分句覆盖结构、文件快照一致性与证据新鲜度，但无法替代真正独立上下文中的模型去判断复核理由是否充分真实。
- **本地控制面**：当前默认面向单机 SQLite 工作区，不包含多租户远端调度或内置 LLM API 调用（保持对任意编码客户端和模型提供商的中立）。
