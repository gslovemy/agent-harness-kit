from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _find_root() -> Path:
    parents = Path(__file__).resolve().parents
    for parent in parents:
        if (parent / ".agents/kit/core/kit-api.json").is_file():
            return parent
    for parent in parents:
        if (parent / "core/kit-api.json").is_file() and (parent / "kit.layout.json").is_file():
            return parent
    raise FileNotFoundError("repository root not found")


ROOT = _find_root()
KIT = ROOT / ".agents/kit" if (ROOT / ".agents/kit").is_dir() else ROOT
DOCTOR = KIT / "core/cli/doctor.py"
MIGRATE = KIT / "core/cli/migrate.py"
COMPAT = KIT / "core/cli/compatibility.py"


@unittest.skipIf(os.environ.get("KIT_COMPATIBILITY_RUN") == "1", "compatibility orchestrator invokes the non-orchestration suite")
class ReleaseProtocolTests(unittest.TestCase):
    def test_api_registers_release_protocol_commands(self) -> None:
        api = json.loads((KIT / "core/kit-api.json").read_text(encoding="utf-8"))
        for command in ("doctor", "migrate", "compatibility-tests"):
            self.assertIn(command, api["commands"])

    def test_project_meta_declares_compatibility_channel_and_extensions(self) -> None:
        if not (ROOT / ".agents/noah-app/project.meta.yaml").is_file():
            self.skipTest("独立 Kit 仓没有 noah-app 项目包")
        text = (ROOT / ".agents/noah-app/project.meta.yaml").read_text(encoding="utf-8")
        self.assertIn("compatibility:", text)
        self.assertIn("channel: stable", text)
        self.assertIn("enabled_extensions:", text)
        self.assertIn("features:", text)
        self.assertIn("rule_policy:", text)

    def test_doctor_json_passes_for_current_project(self) -> None:
        result = subprocess.run(
            [sys.executable, str(DOCTOR), "--root", str(ROOT), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["code"], "KIT_DOCTOR_OK")

    def test_compatibility_tests_json_pass_for_current_project(self) -> None:
        if not (ROOT / ".agents/noah-app").is_dir():
            self.skipTest("独立 Kit 仓不运行项目包兼容性编排")
        result = subprocess.run(
            [sys.executable, str(COMPAT), "--root", str(ROOT), "--json"],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["code"], "KIT_COMPATIBILITY_OK")

    def test_migrate_dry_run_and_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta = root / ".agents" / "demo" / "project.meta.yaml"
            meta.parent.mkdir(parents=True)
            meta.write_text(
                "project:\n  id: demo\nkit:\n  version: \"0.3.1\"\n",
                encoding="utf-8",
            )
            dry_run = subprocess.run(
                [sys.executable, str(MIGRATE), "--root", str(root), "--from", "0.3.1", "--to", "0.4.0", "--dry-run", "--json"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(dry_run.returncode, 0, dry_run.stderr)
            self.assertIn('version: "0.3.1"', meta.read_text(encoding="utf-8"))

            applied = subprocess.run(
                [sys.executable, str(MIGRATE), "--root", str(root), "--from", "0.3.1", "--to", "0.4.0", "--apply", "--json"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            backup = Path(json.loads(applied.stdout)["data"]["backup"])
            self.assertIn('version: "0.4.0"', meta.read_text(encoding="utf-8"))

            rollback = subprocess.run(
                [sys.executable, str(MIGRATE), "--root", str(root), "--rollback", str(backup), "--json"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(rollback.returncode, 0, rollback.stderr)
            self.assertIn('version: "0.3.1"', meta.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
