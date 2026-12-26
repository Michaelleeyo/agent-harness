"""Tests for SessionStart, PreToolUse, and Stop lifecycle hooks."""
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import hooks, tasks


class LifecycleHooksTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "app.py").write_text("x = 1\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        self.tmp.cleanup()

    def test_pre_tool_use_blocks_secrets_force_push_and_readonly_edits(self):
        # No active tasks -> warn on external edit, block in strict mode
        decision, _ = hooks.pre_tool_use({"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "app.py")}})
        self.assertEqual(decision, "warn")
        decision_strict, _ = hooks.pre_tool_use(
            {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "app.py")}}, strict=True
        )
        self.assertEqual(decision_strict, "block")

        # Dangerous bash & secrets blocked
        self.assertEqual(
            hooks.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "git push --force origin main"}})[0],
            "block",
        )
        self.assertEqual(
            hooks.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "export secret=topsecret"}})[0],
            "block",
        )
        self.assertEqual(
            hooks.pre_tool_use({"tool_name": "Bash", "tool_input": {"command": "git status"}})[0],
            "allow",
        )

        # Read-only active task blocks edits inside its project root
        tasks.update(
            "RO-1", "new", 0, project_root=str(self.root), requirement="Read-only audit", intent="diagnosis"
        )
        self.assertEqual(
            hooks.pre_tool_use({"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "app.py")}})[0],
            "block",
        )

        # SessionStart and Stop report the open task
        self.assertIn("RO-1", hooks.session_start())
        stop_msg, pending = hooks.stop_check()
        self.assertIn("RO-1", stop_msg)
        self.assertEqual(len(pending), 1)


if __name__ == "__main__":
    unittest.main()
