---
name: dev-workflow
description: 通用研发工作流统一入口。用于排查、缺陷修复、功能开发、重构与发布验收，串联任务建单、基线快照、按需规范注入、证据提交、独立盲审与知识沉淀。
---

# 确定性研发工作流

大模型负责理解与执行，确定性代码（`agent-harness`）负责状态机、乐观锁、需求澄清门禁、文件快照、机器验收执行器、L1–L5 证据门禁与独立盲审校验。

## 角色分工规范（文档层约定）

`agents/` 提供四份按阶段划分的角色规范（供 Prompt 编排或由宿主机客户端委派独立子智能体时使用，控制面本身不内置自动调度器）：

- **需求拆解与澄清**（`agents/requirement-analyst.md`）：拆解原话、明确范围/角色/验收标准、决策表与反例。
- **缺陷排查与根因定位**（`agents/bug-investigator.md`）：五步法复现基线、文件:行号根因链、两轮止损与最小改动。
- **页面功能与视觉验收**（`agents/ui-auditor.md`）：改前/改后多视口基线、脱敏遮罩与五维视觉审查。
- **独立盲审复核**（`agents/requirement-reviewer.md`）：仅看复核包、Diff 与证据附件，按 `critical`/`required`/`optional`/`nit` 分级把关。

## 1 定位预览与需求澄清门禁（未定不许开工）

- 保留用户脱敏原话与换行，禁止自行总结改写后建单。
- **需求澄清硬门禁**：范围、角色/操作主体、验收标准或关键歧义未确认前，建单必须带 `--clarify-first` / `--question` 锁定澄清门禁；门禁未解除前，`PreToolUse` 钩子会阻断代码修改，且禁止结单。用户确认后通过 `agent-harness clarify`（或 `resolve_clarification`）解除。
- 先检索同类历史经验（`recall_lessons` 或 `agent-harness lessons ... --related`），历史经验仅作线索，不能替代本次证据。

## 2 建单定界与续办交接

- 改动前调用 `start_task` 或 `agent-harness start`，系统会自动从原话推断意图（只读信号自动锁只读）与 9 类业务影响维度（`time`/`people`/`identity`/`form`/`write`/`external`/`lifecycle`/`ui`/`no_send`），生成实施前决策清单与业务检查项，并锁定项目起始文件快照。
- 结合源码追踪结果按 `docs/standards/business-acceptance.md` 补全 `--impact`、`--scenario`（机器可执行验收用例）、`--allow-file` 与 `--require`；涉及视觉改动同步遵守 `docs/standards/ui-acceptance.md`。
- 需求追加或变更调用 `revise_task` / `agent-harness revise` 并传当前 `revision`。跨会话中断时使用 `pause` / `block` 保存断点，新窗口先调 `handoff` 读取机器核验交接单再 `resume`。

## 3 实施与机器验收执行

- 严格遵守建单后动态注入的场景规范（`profiles/`：`debugging` / `frontend` / `sql` / `visual`）。
- 登记的 `scenario/*` 用例**禁止自报通过**，必须由 `agent-harness verify` / `verify-suite`（或 MCP `run_verification`）由机器真实执行并生成带 `case_sha256` 的防伪证据文件。
- 仅在授权范围内操作，禁止泄露凭据或绕过 `PreToolUse` 钩子。

## 4 证据与独立盲审结单

- 调用 `submit_evidence` 或 `agent-harness evidence` 记录每项验收证据，绑定 `--watch` 源码文件、`--level` 证据等级与 `--proof` 脱敏证据文件。
- 非只读任务（`fix` / `release`）结单前必须按 `agents/requirement-reviewer.md` 完成独立盲审，使用 `agent-harness recheck` 导出复核包并提交结构化复核结果。
- 存在 `critical` 或 `required` 阻塞项时必须先修复并重验（修改源码后旧证据会自动变为 `stale`），全部门禁通过后调用 `finish_task` / `agent-harness finish` 结单。

## 反合理化表（禁止走捷径）

| 常见借口 | 强制要求 |
|---|---|
| 用户原话太长/带换行，先总结成一句再建单 | 必须传完整脱敏原话，禁止改写丢失边界条件 |
| 需求有点模糊，先按常见做法改完再看 | 环境、兼容范围或权限存在分歧必须先问清再改动 |
| 改动只有几行，不用独立盲审或不用验反例 | 非只读任务一律走独立盲审并验证反例 |
| 历史旧数据/旧入口代码没动，肯定不受影响 | 必须核对调用方与历史兼容反例，未验证标 `unverified` |
| 报错了再换个写法试几次 | 连续两轮未生效立即止损，回到复现基线重查根因 |
| 静态检查或口头推演通过，直接标 `passed` | 满足等级要求并附真实脱敏证据文件，未实测严禁标 `passed` |

按需参考：[references/rationalizations.md](references/rationalizations.md) · [references/review-protocol.md](references/review-protocol.md)
