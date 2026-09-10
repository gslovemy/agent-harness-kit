#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
VALIDATE = GATES / "plan_validate.py"


def _spec() -> dict:
    return {
        "req_id": "R-123",
        "acceptance_criteria": [
            {"id": "AC-1", "text": "用户可提交", "nfr": False},
            {"id": "AC-2", "text": "金额向上取整", "nfr": False},
        ],
        "nfr": [{"id": "NFR-1", "text": "P95 < 200ms"}],
    }


def _plan() -> dict:
    return {
        "req_id": "R-123",
        "cards": [
            {
                "id": "T-1",
                "title": "表单页",
                "acceptance_criteria": ["AC-1"],
                "blast_radius": ["lib/features/pay/view"],
                "risk_tier": "L1",
            },
            {
                "id": "T-2",
                "title": "金额计算",
                "acceptance_criteria": ["AC-2"],
                "blast_radius": ["lib/features/pay/repository"],
                "risk_tier": "L2",
            },
        ],
    }


def _test_cases() -> dict:
    return {
        "req_id": "R-123",
        "cases": [
            {
                "id": "TC-1",
                "trace": "R-123#AC-1",
                "given": "已登录",
                "expect": "提交成功",
                "status": "failing",
            },
            {
                "id": "TC-2",
                "trace": "R-123#AC-2",
                "given": "输入 1.001",
                "expect": "应付向上取整 1.01",
                "status": "failing",
            },
        ],
    }


class PlanValidateTests(unittest.TestCase):
    def _run(
        self, plan: object, tc: object, spec: object | None
    ) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            (tmp / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            (tmp / "tc.json").write_text(json.dumps(tc), encoding="utf-8")
            args = [
                sys.executable,
                str(VALIDATE),
                "--plan",
                str(tmp / "plan.json"),
                "--test-cases",
                str(tmp / "tc.json"),
                "--json",
            ]
            if spec is not None:
                (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
                args += ["--spec", str(tmp / "spec.json")]
            return subprocess.run(args, capture_output=True, text=True, check=False)

    def _codes(self, result: subprocess.CompletedProcess[str]) -> list[str]:
        payload = json.loads(result.stdout)
        return [x["code"] for x in payload["violations"]]

    # --- 必需用例(任务卡指定) ---

    def test_compliant_passes(self) -> None:
        result = self._run(_plan(), _test_cases(), _spec())
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertEqual(self._codes(result), [])

    def test_card_missing_acceptance_fails(self) -> None:
        plan = _plan()
        del plan["cards"][0]["acceptance_criteria"]
        result = self._run(plan, _test_cases(), _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("card_empty_acceptance", self._codes(result))

    def test_case_trace_not_in_spec_fails(self) -> None:
        tc = _test_cases()
        tc["cases"][0]["trace"] = "R-123#AC-99"  # 不存在的验收标准
        result = self._run(_plan(), tc, _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("tc_trace_not_in_spec", self._codes(result))

    def test_too_many_cards_fails(self) -> None:
        plan = _plan()
        base = plan["cards"][0]
        plan["cards"] = [
            {**base, "id": f"T-{i}"} for i in range(6)  # 6 > 5
        ]
        result = self._run(plan, _test_cases(), _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("plan_too_many_cards", self._codes(result))

    # --- 深层:区分力 / 漏报误报 ---

    def test_bad_risk_tier_fails(self) -> None:
        plan = _plan()
        plan["cards"][0]["risk_tier"] = "L9"
        result = self._run(plan, _test_cases(), _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("card_bad_risk_tier", self._codes(result))

    def test_empty_blast_radius_fails(self) -> None:
        plan = _plan()
        plan["cards"][1]["blast_radius"] = []
        result = self._run(plan, _test_cases(), _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("card_empty_blast_radius", self._codes(result))

    def test_card_ac_not_in_spec_fails(self) -> None:
        plan = _plan()
        plan["cards"][0]["acceptance_criteria"] = ["AC-1", "AC-404"]
        result = self._run(plan, _test_cases(), _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("card_ac_not_in_spec", self._codes(result))

    def test_without_spec_skips_trace_checks(self) -> None:
        # 不给 spec:AC-99 之类不做存在性校验,但结构仍须合规 -> pass
        tc = _test_cases()
        tc["cases"][0]["trace"] = "R-123#AC-99"
        result = self._run(_plan(), tc, None)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        codes = self._codes(result)
        self.assertNotIn("tc_trace_not_in_spec", codes)
        self.assertNotIn("card_ac_not_in_spec", codes)

    def test_bad_case_status_fails(self) -> None:
        tc = _test_cases()
        tc["cases"][0]["status"] = "green"  # 非法
        result = self._run(_plan(), tc, _spec())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("tc_bad_status", self._codes(result))

    def test_missing_plan_file_is_usage_error(self) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(VALIDATE),
                "--plan",
                "/no/such/plan.json",
                "--test-cases",
                "/no/such/tc.json",
                "--json",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == "__main__":
    unittest.main()
