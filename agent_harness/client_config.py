"""Generate ready-to-use local MCP, Hooks, and Skill configs for popular coding clients.

Writes only to the target output directory (default: data/clients) without mutating
any installed user client configuration.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from agent_harness import paths


def generate(
    root: Path | None = None,
    dest: Path | None = None,
    python_bin: str | None = None,
    enable_tasks: bool = False,
) -> dict:
    """Generate local client integration templates for Claude Code, Codex, Gemini, and OpenCode."""
    repo_root = (root or paths.BASE).resolve()
    out_dir = (dest or (paths.data_dir() / "clients")).resolve()
    python = python_bin or sys.executable

    command = [
        python,
        "-I",
        "-c",
        f"import sys; sys.path.insert(0, {str(repo_root)!r}); from agent_harness.server import server; server.run()",
    ]
    env_block = {"AGENT_HARNESS_TASKS": "1"} if enable_tasks else {}
    stdio: dict = {"command": command[0], "args": command[1:]}
    if env_block:
        stdio["env"] = env_block

    opencode_entry: dict = {"type": "local", "command": command}
    if env_block:
        opencode_entry["environment"] = env_block

    json_configs = {
        "claude/.mcp.json": {"mcpServers": {"agent-harness": {"type": "stdio", **stdio}}},
        "gemini/.gemini/settings.json": {"mcpServers": {"agent-harness": stdio}},
        "opencode/opencode.json": {"mcp": {"agent-harness": opencode_entry}},
    }

    written: list[str] = []
    for rel, payload in json_configs.items():
        target = out_dir / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(str(target))

    codex_path = out_dir / "codex" / "config.toml"
    codex_path.parent.mkdir(parents=True, exist_ok=True)
    codex_lines = [
        "[mcp_servers.agent-harness]",
        f"command = {json.dumps(python)}",
        f"args = {json.dumps(command[1:], ensure_ascii=False)}",
    ]
    if env_block:
        codex_lines += ["", "[mcp_servers.agent-harness.env]", 'AGENT_HARNESS_TASKS = "1"']
    codex_path.write_text("\n".join(codex_lines) + "\n", encoding="utf-8")
    written.append(str(codex_path))

    hooks_src = repo_root / "hooks" / "hooks.json"
    if hooks_src.is_file():
        hooks_text = hooks_src.read_text(encoding="utf-8").replace(
            "/ABS/PATH/TO/agent-harness", str(repo_root)
        )
        hooks_dest = out_dir / "claude" / "hooks.json"
        hooks_dest.parent.mkdir(parents=True, exist_ok=True)
        hooks_dest.write_text(hooks_text, encoding="utf-8")
        written.append(str(hooks_dest))

    skill_src = repo_root / "skills" / "dev-workflow" / "SKILL.md"
    if skill_src.is_file():
        parts = skill_src.read_text(encoding="utf-8").split("---", 2)
        guide_body = parts[2].strip() if len(parts) == 3 else skill_src.read_text(encoding="utf-8").strip()
        header = (
            f"Use `agent-harness` (root: `{repo_root}`) to manage task state, evidence, and blind review.\n"
            "Prefer MCP tools (`list_tasks`, `inspect_task`, `recall_lessons`; and `start_task`, `revise_task`, "
            "`submit_evidence`, `submit_review`, `finish_task` when `AGENT_HARNESS_TASKS=1`), or fall back to "
            "`agent-harness` CLI.\n\n"
        )
        for folder, filename in (
            ("claude", "CLAUDE.md"),
            ("gemini", "GEMINI.md"),
            ("opencode", "AGENTS.md"),
            ("codex", "AGENTS.md"),
        ):
            guide_path = out_dir / folder / filename
            guide_path.parent.mkdir(parents=True, exist_ok=True)
            guide_path.write_text(header + guide_body + "\n", encoding="utf-8")
            written.append(str(guide_path))

    return {
        "dest": str(out_dir),
        "enable_tasks": enable_tasks,
        "files": written,
    }
