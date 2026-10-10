from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".agents/kit/core/kit-api.json").is_file():
            return parent
    for parent in here.parents:
        if (parent / "core/kit-api.json").is_file() and (parent / "kit.layout.json").is_file():
            return parent
    raise FileNotFoundError("repository root not found")


ROOT = _find_repo_root()
KIT = ROOT / ".agents/kit" if (ROOT / ".agents/kit").is_dir() else ROOT
OUTPUT = KIT / "core/cli/output.py"
CONTRACT_GATE = KIT / "core/cli/contract_gate.py"
UPGRADE = KIT / "core/cli/upgrade.py"
CONTEXT = KIT / "core/cli/context.py"
QUALITY_GATE = ROOT / "scripts/ai-gates/quality_gate.sh"
ADAPTERS = KIT / "core/cli/check_adapters.py"
PACK = KIT / "core/cli/pack.py"
HAS_PROJECT_PACK = (ROOT / ".agents/noah-app").is_dir()

spec = importlib.util.spec_from_file_location("kit_output", OUTPUT)
assert spec is not None and spec.loader is not None
kit_output = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kit_output)


class CliOutputTests(unittest.TestCase):
    def test_result_has_stable_fields_and_json_rendering(self) -> None:
        payload = kit_output.result(
            "passed", "KIT_CONTRACT_OK", "契约校验通过", {"count": 2}
        )
        self.assertEqual(
            set(payload), {"protocol_version", "status", "code", "message", "data"}
        )
        self.assertEqual(payload["protocol_version"], "1")
        rendered = kit_output.render(payload, json_mode=True)
        self.assertEqual(json.loads(rendered)["code"], "KIT_CONTRACT_OK")

    def test_contract_gate_json_output_is_machine_parseable(self) -> None:
        if not HAS_PROJECT_PACK:
            self.skipTest("独立 Kit 仓没有 noah-app 项目包")
        completed = subprocess.run(
            [sys.executable, str(CONTRACT_GATE), "--root", str(ROOT), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "passed")
        self.assertEqual(payload["code"], "KIT_CONTRACT_OK")

    def test_upgrade_json_output_uses_same_protocol(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(UPGRADE), "--root", str(ROOT), "--check", "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["protocol_version"], "1")
        self.assertEqual(payload["code"], "KIT_MIGRATION_OK")

    def test_context_json_output_uses_same_protocol(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(CONTEXT), "--changed", "lib/a.dart", "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "passed")
        self.assertIn("context", payload["data"])

    def test_quality_gate_json_output_uses_same_protocol(self) -> None:
        if not HAS_PROJECT_PACK:
            self.skipTest("独立 Kit 仓没有项目包质量门禁")
        completed = subprocess.run(
            [str(QUALITY_GATE), "--json", "--skip-analyze"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["protocol_version"], "1")
        self.assertEqual(payload["code"], "KIT_QUALITY_GATE_OK")

    def test_adapter_check_json_output_uses_same_protocol(self) -> None:
        if not HAS_PROJECT_PACK:
            self.skipTest("独立 Kit 仓没有项目包适配层")
        completed = subprocess.run(
            [sys.executable, str(ADAPTERS), "--root", str(ROOT), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "passed")
        self.assertEqual(payload["code"], "KIT_ADAPTERS_OK")

    def test_pack_json_output_uses_same_protocol(self) -> None:
        if not HAS_PROJECT_PACK:
            self.skipTest("独立 Kit 仓没有项目包解析目标")
        completed = subprocess.run(
            [sys.executable, str(PACK), "--root", str(ROOT), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["status"], "passed")
        self.assertEqual(payload["code"], "KIT_PACK_RESOLVED")


if __name__ == "__main__":
    unittest.main()
