#!/usr/bin/env python3
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

def _find_resolve_pack() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        for cand in (
            parent / ".agents/kit/scripts/ai-config/resolve_pack.py",
            parent / "scripts/ai-config/resolve_pack.py",
        ):
            if cand.is_file() and "Shim: implementation" not in cand.read_text(
                encoding="utf-8"
            )[:120]:
                return cand
    raise FileNotFoundError("resolve_pack.py not found")


def _find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / ".agents").is_dir() and (parent / "AGENTS.md").is_file():
            return parent
    return here.parents[3]


KIT_RESOLVE = _find_resolve_pack()
ROOT = _find_repo_root()

import importlib.util

spec = importlib.util.spec_from_file_location("kit_resolve_pack", KIT_RESOLVE)
mod = importlib.util.module_from_spec(spec)
assert spec is not None and spec.loader is not None
spec.loader.exec_module(mod)


class ResolvePackRepoTests(unittest.TestCase):
    @unittest.skipUnless(
        (ROOT / ".agents/noah-app/project.meta.yaml").is_file(),
        "not the noah-app checkout",
    )
    def test_this_repo_resolves_noah_app(self) -> None:
        env = os.environ.pop("AGENTS_PACK", None)
        env_id = os.environ.pop("AGENTS_PROJECT_ID", None)
        try:
            info = mod.resolve(ROOT)
        finally:
            if env is not None:
                os.environ["AGENTS_PACK"] = env
            if env_id is not None:
                os.environ["AGENTS_PROJECT_ID"] = env_id
        self.assertEqual(info["project_id"], "noah-app")
        self.assertTrue(info["constitution_rules"].endswith("constitution.rules.json"))
        self.assertTrue(Path(info["plugin_mdc"]).name.startswith("00-"))


class ResolvePackIsolationTests(unittest.TestCase):
    def test_unique_pack(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pack = root / ".agents" / "demo"
            pack.mkdir(parents=True)
            (pack / "project.meta.yaml").write_text(
                "project:\n  id: demo\nquality_gate:\n  file_glob: \"*.ts\"\n"
                "  analyze_cmd: skip\n  constitution_rules: .agents/demo/constitution.rules.json\n"
                "kit:\n  version: \"0.3.0\"\n",
                encoding="utf-8",
            )
            (pack / "constitution.rules.json").write_text("{\"rules\":[]}\n", encoding="utf-8")
            info = mod.resolve(root)
            self.assertEqual(info["project_id"], "demo")
            self.assertEqual(info["file_glob"], "*.ts")
            self.assertEqual(info["analyze_cmd"], "skip")
            self.assertEqual(info["kit_version_meta"], "0.3.0")

    def test_multiple_packs_need_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("aaa", "bbb"):
                pack = root / ".agents" / name
                pack.mkdir(parents=True)
                (pack / "project.meta.yaml").write_text(
                    f"project:\n  id: {name}\n", encoding="utf-8"
                )
            with self.assertRaises(FileNotFoundError):
                mod.resolve(root)
            os.environ["AGENTS_PROJECT_ID"] = "bbb"
            try:
                info = mod.resolve(root)
                self.assertEqual(info["project_id"], "bbb")
            finally:
                os.environ.pop("AGENTS_PROJECT_ID", None)

    def test_skips_kit_and_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".agents" / "kit").mkdir(parents=True)
            (root / ".agents" / "kit" / "project.meta.yaml").write_text(
                "project:\n  id: kit\n", encoding="utf-8"
            )
            tpl = root / ".agents" / "project-pack.template"
            tpl.mkdir(parents=True)
            (tpl / "project.meta.yaml").write_text("project:\n  id: tpl\n", encoding="utf-8")
            real = root / ".agents" / "app"
            real.mkdir()
            (real / "project.meta.yaml").write_text("project:\n  id: app\n", encoding="utf-8")
            info = mod.resolve(root)
            self.assertEqual(info["project_id"], "app")


if __name__ == "__main__":
    unittest.main()
