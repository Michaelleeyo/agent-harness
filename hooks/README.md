# Lifecycle Hooks

`hooks/` provides read-only, client-agnostic lifecycle hooks that close the gap when a coding client's built-in tools (`Edit` / `Write` / `Bash`) bypass MCP or CLI gates:

| Hook | Script | Default Behavior | `--strict` |
| --- | --- | --- | --- |
| `SessionStart` | `hooks/session_start.py` | Lists open tasks and checkpoints to prevent duplicate task creation | — |
| `PreToolUse` | `hooks/pre_tool_use.py` | Blocks read-only scope violations, unresolved clarification gates, secret leaks, and destructive commands (`exit 2`); warns on edits without an active task | Also blocks edits without an active task (`exit 2`) |
| `Stop` | `hooks/stop_check.py` | Reports active tasks with unfinished acceptance or blind review gates | Exits `2` when open gates remain |

## Integration

Replace `/ABS/PATH/TO/agent-harness` in [hooks.json](hooks.json) with your local repository path (or run `agent-harness setup-clients`), then merge it into your client's hook configuration.
