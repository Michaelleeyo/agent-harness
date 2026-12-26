#!/usr/bin/env python3
"""30-second Proof-by-Failure walkthrough for agent-harness.

Demonstrates the complete methodology skeleton end to end:
1. Start task (auto-infer intent & impact dimensions) with Clarification Gate locked -> PreToolUse blocks edits.
2. Resolve clarification (scope, actors, criteria, open question) -> unlocks editing.
3. Primary agent implements partial fix; self-reporting scenario/unit_tests is rejected (anti-spoofing),
   machine runner executes verify-suite, yet finish is blocked (missing independent blind review).
4. Independent blind reviewer blocks completion due to missing legacy compatibility.
5. Pause -> Handoff -> Resume across sessions, then fix legacy compatibility -> prior evidence becomes STALE.
6. Re-run machine verify-suite, pass blind review (non-blocking nit allowed), finish, and promote candidate card.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from agent_harness import experience, guidance, hooks, runner, tasks


def banner(step: int, title: str) -> None:
    print(f"\n=== Step {step}: {title} ===")


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="agent-harness-demo-") as tmp:
        tmp_path = Path(tmp)
        project_dir = tmp_path / "demo-app"
        shutil.copytree(REPO_ROOT / "examples" / "demo-app", project_dir)
        os.environ["AGENT_HARNESS_DATA"] = str(tmp_path / "data")
        os.environ["AGENT_HARNESS_DB"] = str(tmp_path / "state.sqlite")
        os.environ["AGENT_HARNESS_KNOWLEDGE"] = str(tmp_path / "knowledge")

        # 1. Start task with clarification gate locked -> PreToolUse blocks edits before scope/actors/criteria are confirmed
        banner(1, "Start task (auto-infer intent & impact) with Clarification Gate locked")
        task = tasks.update(
            "DEMO-01",
            "new",
            0,
            project_root=str(project_dir),
            workspace="demo",
            project="order-service",
            requirement="Support multi-attachment saving; preserve legacy single-attachment compatibility",
            scenario=["unit_tests"],
            require_clarification=True,
            open_questions=["Empty attachment list allowed?"],
            allow_file=["app.py", "test_app.py"],
        )
        loaded_profiles = list(guidance.instructions(task["acceptance"]))
        decisions = list(task["acceptance"]["decisions"].keys())
        print(
            f"Created task {task['id']} r{task['revision']} | inferred intent={task['intent']} "
            f"| impact={decisions} | profiles={len(loaded_profiles)}"
        )
        decision, msg = hooks.pre_tool_use(
            {"tool_name": "Edit", "tool_input": {"file_path": str(project_dir / "app.py")}}
        )
        assert decision == "block", f"Expected clarification gate to block edit, got {decision}"
        print(f"PreToolUse blocked edit before clarification -> {msg}")

        # 2. Resolve clarification gate -> unlocks editing
        banner(2, "Resolve clarification gate (scope, actors, criteria, open question)")
        rev = tasks.update(
            "DEMO-01",
            "progress",
            task["revision"],
            clarify={
                "scope_confirmed": True,
                "actors": "order-editor",
                "criteria_confirmed": True,
                "answers": {"Empty attachment list allowed?": "Yes, return []"},
            },
            note="Clarification confirmed by user",
            next="Implement multi-attachment support",
        )["revision"]
        decision2, _ = hooks.pre_tool_use(
            {"tool_name": "Edit", "tool_input": {"file_path": str(project_dir / "app.py")}}
        )
        assert decision2 == "allow"
        print("Clarification resolved -> PreToolUse now allows scoped edits")

        # 3. Partial fix + anti-spoofing check + machine verify-suite + finish blocked without blind review
        banner(3, "Partial fix: anti-spoofing blocks self-reported scenario, machine runner verifies")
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

        # Anti-spoofing: self-reporting scenario/unit_tests is rejected!
        try:
            tasks.update(
                "DEMO-01",
                "progress",
                rev,
                check=["scenario/unit_tests", "passed", "Trust me it passed", "self-report"],
            )
            raise AssertionError("Expected anti-spoofing to block self-reported scenario")
        except ValueError as err:
            print(f"Anti-spoofing blocked self-report -> {err}")

        # Machine runner executes verify-suite and attaches tamper-evident proof
        suite_res = runner.run_suite("DEMO-01")
        assert suite_res["all_passed"]
        proof1 = suite_res["results"][0]["proof"]
        rev = suite_res["results"][-1]["revision"]
        print(f"Machine runner executed verify-suite -> {suite_res['results'][0]['summary']}")

        manual_items = [k for k in task["acceptance"]["criteria"] if not k.startswith("scenario/")]
        for label in manual_items:
            rev = tasks.update(
                "DEMO-01",
                "progress",
                rev,
                check=[label, "passed", "Multi-attachment tests passed", "unittest"],
                level=3,
                proof=proof1,
                watch=["app.py", "test_app.py"],
            )["revision"]

        try:
            tasks.update("DEMO-01", "finish", rev)
            raise AssertionError("Expected finish to be blocked without blind review")
        except ValueError as err:
            print(f"Completion gate blocked -> {err}")

        # 4. Blind reviewer catches missing legacy compatibility
        banner(4, "Independent blind reviewer blocks missing legacy compatibility")
        packet = tasks.report("DEMO-01")["review_packet"]
        try:
            tasks.update(
                "DEMO-01",
                "progress",
                rev,
                recheck={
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
                },
            )
            raise AssertionError("Expected required finding to block review")
        except ValueError as err:
            print(f"Blind review blocked -> {err}")

        # 5. Pause -> Handoff -> Resume, then fix legacy compatibility -> prior evidence becomes STALE
        banner(5, "Pause -> Handoff -> Resume, then fix legacy compatibility (triggers STALE)")
        rev = tasks.update("DEMO-01", "pause", rev, note="Handing off to next session", next="Fix legacy single attachment")["revision"]
        brief = tasks.handoff("DEMO-01")
        print(f"Handoff brief generated -> status={brief['status']}, recommended=`{brief['recommended_command']}`")
        rev = tasks.update("DEMO-01", "resume", rev, scope="Scoped modification: app.py, test_app.py")["revision"]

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

        # 6. Re-run machine verify-suite, pass blind review (non-blocking nit), finish, and promote
        banner(6, "Re-run machine verify-suite, pass blind review, finish & promote lesson")
        suite_res2 = runner.run_suite("DEMO-01")
        assert suite_res2["all_passed"]
        proof2 = suite_res2["results"][0]["proof"]
        rev = suite_res2["results"][-1]["revision"]

        for label in manual_items:
            rev = tasks.update(
                "DEMO-01",
                "progress",
                rev,
                check=[label, "passed", "Both multi and legacy single attachment tests passed", "unittest"],
                level=3,
                proof=proof2,
                watch=["app.py", "test_app.py"],
            )["revision"]

        fresh_packet = tasks.report("DEMO-01")["review_packet"]
        rev = tasks.update(
            "DEMO-01",
            "progress",
            rev,
            recheck={
                "digest": fresh_packet["digest"],
                "coverage": [
                    {"label": "source", "reason": "Multi-attachment save implemented and tested"},
                    {"label": "scenario/unit_tests", "reason": "Machine runner verified both multi and legacy single attachment tests"},
                ],
                "counterexample": "Verified legacy {'attachment': 'old.pdf'} returns ['old.pdf'] and empty returns []",
                "scope_check": "Changes strictly within allowed files app.py and test_app.py",
                "findings": [{"severity": "nit", "summary": "Consider adding type alias for attachment records later"}],
            },
        )["revision"]
        done = tasks.update("DEMO-01", "finish", rev, note="All gates satisfied")
        lessons = experience.recall("demo", "order-service", "local")
        promoted = experience.promote("DEMO-01", dry_run=True)
        print(f"Finished task {done['id']} r{done['revision']} | verdict={done['delivery']['verdict']}")
        print(f"Captured lessons: {len(lessons)} | promoted candidate card: {promoted['card']['id']}")

    print("\nProof-by-failure walkthrough completed cleanly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
