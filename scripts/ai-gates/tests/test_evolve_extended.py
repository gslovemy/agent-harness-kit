#!/usr/bin/env python3
"""Self-test for the flywheel scaffolds: demote / tune / discover / measure.

红线断言：四个子命令均只读，跑完后 constitution.rules.json 逐字不变。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
EVOLVE = GATES / "evolve_propose.py"

RULES_JSON = (
    '{"version":1,"rules":['
    '{"id":"no-magic-color","pattern":"Color\\\\(0x[Ff][Ff]"},'
    '{"id":"no-mediaquery-of","pattern":"MediaQuery\\\\.of"},'
    '{"id":"dead-rule","pattern":"NEVER_FIRES"}'
    "]}\n"
)


def _journal_entry(*violations: dict) -> str:
    return json.dumps(
        {"status": "fail", "count": len(violations), "violations": list(violations)}
    )


class EvolveExtendedTests(unittest.TestCase):
    def _pack(self, tmp: Path, *, with_journal: bool = True) -> Path:
        pack = tmp / ".agents" / "demo"
        pack.mkdir(parents=True)
        (pack / "project.meta.yaml").write_text(
            "project:\n  id: demo\nquality_gate:\n  constitution_rules: "
            ".agents/demo/constitution.rules.json\n",
            encoding="utf-8",
        )
        (pack / "constitution.rules.json").write_text(RULES_JSON, encoding="utf-8")
        (pack / "benchmarks/cases").mkdir(parents=True)
        evo = pack / "evolution"
        (evo / "journal").mkdir(parents=True)
        (evo / "candidates").mkdir(parents=True)
        if with_journal:
            j = evo / "journal"
            # 早半段：no-mediaquery-of 高频，no-magic-color 出现一次
            (j / "20260101T000001Z.json").write_text(
                _journal_entry(
                    {"id": "no-mediaquery-of", "file": "a.dart", "content": "MediaQuery.of(ctx)"},
                    {"id": "no-magic-color", "file": "a.dart", "content": "Color(0xFF112233)"},
                ),
                encoding="utf-8",
            )
            (j / "20260101T000002Z.json").write_text(
                _journal_entry(
                    {"id": "no-mediaquery-of", "file": "b.dart", "content": "MediaQuery.of(ctx)"},
                    # orphan id（无对应规则）+ 自由文本，供 discover 聚类
                    {"id": "orphan-x", "file": "b.dart", "content": "some new smell"},
                    {"file": "b.dart", "content": "review note: 弹窗未用 showOkDialog 111"},
                ),
                encoding="utf-8",
            )
            # 晚半段：no-mediaquery-of 复发下降为 0；orphan/freeform 再次出现（凑≥2）
            (j / "20260101T000003Z.json").write_text(
                _journal_entry(
                    {"id": "orphan-x", "file": "c.dart", "content": "some new smell"},
                    {"file": "c.dart", "content": "review note: 弹窗未用 showOkDialog 222"},
                ),
                encoding="utf-8",
            )
        return pack

    def _run(self, tmp: Path, *args: str) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        env["AGENTS_PACK"] = str(tmp / ".agents/demo")
        return subprocess.run(
            [sys.executable, str(EVOLVE), "--root", str(tmp), *args],
            cwd=str(tmp),
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )

    def _rules_bytes(self, pack: Path) -> bytes:
        return (pack / "constitution.rules.json").read_bytes()

    # --- 红线：所有子命令跑后 rules.json 逐字不变 ---------------------------
    def test_all_commands_never_touch_rules(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pack = self._pack(tmp)
            before = self._rules_bytes(pack)
            for cmd in ("demote", "tune", "discover", "measure"):
                for extra in ([], ["--json"]):
                    res = self._run(tmp, cmd, *extra)
                    self.assertEqual(res.returncode, 0, f"{cmd} {extra}: {res.stderr}")
                self.assertEqual(
                    before,
                    self._rules_bytes(pack),
                    f"{cmd} 修改了 constitution.rules.json（红线违规）",
                )

    def test_demote_json_structure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            res = self._run(tmp, "demote", "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            body = json.loads(res.stdout)
            self.assertEqual(body["command"], "demote")
            dead_ids = {d["id"] for d in body["dead_rules"]}
            # dead-rule 从不命中 → 必在死规则候选；no-mediaquery-of 命中过 → 不在
            self.assertIn("dead-rule", dead_ids)
            self.assertNotIn("no-mediaquery-of", dead_ids)
            self.assertEqual(body["suspected_false_positive"], [])

    def test_demote_with_fp_metrics(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            metrics = tmp / "fp.json"
            metrics.write_text(
                json.dumps(
                    {
                        "no-mediaquery-of": {"fired": 10, "false_positive": 5},
                        "no-magic-color": {"fired": 10, "false_positive": 1},
                    }
                ),
                encoding="utf-8",
            )
            res = self._run(tmp, "demote", "--json", "--fp-metrics", str(metrics))
            self.assertEqual(res.returncode, 0, res.stderr)
            body = json.loads(res.stdout)
            sus_ids = {s["id"] for s in body["suspected_false_positive"]}
            self.assertIn("no-mediaquery-of", sus_ids)  # 0.5 ≥ 0.3
            self.assertNotIn("no-magic-color", sus_ids)  # 0.1 < 0.3

    def test_tune_json_structure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            res = self._run(tmp, "tune", "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            body = json.loads(res.stdout)
            self.assertEqual(body["command"], "tune")
            by_id = {s["id"]: s for s in body["suggestions"]}
            self.assertIn("no-mediaquery-of", by_id)
            # 频次 2（<3）→ 阈值 4；且已在宪法内 already_promoted=True
            self.assertEqual(by_id["no-mediaquery-of"]["hits"], 2)
            self.assertEqual(by_id["no-mediaquery-of"]["suggested_threshold"], 4)
            self.assertTrue(by_id["no-mediaquery-of"]["already_promoted"])
            # orphan-x 命中 2 次但不在宪法 → already_promoted=False
            self.assertFalse(by_id["orphan-x"]["already_promoted"])

    def test_discover_clusters_uncovered(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            res = self._run(tmp, "discover", "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            body = json.loads(res.stdout)
            self.assertEqual(body["command"], "discover")
            kinds = {c["kind"] for c in body["clusters"]}
            sigs = {c["signature"] for c in body["clusters"]}
            # orphan-id（出现 2 次）与 freeform review note（出现 2 次，数字被归一）都应成簇
            self.assertIn("orphan-id:orphan-x", sigs)
            self.assertIn("orphan-id", kinds)
            self.assertTrue(any(k == "freeform" for k in kinds))
            # 已被正则覆盖的 no-mediaquery-of 不该出现在发现簇里
            self.assertFalse(any("no-mediaquery-of" in c["signature"] for c in body["clusters"]))

    def test_measure_trend(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            res = self._run(tmp, "measure", "--json")
            self.assertEqual(res.returncode, 0, res.stderr)
            body = json.loads(res.stdout)
            self.assertEqual(body["command"], "measure")
            by_id = {r["id"]: r for r in body["rules"]}
            # no-mediaquery-of 前半段命中、后半段 0 → 复发下降
            self.assertTrue(by_id["no-mediaquery-of"]["reduced_recurrence"])
            self.assertEqual(by_id["no-mediaquery-of"]["trend"], "down")
            self.assertIsNone(by_id["dead-rule"]["reduced_recurrence"])

    # --- 边界：空 journal / 无 rules / 坏 JSON 优雅空跑，退出 0 ---------------
    def test_empty_journal_graceful(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pack = self._pack(tmp, with_journal=False)
            before = self._rules_bytes(pack)
            for cmd in ("demote", "tune", "discover", "measure"):
                res = self._run(tmp, cmd, "--json")
                self.assertEqual(res.returncode, 0, f"{cmd}: {res.stderr}")
                body = json.loads(res.stdout)
                self.assertEqual(body["command"], cmd)
                if cmd == "demote":
                    self.assertEqual(body["dead_rules"], [])
            self.assertEqual(before, self._rules_bytes(pack))

    def test_missing_rules_graceful(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pack = self._pack(tmp)
            (pack / "constitution.rules.json").unlink()
            for cmd in ("demote", "tune", "discover", "measure"):
                res = self._run(tmp, cmd, "--json")
                self.assertEqual(res.returncode, 0, f"{cmd}: {res.stderr}")
                body = json.loads(res.stdout)
                self.assertEqual(body["command"], cmd)

    def test_corrupt_journal_and_rules_graceful(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pack = self._pack(tmp)
            # 坏 journal 文件应被跳过而非崩溃
            (pack / "evolution/journal/broken.json").write_text(
                "{not valid json", encoding="utf-8"
            )
            # 坏 rules.json 应被优雅当空规则
            (pack / "constitution.rules.json").write_text(
                "{broken", encoding="utf-8"
            )
            before = self._rules_bytes(pack)
            for cmd in ("demote", "tune", "discover", "measure"):
                res = self._run(tmp, cmd, "--json")
                self.assertEqual(res.returncode, 0, f"{cmd}: {res.stderr}")
                json.loads(res.stdout)  # 输出仍是合法 JSON
            self.assertEqual(before, self._rules_bytes(pack))  # 坏文件也不被改写


if __name__ == "__main__":
    unittest.main()
