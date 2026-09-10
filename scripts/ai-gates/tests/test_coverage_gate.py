#!/usr/bin/env python3
"""Self-test for coverage_gate.py (stdlib unittest only)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
COVERAGE_GATE = GATES / "coverage_gate.py"
sys.path.insert(0, str(GATES))

import coverage_gate as cg  # noqa: E402


# --- fixtures ---------------------------------------------------------------

# 合规:改动文件覆盖 0.9(≥0.8),变异 0.7(≥0.6)
COMPLIANT = {
    "req_id": "R-1",
    "files": [
        {"path": "lib/a.dart", "covered": 90, "total": 100, "changed": True},
        # 存量低覆盖文件未标 changed,不参与评判
        {"path": "lib/legacy.dart", "covered": 1, "total": 100},
    ],
    "mutation": {"killed": 14, "total": 20},
}

# 覆盖不足:改动文件仅 0.5 < 0.8;变异达标
LOW_COVERAGE = {
    "req_id": "R-2",
    "files": [
        {"path": "lib/b.dart", "covered": 50, "total": 100, "changed": True},
    ],
    "mutation": {"killed": 18, "total": 20},
}

# 变异不足:覆盖达标(0.9),但变异 0.3 < 0.6
LOW_MUTATION = {
    "req_id": "R-3",
    "files": [
        {"path": "lib/c.dart", "covered": 90, "total": 100, "changed": True},
    ],
    "mutation": {"killed": 6, "total": 20},
}

# 无变异字段:只判覆盖,变异跳过
NO_MUTATION = {
    "req_id": "R-4",
    "files": [
        {"path": "lib/d.dart", "covered": 85, "total": 100, "changed": True},
    ],
}


def _write(tmp: Path, name: str, data: dict) -> Path:
    p = tmp / name
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _run(*args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.pop("COVERAGE_REPORT", None)  # 隔离,防「无报告跳过」用例被环境串扰
    return subprocess.run(
        [sys.executable, str(COVERAGE_GATE), *args],
        capture_output=True,
        text=True,
        env=env,
    )


# --- required exit codes: 0 / 1 / 1 / 0(skip) / 2 --------------------------

class ExitCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_compliant_passes(self) -> None:
        p = _write(self.tmp, "ok.json", COMPLIANT)
        self.assertEqual(_run("--report", str(p)).returncode, 0)

    def test_low_coverage_fails(self) -> None:
        p = _write(self.tmp, "lowcov.json", LOW_COVERAGE)
        cp = _run("--report", str(p))
        self.assertEqual(cp.returncode, 1)
        self.assertIn("覆盖不足", cp.stderr)

    def test_low_mutation_fails(self) -> None:
        p = _write(self.tmp, "lowmut.json", LOW_MUTATION)
        cp = _run("--report", str(p))
        self.assertEqual(cp.returncode, 1)
        self.assertIn("变异不足", cp.stderr)

    def test_no_report_skips(self) -> None:
        # 未提供 --report,也没有 COVERAGE_REPORT → 跳过退 0
        cp = _run()
        self.assertEqual(cp.returncode, 0)
        self.assertIn("SKIP", cp.stderr + cp.stdout)

    def test_missing_report_path_skips(self) -> None:
        # 给了不存在的路径 → 视为「未提供」跳过退 0(非输入错)
        cp = _run("--report", str(self.tmp / "nope.json"))
        self.assertEqual(cp.returncode, 0)

    def test_bad_json_is_input_error(self) -> None:
        p = self.tmp / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        self.assertEqual(_run("--report", str(p)).returncode, 2)

    def test_non_object_top_level_is_error(self) -> None:
        p = self.tmp / "arr.json"
        p.write_text("[1,2,3]", encoding="utf-8")
        self.assertEqual(_run("--report", str(p)).returncode, 2)

    def test_empty_file_is_error(self) -> None:
        p = self.tmp / "empty.json"
        p.write_text("", encoding="utf-8")
        self.assertEqual(_run("--report", str(p)).returncode, 2)


# --- require-report:防「无报告永久绕过」 -----------------------------------

class RequireReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_require_report_missing_fails(self) -> None:
        # 采用态:缺报告由「跳过退0」变为「失败退1」
        cp = _run("--require-report")
        self.assertEqual(cp.returncode, 1)
        self.assertIn("--require-report", cp.stderr)

    def test_require_report_present_still_evaluates(self) -> None:
        p = _write(self.tmp, "ok.json", COMPLIANT)
        self.assertEqual(_run("--report", str(p), "--require-report").returncode, 0)


# --- 阈值越界 → 用法错 2 ----------------------------------------------------

class ThresholdValidationTests(unittest.TestCase):
    def test_coverage_out_of_range(self) -> None:
        self.assertEqual(_run("--min-coverage", "1.5").returncode, 2)

    def test_mutation_negative(self) -> None:
        self.assertEqual(_run("--min-mutation", "-0.1").returncode, 2)


# --- evaluate 单元级:边界 / 范围 / 变异跳过 --------------------------------

class EvaluateTests(unittest.TestCase):
    def test_compliant_pass(self) -> None:
        status, _ = cg.evaluate(COMPLIANT, 0.8, 0.6)
        self.assertEqual(status, "pass")

    def test_low_coverage_flags_file(self) -> None:
        status, details = cg.evaluate(LOW_COVERAGE, 0.8, 0.6)
        self.assertEqual(status, "fail")
        paths = [f["path"] for f in details["coverage"]["failures"]]
        self.assertEqual(paths, ["lib/b.dart"])
        # 变异达标,不应报变异失败
        self.assertIsNone(details["mutation"]["failure"])

    def test_low_mutation_flags_mutation_only(self) -> None:
        status, details = cg.evaluate(LOW_MUTATION, 0.8, 0.6)
        self.assertEqual(status, "fail")
        self.assertEqual(details["coverage"]["failures"], [])
        self.assertIsNotNone(details["mutation"]["failure"])

    def test_missing_mutation_skips_mutation(self) -> None:
        status, details = cg.evaluate(NO_MUTATION, 0.8, 0.6)
        self.assertEqual(status, "pass")
        self.assertFalse(details["mutation"]["evaluated"])
        self.assertIsNone(details["mutation"]["score"])

    def test_mutation_zero_total_skips(self) -> None:
        rep = {"files": [{"path": "x", "covered": 9, "total": 10, "changed": True}],
               "mutation": {"killed": 0, "total": 0}}
        status, details = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")
        self.assertFalse(details["mutation"]["evaluated"])

    def test_coverage_boundary_equal_passes(self) -> None:
        # ratio 恰等于阈值 → 通过(EPS 兜底,防浮点误判)
        rep = {"files": [{"path": "x", "covered": 8, "total": 10, "changed": True}]}
        status, _ = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")

    def test_coverage_just_below_boundary_fails(self) -> None:
        rep = {"files": [{"path": "x", "covered": 79, "total": 100, "changed": True}]}
        status, _ = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "fail")

    def test_mutation_boundary_equal_passes(self) -> None:
        rep = {"files": [{"path": "x", "covered": 10, "total": 10, "changed": True}],
               "mutation": {"killed": 6, "total": 10}}
        status, _ = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")

    def test_changed_scope_isolates_legacy(self) -> None:
        # 只评 changed 文件;存量低覆盖不拖累
        status, details = cg.evaluate(COMPLIANT, 0.8, 0.6)
        self.assertEqual(status, "pass")
        self.assertEqual(details["coverage"]["evaluated"], 1)

    def test_no_changed_flag_evaluates_all(self) -> None:
        # 没有任何文件标 changed → 评全部
        rep = {"files": [
            {"path": "a", "covered": 90, "total": 100},
            {"path": "b", "covered": 50, "total": 100},
        ]}
        status, details = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "fail")
        self.assertEqual(details["coverage"]["evaluated"], 2)

    def test_zero_total_file_not_counted(self) -> None:
        # total<=0 无可覆盖行,跳过不算失败
        rep = {"files": [{"path": "gen", "covered": 0, "total": 0, "changed": True}]}
        status, details = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")
        self.assertIsNone(details["coverage"]["aggregate"])

    def test_covered_clamped_to_total(self) -> None:
        # 脏数据 covered>total 被夹紧,ratio 不超 1
        rep = {"files": [{"path": "x", "covered": 200, "total": 100, "changed": True}]}
        status, _ = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")

    def test_bool_not_treated_as_number(self) -> None:
        # total=True 不该被当成 1;应跳过该文件
        rep = {"files": [{"path": "x", "covered": True, "total": True, "changed": True}]}
        status, details = cg.evaluate(rep, 0.8, 0.6)
        self.assertEqual(status, "pass")
        self.assertEqual(details["coverage"]["scored"], 0)


# --- --json 输出 ------------------------------------------------------------

class JsonOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_json_pass(self) -> None:
        p = _write(self.tmp, "ok.json", COMPLIANT)
        cp = _run("--report", str(p), "--json")
        self.assertEqual(cp.returncode, 0)
        obj = json.loads(cp.stdout.strip().splitlines()[-1])
        self.assertEqual(obj["status"], "pass")

    def test_json_skip(self) -> None:
        cp = _run("--json")
        self.assertEqual(cp.returncode, 0)
        obj = json.loads(cp.stdout.strip().splitlines()[-1])
        self.assertEqual(obj["status"], "skip")

    def test_json_out_written(self) -> None:
        p = _write(self.tmp, "lowcov.json", LOW_COVERAGE)
        out = self.tmp / "sub" / "result.json"
        cp = _run("--report", str(p), "--json-out", str(out))
        self.assertEqual(cp.returncode, 1)
        obj = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(obj["status"], "fail")


if __name__ == "__main__":
    unittest.main()
