#!/usr/bin/env python3
"""Self-test for attention_gate.py (stdlib unittest).

覆盖:四象限决策全覆盖、信任分箱边界自洽、红线在任何信任下都不被绕过、
metrics.json 取 trust 路径、非法输入 → 退出码 2。
"""
from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import attention_gate as ag  # noqa: E402

EMPTY = frozenset()
FINANCE = frozenset({"finance"})
TWOFA = frozenset({"2fa"})


class TrustTierBinningTest(unittest.TestCase):
    """信任分箱边界自洽:半开区间,无缝无叠,边界归上一档。"""

    def test_tier_representatives(self) -> None:
        self.assertEqual(ag.trust_tier(0.0), "T0")
        self.assertEqual(ag.trust_tier(0.49), "T0")
        self.assertEqual(ag.trust_tier(0.6), "T1")
        self.assertEqual(ag.trust_tier(0.8), "T2")
        self.assertEqual(ag.trust_tier(0.95), "T3")
        self.assertEqual(ag.trust_tier(1.0), "T3")

    def test_tier_boundaries_go_up(self) -> None:
        # 边界值 0.5 / 0.7 / 0.9 归入上一档(半开 [lo, hi))。
        self.assertEqual(ag.trust_tier(0.5), "T1")
        self.assertEqual(ag.trust_tier(0.7), "T2")
        self.assertEqual(ag.trust_tier(0.9), "T3")

    def test_no_gap_no_overlap_full_sweep(self) -> None:
        # 0..1 全扫,每个分值恰好落一个合法档,无缝无叠。
        valid = {"T0", "T1", "T2", "T3"}
        for i in range(0, 1001):
            s = i / 1000.0
            self.assertIn(ag.trust_tier(s), valid)


class QuadrantMatrixTest(unittest.TestCase):
    """四象限决策全覆盖。"""

    def test_high_trust_low_risk_L0_auto_pass(self) -> None:
        r = ag.decide("L0", 0.95, EMPTY)  # T3 + L0
        self.assertEqual(r["decision"], "auto_pass")
        self.assertIn("sample_rate", r)  # 带漂移抽检基线
        self.assertFalse(r["red_line"])

    def test_high_trust_low_risk_sample(self) -> None:
        # T3 + L1 → sample;T2 + L0 → sample。
        r1 = ag.decide("L1", 0.95, EMPTY)
        self.assertEqual(r1["decision"], "sample")
        self.assertEqual(r1["sample_rate"], ag.SAMPLE_RATE_BY_TIER["T3"])
        r2 = ag.decide("L0", 0.8, EMPTY)
        self.assertEqual(r2["decision"], "sample")
        self.assertEqual(r2["sample_rate"], ag.SAMPLE_RATE_BY_TIER["T2"])

    def test_low_trust_low_risk_light_review(self) -> None:
        # 低信任 + L0 → light_review(门禁 + 轻审)。
        r = ag.decide("L0", 0.2, EMPTY)  # T0 + L0
        self.assertEqual(r["decision"], "light_review")
        self.assertNotIn("sample_rate", r)
        self.assertFalse(r["red_line"])

    def test_high_trust_high_risk_L2_light_review(self) -> None:
        # 高信任 + L2 → 人审边界(light_review),非红线。
        r = ag.decide("L2", 0.95, EMPTY)  # T3 + L2
        self.assertEqual(r["decision"], "light_review")
        self.assertFalse(r["red_line"])

    def test_low_trust_high_risk_L2_deep_review(self) -> None:
        # 低信任 + L2 → 深审 + 强制人确认。
        r = ag.decide("L2", 0.3, EMPTY)  # T0 + L2
        self.assertEqual(r["decision"], "deep_review")
        self.assertFalse(r["red_line"])  # L2 非红线,是象限判的深审

    def test_all_four_decisions_reachable(self) -> None:
        seen = {
            ag.decide("L0", 0.95, EMPTY)["decision"],  # auto_pass
            ag.decide("L0", 0.8, EMPTY)["decision"],   # sample
            ag.decide("L0", 0.2, EMPTY)["decision"],   # light_review
            ag.decide("L2", 0.3, EMPTY)["decision"],   # deep_review
        }
        self.assertEqual(seen, {"auto_pass", "sample", "light_review", "deep_review"})


class RedLineTest(unittest.TestCase):
    """红线:任何信任下都不被高信任绕过。"""

    def test_L3_always_deep_even_perfect_trust(self) -> None:
        for score in (0.0, 0.5, 0.7, 0.9, 0.95, 1.0):
            r = ag.decide("L3", score, EMPTY)
            self.assertEqual(r["decision"], "deep_review", f"score={score}")
            self.assertTrue(r["red_line"])
            self.assertEqual(r["red_line_cause"], "risk_L3")

    def test_finance_domain_always_deep_even_high_trust_low_risk(self) -> None:
        # finance + 高信任 + L1 → 红线深审(任务点名用例)。
        r = ag.decide("L1", 0.99, FINANCE)
        self.assertEqual(r["decision"], "deep_review")
        self.assertTrue(r["red_line"])
        self.assertEqual(r["red_line_cause"], "domain")
        self.assertEqual(r["domains_hit"], ["finance"])

    def test_2fa_domain_always_deep_even_L0_T3(self) -> None:
        # 最该被"高信任低风险"放行的格子(L0+T3)也被 2fa 红线拦下。
        r = ag.decide("L0", 1.0, TWOFA)
        self.assertEqual(r["decision"], "deep_review")
        self.assertTrue(r["red_line"])
        self.assertNotIn("sample_rate", r)  # 红线不给放行/抽样

    def test_red_line_never_bypassed_full_grid(self) -> None:
        # 全网格暴力扫:凡 L3 或含红线域,无论信任分,decision 必为 deep_review。
        for risk in ag.VALID_RISK_TIERS:
            for i in range(0, 101):
                score = i / 100.0
                for domains in (EMPTY, FINANCE, TWOFA, frozenset({"finance", "2fa"})):
                    r = ag.decide(risk, score, domains)
                    is_red = risk == "L3" or bool(domains & ag.RED_LINE_DOMAINS)
                    if is_red:
                        self.assertEqual(
                            r["decision"],
                            "deep_review",
                            f"红线被绕过! risk={risk} score={score} domains={domains}",
                        )
                        self.assertTrue(r["red_line"])

    def test_non_red_line_domain_ignored(self) -> None:
        # 非红线域(如 ui)不触发红线。
        r = ag.decide("L0", 0.95, frozenset({"ui"}))
        self.assertEqual(r["decision"], "auto_pass")
        self.assertFalse(r["red_line"])
        self.assertEqual(r["domains_hit"], [])


class MetricsSourceTest(unittest.TestCase):
    """从 metrics.json 取 trust 的路径。"""

    def _metrics(self, tracks: list[dict]) -> Path:
        d = Path(self._tmp.name) / "metrics.json"
        d.write_text(json.dumps({"trust": tracks}), encoding="utf-8")
        return d

    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_score_from_metrics_found(self) -> None:
        payload = {"trust": [{"track": "no-magic-color", "score": 0.83}]}
        score, note = ag.score_from_metrics(payload, "no-magic-color")
        self.assertAlmostEqual(score, 0.83)
        self.assertIn("no-magic-color", note)

    def test_score_from_metrics_missing_is_cold_start_T0(self) -> None:
        payload = {"trust": [{"track": "other", "score": 0.9}]}
        score, note = ag.score_from_metrics(payload, "unseen-track")
        self.assertEqual(score, 0.0)  # 冷启动保守 T0
        self.assertIn("未找到", note)

    def test_score_bool_not_leaked_as_high_trust(self) -> None:
        # score=True 是脏数据,绝不能当 1.0 高信任;应回落冷启动 T0。
        payload = {"trust": [{"track": "t", "score": True}]}
        score, _ = ag.score_from_metrics(payload, "t")
        self.assertEqual(score, 0.0)

    def test_score_out_of_range_falls_back_to_cold_start(self) -> None:
        payload = {"trust": [{"track": "t", "score": 1.7}]}
        score, _ = ag.score_from_metrics(payload, "t")
        self.assertEqual(score, 0.0)

    def test_main_reads_metrics_and_decides(self) -> None:
        p = self._metrics([{"track": "clean-rule", "score": 0.95}])
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = ag.main(["--risk", "L0", "--metrics", str(p), "--track", "clean-rule", "--json"])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["decision"], "auto_pass")
        self.assertEqual(out["trust_tier"], "T3")

    def test_main_missing_track_cold_start_deepens(self) -> None:
        # 未知 track + L1 → T0 冷启动 → light_review(低信任低风险),不误放行。
        p = self._metrics([{"track": "known", "score": 0.99}])
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = ag.main(["--risk", "L1", "--metrics", str(p), "--track", "ghost", "--json"])
        self.assertEqual(rc, 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["trust_tier"], "T0")
        self.assertEqual(out["decision"], "light_review")


class IllegalInputTest(unittest.TestCase):
    """非法输入 → 退出码 2。"""

    def _rc(self, argv: list[str]) -> int:
        buf, err = io.StringIO(), io.StringIO()
        with redirect_stdout(buf):
            # stderr 静默,只看退出码
            old = sys.stderr
            sys.stderr = err
            try:
                return ag.main(argv)
            finally:
                sys.stderr = old

    def test_bad_risk(self) -> None:
        self.assertEqual(self._rc(["--risk", "L9", "--trust", "0.5"]), 2)

    def test_no_trust_source(self) -> None:
        self.assertEqual(self._rc(["--risk", "L0"]), 2)

    def test_both_trust_sources_conflict(self) -> None:
        self.assertEqual(
            self._rc(["--risk", "L0", "--trust", "0.5", "--metrics", "x", "--track", "y"]),
            2,
        )

    def test_trust_out_of_range(self) -> None:
        self.assertEqual(self._rc(["--risk", "L0", "--trust", "1.5"]), 2)
        self.assertEqual(self._rc(["--risk", "L0", "--trust", "-0.1"]), 2)

    def test_metrics_without_track(self) -> None:
        self.assertEqual(self._rc(["--risk", "L0", "--metrics", "x"]), 2)

    def test_track_without_metrics(self) -> None:
        self.assertEqual(self._rc(["--risk", "L0", "--track", "t"]), 2)

    def test_metrics_file_missing(self) -> None:
        self.assertEqual(
            self._rc(["--risk", "L0", "--metrics", "/no/such/file.json", "--track", "t"]),
            2,
        )

    def test_metrics_file_corrupt(self) -> None:
        with TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(
                self._rc(["--risk", "L0", "--metrics", str(bad), "--track", "t"]), 2
            )

    def test_valid_input_exit_zero(self) -> None:
        # 决策本身(含 deep_review)不是失败:退出码 0。
        self.assertEqual(self._rc(["--risk", "L3", "--trust", "0.99"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
