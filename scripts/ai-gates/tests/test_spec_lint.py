#!/usr/bin/env python3
"""Self-test for spec_lint.py (stdlib unittest only)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
SPEC_LINT = GATES / "spec_lint.py"
sys.path.insert(0, str(GATES))

import spec_lint as sl  # noqa: E402


# --- fixtures ---------------------------------------------------------------

COMPLIANT = {
    "req_id": "R-1",
    "goal": "提现页金额校验",
    "scope": "lib/features/withdraw/",
    "risk_tier": "L2",
    "domain": ["finance"],
    "acceptance_criteria": [
        {"id": "AC-1", "text": "超余额时提交禁用", "nfr": False},
    ],
    "nfr": [{"id": "NFR-1", "text": "全程 Decimal"}],
}

# 缺 acceptance_criteria(空数组)——其余齐备,只应因 AC 失败
MISSING_AC = {
    "req_id": "R-2",
    "goal": "改个文案",
    "scope": "lib/features/foo/",
    "risk_tier": "L0",
    "domain": ["i18n"],
    "acceptance_criteria": [],
    "nfr": [],
}

# finance 域但 nfr 为空——AC/scope/risk_tier 齐备,只应因缺 NFR 失败
FINANCE_NO_NFR = {
    "req_id": "R-3",
    "goal": "汇率展示",
    "scope": "lib/features/rate/",
    "risk_tier": "L2",
    "domain": ["finance"],
    "acceptance_criteria": [
        {"id": "AC-1", "text": "展示实时汇率", "nfr": False},
    ],
    "nfr": [],
}


def _write(tmp: Path, name: str, data: dict) -> Path:
    p = tmp / name
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _run(path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SPEC_LINT), str(path), *extra],
        capture_output=True,
        text=True,
    )


# --- required assertions: exit codes 0 / 1 / 1 -----------------------------

class ExitCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_compliant_passes(self) -> None:
        p = _write(self.tmp, "ok.json", COMPLIANT)
        self.assertEqual(_run(p).returncode, 0)

    def test_missing_acceptance_criteria_fails(self) -> None:
        p = _write(self.tmp, "no_ac.json", MISSING_AC)
        cp = _run(p)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("acceptance_criteria", cp.stderr)

    def test_finance_missing_nfr_fails(self) -> None:
        p = _write(self.tmp, "fin.json", FINANCE_NO_NFR)
        cp = _run(p)
        self.assertEqual(cp.returncode, 1)
        self.assertIn("nfr", cp.stderr)


# --- check_spec unit-level: no false positives / negatives ------------------

class CheckSpecTests(unittest.TestCase):
    def test_compliant_no_missing(self) -> None:
        self.assertEqual(sl.check_spec(COMPLIANT), [])

    def test_missing_ac_only_flags_ac(self) -> None:
        fields = [m["field"] for m in sl.check_spec(MISSING_AC)]
        self.assertEqual(fields, ["acceptance_criteria"])

    def test_finance_no_nfr_only_flags_nfr(self) -> None:
        fields = [m["field"] for m in sl.check_spec(FINANCE_NO_NFR)]
        self.assertEqual(fields, ["nfr"])

    def test_non_finance_empty_nfr_ok(self) -> None:
        spec = dict(MISSING_AC)
        spec["acceptance_criteria"] = [{"id": "AC-1", "text": "x"}]
        # domain=i18n, nfr 空 → 不应因 nfr 失败
        self.assertEqual(sl.check_spec(spec), [])

    def test_missing_scope_and_risk_flagged(self) -> None:
        spec = {"acceptance_criteria": [{"id": "AC-1", "text": "x"}], "domain": []}
        fields = {m["field"] for m in sl.check_spec(spec)}
        self.assertEqual(fields, {"risk_tier", "scope"})

    def test_whitespace_scope_is_empty(self) -> None:
        spec = dict(COMPLIANT)
        spec["scope"] = "   "
        fields = [m["field"] for m in sl.check_spec(spec)]
        self.assertIn("scope", fields)

    def test_acceptance_criteria_wrong_type_flagged(self) -> None:
        # 误写成字符串"TBD"不能算「有验收标准」——防假阴性
        spec = dict(COMPLIANT)
        spec["acceptance_criteria"] = "TBD"
        fields = [m["field"] for m in sl.check_spec(spec)]
        self.assertIn("acceptance_criteria", fields)

    def test_domain_as_string_finance(self) -> None:
        spec = dict(COMPLIANT)
        spec["domain"] = "finance"
        spec["nfr"] = []
        fields = [m["field"] for m in sl.check_spec(spec)]
        self.assertEqual(fields, ["nfr"])


# --- input errors → exit 2 --------------------------------------------------

class InputErrorTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_missing_file(self) -> None:
        cp = _run(self.tmp / "nope.json")
        self.assertEqual(cp.returncode, 2)

    def test_invalid_json(self) -> None:
        p = self.tmp / "bad.json"
        p.write_text("{not json", encoding="utf-8")
        self.assertEqual(_run(p).returncode, 2)

    def test_non_object_top_level(self) -> None:
        p = self.tmp / "arr.json"
        p.write_text("[1, 2, 3]", encoding="utf-8")
        self.assertEqual(_run(p).returncode, 2)

    def test_empty_file(self) -> None:
        p = self.tmp / "empty.json"
        p.write_text("", encoding="utf-8")
        self.assertEqual(_run(p).returncode, 2)


# --- --json one-line output -------------------------------------------------

class JsonOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_json_pass(self) -> None:
        p = _write(self.tmp, "ok.json", COMPLIANT)
        cp = _run(p, "--json")
        self.assertEqual(cp.returncode, 0)
        line = cp.stdout.strip().splitlines()[-1]
        obj = json.loads(line)
        self.assertEqual(obj["status"], "pass")
        self.assertEqual(obj["missing"], [])

    def test_json_fail_lists_missing(self) -> None:
        p = _write(self.tmp, "fin.json", FINANCE_NO_NFR)
        cp = _run(p, "--json")
        self.assertEqual(cp.returncode, 1)
        obj = json.loads(cp.stdout.strip().splitlines()[-1])
        self.assertEqual(obj["status"], "fail")
        self.assertEqual([m["field"] for m in obj["missing"]], ["nfr"])


if __name__ == "__main__":
    unittest.main()
