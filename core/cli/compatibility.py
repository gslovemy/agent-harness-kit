#!/usr/bin/env python3
"""Run the Kit/project-pack compatibility contract checks."""
from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
from pathlib import Path


def _load_output():
    path = Path(__file__).with_name("output.py")
    spec = importlib.util.spec_from_file_location("kit_cli_output_compatibility", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 CLI 输出模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load_output()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Kit and project-pack compatibility test suite")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    test_dir = root / ".agents/kit/scripts/ai-gates/tests"
    if not test_dir.is_dir():
        test_dir = root / "scripts/ai-gates/tests"
    command = [sys.executable, "-m", "unittest", "discover", "-s", str(test_dir), "-p", "test_*.py"]
    environment = dict(os.environ)
    environment["KIT_COMPATIBILITY_RUN"] = "1"
    completed = subprocess.run(
        command, cwd=root, env=environment, text=True, capture_output=True, check=False
    )
    if completed.returncode:
        payload = OUTPUT.result(
            "failed", "KIT_COMPATIBILITY_FAILED", "Compatibility tests failed",
            {"stdout": completed.stdout, "stderr": completed.stderr, "returncode": completed.returncode},
        )
    else:
        payload = OUTPUT.result(
            "passed", "KIT_COMPATIBILITY_OK", "Compatibility tests passed",
            {"stdout": completed.stdout, "stderr": completed.stderr},
        )
    OUTPUT.emit(payload, json_mode=args.json)
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
