#!/usr/bin/env python3
"""merge_queue.py self-test(stdlib unittest)。

覆盖任务卡要求:无交集→可并行分组;共享路径前缀→冲突对 + 串行序;高影响面优先排序;
--dedup 命中相似意图;非法输入→2。另加边界:单任务、全冲突、空列表、lib/a vs lib/ab
不误判、串行序可复现。
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
MQ = GATES / "merge_queue.py"


def _run(payload: object, *extra: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as raw:
        f = Path(raw) / "tasks.json"
        f.write_text(json.dumps(payload), encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(MQ), str(f), "--json", *extra],
            capture_output=True,
            text=True,
            check=False,
        )


def _out(result: subprocess.CompletedProcess[str]) -> dict:
    return json.loads(result.stdout)


def _pair_set(pairs: list[dict]) -> set[frozenset]:
    return {frozenset((p["a"], p["b"])) for p in pairs}


class QueueTests(unittest.TestCase):
    # --- 第1轮:任务卡必需用例 ---

    def test_disjoint_all_parallel(self) -> None:
        tasks = [
            {"id": "T-1", "blast_radius": ["lib/features/pay"]},
            {"id": "T-2", "blast_radius": ["lib/features/kyc"]},
            {"id": "T-3", "blast_radius": ["lib/features/home"]},
        ]
        r = _run(tasks)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = _out(r)
        self.assertFalse(out["has_conflicts"])
        self.assertEqual(out["conflict_pairs"], [])
        # 互不冲突 → 全落一个并行波
        self.assertEqual(len(out["parallel_groups"]), 1)
        self.assertEqual(sorted(out["parallel_groups"][0]), ["T-1", "T-2", "T-3"])

    def test_shared_prefix_conflict_and_serialize(self) -> None:
        tasks = [
            {"id": "T-1", "blast_radius": ["lib/features/pay"]},
            {"id": "T-2", "blast_radius": ["lib/features/pay/view"]},  # T-1 的后代
        ]
        r = _run(tasks)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = _out(r)
        self.assertTrue(out["has_conflicts"])
        self.assertEqual(_pair_set(out["conflict_pairs"]), {frozenset(("T-1", "T-2"))})
        # 冲突 → 必须落不同波(串行)
        self.assertEqual(len(out["parallel_groups"]), 2)
        self.assertEqual(len(out["serialized_order"]), 2)
        # 契约测试对(依赖对)也应给出,且带边界
        self.assertEqual(len(out["contract_test_pairs"]), 1)
        self.assertIn("lib/features/pay", out["contract_test_pairs"][0]["boundary"])
        self.assertEqual(out["contract_test_pairs"][0]["kind"], "interface")

    def test_high_impact_first(self) -> None:
        # T-big 触及 2 片区域且更宽 → 应排在串行序最前
        tasks = [
            {"id": "T-small", "blast_radius": ["lib/features/kyc/view/detail"]},
            {"id": "T-big", "blast_radius": ["lib/common", "lib/features/pay"]},
        ]
        r = _run(tasks)
        out = _out(r)
        # 二者不冲突 → 同一并行波,但波内顺序按影响面
        self.assertEqual(out["serialized_order"][0], "T-big")

    def test_dedup_hits_similar_intent(self) -> None:
        tasks = [
            {"id": "T-1", "title": "Create recharge amount input widget"},
            {"id": "T-2", "title": "Build recharge amount input"},
            {"id": "T-3", "title": "Refactor login token storage"},
        ]
        r = _run(tasks, "--dedup")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = _out(r)
        self.assertTrue(out["has_duplicates"])
        pairs = _pair_set(out["suspected_duplicates"])
        self.assertIn(frozenset(("T-1", "T-2")), pairs)
        # 语义无关的不应命中
        self.assertNotIn(frozenset(("T-1", "T-3")), pairs)
        self.assertNotIn(frozenset(("T-2", "T-3")), pairs)

    def test_illegal_input_exit_2(self) -> None:
        # blast_radius 缺失
        r = _run([{"id": "T-1"}])
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_illegal_missing_id_exit_2(self) -> None:
        r = _run([{"blast_radius": ["lib/x"]}])
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_bad_json_exit_2(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            f = Path(raw) / "x.json"
            f.write_text("{not json", encoding="utf-8")
            r = subprocess.run(
                [sys.executable, str(MQ), str(f), "--json"],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(r.returncode, 2, r.stdout)

    # --- 第1轮边界:单任务 / 全冲突 / 空列表 ---

    def test_single_task(self) -> None:
        r = _run([{"id": "T-1", "blast_radius": ["lib/x"]}])
        out = _out(r)
        self.assertFalse(out["has_conflicts"])
        self.assertEqual(out["parallel_groups"], [["T-1"]])
        self.assertEqual(out["serialized_order"], ["T-1"])

    def test_all_conflict_fully_serial(self) -> None:
        # 三任务两两共享同一路径 → 全冲突 → 3 波各 1 个
        tasks = [
            {"id": "T-1", "blast_radius": ["lib/common"]},
            {"id": "T-2", "blast_radius": ["lib/common"]},
            {"id": "T-3", "blast_radius": ["lib/common"]},
        ]
        r = _run(tasks)
        out = _out(r)
        self.assertEqual(len(out["conflict_pairs"]), 3)
        self.assertEqual(len(out["parallel_groups"]), 3)
        for group in out["parallel_groups"]:
            self.assertEqual(len(group), 1)

    def test_empty_list_ok(self) -> None:
        r = _run([])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = _out(r)
        self.assertEqual(out["task_count"], 0)
        self.assertEqual(out["parallel_groups"], [])
        self.assertEqual(out["conflict_pairs"], [])

    # --- 第2轮深层:前缀误判 / 可复现 / dedup 松紧 ---

    def test_prefix_lib_a_vs_lib_ab_not_conflict(self) -> None:
        # 纯字符串前缀会误判;按段比对必须判为不冲突
        tasks = [
            {"id": "T-1", "blast_radius": ["lib/a"]},
            {"id": "T-2", "blast_radius": ["lib/ab"]},
        ]
        r = _run(tasks)
        out = _out(r)
        self.assertFalse(out["has_conflicts"], out)
        self.assertEqual(len(out["parallel_groups"]), 1)

    def test_prefix_lib_a_vs_lib_a_b_conflict(self) -> None:
        # 真祖先关系必须判冲突(和上一条对照,证明有区分力)
        tasks = [
            {"id": "T-1", "blast_radius": ["lib/a"]},
            {"id": "T-2", "blast_radius": ["lib/a/b"]},
        ]
        out = _out(_run(tasks))
        self.assertTrue(out["has_conflicts"])

    def test_serialization_deterministic(self) -> None:
        tasks = [
            {"id": "T-3", "blast_radius": ["lib/a"]},
            {"id": "T-1", "blast_radius": ["lib/a/b"]},
            {"id": "T-2", "blast_radius": ["lib/c"]},
        ]
        first = _out(_run(tasks))["serialized_order"]
        # 打乱输入顺序,结果串行序必须一致(可复现)
        shuffled = [tasks[2], tasks[0], tasks[1]]
        second = _out(_run(shuffled))["serialized_order"]
        self.assertEqual(first, second)

    def test_dedup_threshold_tightness(self) -> None:
        # 部分重叠(Jaccard≈0.6):高阈值不命中,低阈值命中 → 证明阈值有效、签名不过松
        tasks = [
            {"id": "T-1", "title": "recharge amount input field"},
            {"id": "T-2", "title": "recharge amount output field"},
        ]
        strict = _out(_run(tasks, "--dedup", "--dedup-threshold", "0.9"))
        self.assertFalse(strict["has_duplicates"])
        loose = _out(_run(tasks, "--dedup", "--dedup-threshold", "0.5"))
        self.assertTrue(loose["has_duplicates"])

    def test_dedup_cjk_bigram(self) -> None:
        # 无空格中文标题:字符 bigram 兜底,近义标题命中,无关不命中
        tasks = [
            {"id": "T-1", "title": "充值金额输入框"},
            {"id": "T-2", "title": "充值金额输入组件"},
            {"id": "T-3", "title": "登录密码重置流程"},
        ]
        out = _out(_run(tasks, "--dedup"))
        pairs = _pair_set(out["suspected_duplicates"])
        self.assertIn(frozenset(("T-1", "T-2")), pairs)
        self.assertNotIn(frozenset(("T-1", "T-3")), pairs)

    def test_plan_shape_input(self) -> None:
        # 直接吃 plan.json(带 cards)也应正常
        plan = {
            "req_id": "R-1",
            "cards": [
                {"id": "T-1", "blast_radius": ["lib/x"], "risk_tier": "L1",
                 "title": "a", "acceptance_criteria": ["AC-1"]},
                {"id": "T-2", "blast_radius": ["lib/x/y"], "risk_tier": "L1",
                 "title": "b", "acceptance_criteria": ["AC-2"]},
            ],
        }
        out = _out(_run(plan))
        self.assertEqual(out["task_count"], 2)
        self.assertTrue(out["has_conflicts"])


if __name__ == "__main__":
    unittest.main()
