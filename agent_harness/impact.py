"""Cross-application impact dimension engine.

Derives pre-implementation decisions and independent business verification checks
directly from verbatim requirements. Nothing here grants permission to act.
"""
from __future__ import annotations

import re

# dimension -> (signal regex, pre-implementation decision, {check_label: expected_observation})
RULES: dict[str, tuple[str, str, dict[str, str]]] = {
    "time": (
        r"(?i)时间|日期|有效期|到期|截止|时区|跨天|起止|期限|\b(?:time|date|deadline|expir\w*|timezone|ttl|schedule)\b",
        "Determine precedence, timezone, precision, null handling, and inclusive/exclusive boundary ownership",
        {
            "time_boundary": "Compare before-boundary, exact-boundary, after-boundary, and null values across UI and server",
            "time_invalid": "Verify invalid values, inverted ranges, and legacy defaults show visible errors without corrupting data",
        },
    ),
    "people": (
        r"(?i)人员|成员|收件人|接收人|名单|用户集合|批量分配|参与人|受众|\b(?:users?|members?|recipients?|audience|roster|participants?)\b",
        "Clarify set source, exclusion rules, deduplication key, and multi-role conflict precedence",
        {
            "set_diff": "Compare actual output against an independently computed expected set with no missing or extra entries",
            "set_counterexample": "Cover excluded states, duplicate identities, invalid IDs, and empty sets",
        },
    ),
    "identity": (
        r"(?i)角色|权限|身份|账号|代理|代办|代发|发送人|操作人|\b(?:role|permission|authz|identity|impersonat\w*|actor|delegate)\b",
        "Separate login principal, execution credential, business owner, and target recipient; never conflate them",
        {
            "identity_authz": "Verify both allowed and denied paths, confirming actual execution identity and object scope",
        },
    ),
    "form": (
        r"(?i)表单|填写|弹窗|抽屉|回填|新增页|编辑页|详情页|新建页面|\b(?:form|modal|drawer|prefill|create page|edit page)\b",
        "List all entry points, per-mode defaults, read-only fields, and permitted actions",
        {
            "form_validation": "Verify conditional required fields and submission failures preserve user input with actionable errors",
        },
    ),
    "write": (
        r"(?i)保存|写入|落库|入库|持久化|提交表单|批量更新|\b(?:save|write|persist|upsert|commit|batch update|submit)\b",
        "Define success signal, transaction boundary, unique key, and retry/idempotency strategy",
        {
            "persistence": "Independently re-read target records by business key after submit and verify non-target data is untouched",
            "write_rollback": "Verify failure paths never fake success or leave partial writes; duplicate submits do not create duplicates",
        },
    ),
    "no_send": (
        r"(?!)",
        "Confirm prohibited external side effects and isolated verification method",
        {
            "no_external_send": "Prove prohibited paths trigger zero outbound calls via isolated call counters or redacted audit logs",
        },
    ),
    "external": (
        r"(?i)第三方|外部系统|跨系统|对接|推送|发送|通知|投递|回调|联动同步|\b(?:webhook|third[- ]party|external|notify|notification|push|callback|dispatch)\b",
        "Verify API contract version, execution identity, recipient scope, success criteria, and compensation owner",
        {
            "api_contract": "Verify actual outbound payload required fields, types, auth headers, and response handling against contract",
            "delivery": "Independently verify content, recipient, and final state on the target system by business key",
            "external_failure": "Verify rejection, timeout, error surfacing, and compensation using isolated faults without blind retries",
        },
    ),
    "lifecycle": (
        r"(?i)增删改|生命周期|双向同步|联动同步|同步更新|关联删除|级联删除|\b(?:crud|lifecycle|two[- ]way sync|cascade delete|sync update)\b",
        "Verify correlation keys and supported scope across create, update, and remove transitions",
        {
            "lifecycle_create": "After create, verify primary record, correlation key, and downstream state",
            "lifecycle_update": "After update, re-read to confirm stale values are invalidated without creating duplicates",
            "lifecycle_delete": "On authorized samples, verify cancel/delete downstream state and failure consistency",
        },
    ),
    "ui": (
        r"(?i)交互|布局|配色|样式|组件|按钮|控件|页面改版|\b(?:layout|styling|theme|css|button|widget|redesign|ui)\b",
        "Mark allowed visual change zones and protected UI regions, permissions, and entry points",
        {
            "existing_ux": "Verify entry points, prompts, keyboard/click interactions, and protected regions against pre-change baseline",
        },
    ),
}

HIGH_LEVELS = {"form_validation": 5, "existing_ux": 5}

NEGATED_ACTIONS = re.compile(
    r"(?i)(?:不(?:用|要|需要)?|无需|禁止|仅模拟)(?:实际)?(?:发送|推送|通知|保存|写入|删除)"
    r"|\b(?:do not|don't|never|no|without|mock[- ]only)\s+(?:actually\s+)?(?:send|push|notify|save|write|delete|dispatch)\b"
)
NO_SEND_SIGNAL = re.compile(
    r"(?i)(?:禁止|不要|不允许|无需|不用|不|仅模拟)(?:实际|真实|对外)*(?:发送|推送|投递|通知|外发|实发)"
    r"|\b(?:do not|don't|never|forbid|no)\s+(?:actually\s+|really\s+)?(?:send|push|notify|dispatch|deliver)\b"
)
NO_WRITE_SIGNAL = re.compile(
    r"(?i)禁止写入|不落库|不保存|只读展示|仅展示|仅查看|\b(?:read[- ]?only|do not save|no writes?|never persist)\b"
)


def build(
    text: str,
    profiles: list[str],
    channel: str | None = None,
    explicit: list[str] | tuple[str, ...] | None = None,
    local: bool = True,
) -> tuple[dict[str, str], dict[str, str], dict[str, int]]:
    """Derive (decisions, checks, min_levels) from requirement text and explicit impact flags."""
    if set(profiles) <= {"diagnosis", "sql"}:
        return {}, {}, {}

    found = set(explicit or ())
    unknown = found - set(RULES)
    if unknown:
        raise ValueError(f"Unknown impact dimension(s): {', '.join(sorted(unknown))}")

    if set(profiles) & {"fix", "release", "visual", "api"} or re.search(
        r"(?i)实测|验收|验证|实际测试|\b(?:verify|acceptance|test)\b", text
    ):
        positive = NEGATED_ACTIONS.sub("", text)
        found.update(k for k, (pattern, _, _) in RULES.items() if re.search(pattern, positive))
        if channel == "external":
            found.add("external")
        if channel == "write":
            found.add("write")
        if "visual" in profiles:
            found.add("ui")
        if "external" in found and re.search(r"(?i)同步|联动|\bsync\b", positive):
            found.add("lifecycle")

    if NO_SEND_SIGNAL.search(text):
        if channel == "external":
            raise ValueError("Conflict: requirement forbids outbound sending while verification channel is 'external'")
        found.difference_update(("external", "lifecycle"))
        found.add("no_send")

    if "form" in found and not NO_WRITE_SIGNAL.search(text):
        found.add("write")
    if "lifecycle" in found:
        found.add("write")
    if NO_WRITE_SIGNAL.search(text):
        found.difference_update(("write", "lifecycle"))
    if "external" in found:
        found.add("identity")

    decisions: dict[str, str] = {}
    checks: dict[str, str] = {}
    levels: dict[str, int] = {}
    for key, (_, decision, items) in RULES.items():
        if key not in found:
            continue
        decisions[key] = decision
        for label, expected in items.items():
            checks[label] = expected
            levels[label] = 2 if (local and label != "delivery") else HIGH_LEVELS.get(label, 4)

    return decisions, checks, levels


def recovery(rows: list[dict]) -> str:
    """Return deterministic next-step recovery guidance from evaluated criterion rows."""
    failed = [r["label"] for r in rows if r["state"] == "failed"]
    stale = [r["label"] for r in rows if r["state"] == "stale"]
    pending = [r["label"] for r in rows if r["state"] == "unverified"]
    if failed:
        return (
            "Locate root cause for failed item(s): "
            + ", ".join(failed)
            + ". Inspect inputs, logs, and persisted state; fix and re-run failed + counterexample cases before retrying writes."
        )
    if stale:
        return "Re-verify stale item(s) on current snapshot: " + ", ".join(stale)
    if pending:
        return "Missing required evidence for: " + ", ".join(pending)
    return ""
