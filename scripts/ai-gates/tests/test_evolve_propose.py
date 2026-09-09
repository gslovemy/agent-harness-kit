#!/usr/bin/env python3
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


class EvolveProposeTests(unittest.TestCase):
    def _pack(self, tmp: Path) -> Path:
        pack = tmp / ".agents" / "demo"
        pack.mkdir(parents=True)
        (pack / "project.meta.yaml").write_text(
            "project:\n  id: demo\nquality_gate:\n  constitution_rules: "
            ".agents/demo/constitution.rules.json\n",
            encoding="utf-8",
        )
        (pack / "constitution.rules.json").write_text(
            '{"rules":[{"id":"taken-id","pattern":"x"}]}\n', encoding="utf-8"
        )
        (pack / "benchmarks/cases").mkdir(parents=True)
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

    def test_check_rejects_existing_id(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            self._pack(tmp)
            cand = tmp / "c.json"
            cand.write_text(
                json.dumps(
                    {
                        "id": "taken-id",
                        "pattern": "foo\\(",
                        "seed_file": "a.ts",
                        "seed_line": "foo();",
                    }
                ),
                encoding="utf-8",
            )
            result = self._run(tmp, "check", "--from", str(cand))
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn("已存在", result.stderr)

    def test_scaffold_writes_case(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            tmp = Path(raw)
            pack = self._pack(tmp)
            cand = tmp / "c.json"
            cand.write_text(
                json.dumps(
                    {
                        "id": "no-foo-call",
                        "pattern": "foo\\(",
                        "seed_file": "src/a.ts",
                        "seed_line": "foo();",
                        "rationale": "test",
                    }
                ),
                encoding="utf-8",
            )
            result = self._run(tmp, "scaffold", "--from", str(cand))
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            case = pack / "benchmarks/cases/01-no-foo-call"
            self.assertTrue((case / "seed.diff").is_file())
            expect = json.loads((case / "expect.json").read_text(encoding="utf-8"))
            self.assertEqual(expect["violation_ids"], ["no-foo-call"])
            self.assertIn("foo();", (case / "seed.diff").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
