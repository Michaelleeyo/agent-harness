# Lifecycle Hooks

`hooks/` 提供只读、客户端无关的生命周期钩子，补齐通用客户端内置工具（`Edit`/`Write`/`Bash`）绕过任务门禁的盲区：

| 钩子 | 脚本 | 默认行为 | `--strict` |
| --- | --- | --- | --- |
| `SessionStart` | `hooks/session_start.py` | 列出未结单任务与断点，避免重复建单 | — |
| `PreToolUse` | `hooks/pre_tool_use.py` | 拦截只读任务越权改文件、明文凭据、高危不可逆命令（退出码 `2`）；无活跃任务改外部文件时提醒 | 无活跃任务改外部文件也阻断（退出码 `2`） |
| `Stop` | `hooks/stop_check.py` | 提醒仍有未通过验收或待盲审的活跃任务 | 存在未完成门禁时返回退出码 `2` |

## 接入方式

将 [hooks.json](hooks.json) 中的 `/ABS/PATH/TO/agent-harness` 替换为本机仓库绝对路径，合并到支持生命周期钩子的客户端配置中即可。
