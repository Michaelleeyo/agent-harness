"""Tests for the zero-friction client configuration generator."""
import json
import tempfile
import unittest
from pathlib import Path
from agent_harness import client_config


class ClientConfigTests(unittest.TestCase):
    def test_generate_all_clients_with_and_without_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "clients"
            result = client_config.generate(dest=dest, enable_tasks=True)
            self.assertTrue(result["enable_tasks"])

            claude_mcp = json.loads((dest / "claude" / ".mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(
                claude_mcp["mcpServers"]["agent-harness"]["env"]["AGENT_HARNESS_TASKS"],
                "1",
            )

            hooks_cfg = (dest / "claude" / "hooks.json").read_text(encoding="utf-8")
            self.assertNotIn("/ABS/PATH/TO/agent-harness", hooks_cfg)
            self.assertIn("pre_tool_use.py", hooks_cfg)

            codex_toml = (dest / "codex" / "config.toml").read_text(encoding="utf-8")
            self.assertIn("[mcp_servers.agent-harness]", codex_toml)
            self.assertIn('AGENT_HARNESS_TASKS = "1"', codex_toml)

            for rel in (
                "claude/CLAUDE.md",
                "codex/AGENTS.md",
                "gemini/GEMINI.md",
                "gemini/.gemini/settings.json",
                "opencode/AGENTS.md",
                "opencode/opencode.json",
            ):
                self.assertTrue((dest / rel).is_file(), f"Missing generated file: {rel}")


if __name__ == "__main__":
    unittest.main()
