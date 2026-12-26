"""Read-only lifecycle hooks for coding agent clients (SessionStart, PreToolUse, Stop)."""
from __future__ import annotations

import re
from pathlib import Path
from agent_harness import acceptance, clarify, paths, tasks

EDIT_TOOLS = {"Edit", "Write", "MultiEdit"}
DANGEROUS_BASH = re.compile(
    r"(?i)(?:\bgit\s+push\b[^\n]*(?:--force\b|-f\b|--force-with-lease\b)"
    r"|\brm\s+-[a-zA-Z]*r[a-zA-Z]*f[a-zA-Z]*\s+(?:/\s*$|/\s|~\s*$|~/\s*$))"
)


def _open_tasks() -> list[dict]:
    if not paths.db_path().exists():
        return []
    rows = [t for t in tasks.read() if t["status"] != "done"]
    return sorted(rows, key=lambda t: (t["updated"], t["id"]), reverse=True)


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (OSError, ValueError):
        return False


def pre_tool_use(payload: dict, strict: bool = False) -> tuple[str, str]:
    """Evaluate a PreToolUse event and return (decision, message) in {'allow', 'warn', 'block'}."""
    if not isinstance(payload, dict):
        return "allow", ""
    tool = payload.get("tool_name") or payload.get("tool") or ""
    tool_input = payload.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        return "allow", ""

    if tool == "Bash":
        command = str(tool_input.get("command") or "")
        if not command.strip():
            return "allow", ""
        try:
            tasks.required(command)
        except ValueError:
            return "block", "[agent-harness] Blocked command containing suspected credentials or secrets."
        if DANGEROUS_BASH.search(command):
            return "block", "[agent-harness] Blocked irreversible high-risk shell command."
        return "allow", ""

    if tool in EDIT_TOOLS:
        raw_path = tool_input.get("file_path") or tool_input.get("path") or ""
        if not raw_path:
            return "allow", ""
        target = Path(raw_path).expanduser()
        active = [tasks.read(row["id"]) for row in _open_tasks() if row["status"] == "active"]
        matched = [
            t for t in active if t.get("project_root") and _is_within(target, Path(t["project_root"]))
        ]
        if matched:
            for task in matched:
                if acceptance.is_readonly_scope(task, task.get("acceptance") or {}):
                    return (
                        "block",
                        f"[agent-harness] Task '{task['id']}' is read-only; editing {raw_path} is blocked.",
                    )
                pending_clarify = clarify.pending_reasons(task)
                if pending_clarify:
                    return (
                        "block",
                        f"[agent-harness] Task '{task['id']}' has an unresolved clarification gate "
                        f"({'; '.join(pending_clarify[:2])}); confirm scope, actors, and criteria before editing {raw_path}.",
                    )
            return "allow", ""
        if _is_within(target, paths.BASE):
            return "allow", ""
        if not active:
            msg = f"[agent-harness] Editing {raw_path} without an active task baseline; start a task first."
            return ("block" if strict else "warn"), msg
    return "allow", ""


def session_start(limit: int = 5) -> str:
    """Summarize open tasks at session start so agents resume instead of duplicating."""
    rows = _open_tasks()
    if not rows:
        return ""
    lines = ["[agent-harness] Open tasks found. Review before creating a new task:"]
    for row in rows[:limit]:
        next_step = f" | next: {row['next']}" if row.get("next") else ""
        lines.append(
            f"- {row['id']} (r{row['revision']}, {row['status']}) "
            f"[{row['workspace']}/{row['project']}/{row['env']}] {row['title']}{next_step}"
        )
    if len(rows) > limit:
        lines.append(f"- ... and {len(rows) - limit} more (run `agent-harness list`)")
    return "\n".join(lines)


def stop_check(limit: int = 5) -> tuple[str, list[dict]]:
    """Report active tasks that have not yet satisfied acceptance or blind review gates."""
    rows = [t for t in _open_tasks() if t["status"] == "active"]
    if not rows:
        return "", []
    pending: list[dict] = []
    for row in rows[:limit]:
        try:
            report = tasks.report(row["id"])
        except Exception:
            continue
        verdict = report.get("verdict")
        if verdict == "passed":
            continue
        detail = "; ".join((report.get("reasons") or report.get("todo") or [])[:3])
        pending.append(
            {
                "id": row["id"],
                "revision": row["revision"],
                "title": row["title"],
                "verdict": verdict,
                "detail": detail,
            }
        )
    if not pending:
        return "", []
    lines = ["[agent-harness] Active tasks with unfinished verification or blind review gates:"]
    for item in pending:
        suffix = f": {item['detail']}" if item["detail"] else ""
        lines.append(f"- {item['id']} (r{item['revision']}, {item['verdict']}) {item['title']}{suffix}")
    return "\n".join(lines), pending
