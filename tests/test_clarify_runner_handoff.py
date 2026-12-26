"""Tests for Clarification Gate, Machine Verification Runner (anti-spoofing), and Pause/Resume/Handoff."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import hooks, runner, tasks


class ClarifyRunnerHandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.root / ".agent-harness").mkdir()
        (self.root / ".agent-harness" / "cases.json").write_text(
            json.dumps(
                {
                    "smoke": {
                        "mode": "command",
                        "command": ["${PYTHON}", "-c", "import app; assert app.VALUE == 1; print('smoke-ok')"],
                        "expect_exit": 0,
                        "expect_stdout_contains": "smoke-ok",
                        "watch": ["app.py"],
                        "level": 3,
                    }
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        self.prev_data = os.environ.get("AGENT_HARNESS_DATA")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DATA"] = str(Path(self.tmp.name) / "data")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        for key, prev in (("AGENT_HARNESS_DATA", self.prev_data), ("AGENT_HARNESS_DB", self.prev_db)):
            if prev is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = prev
        self.tmp.cleanup()

    def test_clarification_gate_blocks_edit_and_finish_until_resolved(self):
        t = tasks.update(
            "CLR-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Support batch export",
            intent="fix",
            require_clarification=True,
            open_questions=["Include archived rows?"],
        )
        # PreToolUse blocks editing while clarification is pending
        decision, msg = hooks.pre_tool_use(
            {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "app.py")}}
        )
        self.assertEqual(decision, "block")
        self.assertIn("clarification gate", msg)

        # Resolve clarification -> unlocks editing
        t2 = tasks.update(
            "CLR-1",
            "progress",
            t["revision"],
            clarify={
                "scope_confirmed": True,
                "actors": "ops-admin",
                "criteria_confirmed": True,
                "answers": {"Include archived rows?": "No, active only"},
            },
        )
        self.assertEqual(t2["clarification"]["status"], "resolved")
        decision2, _ = hooks.pre_tool_use(
            {"tool_name": "Edit", "tool_input": {"file_path": str(self.root / "app.py")}}
        )
        self.assertEqual(decision2, "allow")

    def test_machine_runner_anti_spoofing_and_case_change_staleness(self):
        t = tasks.update(
            "RUN-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Fix value check",
            intent="fix",
            scenario=["smoke"],
        )
        # Self-reporting scenario/smoke is rejected
        with self.assertRaises(ValueError):
            tasks.update(
                "RUN-1",
                "progress",
                t["revision"],
                check=["scenario/smoke", "passed", "Self-reported", "manual"],
            )

        # Machine runner executes and passes
        res = runner.run_suite("RUN-1")
        self.assertTrue(res["all_passed"])
        rep = tasks.report("RUN-1")
        sc = next(i for i in rep["items"] if i["label"] == "scenario/smoke")
        self.assertEqual(sc["state"], "passed")

        # Changing cases.json invalidates previous runner evidence -> stale
        (self.root / ".agent-harness" / "cases.json").write_text(
            json.dumps(
                {
                    "smoke": {
                        "mode": "command",
                        "command": ["${PYTHON}", "-c", "import app; assert app.VALUE == 1; print('changed')"],
                        "expect_exit": 0,
                        "watch": ["app.py"],
                        "level": 3,
                    }
                }
            ),
            encoding="utf-8",
        )
        rep2 = tasks.report("RUN-1")
        sc2 = next(i for i in rep2["items"] if i["label"] == "scenario/smoke")
        self.assertEqual(sc2["state"], "stale")

    def test_pause_handoff_and_resume_detects_offline_changes(self):
        t = tasks.update(
            "HO-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Refactor app module",
            intent="fix",
            scenario=["smoke"],
        )
        res = runner.run_case("HO-1", "smoke")
        rev = tasks.update(
            "HO-1", "pause", res["revision"], note="Stopping for today", next="Finish blind review tomorrow"
        )["revision"]

        pkt = tasks.handoff("HO-1")
        self.assertEqual(pkt["status"], "paused")
        self.assertIn("resume HO-1", pkt["recommended_command"])
        md = tasks.render_handoff(pkt)
        self.assertIn("# Task Handoff", md)

        # Edit file while paused -> resume detects resume_changes and resets scope to read-only by default
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        resumed = tasks.update("HO-1", "resume", rev)
        self.assertEqual(resumed["status"], "active")
        self.assertIn("scenario/smoke", resumed["resume_changes"])
        self.assertIn("Read-only", resumed["scope"])


if __name__ == "__main__":
    unittest.main()
