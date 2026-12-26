"""Optional MCP stdio server. Read-only by default; task writes require AGENT_HARNESS_TASKS=1."""
from __future__ import annotations

import os
from typing import Literal, Optional
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from agent_harness import acceptance, experience, guidance, paths, tasks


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
    include_related: bool = True,
) -> str:
    """Recall tiered lessons (exact -> other_env -> redacted cross_project counterexamples)."""
    return paths.dump(
        experience.recall(
            workspace, project, env, profiles=profiles, include_related=include_related
        )
    )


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
        require=require,
        allow_file=allow_file,
    )
    return paths.dump({"task": created, "guidance": list(guidance.instructions(created["acceptance"]))})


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
    for fn in (start_task, revise_task, submit_evidence, submit_review, finish_task):
        server.tool(annotations=WRITE_LOCAL)(fn)


if __name__ == "__main__":
    server.run(transport="stdio")
