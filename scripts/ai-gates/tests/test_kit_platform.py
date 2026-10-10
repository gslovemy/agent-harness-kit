from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _find_kit_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / ".agents" / "kit"
        if (candidate / "README.md").is_file():
            return candidate
        if (parent / "README.md").is_file() and (parent / "kit.layout.json").is_file():
            return parent
    raise FileNotFoundError(".agents/kit not found")


KIT = _find_kit_root()
UPGRADE = KIT / "core/cli/upgrade.py"
CONTEXT = KIT / "core/cli/context.py"


class KitPlatformTests(unittest.TestCase):
    def test_api_manifest_exposes_versioned_core_contract(self) -> None:
        api = json.loads((KIT / "core/kit-api.json").read_text(encoding="utf-8"))
        self.assertEqual(api["api_version"], "1")
        self.assertIn("project-meta", api["schemas"])
        self.assertIn("gate", api["commands"])
        self.assertIn("upgrade", api["commands"])

    def test_upgrade_check_and_apply_project_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            meta = root / ".agents" / "demo" / "project.meta.yaml"
            meta.parent.mkdir(parents=True)
            meta.write_text(
                "project:\n  id: demo\nkit:\n  version: \"0.3.1\"\n",
                encoding="utf-8",
            )
            check = subprocess.run(
                [sys.executable, str(UPGRADE), "--root", str(root), "--check"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(check.returncode, 1)
            applied = subprocess.run(
                [sys.executable, str(UPGRADE), "--root", str(root), "--apply", "--to", "0.4.0"],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(applied.returncode, 0, applied.stderr)
            self.assertIn('version: "0.4.0"', meta.read_text(encoding="utf-8"))

    def test_context_cli_returns_only_relevant_routes(self) -> None:
        result = subprocess.run(
            [sys.executable, str(CONTEXT), "--changed", "lib/features/payments/pages/pay.dart"],
            text=True,
            capture_output=True,
            check=True,
        )
        payload = json.loads(result.stdout)
        if ".agents/noah-app/rules/flow-security.md" in payload["context"]:
            self.assertIn(".agents/noah-app/rules/flow-security.md", payload["context"])
            self.assertNotIn(".agents/noah-app/rules/market-live-ticker.md", payload["context"])
        else:
            self.assertIn(".agents/kit/core/README.md", payload["context"])

    def test_compatibility_matrix_has_legacy_and_current_entrypoints(self) -> None:
        matrix = json.loads((KIT / "core/compatibility.json").read_text(encoding="utf-8"))
        self.assertIn("0.3.x", matrix["supported_project_pack_versions"])
        self.assertIn("0.4.x", matrix["supported_project_pack_versions"])
        self.assertIn("project-pack.template", matrix["legacy_entrypoints"])
        self.assertIn("templates/generic", matrix["canonical_entrypoints"])
        for path in matrix["legacy_entrypoints"] + matrix["canonical_entrypoints"]:
            self.assertTrue((KIT / path).exists(), path)

    def test_generic_template_contains_platform_inputs(self) -> None:
        template = KIT / "templates/generic"
        for name in ("impact-map.json", "test-map.json", "CODEOWNERS.example", "rule-tiers.json"):
            self.assertTrue((template / name).is_file(), name)

    def test_export_script_includes_platform_commands(self) -> None:
        export = next(
            (parent / "scripts/ai-config/export_kit.sh" for parent in KIT.parents if (parent / "scripts/ai-config/export_kit.sh").is_file()),
            None,
        )
        if export is None:
            self.skipTest("独立 Kit 仓不包含 noah-app 的 export_kit.sh")
        text = export.read_text(encoding="utf-8")
        for name in ("code_graph.py", "impact_check.py", "test_select.py", "ownership_check.py"):
            self.assertIn(name, text)


if __name__ == "__main__":
    unittest.main()
