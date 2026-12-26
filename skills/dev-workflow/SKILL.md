---
name: dev-workflow
description: 通用研发工作流统一入口。用于排查、缺陷修复、功能开发、重构与发布验收，串联任务建单、基线快照、按需规范注入、证据提交、独立盲审与知识沉淀。
---

# 确定性研发工作流

大模型负责理解与执行，确定性代码（`agent-harness`）负责状态机、乐观锁、文件快照、L1–L5 证据门禁与独立盲审校验。

## 1 定位预览与歧义澄清

- 保留用户脱敏原话与换行，禁止自行总结改写后建单。
- **歧义门禁（停下来反问）**：当目标范围、运行环境、历史数据兼容或操作授权存在分歧且无法从本地源码消除时，带着选项与后果一次问清，禁止靠猜测直接改动。
- 先检索同类历史经验（`recall_lessons` 或 `agent-harness lessons ... --related`），历史经验仅作线索，不能替代本次证据。

## 2 建单定界

- 改动前调用 `start_task` 或 `agent-harness start`，系统会自动从原话推断意图（只读信号自动锁只读）与 9 类业务影响维度（`time`/`people`/`identity`/`form`/`write`/`external`/`lifecycle`/`ui`/`no_send`），生成实施前决策清单与业务检查项，并锁定项目起始文件快照。
- 结合源码追踪结果按 `docs/standards/business-acceptance.md` 补全 `--impact`、决策表、反例、`--allow-file`（允许修改边界）与 `--require`（自定义验收项）；涉及页面视觉改动时同步遵守 `docs/standards/ui-acceptance.md`。
- 需求追加或变更时调用 `revise_task` / `agent-harness revise` 并传入当前 `revision`，防止并发覆盖。

## 3 实施验证

- 严格遵守建单后动态注入的场景规范（`profiles/`：`debugging` / `frontend` / `sql` / `visual`）。
- 排错遵循“复现 -> 定位（文件:行号）-> 最小化 -> 修复 -> 补防线”，连续两轮未生效立即止损回查假设。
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
