#!/usr/bin/env python3
"""Self-test for trace_gate.py —完整合规链 vs 各类断链是否被精确区分。

unittest + tmpdir,不落 lib/、不碰 registry;stdlib only。
运行: python3 -m unittest scripts/ai-gates/tests/test_trace_gate.py -v
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
GATE = GATES / "trace_gate.py"
sys.path.insert(0, str(GATES))

import trace_gate as tg  # noqa: E402


# ---- 合规基线:完整无断链的 spec/plan/test ----------------------------------

def good_spec() -> dict:
    return {
        "req_id": "R-123",
        "acceptance_criteria": [
            {"id": "AC-1", "text": "余额不足禁用提交", "nfr": False},
            {"id": "AC-2", "text": "向上舍入到分", "nfr": False},
        ],
        "nfr": [{"id": "NFR-1", "text": "全程 Decimal"}],
    }


def good_plan() -> dict:
    return {
        "req_id": "R-123",
        "cards": [
            {
                "id": "T-1",
                "title": "提交校验",
                "acceptance_criteria": ["AC-1"],
                "blast_radius": ["lib/features/finance"],
                "risk_tier": "L1",
            },
            {
                "id": "T-2",
                "title": "舍入",
                "acceptance_criteria": ["AC-2", "NFR-1"],
                "blast_radius": ["lib/features/finance"],
                "risk_tier": "L2",
            },
        ],
    }


def good_tests() -> dict:
    return {
        "req_id": "R-123",
        "cases": [
            {"id": "TC-1", "trace": "R-123#AC-1", "given": "超余额", "expect": "置灰", "status": "failing"},
            {"id": "TC-2", "trace": "R-123#AC-2", "given": "0.005", "expect": "0.01", "status": "failing"},
        ],
    }


def good_manifest() -> dict:
    return {"req_id": "R-123", "cards": ["T-1", "T-2"]}


class TraceGateApiTests(unittest.TestCase):
    """直接调 collect_breaks,精确断言断链种类。"""

    def test_full_chain_ok(self) -> None:
        breaks = tg.collect_breaks(good_spec(), good_plan(), good_tests(), good_manifest())
        self.assertEqual(breaks, [], f"合规链不应有断点: {breaks}")

    def test_full_chain_ok_without_manifest(self) -> None:
        self.assertEqual(tg.collect_breaks(good_spec(), good_plan(), good_tests(), None), [])

    def test_card_refs_missing_ac(self) -> None:
        plan = good_plan()
        plan["cards"][0]["acceptance_criteria"] = ["AC-9"]  # spec 无 AC-9
        breaks = tg.collect_breaks(good_spec(), plan, good_tests(), None)
        kinds = {b["kind"] for b in breaks}
        self.assertIn("card_ac_missing", kinds)
        self.assertTrue(any("AC-9" in b["detail"] for b in breaks))

    def test_case_trace_missing_ac(self) -> None:
        tests = good_tests()
        tests["cases"][0]["trace"] = "R-123#AC-9"  # spec 无 AC-9
        breaks = tg.collect_breaks(good_spec(), good_plan(), tests, None)
        self.assertIn("trace_ac_missing", {b["kind"] for b in breaks})

    def test_req_id_inconsistent(self) -> None:
        tests = good_tests()
        tests["req_id"] = "R-999"
        for c in tests["cases"]:
            c["trace"] = c["trace"].replace("R-123", "R-999")
        breaks = tg.collect_breaks(good_spec(), good_plan(), tests, None)
        kinds = {b["kind"] for b in breaks}
        self.assertIn("req_id_mismatch", kinds)
        # trace 前缀虽与自身 req_id 一致,但与 spec 不一致,应同时报 trace_req_mismatch
        self.assertIn("trace_req_mismatch", kinds)

    def test_trace_prefix_mismatch_only(self) -> None:
        tests = good_tests()
        tests["cases"][0]["trace"] = "R-777#AC-1"  # 标准存在但 req 前缀错
        breaks = tg.collect_breaks(good_spec(), good_plan(), tests, None)
        kinds = {b["kind"] for b in breaks}
        self.assertIn("trace_req_mismatch", kinds)
        self.assertNotIn("trace_ac_missing", kinds)  # AC-1 存在,不应误报

    def test_trace_malformed(self) -> None:
        tests = good_tests()
        tests["cases"][0]["trace"] = "AC-1"  # 缺 '#'
        breaks = tg.collect_breaks(good_spec(), good_plan(), tests, None)
        self.assertIn("trace_malformed", {b["kind"] for b in breaks})

    def test_manifest_card_not_in_plan(self) -> None:
        man = {"req_id": "R-123", "cards": ["T-1", "T-9"]}  # plan 无 T-9
        breaks = tg.collect_breaks(good_spec(), good_plan(), good_tests(), man)
        self.assertIn("diff_card_missing", {b["kind"] for b in breaks})
        self.assertTrue(any("T-9" in b["detail"] for b in breaks))

    def test_manifest_changes_form(self) -> None:
        man = {"req_id": "R-123", "changes": [{"path": "lib/x.dart", "cards": ["T-1"]}]}
        self.assertEqual(tg.collect_breaks(good_spec(), good_plan(), good_tests(), man), [])

    def test_empty_cases_is_ok(self) -> None:
        tests = {"req_id": "R-123", "cases": []}
        self.assertEqual(tg.collect_breaks(good_spec(), good_plan(), tests, None), [])

    def test_malformed_shapes_do_not_crash(self) -> None:
        # cards/acceptance_criteria 写成字符串等非法形状:不得逐字符误迭代或抛异常
        spec = good_spec()
        plan = {"req_id": "R-123", "cards": "T-1"}  # 应当作空 cards
        tests = {"req_id": "R-123", "cases": "TC-1"}  # 应当作空 cases
        breaks = tg.collect_breaks(spec, plan, tests, {"req_id": "R-123", "cards": "T-1"})
        # 无卡、无用例 → 仅可能 diff_card_missing(manifest cards 为字符串亦当空)
        self.assertNotIn("trace_malformed", {b["kind"] for b in breaks})

    def test_nfr_trace_accepted(self) -> None:
        tests = good_tests()
        tests["cases"][0]["trace"] = "R-123#NFR-1"  # 用例指向 NFR 也算有效
        self.assertEqual(tg.collect_breaks(good_spec(), good_plan(), tests, None), [])


# ---- 端到端:经 CLI 跑,验证退出码与 JSON 契约 -------------------------------

def _write(d: Path, name: str, obj: dict) -> str:
    p = d / name
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return str(p)


def _run(spec: str, plan: str, tests: str, manifest: str | None = None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(GATE), "--spec", spec, "--plan", plan, "--tests", tests, "--json"]
    if manifest:
        cmd += ["--manifest", manifest]
    return subprocess.run(cmd, capture_output=True, text=True)


class TraceGateCliTests(unittest.TestCase):
    def test_cli_full_chain_exit0(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            r = _run(
                _write(dd, "spec.json", good_spec()),
                _write(dd, "plan.json", good_plan()),
                _write(dd, "test-cases.json", good_tests()),
                _write(dd, "manifest.json", good_manifest()),
            )
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(json.loads(r.stdout)["status"], "pass")

    def test_cli_card_ac_missing_exit1(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            plan = good_plan()
            plan["cards"][0]["acceptance_criteria"] = ["AC-9"]
            r = _run(
                _write(dd, "spec.json", good_spec()),
                _write(dd, "plan.json", plan),
                _write(dd, "test-cases.json", good_tests()),
            )
            self.assertEqual(r.returncode, 1, r.stderr)
            payload = json.loads(r.stdout)
            self.assertEqual(payload["status"], "fail")
            self.assertGreaterEqual(payload["count"], 1)

    def test_cli_trace_ac_missing_exit1(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            tests = good_tests()
            tests["cases"][0]["trace"] = "R-123#AC-9"
            r = _run(
                _write(dd, "spec.json", good_spec()),
                _write(dd, "plan.json", good_plan()),
                _write(dd, "test-cases.json", tests),
            )
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertEqual(json.loads(r.stdout)["status"], "fail")

    def test_cli_req_id_mismatch_exit1(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            plan = good_plan()
            plan["req_id"] = "R-999"
            r = _run(
                _write(dd, "spec.json", good_spec()),
                _write(dd, "plan.json", plan),
                _write(dd, "test-cases.json", good_tests()),
            )
            self.assertEqual(r.returncode, 1, r.stderr)
            self.assertEqual(json.loads(r.stdout)["status"], "fail")

    def test_cli_missing_file_exit2(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            r = _run(
                str(dd / "nope-spec.json"),
                _write(dd, "plan.json", good_plan()),
                _write(dd, "test-cases.json", good_tests()),
            )
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_cli_bad_json_exit2(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            bad = dd / "spec.json"
            bad.write_text("{ not json", encoding="utf-8")
            r = _run(
                str(bad),
                _write(dd, "plan.json", good_plan()),
                _write(dd, "test-cases.json", good_tests()),
            )
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_cli_missing_req_id_exit2(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            spec = good_spec()
            del spec["req_id"]
            r = _run(
                _write(dd, "spec.json", spec),
                _write(dd, "plan.json", good_plan()),
                _write(dd, "test-cases.json", good_tests()),
            )
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_cli_json_out_written(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            out = dd / "sub" / "trace.json"
            cmd = [
                sys.executable, str(GATE),
                "--spec", _write(dd, "spec.json", good_spec()),
                "--plan", _write(dd, "plan.json", good_plan()),
                "--tests", _write(dd, "test-cases.json", good_tests()),
                "--json-out", str(out),
            ]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out.is_file())
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["status"], "pass")


if __name__ == "__main__":
    unittest.main()
