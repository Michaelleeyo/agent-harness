# 独立盲审协议速查

1. 导出复核包：`agent-harness recheck TASK_ID`
2. 独立上下文仅读取：复核包（`requests`、`clauses`、`changes`、`evidence`、`digest`）、脱敏 `git diff` 与证据附件。
3. 按 `agents/requirement-reviewer.md` 审查四轴（需求覆盖、反例与兼容、变更边界、数据与权限安全）。
4. 仅 `critical` 与 `required` 阻塞结单；`optional` 与 `nit` 留档供交付参考。
5. 提交复核：`agent-harness recheck TASK_ID --revision REV --file review.json`
6. 复核后若继续修改源码，复核包 `digest` 与文件快照变化会自动使旧证据与旧复核失效，强制重验。
