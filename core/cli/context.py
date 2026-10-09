#!/usr/bin/env python3
"""Return only context routes relevant to changed files."""
from __future__ import annotations

import argparse
import fnmatch
import json
from pathlib import Path


KIT_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = KIT_ROOT.parents[1]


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
    args = parser.parse_args()
    print(json.dumps({"context": select(args.changed)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
