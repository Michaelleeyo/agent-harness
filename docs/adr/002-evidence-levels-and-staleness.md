# ADR-002: L1–L5 Evidence Levels and File-Snapshot Staleness

- **Status**: Accepted

## Context

常见 Agent 失败案例之一是“测试先跑过了，后来又顺手改了两行代码，直接拿旧测试输出结单”，或者“仅静态看了一眼代码就标 `passed`”。

## Decision

1. **分级证据（L1–L5）**：按任务类型（`fix` / `release` / `visual`）自动施加最低证据等级，高风险项必须附带可校验 SHA-256 的脱敏证据文件（`proof`）。
2. **自动过期（Staleness）**：建单时记录项目基线快照，提交证据时绑定跟踪文件哈希（或全项目快照哈希）。评估时若源码或证据文件 SHA-256 发生变化，对应检查项自动降级为 `stale`，阻断结单。

## Consequences

- **收益**：彻底阻断“改后未重测”和“事后篡改证据文件”。
- **边界**：程序保障证据的新鲜度与完整性，但仍需配合真实测试脚本保证断言本身有效。
