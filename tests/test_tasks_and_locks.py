"""Tests for SQLite task ledger, optimistic locking, redaction, and multi-turn requests."""
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import tasks


class TaskLedgerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "main.py").write_text("print('hello')\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        self.tmp.cleanup()

    def test_optimistic_lock_rejects_stale_revision(self):
        created = tasks.update(
            "LOCK-1", "new", 0, project_root=str(self.root), requirement="Inspect startup flow", intent="diagnosis"
        )
        self.assertEqual(created["revision"], 1)
        tasks.update(
            "LOCK-1", "progress", 1, check=["analysis", "passed", "Traced main.py:1", "source"]
        )
        with self.assertRaises(ValueError):
            tasks.update("LOCK-1", "progress", 1, note="Stale write")

    def test_multiline_verbatim_requests_and_secret_blocking(self):
        raw = "Line 1: support multi-file upload\nLine 2: preserve legacy single-file payload"
        created = tasks.update(
            "REQ-1", "new", 0, project_root=str(self.root), requirement=raw, intent="fix"
        )
        self.assertEqual(created["raw_request"], raw)
        self.assertEqual(created["requests"], [raw])
        revised = tasks.update(
            "REQ-1", "revise", 1, requirement="Line 3: reject files > 10MB", append=True
        )
        self.assertEqual(len(revised["requests"]), 2)
        with self.assertRaises(ValueError):
            tasks.update(
                "SEC-1",
                "new",
                0,
                project_root=str(self.root),
                requirement="Use api_key=sk-live-secret-12345",
                intent="diagnosis",
            )


if __name__ == "__main__":
    unittest.main()
