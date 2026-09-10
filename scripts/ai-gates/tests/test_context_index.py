#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

GATES = Path(__file__).resolve().parents[1]
SCRIPT = GATES / "context_index.py"


class ContextIndexTests(unittest.TestCase):
    def _run(self, root: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(root), *args],
            capture_output=True,
            text=True,
            check=False,
        )

    def _mk(self, root: Path, rel: str, body: str) -> Path:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body, encoding="utf-8")
        return p

    # --- 基本抽取:class / widget / method ---------------------------------

    def test_extracts_class_widget_method(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(
                root,
                "lib/features/pay/pay_page.dart",
                (
                    "import 'package:flutter/material.dart';\n"
                    "class PayPage extends StatelessWidget {\n"
                    "  Widget build(BuildContext context) => Container();\n"
                    "  Future<void> submit() async {}\n"
                    "  void _private() {}\n"
                    "}\n"
                    "class PayRepository {\n"
                    "  Future<int> fetchBalance() async => 0;\n"
                    "}\n"
                    "enum PayStatus { pending, done }\n"
                    "mixin PayMixin {}\n"
                ),
            )
            r = self._run(root)
            self.assertEqual(r.returncode, 0, r.stderr)
            idx = json.loads(r.stdout)
            got = {(e["symbol"], e["kind"]) for e in idx["entries"]}
            self.assertIn(("PayPage", "widget"), got)
            self.assertIn(("PayRepository", "class"), got)
            self.assertIn(("PayStatus", "enum"), got)
            self.assertIn(("PayMixin", "mixin"), got)
            self.assertIn(("submit", "method"), got)
            self.assertIn(("fetchBalance", "method"), got)
            # 私有方法不入索引
            self.assertNotIn(("_private", "method"), got)
            # 每条 entry 含 path
            self.assertTrue(all("path" in e for e in idx["entries"]))
            self.assertTrue(
                all(e["path"] == "lib/features/pay/pay_page.dart" for e in idx["entries"])
            )

    def test_widget_by_name_suffix(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # 名字以 Widget 收尾,即便超类看不出也判 widget
            self._mk(
                root,
                "lib/common/amount_widget.dart",
                "class AmountWidget extends SomethingCustom {}\n",
            )
            r = self._run(root)
            idx = json.loads(r.stdout)
            got = {(e["symbol"], e["kind"]) for e in idx["entries"]}
            self.assertIn(("AmountWidget", "widget"), got)

    def test_keyword_not_taken_as_method(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(
                root,
                "lib/x.dart",
                (
                    "class C {\n"
                    "  void go() {\n"
                    "    if (ok) {}\n"
                    "    for (var x in y) {}\n"
                    "    return;\n"
                    "  }\n"
                    "}\n"
                ),
            )
            r = self._run(root)
            idx = json.loads(r.stdout)
            got = {e["symbol"] for e in idx["entries"]}
            self.assertIn("go", got)
            self.assertNotIn("if", got)
            self.assertNotIn("for", got)
            self.assertNotIn("return", got)

    def test_multiline_signature_and_call_guard(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            # 真实形态:多行具名参数签名 + 方法体内是调用/return,不能误抽调用名
            self._mk(
                root,
                "lib/repo.dart",
                (
                    "class TransferRepository {\n"
                    "  static Future<bool> transfer({\n"
                    "    required TransferRequest request,\n"
                    "    CancelToken? cancelToken,\n"
                    "  }) async {\n"
                    "    final result = await ApiClient().post(\n"
                    "      ApiPath.transfer,\n"
                    "    );\n"
                    "    return compute(result);\n"
                    "  }\n"
                    "}\n"
                ),
            )
            r = self._run(root)
            idx = json.loads(r.stdout)
            methods = {e["symbol"] for e in idx["entries"] if e["kind"] == "method"}
            # 多行签名的声明必须抽到
            self.assertIn("transfer", methods)
            # 方法体内的调用不能被当成方法声明
            self.assertNotIn("post", methods)
            self.assertNotIn("compute", methods)
            self.assertNotIn("await", methods)
            self.assertNotIn("return", methods)

    # --- 边界:空目录 / 无匹配 --------------------------------------------

    def test_empty_dir_graceful(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            r = self._run(root)
            self.assertEqual(r.returncode, 0, r.stderr)
            idx = json.loads(r.stdout)
            self.assertEqual(idx["count"], 0)
            self.assertEqual(idx["entries"], [])
            self.assertIn("generated_at", idx)
            self.assertIn("generated_at_epoch", idx)

    def test_no_match_glob(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(root, "lib/a.dart", "class A {}\n")
            r = self._run(root, "--glob", "test/**/*.dart")
            idx = json.loads(r.stdout)
            self.assertEqual(idx["count"], 0)

    def test_limit(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for i in range(5):
                self._mk(root, f"lib/f{i}.dart", f"class C{i} {{}}\n")
            r = self._run(root, "--limit", "2")
            idx = json.loads(r.stdout)
            self.assertEqual(idx["files_scanned"], 2)

    def test_out_flag_writes_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(root, "lib/a.dart", "class A {}\n")
            out = root / "index.json"
            r = self._run(root, "--out", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(out.is_file())
            idx = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(idx["count"], 1)

    def test_bad_utf8_does_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            p = root / "lib" / "bad.dart"
            p.parent.mkdir(parents=True)
            p.write_bytes(b"class Good {}\n\xff\xfe garbage \x00 class Also {}\n")
            r = self._run(root)
            self.assertEqual(r.returncode, 0, r.stderr)
            idx = json.loads(r.stdout)
            got = {e["symbol"] for e in idx["entries"]}
            self.assertIn("Good", got)

    # --- 新鲜度 SLA -------------------------------------------------------

    def test_freshness_fresh(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(root, "lib/a.dart", "class A {}\n")
            out = root / "index.json"
            self._run(root, "--out", str(out))
            # 索引刚生成 → 比源新或同期 → FRESH → 退 0
            r = self._run(root, "--freshness", str(out))
            self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
            self.assertIn("FRESH", r.stdout)

    def test_freshness_stale_when_source_newer(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            src = self._mk(root, "lib/a.dart", "class A {}\n")
            out = root / "index.json"
            self._run(root, "--out", str(out))
            # 把源 mtime 推到索引之后(远超 epsilon)→ STALE → 退 1
            future = time.time() + 60
            os.utime(src, (future, future))
            r = self._run(root, "--freshness", str(out))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("STALE", r.stderr)

    def test_freshness_stale_when_new_file_added(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self._mk(root, "lib/a.dart", "class A {}\n")
            out = root / "index.json"
            self._run(root, "--out", str(out))
            # 新增一个可复用件后索引应判过期(新文件 mtime 晚于索引)
            newp = self._mk(root, "lib/b.dart", "class B {}\n")
            future = time.time() + 60
            os.utime(newp, (future, future))
            r = self._run(root, "--freshness", str(out))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("STALE", r.stderr)

    def test_freshness_missing_index(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            r = self._run(root, "--freshness", str(root / "nope.json"))
            self.assertEqual(r.returncode, 2)

    def test_freshness_empty_dir_index_is_fresh(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            out = root / "index.json"
            self._run(root, "--out", str(out))  # 空索引
            r = self._run(root, "--freshness", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
