#!/usr/bin/env python3
"""Check or apply safe Kit project-pack migrations."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def find_meta_files(root: Path) -> list[Path]:
    agents = root / ".agents"
    if not agents.is_dir():
        return []
    return sorted(
        meta
        for meta in agents.glob("*/project.meta.yaml")
        if meta.parent.name not in {"kit", "project-pack.template"}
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
    parser.add_argument("--to", default="0.4.0")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    metas = find_meta_files(root)
    if not metas:
        print("OK: no project packs found")
        return 0
    stale = [(meta, declared_version(meta)) for meta in metas if declared_version(meta) != args.to]
    if args.check:
        if stale:
            for meta, version in stale:
                print(f"MIGRATION_REQUIRED {meta}: {version or '<missing>'} -> {args.to}")
            return 1
        print(f"OK: all project packs use Kit {args.to}")
        return 0
    for meta, _ in stale:
        update_version(meta, args.to)
        print(f"UPDATED {meta} -> {args.to}")
    print(f"OK: migrated {len(stale)} project pack(s) to Kit {args.to}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
