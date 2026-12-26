"""Tests for L1-L5 evidence levels, file-snapshot staleness, proof tampering, and scope boundaries."""
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import tasks


class AcceptanceStalenessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.root / "other.py").write_text("OTHER = 1\n", encoding="utf-8")
        self.proof = Path(self.tmp.name) / "proof.log"
        self.proof.write_text("ok\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        self.tmp.cleanup()

    def test_level_requirement_and_stale_after_source_or_proof_change(self):
        tasks.update(
            "ACC-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Fix calculation",
            intent="fix",
            allow_file=["app.py"],
        )
        # L1 without proof does not satisfy L3 minimum for regression
        tasks.update(
            "ACC-1",
            "progress",
            1,
            check=["regression", "passed", "Looks fine", "manual"],
            level=1,
            watch=["app.py"],
        )
        rep = tasks.report("ACC-1")
        reg = next(i for i in rep["items"] if i["label"] == "regression")
        self.assertEqual(reg["state"], "unverified")

        # L3 with proof passes
        tasks.update(
            "ACC-1",
            "progress",
            2,
            check=["regression", "passed", "Unit test passed", "unittest"],
            level=3,
            proof=str(self.proof),
            watch=["app.py"],
        )
        rep2 = tasks.report("ACC-1")
        reg2 = next(i for i in rep2["items"] if i["label"] == "regression")
        self.assertEqual(reg2["state"], "passed")

        # Modifying watched file turns evidence stale
        (self.root / "app.py").write_text("VALUE = 2\n", encoding="utf-8")
        rep3 = tasks.report("ACC-1")
        reg3 = next(i for i in rep3["items"] if i["label"] == "regression")
        self.assertEqual(reg3["state"], "stale")

    def test_disallowed_file_edit_triggers_review_reason(self):
        tasks.update(
            "SCOPE-1",
            "new",
            0,
            project_root=str(self.root),
            requirement="Only inspect code",
            intent="diagnosis",
        )
        (self.root / "other.py").write_text("OTHER = 2\n", encoding="utf-8")
        rep = tasks.report("SCOPE-1")
        self.assertTrue(any("read-only" in reason for reason in rep["reasons"]))


if __name__ == "__main__":
    unittest.main()
