"""Tests for automated lesson capture, tiered recall, cross-project redaction, and card promotion."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import experience, tasks


class ExperienceLoopTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "service.py").write_text("ok = True\n", encoding="utf-8")
        self.proof = Path(self.tmp.name) / "out.log"
        self.proof.write_text("passed\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        self.prev_kb = os.environ.get("AGENT_HARNESS_KNOWLEDGE")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")
        os.environ["AGENT_HARNESS_KNOWLEDGE"] = str(Path(self.tmp.name) / "knowledge")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        if self.prev_kb is None:
            os.environ.pop("AGENT_HARNESS_KNOWLEDGE", None)
        else:
            os.environ["AGENT_HARNESS_KNOWLEDGE"] = self.prev_kb
        self.tmp.cleanup()

    def test_capture_tiered_recall_redaction_and_promote(self):
        tasks.update(
            "EXP-1",
            "new",
            0,
            project_root=str(self.root),
            workspace="team-a",
            project="billing",
            env="local",
            requirement="Fix rounding",
            intent="fix",
        )
        rev = 1
        for label in ("source", "regression", "scenario"):
            rev = tasks.update(
                "EXP-1",
                "progress",
                rev,
                check=[label, "passed", "Verified", "unittest"],
                level=3,
                proof=str(self.proof),
                watch=["service.py"],
            )["revision"]
        packet = tasks.report("EXP-1")["review_packet"]
        rev = tasks.update(
            "EXP-1",
            "progress",
            rev,
            recheck={
                "digest": packet["digest"],
                "coverage": [{"label": "regression", "reason": "Verified rounding edge cases"}],
                "counterexample": "Tested 0.005 half-even boundary",
                "scope_check": "Only service.py changed",
                "findings": [],
            },
        )["revision"]
        tasks.update("EXP-1", "finish", rev)

        # Exact recall includes files and recheck summary
        exact = experience.recall("team-a", "billing", "local")
        self.assertEqual(len(exact), 1)
        self.assertEqual(exact[0]["scope"], "exact")
        self.assertIn("service.py", exact[0]["files"])

        # Cross-project recall strips project file paths
        cross = experience.recall("team-b", "orders", "local", profiles=["fix"], include_related=True)
        self.assertEqual(len(cross), 1)
        self.assertEqual(cross[0]["scope"], "cross_project")
        self.assertNotIn("files", cross[0])

        # Promote writes candidate card
        promoted = experience.promote("EXP-1", card_id="rounding-edge")
        self.assertTrue(promoted["written"])
        cards = json.loads(Path(promoted["path"]).read_text(encoding="utf-8"))
        self.assertEqual(cards[0]["id"], "rounding-edge")


if __name__ == "__main__":
    unittest.main()
