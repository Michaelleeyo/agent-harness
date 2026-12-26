#!/usr/bin/env python3
"""30-second Proof-by-Failure walkthrough for agent-harness.

Demonstrates:
1. Task creation with baseline file snapshot & dynamic profile guidance.
2. Primary agent marks all listed checks passed, yet finish is blocked (missing blind review).
3. Independent blind reviewer blocks completion due to missing legacy compatibility.
4. Fixing the code automatically turns previously passed evidence into `stale`.
5. Re-running tests + passing blind review (with a non-blocking `nit`) allows completion.
6. Completion automatically captures a lesson and supports candidate card promotion.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent_harness import experience, guidance, tasks


def banner(step: int, title: str) -> None:
    print(f"\n=== Step {step}: {title} ===")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="agent-harness-demo-") as tmp:
        tmp_path = Path(tmp)
        project_dir = tmp_path / "demo-app"
        shutil.copytree(REPO_ROOT / "examples" / "demo-app", project_dir)
        os.environ["AGENT_HARNESS_DB"] = str(tmp_path / "state.sqlite")
        os.environ["AGENT_HARNESS_KNOWLEDGE"] = str(tmp_path / "knowledge")

        # 1. Start task (intent & impact dimensions auto-inferred!) and lock baseline snapshot
        banner(1, "Start task (auto-infer intent & impact dimensions) and lock baseline snapshot")
        task = tasks.update(
            "DEMO-01",
            "new",
            0,
            project_root=str(project_dir),
            workspace="demo",
            project="order-service",
            requirement="支持多附件保存，同时兼容历史单附件数据",
            allow_file=["app.py", "test_app.py"],
        )
        loaded_profiles = list(guidance.instructions(task["acceptance"]))
        decisions = list(task["acceptance"]["decisions"].keys())
        required_items = list(task["acceptance"]["criteria"].keys())
        print(
            f"Created task {task['id']} r{task['revision']} | inferred intent={task['intent']} "
            f"| impact dimensions={decisions} | loaded profiles={len(loaded_profiles)}"
        )

        # 2. Primary agent only implements multi-attachment and forgets legacy single-attachment!
        banner(2, "Primary agent implements partial fix and passes self-checks")
        (project_dir / "app.py").write_text(
            'def normalize_attachments(record: dict) -> list[str]:\n'
            '    return list(record.get("attachments") or [])\n\n'
            'def save_order(order_id: str, attachments: list[str]) -> dict:\n'
            '    return {"order_id": order_id, "attachments": list(attachments)}\n',
            encoding="utf-8",
        )
        (project_dir / "test_app.py").write_text(
            'import unittest\n'
            'from app import normalize_attachments, save_order\n\n'
            'class OrderAttachmentTests(unittest.TestCase):\n'
            '    def test_multi_attachments(self):\n'
            '        order = save_order("ORD-2", ["a.pdf", "b.pdf"])\n'
            '        self.assertEqual(normalize_attachments(order), ["a.pdf", "b.pdf"])\n\n'
            'if __name__ == "__main__":\n'
            '    unittest.main()\n',
            encoding="utf-8",
        )
        run1 = subprocess.run(
            [sys.executable, "-m", "unittest", "test_app.py"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        proof1 = tmp_path / "test_run_1.log"
        proof1.write_text(run1.stdout + run1.stderr, encoding="utf-8")

        rev = task["revision"]
        for label in required_items:
            updated = tasks.update(
                "DEMO-01",
                "progress",
                rev,
                check=[label, "passed", "Multi-attachment tests passed", "unittest"],
                level=3,
                proof=str(proof1),
                watch=["app.py", "test_app.py"],
            )
            rev = updated["revision"]

        try:
            tasks.update("DEMO-01", "finish", rev)
            raise AssertionError("Expected finish to be blocked without blind review")
        except ValueError as err:
            print(f"Blocked as expected -> {err}")

        # 3. Blind reviewer catches missing legacy compatibility (severity=required)
        banner(3, "Independent blind reviewer blocks missing legacy compatibility")
        packet = tasks.report("DEMO-01")["review_packet"]
        blocking_review = {
            "digest": packet["digest"],
            "coverage": [
                {"label": "source", "reason": "Multi-attachment save implemented"},
                {"label": "regression", "reason": "Legacy single-attachment field is NOT handled"},
            ],
            "counterexample": "Legacy record {'attachment': 'old.pdf'} returns [] instead of ['old.pdf']",
            "scope_check": "Only app.py and test_app.py modified",
            "findings": [
                {"severity": "required", "summary": "Missing backward compatibility for legacy 'attachment' field"}
            ],
        }
        try:
            tasks.update("DEMO-01", "progress", rev, recheck=blocking_review)
            raise AssertionError("Expected required finding to block review acceptance")
        except ValueError as err:
            print(f"Blocked as expected -> {err}")

        # 4. Fix legacy compatibility -> prior evidence automatically turns STALE
        banner(4, "Fix legacy compatibility -> prior evidence automatically becomes STALE")
        (project_dir / "app.py").write_text(
            'def normalize_attachments(record: dict) -> list[str]:\n'
            '    if record.get("attachments"):\n'
            '        return list(record["attachments"])\n'
            '    legacy = record.get("attachment")\n'
            '    return [legacy] if legacy else []\n\n'
            'def save_order(order_id: str, attachments: list[str]) -> dict:\n'
            '    return {"order_id": order_id, "attachments": list(attachments)}\n',
            encoding="utf-8",
        )
        (project_dir / "test_app.py").write_text(
            'import unittest\n'
            'from app import normalize_attachments, save_order\n\n'
            'class OrderAttachmentTests(unittest.TestCase):\n'
            '    def test_multi_attachments(self):\n'
            '        order = save_order("ORD-2", ["a.pdf", "b.pdf"])\n'
            '        self.assertEqual(normalize_attachments(order), ["a.pdf", "b.pdf"])\n\n'
            '    def test_legacy_single_attachment(self):\n'
            '        self.assertEqual(normalize_attachments({"order_id": "ORD-1", "attachment": "old.pdf"}), ["old.pdf"])\n\n'
            'if __name__ == "__main__":\n'
            '    unittest.main()\n',
            encoding="utf-8",
        )
        stale_report = tasks.report("DEMO-01")
        states = {item["label"]: item["state"] for item in stale_report["items"]}
        print(f"After edit without re-testing -> verdict={stale_report['verdict']}, states={states}")
        assert all(state == "stale" for state in states.values())

        # 5. Re-run tests, submit fresh evidence + blind review with non-blocking nit, then finish
        banner(5, "Re-verify, pass blind review (non-blocking nit allowed), and finish")
        run2 = subprocess.run(
            [sys.executable, "-m", "unittest", "test_app.py"],
            cwd=project_dir,
            capture_output=True,
            text=True,
            check=True,
        )
        proof2 = tmp_path / "test_run_2.log"
        proof2.write_text(run2.stdout + run2.stderr, encoding="utf-8")

        for label in required_items:
            updated = tasks.update(
                "DEMO-01",
                "progress",
                rev,
                check=[label, "passed", "Both multi and legacy single attachment tests passed", "unittest"],
                level=3,
                proof=str(proof2),
                watch=["app.py", "test_app.py"],
            )
            rev = updated["revision"]

        fresh_packet = tasks.report("DEMO-01")["review_packet"]
        passing_review = {
            "digest": fresh_packet["digest"],
            "coverage": [
                {"label": "source", "reason": "Multi-attachment save implemented and tested"},
                {"label": "regression", "reason": "Legacy single-attachment record verified in test_legacy_single_attachment"},
            ],
            "counterexample": "Verified legacy {'attachment': 'old.pdf'} returns ['old.pdf'] and empty returns []",
            "scope_check": "Changes strictly within allowed files app.py and test_app.py",
            "findings": [{"severity": "nit", "summary": "Consider adding type alias for attachment records later"}],
        }
        rev = tasks.update("DEMO-01", "progress", rev, recheck=passing_review)["revision"]
        done = tasks.update("DEMO-01", "finish", rev, note="All gates satisfied")
        print(f"Finished task {done['id']} r{done['revision']} | verdict={done['delivery']['verdict']}")

        # 6. Automatic lesson capture & candidate knowledge card promotion
        banner(6, "Automatic lesson capture and candidate card promotion")
        lessons = experience.recall("demo", "order-service", "local")
        promoted = experience.promote("DEMO-01", dry_run=True)
        print(f"Captured lessons: {len(lessons)} | counterexample: {lessons[0]['recheck']['counterexample']}")
        print(f"Promoted candidate card ID: {promoted['card']['id']} (dry_run=True)")

    print("\nProof-by-failure walkthrough completed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
