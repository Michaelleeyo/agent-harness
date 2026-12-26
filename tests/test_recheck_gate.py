"""Tests for independent blind review gate, clause coverage, and severity blocking."""
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import tasks


class RecheckGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "app.py").write_text("v = 1\n", encoding="utf-8")
        self.proof = Path(self.tmp.name) / "test.log"
        self.proof.write_text("1 passed\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        self.tmp.cleanup()

    def test_severity_blocking_and_non_blocking_nit(self):
        tasks.update(
            "REV-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Support multi attachments; preserve single attachment compatibility",
            intent="fix",
        )
        rev = 1
        for label in ("source", "regression", "scenario"):
            rev = tasks.update(
                "REV-1",
                "progress",
                rev,
                check=[label, "passed", "Verified", "unittest"],
                level=3,
                proof=str(self.proof),
                watch=["app.py"],
            )["revision"]

        # Cannot finish before blind review
        with self.assertRaises(ValueError):
            tasks.update("REV-1", "finish", rev)

        packet = tasks.report("REV-1")["review_packet"]
        self.assertEqual(len(packet["clauses"]), 2)

        # Incomplete coverage rejected
        with self.assertRaises(ValueError):
            tasks.update(
                "REV-1",
                "progress",
                rev,
                recheck={
                    "digest": packet["digest"],
                    "coverage": [{"label": "source", "reason": "Only covered clause 1"}],
                    "counterexample": "Checked empty",
                    "scope_check": "Only app.py",
                    "findings": [],
                },
            )

        # Required finding blocks review
        with self.assertRaises(ValueError):
            tasks.update(
                "REV-1",
                "progress",
                rev,
                recheck={
                    "digest": packet["digest"],
                    "coverage": [
                        {"label": "source", "reason": "Multi attachment"},
                        {"label": "regression", "reason": "Legacy single attachment"},
                    ],
                    "counterexample": "Missing legacy test",
                    "scope_check": "Only app.py",
                    "findings": [{"severity": "required", "summary": "Legacy path untested"}],
                },
            )

        # Non-blocking optional/nit finding passes and allows finish
        rev = tasks.update(
            "REV-1",
            "progress",
            rev,
            recheck={
                "digest": packet["digest"],
                "coverage": [
                    {"label": "source", "reason": "Multi attachment verified"},
                    {"label": "regression", "reason": "Legacy single attachment verified"},
                ],
                "counterexample": "Tested legacy payload and empty payload",
                "scope_check": "Only app.py modified",
                "findings": [{"severity": "nit", "summary": "Minor naming suggestion"}],
            },
        )["revision"]

        done = tasks.update("REV-1", "finish", rev)
        self.assertEqual(done["status"], "done")
        self.assertEqual(done["delivery"]["verdict"], "passed")


if __name__ == "__main__":
    unittest.main()
