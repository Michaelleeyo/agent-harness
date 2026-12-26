"""Optional MCP stdio server. Read-only by default; task writes require AGENT_HARNESS_TASKS=1."""
from __future__ import annotations

import os
from typing import Literal, Optional
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from agent_harness import acceptance, experience, guidance, knowledge, paths, runner, tasks


class StrictServer(FastMCP):
    """Reject undeclared tool arguments to prevent silent schema drift."""

    async def call_tool(self, name, arguments):
        tool = next((t for t in await self.list_tools() if t.name == name), None)
        if tool and set(arguments or {}) - set(tool.inputSchema["properties"]):
            raise ValueError("Undeclared tool arguments are not allowed")
        return await super().call_tool(name, arguments)


server = StrictServer(
    "agent-harness",
    instructions=(
        "Deterministic task, evidence, and blind-review harness. "
        "Read-only by default; set AGENT_HARNESS_TASKS=1 to enable local task lifecycle tools."
    ),
)
READONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
WRITE_LOCAL = ToolAnnotations(readOnlyHint=False, openWorldHint=False)


@server.tool(annotations=READONLY)
def list_tasks(workspace: Optional[str] = None, project: Optional[str] = None, limit: int = 20) -> str:
    """List recent tasks and their current revision and next-step checkpoints."""
    return paths.dump(tasks.recent(workspace=workspace, project=project, limit=limit))


@server.tool(annotations=READONLY)
def inspect_task(task: str, markdown: bool = False) -> str:
    """Evaluate a task's current acceptance status, file diffs, and blind review packet."""
    report = tasks.report(task)
    return acceptance.render(report) if markdown else paths.dump(report)


@server.tool(annotations=READONLY)
def recall_lessons(
    workspace: str,
    project: str,
    env: Literal["local", "dev", "staging", "prod"] = "local",
    profiles: Optional[list[str]] = None,
    query: str = "",
    include_related: bool = True,
    include_candidates: bool = False,
) -> str:
    """Recall tiered lessons and matching knowledge cards for a workspace/project."""
    return paths.dump(
        {
            "cards": knowledge.search(
                query,
                workspace=workspace,
                project=project,
                profiles=profiles,
                include_candidates=include_candidates,
            ),
            "lessons": experience.recall(
                workspace, project, env, profiles=profiles, include_related=include_related
            ),
        }
    )


@server.tool(annotations=READONLY)
def handoff_task(task: str, markdown: bool = False) -> str:
    """Return a machine-verified handoff brief for resuming a task in a fresh session."""
    pkt = tasks.handoff(task)
    return tasks.render_handoff(pkt) if markdown else paths.dump(pkt)


def start_task(
    task: str,
    project_root: str,
    requirement: str,
    intent: Optional[Literal["diagnosis", "fix", "release"]] = None,
    workspace: str = "default",
    project: Optional[str] = None,
    env: Literal["local", "dev", "staging", "prod"] = "local",
    impact: Optional[list[str]] = None,
    channel: Optional[Literal["write", "external"]] = None,
    scenario: Optional[list[str]] = None,
    require_clarification: bool = False,
    open_questions: Optional[list[str]] = None,
    actors: Optional[str] = None,
    require: Optional[list[str]] = None,
    allow_file: Optional[list[str]] = None,
) -> str:
    """Create a task (auto-inferring intent & impact dimensions), snapshot baseline, and return guidance."""
    created = tasks.update(
        task,
        "new",
        0,
        project_root=project_root,
        requirement=requirement,
        intent=intent,
        workspace=workspace,
        project=project,
        env=env,
        impact=impact,
        channel=channel,
        scenario=scenario,
        require_clarification=require_clarification,
        open_questions=open_questions,
        actors=actors,
        require=require,
        allow_file=allow_file,
    )
    return paths.dump(
        {
            "task": created,
            "guidance": list(guidance.instructions(created["acceptance"])),
            "knowledge_cards": knowledge.search(
                requirement,
                workspace=created["workspace"],
                project=created["project"],
                profiles=created["acceptance"]["profiles"],
            ),
            "lessons": experience.recall(
                created["workspace"],
                created["project"],
                created["env"],
                profiles=created["acceptance"]["profiles"],
                include_related=True,
            ),
        }
    )


def resolve_clarification(
    task: str,
    revision: int,
    scope_confirmed: Optional[bool] = None,
    actors: Optional[str] = None,
    criteria_confirmed: Optional[bool] = None,
    answers: Optional[dict[str, str]] = None,
) -> str:
    """Confirm scope, actors, acceptance criteria, and resolve open clarification questions."""
    return paths.dump(
        tasks.update(
            task,
            "progress",
            revision,
            clarify={
                "scope_confirmed": scope_confirmed,
                "actors": actors,
                "criteria_confirmed": criteria_confirmed,
                "answers": answers or {},
            },
            note="Resolved requirement clarification",
            next="Proceed with implementation",
        )
    )


def run_verification(
    task: str,
    case: Optional[str] = None,
    verified_env: Literal["local", "dev", "staging", "prod"] = "local",
) -> str:
    """Execute one registered verification case (or the full suite when case is omitted)."""
    if case:
        return paths.dump(runner.run_case(task, case, verified_env=verified_env))
    return paths.dump(runner.run_suite(task, verified_env=verified_env))


def pause_task(
    task: str,
    revision: int,
    note: str,
    next_step: str,
    blocked: bool = False,
) -> str:
    """Pause or block an active task with a verified checkpoint."""
    return paths.dump(tasks.update(task, "block" if blocked else "pause", revision, note=note, next=next_step))


def resume_task(
    task: str,
    revision: int,
    scope: Optional[str] = None,
    note: str = "Resumed task",
    next_step: str = "Re-check status and continue",
) -> str:
    """Resume a paused or blocked task and inspect any offline file changes."""
    return paths.dump(tasks.update(task, "resume", revision, scope=scope, note=note, next=next_step))


def revise_task(
    task: str,
    revision: int,
    requirement: str,
    append: bool = True,
    intent: Optional[Literal["diagnosis", "fix", "release"]] = None,
    impact: Optional[list[str]] = None,
    channel: Optional[Literal["write", "external"]] = None,
    require: Optional[list[str]] = None,
    allow_file: Optional[list[str]] = None,
) -> str:
    """Append follow-up instructions or replace the active requirement under optimistic locking."""
    return paths.dump(
        tasks.update(
            task,
            "revise",
            revision,
            requirement=requirement,
            append=append,
            intent=intent,
            impact=impact,
            channel=channel,
            require=require,
            allow_file=allow_file,
        )
    )


def submit_evidence(
    task: str,
    revision: int,
    label: str,
    state: Literal["passed", "failed", "na", "unverified"],
    observed: str,
    source: str,
    level: Optional[int] = None,
    proof: Optional[str] = None,
    watch: Optional[list[str]] = None,
    verified_env: Literal["local", "dev", "staging", "prod"] = "local",
) -> str:
    """Record verification evidence bound to file hashes and proof artifacts."""
    tasks.update(
        task,
        "progress",
        revision,
        check=[label, state, observed, source],
        level=level,
        proof=proof,
        watch=watch,
        verified_env=verified_env,
    )
    return paths.dump(tasks.report(task))


def submit_review(
    task: str,
    revision: int,
    digest: str,
    coverage: list[dict[str, str]],
    counterexample: str,
    scope_check: str,
    findings: list[dict[str, str]],
) -> str:
    """Submit an independent blind review matching the current review packet digest."""
    review = {
        "digest": digest,
        "coverage": coverage,
        "counterexample": counterexample,
        "scope_check": scope_check,
        "findings": findings,
    }
    tasks.update(
        task,
        "progress",
        revision,
        recheck=review,
        note="Submitted independent blind review",
        next="Verify completion gate",
    )
    return paths.dump(tasks.report(task))


def finish_task(task: str, revision: int, note: str = "Verified and completed") -> str:
    """Finish a task only when every acceptance and blind review gate passes."""
    return paths.dump(tasks.update(task, "finish", revision, note=note)["delivery"])


if os.environ.get("AGENT_HARNESS_TASKS") == "1":
    for fn in (
        start_task,
        revise_task,
        resolve_clarification,
        submit_evidence,
        run_verification,
        submit_review,
        pause_task,
        resume_task,
        finish_task,
    ):
        server.tool(annotations=WRITE_LOCAL)(fn)


if __name__ == "__main__":
    server.run(transport="stdio")
