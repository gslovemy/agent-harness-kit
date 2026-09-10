#!/usr/bin/env python3
"""Self-test for metrics.py (stdlib unittest, tmpdir fixtures).

Covers: hit-distribution correctness, trust score bounds/ordering, overturn
accounting, and graceful empty/corrupt handling (exit 0, empty structure).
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

import metrics  # noqa: E402


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(payload, str):
        path.write_text(payload, encoding="utf-8")
    else:
        path.write_text(json.dumps(payload), encoding="utf-8")


def _fail(count, violations) -> dict:
    return {"status": "fail", "count": count, "violations": violations}


def _v(rid, file="lib/x.dart", line=1, **extra) -> dict:
    item = {"id": rid, "file": file, "line": line, "content": "x"}
    item.update(extra)
    return item


class GatherReportTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self.evo = Path(self._tmp.name) / "evolution"
        self.journal = self.evo / "journal"
        self.journal.mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _report(self) -> dict:
        agg = metrics.gather(self.evo)
        return metrics.build_report(agg)

    def test_hit_distribution(self) -> None:
        # Rule A fires 3× (2 distinct files), rule B 1×, across two journal files.
        _write(
            self.journal / "a.json",
            _fail(
                2,
                [
                    _v("no-magic-color", file="lib/a.dart"),
                    _v("no-magic-color", file="lib/b.dart"),
                ],
            ),
        )
        _write(
            self.journal / "b.json",
            _fail(
                2,
                [
                    _v("no-magic-color", file="lib/a.dart"),
                    _v("no-mediaquery-of", file="lib/a.dart"),
                ],
            ),
        )
        report = self._report()

        by_id = {r["id"]: r for r in report["rules"]}
        self.assertEqual(by_id["no-magic-color"]["hits"], 3)
        self.assertEqual(by_id["no-magic-color"]["distinct_files"], 2)
        self.assertEqual(by_id["no-mediaquery-of"]["hits"], 1)
        self.assertEqual(report["totals"]["captured"], 4)
        self.assertEqual(report["totals"]["rules_tracked"], 2)
        self.assertEqual(report["source"]["journal_files"], 2)
        # rules sorted by hits desc
        self.assertEqual(report["rules"][0]["id"], "no-magic-color")

    def test_trust_bounds_and_monotonicity(self) -> None:
        # High-volume clean rule vs low-volume rule vs overturned-heavy rule.
        _write(
            self.journal / "hi.json",
            _fail(20, [_v("clean-rule", file=f"lib/{i}.dart") for i in range(20)]),
        )
        _write(self.journal / "lo.json", _fail(1, [_v("rare-rule")]))
        _write(
            self.journal / "noisy.json",
            _fail(
                6,
                [_v("noisy-rule", overturned=True) for _ in range(4)]
                + [_v("noisy-rule") for _ in range(2)],
            ),
        )
        report = self._report()
        trust = {t["track"]: t for t in report["trust"]}

        for t in report["trust"]:
            self.assertGreaterEqual(t["score"], 0.0)
            self.assertLessEqual(t["score"], 1.0)

        # Many clean hits > few clean hits > overturn-heavy (noisy) rule.
        self.assertGreater(trust["clean-rule"]["score"], trust["rare-rule"]["score"])
        self.assertGreater(trust["rare-rule"]["score"], trust["noisy-rule"]["score"])
        # overturn accounting propagated
        self.assertEqual(trust["noisy-rule"]["overturns"], 4)
        self.assertEqual(report["totals"]["overturns"], 4)
        # trust list sorted by score desc
        scores = [t["score"] for t in report["trust"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_trust_formula_exact(self) -> None:
        _write(self.journal / "j.json", _fail(10, [_v("r") for _ in range(10)]))
        report = self._report()
        t = report["trust"][0]
        # (10 - 0) / (10 + SMOOTHING)
        self.assertAlmostEqual(t["score"], 10 / (10 + metrics.SMOOTHING), places=4)

    def test_last_scan_included_but_not_counted_as_journal(self) -> None:
        _write(self.journal / "j.json", _fail(1, [_v("r-journal")]))
        _write(self.evo / "last-scan.json", _fail(1, [_v("r-last")]))
        report = self._report()
        ids = {r["id"] for r in report["rules"]}
        self.assertEqual(ids, {"r-journal", "r-last"})
        self.assertTrue(report["source"]["last_scan_present"])
        self.assertEqual(report["source"]["journal_files"], 1)  # last-scan excluded

    def test_empty_dir(self) -> None:
        report = self._report()
        self.assertEqual(report["rules"], [])
        self.assertEqual(report["trust"], [])
        self.assertEqual(report["totals"]["captured"], 0)
        self.assertEqual(report["totals"]["rules_tracked"], 0)

    def test_corrupt_and_nondict_json_skipped(self) -> None:
        _write(self.journal / "good.json", _fail(1, [_v("ok-rule")]))
        _write(self.journal / "bad.json", "{not valid json")
        _write(self.journal / "list.json", [1, 2, 3])  # valid JSON, wrong shape
        report = self._report()
        self.assertEqual(report["totals"]["captured"], 1)
        self.assertEqual(report["source"]["skipped_files"], 2)

    def test_missing_evolution_dir_is_empty(self) -> None:
        # Point at a non-existent dir → empty structure, no crash.
        agg = metrics.gather(Path(self._tmp.name) / "does-not-exist")
        report = metrics.build_report(agg)
        self.assertEqual(report["rules"], [])
        self.assertEqual(report["source"]["evolution_dir"], "")

    def test_none_evolution_dir_is_empty(self) -> None:
        report = metrics.build_report(metrics.gather(None))
        self.assertEqual(report["totals"]["captured"], 0)
        self.assertEqual(report["trust"], [])


class MainCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = TemporaryDirectory()
        self.evo = Path(self._tmp.name) / "evolution"
        (self.evo / "journal").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_empty_exit_zero_and_empty_json(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = metrics.main(["--evolution-dir", str(self.evo), "--json"])
        self.assertEqual(rc, 0)
        report = json.loads(buf.getvalue())
        self.assertEqual(report["rules"], [])
        self.assertEqual(report["trust"], [])
        self.assertEqual(report["totals"]["captured"], 0)

    def test_out_file_written(self) -> None:
        _write(
            self.evo / "journal" / "j.json",
            _fail(2, [_v("r1"), _v("r1")]),
        )
        out = Path(self._tmp.name) / "sub" / "metrics.json"
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = metrics.main(
                ["--evolution-dir", str(self.evo), "--out", str(out)]
            )
        self.assertEqual(rc, 0)
        self.assertTrue(out.is_file())
        report = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(report["totals"]["captured"], 2)
        self.assertEqual(report["trust"][0]["track"], "r1")

    def test_human_output_runs(self) -> None:
        _write(self.evo / "journal" / "j.json", _fail(1, [_v("r1")]))
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = metrics.main(["--evolution-dir", str(self.evo)])
        self.assertEqual(rc, 0)
        self.assertIn("trust scores", buf.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
