"""Tests for the impact dimension engine and automatic intent inference."""
import os
import tempfile
import unittest
from pathlib import Path
from agent_harness import acceptance, impact, tasks


class ImpactAndInferTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        (self.root / "app.py").write_text("ok = True\n", encoding="utf-8")
        self.prev_db = os.environ.get("AGENT_HARNESS_DB")
        os.environ["AGENT_HARNESS_DB"] = str(Path(self.tmp.name) / "state.sqlite")

    def tearDown(self):
        if self.prev_db is None:
            os.environ.pop("AGENT_HARNESS_DB", None)
        else:
            os.environ["AGENT_HARNESS_DB"] = self.prev_db
        self.tmp.cleanup()

    def test_intent_auto_inference_and_readonly_lock(self):
        # Chinese & English read-only phrases auto-lock diagnosis
        ro_zh = tasks.update(
            "INF-1", "new", 0, project_root=str(self.root), requirement="只读排查订单导出差异，不改代码"
        )
        self.assertEqual(ro_zh["intent"], "diagnosis")
        self.assertEqual(ro_zh["acceptance"]["profiles"], ["diagnosis"])
        self.assertTrue(acceptance.is_readonly_scope(ro_zh, ro_zh["acceptance"]))

        ro_en = tasks.update(
            "INF-2", "new", 0, project_root=str(self.root), requirement="Read-only audit of webhook retry logic"
        )
        self.assertEqual(ro_en["intent"], "diagnosis")

        # Negated deploy does not trigger release
        fix_only = tasks.update(
            "INF-3", "new", 0, project_root=str(self.root), requirement="修复多附件保存问题，不要发布"
        )
        self.assertEqual(fix_only["intent"], "fix")
        self.assertNotIn("release", fix_only["acceptance"]["profiles"])
        self.assertIn("write", fix_only["acceptance"]["decisions"])
        self.assertIn("persistence", fix_only["acceptance"]["criteria"])

    def test_impact_dimensions_and_no_send_conflict(self):
        decisions, checks, levels = impact.build(
            "按角色权限在表单提交后保存并向外部系统推送通知，同时处理截止时间",
            ["fix"],
            local=False,
        )
        for dim in ("time", "identity", "form", "write", "external"):
            self.assertIn(dim, decisions)
        self.assertIn("delivery", checks)
        self.assertIn("persistence", checks)
        self.assertEqual(levels["form_validation"], 5)

        # Forbidden outbound send suppresses external/lifecycle and adds no_send
        decisions2, checks2, _ = impact.build(
            "修复通知逻辑，禁止实际对外发送，仅本地验证",
            ["fix"],
            local=True,
        )
        self.assertIn("no_send", decisions2)
        self.assertNotIn("external", decisions2)
        self.assertIn("no_external_send", checks2)

        # Conflict between no_send and external verification channel raises ValueError
        with self.assertRaises(ValueError):
            impact.build("禁止实际发送通知", ["fix"], channel="external", local=False)


if __name__ == "__main__":
    unittest.main()
