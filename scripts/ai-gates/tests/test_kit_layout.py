from __future__ import annotations

import json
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


class KitFunctionalLayoutTests(unittest.TestCase):
    def test_layout_manifest_declares_three_functional_layers(self) -> None:
        manifest = json.loads((KIT / "kit.layout.json").read_text(encoding="utf-8"))
        self.assertEqual(list(manifest["layers"]), ["core", "extensions", "templates"])
        for layer in manifest["layers"].values():
            self.assertTrue((KIT / layer["path"]).is_dir(), layer["path"])

    def test_core_contracts_and_cli_are_present(self) -> None:
        for path in (
            "core/schemas/project-meta.schema.json",
            "core/contracts/adapter-contract.md",
            "core/cli/gate.sh",
            "core/cli/pack.py",
        ):
            self.assertTrue((KIT / path).is_file(), path)

    def test_optional_extensions_are_explicit(self) -> None:
        for name in (
            "sdlc-trace",
            "evolution",
            "benchmarks",
            "metrics",
            "review-orchestration",
        ):
            self.assertTrue((KIT / "extensions" / name / "README.md").is_file(), name)

    def test_templates_cover_supported_stacks(self) -> None:
        for name in ("generic", "Flutter", "TypeScript", "Python"):
            template = KIT / "templates" / name
            self.assertTrue((template / "README.md").is_file(), name)
            self.assertTrue((template / "project.meta.yaml.example").is_file(), name)


if __name__ == "__main__":
    unittest.main()
