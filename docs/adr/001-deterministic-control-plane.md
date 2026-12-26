# ADR-001: Deterministic Control Plane Over Prompt-Only Discipline

- **Status**: Accepted

## Context

纯 Markdown Skill / Prompt 方案易于分发，但在长对话、多次报错重试或上下文压缩后，模型仍会出现跳过验收、改写原话或覆盖既有状态的问题。

## Decision

将状态存储、并发控制、文件变化检测与结单门禁下沉到零依赖的 Python 确定性控制面：

- 任务状态以追加式 JSON 快照存入本地 SQLite，每次写操作必须携带当前 `revision`（乐观锁）。
- Prompt / Skill 仅负责引导模型按四阶段工作流与反合理化表协作，不充当最终门禁。

## Consequences

- **收益**：状态可回溯、跨会话可恢复、杜绝并发静默覆盖与“口头宣布已完成”。
- **代价**：写操作必须走显式工具调用（CLI 或 MCP），且需要维护一层轻量的状态机代码。
