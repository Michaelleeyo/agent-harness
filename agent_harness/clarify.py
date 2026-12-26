"""Pre-implementation requirement clarification gate.

Blocks coding edits (via PreToolUse) and task completion when scope, actors/roles,
or acceptance criteria remain unconfirmed or open questions are unresolved.
"""
from __future__ import annotations

from datetime import datetime, timezone


def initial_state(
    open_questions: list[str] | None = None,
    require_clarification: bool = False,
    actors: str | None = None,
    scope_confirmed: bool = False,
    criteria_confirmed: bool = False,
) -> dict:
    """Create initial clarification gate state on task creation."""
    questions = [q.strip() for q in (open_questions or []) if isinstance(q, str) and q.strip()]
    needs_gate = bool(questions) or require_clarification
    if not needs_gate:
        return {
            "status": "resolved",
            "scope_confirmed": True,
            "actors_confirmed": True,
            "criteria_confirmed": True,
            "actors": actors or "",
            "open_questions": [],
            "resolutions": {},
        }
    return {
        "status": "pending",
        "scope_confirmed": bool(scope_confirmed),
        "actors_confirmed": bool(actors),
        "criteria_confirmed": bool(criteria_confirmed),
        "actors": (actors or "").strip(),
        "open_questions": questions,
        "resolutions": {},
    }


def resolve(
    current: dict | None,
    *,
    scope_confirmed: bool | None = None,
    actors: str | None = None,
    criteria_confirmed: bool | None = None,
    answers: dict[str, str] | None = None,
) -> dict:
    """Update clarification state and transition to 'resolved' only when all gates are satisfied."""
    state = dict(current or initial_state())
    resolutions = dict(state.get("resolutions") or {})
    if answers:
        for q, ans in answers.items():
            if isinstance(q, str) and isinstance(ans, str) and q.strip() and ans.strip():
                resolutions[q.strip()] = ans.strip()

    if scope_confirmed is not None:
        state["scope_confirmed"] = bool(scope_confirmed)
    if actors is not None and actors.strip():
        state["actors"] = actors.strip()
        state["actors_confirmed"] = True
    if criteria_confirmed is not None:
        state["criteria_confirmed"] = bool(criteria_confirmed)

    remaining = [q for q in state.get("open_questions", []) if q not in resolutions]
    state["open_questions"] = remaining
    state["resolutions"] = resolutions

    if (
        state.get("scope_confirmed")
        and state.get("actors_confirmed")
        and state.get("criteria_confirmed")
        and not remaining
    ):
        state["status"] = "resolved"
        state["resolved_at"] = datetime.now(timezone.utc).isoformat()
    else:
        state["status"] = "pending"
    return state


def pending_reasons(task: dict) -> list[str]:
    """Return blocking clarification reasons if the task has not cleared the clarification gate."""
    gate = task.get("clarification")
    if not isinstance(gate, dict) or gate.get("status") != "pending":
        return []
    reasons: list[str] = []
    if not gate.get("scope_confirmed"):
        reasons.append("Clarification gate: scope is not confirmed")
    if not gate.get("actors_confirmed"):
        reasons.append("Clarification gate: target roles/actors are not confirmed")
    if not gate.get("criteria_confirmed"):
        reasons.append("Clarification gate: acceptance criteria are not confirmed")
    for q in gate.get("open_questions") or []:
        reasons.append(f"Clarification gate: unresolved question '{q}'")
    return reasons
