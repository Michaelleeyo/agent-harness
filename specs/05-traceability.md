# 05 · Traceability Matrix（需求追踪矩阵）

下表记录每项核心需求的代码依据、自动化测试验证状态与仍需持续证明的边界。规范约定不能替代程序约束。

| 编号 | 需求目标 | 代码与规范依据 | 自动化测试依据 | 仍需持续证明 |
| --- | --- | --- | --- | --- |
| R01 | 任务状态可追溯、防并发覆盖 | [tasks.py](../agent_harness/tasks.py)（追加式 SQLite + `revision` 乐观锁） | [test_tasks_and_locks.py](../tests/test_tasks_and_locks.py) | 多进程高并发写压测 |
| R02 | 完整保留多轮用户原话、拦截凭据 | [tasks.py](../agent_harness/tasks.py)（`raw_request` / `requests` / `SECRET_PATTERN`） | [test_tasks_and_locks.py](../tests/test_tasks_and_locks.py) | 复杂多行转义与新型凭据模式 |
| R03 | 防止主 Agent 自查漏项直接结单 | [recheck.py](../agent_harness/recheck.py)、[requirement-reviewer.md](../agents/requirement-reviewer.md) | [test_recheck_gate.py](../tests/test_recheck_gate.py)、[run_demo.py](../examples/demo-app/run_demo.py) | 独立上下文模型对语义真值的长期准确率 |
| R04 | 防止改后复用过期证据或篡改附件 | [acceptance.py](../agent_harness/acceptance.py)（基线快照、文件与附件 SHA-256 自动 `stale`） | [test_acceptance_and_stale.py](../tests/test_acceptance_and_stale.py) | 大型仓库增量快照性能优化 |
| R05 | 区分静态检查与真实运行证据 | [acceptance.py](../agent_harness/acceptance.py)（L1–L5 最低等级 + 强制 `proof`） | [test_acceptance_and_stale.py](../tests/test_acceptance_and_stale.py) | L4/L5 真实端到端与视觉基线自动采集插件 |
| R06 | 自动识别只读意图与 9 类业务影响维度 | [impact.py](../agent_harness/impact.py)、[acceptance.py](../agent_harness/acceptance.py)（`infer_intent`）、[business-acceptance.md](../docs/standards/business-acceptance.md) | [test_impact_and_infer.py](../tests/test_impact_and_infer.py) | 隐含否定句与多领域表达的边界覆盖 |
| R07 | 防止只读越权与高危命令执行 | [hooks.py](../agent_harness/hooks.py)、[grants.py](../agent_harness/grants.py) | [test_hooks.py](../tests/test_hooks.py)、CI 钩子管道检查 | 更多客户端工具名与自定义沙箱适配 |
| R08 | 知识卡检索、跨项目脱敏晋升与过期/替换淘汰 | [knowledge.py](../agent_harness/knowledge.py)、[experience.py](../agent_harness/experience.py)（`--portable` 剥离 + `expires`/文件哈希失效 + `supersede` 替换） | [test_experience_loop.py](../tests/test_experience_loop.py) | 多人协作下的候选卡审核合并工作流 |
| R09 | 跨客户端零摩擦接入与跨项目扩展 | [server.py](../agent_harness/server.py)、[client_config.py](../agent_harness/client_config.py)、[adapters/base.py](../agent_harness/adapters/base.py) | [test_client_config.py](../tests/test_client_config.py) | Claude / Codex / Gemini / OpenCode 真实跨模型对比实测 |
| R10 | 需求澄清硬门禁（未定不许开工）与角色规范 | [clarify.py](../agent_harness/clarify.py)、[hooks.py](../agent_harness/hooks.py)、[agents/](../agents/requirement-analyst.md)（文档层 4 类角色规范） | [test_clarify_runner_handoff.py](../tests/test_clarify_runner_handoff.py) | 内置或客户端侧自动子智能体调度；自动从模糊需求生成澄清选项 |
| R11 | 机器验收执行器（防伪造）与跨会话续办交接 | [runner.py](../agent_harness/runner.py)（`verify`/`verify-suite` + `case_sha256`）、[tasks.py](../agent_harness/tasks.py)（`pause`/`resume`/`handoff`） | [test_clarify_runner_handoff.py](../tests/test_clarify_runner_handoff.py)、[run_demo.py](../examples/demo-app/run_demo.py) | 更多运行态探针（如无头浏览器视觉基线采集） |
