# ADR-003: Independent Blind Review With Severity Gating

- **Status**: Accepted

## Context

当主执行 Agent 自己拆解验收项、自己改代码、自己验收时，一旦它在第一步就遗漏了用户原话里的隐含约束（例如“兼容历史单附件数据”），所有已登记的验收项都会全绿通过，常规门禁无法察觉漏项。

## Decision

对 `fix` / `release` 任务引入**独立盲审门禁**：

1. 控制面基于多轮原始需求（`requests` 拆句）、当前源码快照摘要、文件差异和证据生成带 `digest` 的复核包。
2. 独立上下文 Reviewer（`agents/requirement-reviewer.md`）只看复核包、脱敏 Diff 与证据附件，不看主执行者的解释。
3. 复核结果必须覆盖全部原话分句、给出 `counterexample` 与 `scope_check`，并对 `findings` 标明严重度：仅 `critical` / `required` 阻塞结单，`optional` / `nit` 留档不误杀。

## Consequences

- **收益**：有效拦截“计划本身漏项”和“顺手越界改动”。
- **已知边界**：程序能够强校验 `digest` 一致性、分句覆盖结构和证据状态，但“复核理由本身是否充分真实”仍依赖真正独立上下文中的模型判断。
