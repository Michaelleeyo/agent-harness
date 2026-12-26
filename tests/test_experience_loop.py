"""Tests for automated lesson capture, tiered recall, cross-project redaction, and card promotion."""
import json
import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from agent_harness import experience, knowledge, tasks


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

        # Promote writes redacted candidate card and makes it searchable
        promoted = experience.promote("EXP-1", card_id="rounding-edge", ttl_days=30)
        self.assertTrue(promoted["written"])
        cards = json.loads(Path(promoted["path"]).read_text(encoding="utf-8"))
        self.assertEqual(cards[0]["id"], "rounding-edge")
        self.assertIn("expires", cards[0])

        # Searchable via knowledge.search(include_candidates=True)
        found = knowledge.search(
            "rounding", workspace="team-a", project="billing", include_candidates=True, project_root=self.root
        )
        self.assertTrue(any(c["id"] == "rounding-edge" for c in found))

        # Expiry hides card from normal search, but audit (include_inactive=True) surfaces it
        future_day = date.fromisoformat(cards[0]["expires"]).replace(year=date.fromisoformat(cards[0]["expires"]).year + 1)
        expired_search = knowledge.search(
            "rounding", workspace="team-a", project="billing", include_candidates=True, today=future_day
        )
        self.assertEqual(expired_search, [])
        audit = knowledge.search(
            "rounding", workspace="team-a", project="billing", include_candidates=True, include_inactive=True, today=future_day
        )
        self.assertEqual(audit[0]["freshness"], "expired")

        # File-hash staleness when watched file changes
        (self.root / "service.py").write_text("ok = False\n", encoding="utf-8")
        stale_search = knowledge.search(
            "rounding", workspace="team-a", project="billing", include_candidates=True, project_root=self.root
        )
        self.assertEqual(stale_search, [])

        # Portable promotion strips workspace, project, file hashes, and task ID; supersedes retires old card
        portable = experience.promote(
            "EXP-1", card_id="rounding-edge-v2", portable=True, supersedes="rounding-edge"
        )
        self.assertEqual(portable["card"]["workspace"], "*")
        self.assertEqual(portable["card"]["project"], "*")
        self.assertEqual(portable["card"]["files"], {})
        self.assertEqual(portable["card"]["sources"], ["redacted-task-summary"])
        self.assertEqual(portable["superseded"]["old_id"], "rounding-edge")

        # Old card is superseded and hidden; new portable card is returned
        after = knowledge.search("rounding", include_candidates=True)
        ids = [c["id"] for c in after]
        self.assertIn("rounding-edge-v2", ids)
        self.assertNotIn("rounding-edge", ids)

    def test_promote_redacts_urls_emails_ips_paths_and_long_ids(self):
        cleaned = experience.redact(
            "Check https://internal.example.com/api from 10.20.30.40 by dev@corp.com at /tmp/secret/run.log order 987654321"
        )
        self.assertIn("<URL>", cleaned)
        self.assertIn("<IP>", cleaned)
        self.assertIn("<EMAIL>", cleaned)
        self.assertIn("<PATH>", cleaned)
        self.assertIn("<ID>", cleaned)
        self.assertNotIn("internal.example.com", cleaned)
        self.assertNotIn("10.20.30.40", cleaned)
        self.assertNotIn("dev@corp.com", cleaned)
        self.assertNotIn("/tmp/secret/run.log", cleaned)
        self.assertNotIn("987654321", cleaned)


if __name__ == "__main__":
    unittest.main()
