#!/usr/bin/env python3
"""Regressions: kit stays portable; repo scripts stay shims / generic."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".agents/kit/VERSION").is_file() and (parent / "AGENTS.md").is_file():
            return parent
    for parent in here.parents:
        if (parent / "VERSION").is_file() and (parent / "kit.layout.json").is_file():
            return parent
    return here.parents[3]


ROOT = _find_repo_root()
KIT = ROOT / ".agents/kit" if (ROOT / ".agents/kit").is_dir() else ROOT


class PortabilityContractTests(unittest.TestCase):
    def test_repo_resolve_pack_is_shim(self) -> None:
        if not (ROOT / ".agents").is_dir():
            self.skipTest("独立 Kit 仓根 scripts 是实现，不是业务仓 shim")
        path = ROOT / "scripts/ai-config/resolve_pack.py"
        if not path.is_file():
            self.skipTest("no repo resolve_pack.py")
        head = path.read_text(encoding="utf-8")[:240]
        self.assertIn("Shim: implementation", head)

    def test_kit_resolve_pack_is_implementation(self) -> None:
        path = KIT / "scripts/ai-config/resolve_pack.py"
        self.assertTrue(path.is_file(), path)
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("Shim: implementation", text[:240])
        self.assertIn("AGENTS_PROJECT_ID", text)

    def test_export_kit_does_not_copy_shim_over_kit(self) -> None:
        export = ROOT / "scripts/ai-config/export_kit.sh"
        if not export.is_file():
            self.skipTest("no export_kit.sh")
        text = export.read_text(encoding="utf-8")
        self.assertIn("禁止用 scripts/ 下的 shim 覆盖", text)
        self.assertIn("resolve_pack.shim.py", text)

    def test_install_writes_shim_not_kit_impl(self) -> None:
        install = KIT / "scripts/install_into_repo.sh"
        if not install.is_file():
            install = ROOT / "scripts/install_into_repo.sh"
        text = install.read_text(encoding="utf-8")
        self.assertIn("resolve_pack.shim.py", text)
        self.assertIn("exclude 'resolve_pack.py'", text)

    def test_install_into_temp_writes_shim(self) -> None:
        install = KIT / "scripts/install_into_repo.sh"
        if not install.is_file():
            install = ROOT / "scripts/install_into_repo.sh"
        self.assertTrue(install.is_file(), install)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".agents").mkdir()
            result = subprocess.run(
                ["bash", str(install)],
                env={**os.environ, "INSTALL_ROOT": str(root)},
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
            dest = root / "scripts/ai-config/resolve_pack.py"
            self.assertTrue(dest.is_file(), dest)
            text = dest.read_text(encoding="utf-8")
            self.assertIn("Shim: implementation", text[:240])
            self.assertNotIn("def find_meta_files", text)

    def test_sync_plugin_uses_project_id_not_noah(self) -> None:
        sync = ROOT / "scripts/ai-config/sync_plugin.sh"
        if not sync.is_file():
            sync = KIT / "scripts/ai-config/sync_plugin.sh"
        text = sync.read_text(encoding="utf-8")
        self.assertNotIn("00-noah-agents.mdc", text)
        self.assertIn("00-${PROJECT_ID}-agents.mdc", text)
        self.assertIn("mcp.plugin.json", text)
        self.assertNotIn("bitradex-activity-api", text)
        self.assertNotIn("@larksuiteoapi/lark-mcp", text)


if __name__ == "__main__":
    unittest.main()
