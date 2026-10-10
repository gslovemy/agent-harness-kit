#!/usr/bin/env python3
"""Return only context routes relevant to changed files."""
from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import json
from pathlib import Path


KIT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = KIT_ROOT.parents[1] if KIT_ROOT.parent.name == ".agents" else KIT_ROOT
OUTPUT_SOURCE = Path(__file__).with_name("output.py")
OUTPUT_SPEC = importlib.util.spec_from_file_location("kit_cli_output_context", OUTPUT_SOURCE)
if OUTPUT_SPEC is None or OUTPUT_SPEC.loader is None:
    raise RuntimeError(f"无法加载 CLI 输出模块: {OUTPUT_SOURCE}")
OUTPUT = importlib.util.module_from_spec(OUTPUT_SPEC)
OUTPUT_SPEC.loader.exec_module(OUTPUT)


def route_file() -> Path:
    project_routes = sorted((REPO_ROOT / ".agents").glob("*/context-routes.json"))
    return project_routes[0] if project_routes else KIT_ROOT / "core/context-routes.json"


def select(changed: list[str]) -> list[str]:
    data = json.loads(route_file().read_text(encoding="utf-8"))
    selected = list(data.get("default", []))
    for path in changed:
        for route in data.get("routes", []):
            if fnmatch.fnmatch(path, route["match"]):
                selected.extend(route.get("context", []))
    return sorted(set(selected))


def main() -> int:
    parser = argparse.ArgumentParser(description="Select task-relevant Kit/project context")
    parser.add_argument("--changed", nargs="+", required=True)
    parser.add_argument("--json", action="store_true", help="emit stable JSON output")
    args = parser.parse_args()
    context = select(args.changed)
    if args.json:
        OUTPUT.emit(
            OUTPUT.result("passed", "KIT_CONTEXT_SELECTED", "已选择相关上下文", {"context": context}),
            json_mode=True,
        )
    else:
        print(json.dumps({"context": context}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
