#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]


def _find_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".agents/kit/constitution.rules.json.example").is_file():
            return parent
        if (parent / "constitution.rules.json.example").is_file() and parent.name == "kit":
            return parent.parent.parent
    return GATES.parents[1]


ROOT = _find_root()
NOAH_RULES = ROOT / ".agents/noah-app/constitution.rules.json"
KIT_RULES = ROOT / ".agents/kit/constitution.rules.json.example"
if not KIT_RULES.is_file():
    KIT_RULES = GATES.parents[2] / "constitution.rules.json.example"
sys.path.insert(0, str(GATES))

import constitution_scan as cs  # noqa: E402


class PathGlobTests(unittest.TestCase):
    def test_finance_path(self) -> None:
        self.assertTrue(
            cs.path_matches(
                "lib/features/finance/page.dart",
                ["**/features/finance/**"],
            )
        )
        self.assertFalse(
            cs.path_matches(
                "lib/features/home/page.dart",
                ["**/features/finance/**"],
            )
        )

    def test_double_star_slash_matches_zero_and_nested_subdirs(self) -> None:
        self.assertTrue(cs.path_matches("src/app.ts", ["src/**/*.ts"]))
        self.assertTrue(cs.path_matches("src/labs/a/b.ts", ["src/**/*.ts"]))
        self.assertFalse(cs.path_matches("scripts/parity/diff.mjs", ["src/**/*.ts"]))
        self.assertTrue(cs.path_matches("app.ts", ["**/*.ts"]))
        self.assertTrue(cs.path_matches("a/b/app.ts", ["**/*.ts"]))


class RuleMatchTests(unittest.TestCase):
    def test_magic_color(self) -> None:
        rule = {"id": "no-magic-color", "pattern": r"Color\(0x[Ff][Ff]"}
        self.assertTrue(cs.line_matches_rule("final c = Color(0xFF112233);", rule))
        self.assertFalse(cs.line_matches_rule("final c = context.themeColors.primary;", rule))

    def test_patterns_all(self) -> None:
        rule = {
            "id": "finance-double",
            "patterns_all": [
                "(amount|fee)",
                "(\\.toDouble\\()",
            ],
        }
        self.assertTrue(cs.line_matches_rule("amount.toDouble()", rule))
        self.assertFalse(cs.line_matches_rule("amount.formatUp()", rule))

    def test_promoted_qa_p0(self) -> None:
        self.assertTrue(
            cs.line_matches_rule(
                "repo.fetchDepth(limit: 1000)",
                {"id": "no-depth-limit-1000", "pattern": r"limit:\s*1000\b"},
            )
        )
        self.assertTrue(
            cs.line_matches_rule(
                "controller._foo.value = 1",
                {"id": "no-controller-private-write", "pattern": r"controller\._"},
            )
        )
        self.assertTrue(
            cs.line_matches_rule(
                "logger.d('TEMP QA — remove after acceptance')",
                {
                    "id": "no-temp-qa-residue",
                    "pattern": r"TEMP QA|TODO: remove after acceptance",
                },
            )
        )


class ScanIntegrationTests(unittest.TestCase):
    def test_allow_marker_skips(self) -> None:
        diff = """+++ b/lib/a.dart
@@ -1 +1,2 @@
+final x = Color(0xFF000000); // constitution-allow: legacy neighbor
"""
        lines = cs.parse_added_lines(diff)
        self.assertEqual(len(lines), 1)
        _, _, content = lines[0]
        self.assertIn("constitution-allow", content)


class PromotedRuleScopeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not NOAH_RULES.is_file():
            raise unittest.SkipTest("noah-app constitution.rules.json not present")
        cls.cfg = cs.load_rules(NOAH_RULES)

    def test_depth_limit_skips_otc_non_hotpath(self) -> None:
        diff = """+++ b/lib/features/otc/pages/otc_page.dart
@@ -1 +1,2 @@
+    fetchOrders(limit: 1000);
"""
        ids = [v["id"] for v in cs.collect_violations(diff, self.cfg)]
        self.assertNotIn("no-depth-limit-1000", ids)

    def test_depth_limit_hits_trade_depth_widget(self) -> None:
        diff = """+++ b/lib/features/trade/depth_widget.dart
@@ -1 +1,2 @@
+    unawaited(repo.fetchDepth(symbol: symbol, limit: 1000));
"""
        ids = [v["id"] for v in cs.collect_violations(diff, self.cfg)]
        self.assertIn("no-depth-limit-1000", ids)

    def test_controller_private_write_skips_non_page(self) -> None:
        diff = """+++ b/lib/features/home/home_controller.dart
@@ -1 +1,2 @@
+    controller._selectedTab.value = 1;
"""
        ids = [v["id"] for v in cs.collect_violations(diff, self.cfg)]
        self.assertNotIn("no-controller-private-write", ids)

    def test_controller_private_write_hits_page(self) -> None:
        diff = """+++ b/lib/features/home/home_page.dart
@@ -1 +1,2 @@
+    controller._selectedTab.value = 1;
"""
        ids = [v["id"] for v in cs.collect_violations(diff, self.cfg)]
        self.assertIn("no-controller-private-write", ids)


class JsonCliTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not KIT_RULES.is_file():
            raise unittest.SkipTest("kit constitution.rules.json.example not present")

    def _run_json(self, diff: str) -> subprocess.CompletedProcess[str]:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".diff", delete=False, encoding="utf-8"
        ) as handle:
            handle.write(diff)
            diff_path = handle.name
        try:
            return subprocess.run(
                [
                    sys.executable,
                    str(GATES / "constitution_scan.py"),
                    "--rules",
                    str(KIT_RULES if KIT_RULES.is_file() else NOAH_RULES),
                    "--diff-file",
                    diff_path,
                    "--json",
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            Path(diff_path).unlink(missing_ok=True)

    def test_json_fail_parseable(self) -> None:
        result = self._run_json(
            """+++ b/src/app.ts
@@ -1 +1,2 @@
+    console.log("debug");
"""
        )
        self.assertEqual(result.returncode, 1)
        payload = json.loads(result.stdout.strip())
        self.assertEqual(payload["status"], "fail")
        self.assertGreater(payload["count"], 0)
        self.assertEqual(payload["count"], len(payload["violations"]))
        first = payload["violations"][0]
        self.assertEqual(
            set(first),
            {"id", "file", "line", "content"},
        )
        self.assertIn("FAIL", result.stderr)
        self.assertIn("example-no-console", result.stderr)

    def test_json_pass_parseable(self) -> None:
        result = self._run_json(
            """+++ b/src/app.ts
@@ -1 +1,2 @@
+    logger.info("ok");
"""
        )
        self.assertEqual(result.returncode, 0)
        payload = json.loads(result.stdout.strip())
        self.assertEqual(
            payload,
            {"status": "pass", "count": 0, "violations": []},
        )


if __name__ == "__main__":
    unittest.main()
