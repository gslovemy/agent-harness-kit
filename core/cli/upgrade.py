#!/usr/bin/env python3
"""Check or apply safe Kit project-pack migrations."""
from __future__ import annotations

import argparse
import importlib.util
import re
import sys
from pathlib import Path


OUTPUT_SOURCE = Path(__file__).with_name("output.py")
OUTPUT_SPEC = importlib.util.spec_from_file_location("kit_cli_output_upgrade", OUTPUT_SOURCE)
if OUTPUT_SPEC is None or OUTPUT_SPEC.loader is None:
    raise RuntimeError(f"无法加载 CLI 输出模块: {OUTPUT_SOURCE}")
OUTPUT = importlib.util.module_from_spec(OUTPUT_SPEC)
OUTPUT_SPEC.loader.exec_module(OUTPUT)


def default_kit_version() -> str:
    version_file = Path(__file__).resolve().parents[2] / "VERSION"
    if version_file.is_file():
        val = version_file.read_text(encoding="utf-8").strip()
        if val:
            return val
    return "0.5.0"


def find_meta_files(root: Path) -> list[Path]:
    agents = root / ".agents"
    if not agents.is_dir():
        return []
    return sorted(
        meta
        for meta in agents.glob("*/project.meta.yaml")
        if meta.parent.name not in {"kit", "project-pack.template", "rules", "skills", "agents", "hooks"}
    )


def declared_version(meta: Path) -> str:
    text = meta.read_text(encoding="utf-8")
    match = re.search(r"(?ms)^kit:\s*\n(?:^[ \t].*\n)*?^[ \t]+version:\s*[\"']?([^\"'\s]+)", text)
    return match.group(1) if match else ""


def update_version(meta: Path, target: str) -> bool:
    text = meta.read_text(encoding="utf-8")
    pattern = re.compile(r"(?ms)(^kit:\s*\n(?:^[ \t].*\n)*?^[ \t]+version:\s*[\"']?)([^\"'\s]+)([\"']?)")
    updated, count = pattern.subn(rf"\g<1>{target}\g<3>", text, count=1)
    if count == 0:
        raise ValueError(f"无法定位 kit.version: {meta}")
    if updated == text:
        return False
    meta.write_text(updated, encoding="utf-8")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check/apply Kit project-pack migration")
    parser.add_argument("--root", default=".")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--apply", action="store_true")
    parser.add_argument("--to", default=default_kit_version())
    parser.add_argument("--json", action="store_true", help="emit stable JSON output")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    metas = find_meta_files(root)
    if not metas:
        payload = OUTPUT.result("passed", "KIT_MIGRATION_OK", "No project packs found", {"updated": []})
        OUTPUT.emit(payload, json_mode=args.json)
        return 0
    stale = [(meta, declared_version(meta)) for meta in metas if declared_version(meta) != args.to]
    if args.check:
        if stale:
            entries = [
                {"path": str(meta), "from": version or None, "to": args.to}
                for meta, version in stale
            ]
            if args.json:
                OUTPUT.emit(
                    OUTPUT.result(
                        "failed", "KIT_MIGRATION_REQUIRED", "Project packs require migration", {"stale": entries}
                    ),
                    json_mode=True,
                )
            else:
                for entry in entries:
                    print(f"MIGRATION_REQUIRED {entry['path']}: {entry['from'] or '<missing>'} -> {entry['to']}")
            return 1
        OUTPUT.emit(
            OUTPUT.result("passed", "KIT_MIGRATION_OK", f"All project packs use Kit {args.to}", {"updated": []}),
            json_mode=args.json,
        )
        return 0
    updated: list[str] = []
    for meta, _ in stale:
        if update_version(meta, args.to):
            updated.append(str(meta))
            if not args.json:
                print(f"UPDATED {meta} -> {args.to}")
    OUTPUT.emit(
        OUTPUT.result(
            "passed", "KIT_MIGRATION_APPLIED", f"Migrated {len(updated)} project pack(s)", {"updated": updated}
        ),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
