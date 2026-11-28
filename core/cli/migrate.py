#!/usr/bin/env python3
"""Apply reversible Kit project-pack version migrations."""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_migrate", Path(__file__).with_name("output.py"))
UPGRADE = _load("kit_upgrade_migrate", Path(__file__).with_name("upgrade.py"))


def _backup(root: Path, metas: list[Path]) -> Path:
    directory = root / ".kit-migrations" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    directory.mkdir(parents=True, exist_ok=False)
    entries = []
    for meta in metas:
        relative = meta.relative_to(root)
        destination = directory / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(meta, destination)
        entries.append({"source": str(destination), "destination": str(meta)})
    (directory / "manifest.json").write_text(
        json.dumps({"version": 1, "entries": entries}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return directory


def _rollback(directory: Path) -> list[str]:
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    restored = []
    for entry in manifest.get("entries", []):
        source = Path(entry["source"])
        destination = Path(entry["destination"])
        if not source.is_file():
            raise FileNotFoundError(f"备份文件不存在: {source}")
        shutil.copy2(source, destination)
        restored.append(str(destination))
    return restored


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="执行可回滚的 Kit 项目包迁移")
    parser.add_argument("--root", default=".")
    parser.add_argument("--from", dest="source_version")
    parser.add_argument("--to", default=UPGRADE.default_kit_version())
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--dry-run", action="store_true")
    modes.add_argument("--apply", action="store_true")
    modes.add_argument("--rollback")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        if args.rollback:
            restored = _rollback(Path(args.rollback).resolve())
            payload = OUTPUT.result("passed", "KIT_MIGRATION_ROLLED_BACK", "迁移已回滚", {"restored": restored})
        else:
            metas = UPGRADE.find_meta_files(root)
            stale = [
                meta for meta in metas
                if (not args.source_version or UPGRADE.declared_version(meta) == args.source_version)
                and UPGRADE.declared_version(meta) != args.to
            ]
            if args.dry_run:
                payload = OUTPUT.result(
                    "passed", "KIT_MIGRATION_PLAN", "已生成迁移计划",
                    {"from": args.source_version, "to": args.to, "projects": [str(item) for item in stale]},
                )
            else:
                backup = _backup(root, stale)
                updated = []
                for meta in stale:
                    if UPGRADE.update_version(meta, args.to):
                        updated.append(str(meta))
                payload = OUTPUT.result(
                    "passed", "KIT_MIGRATION_APPLIED", "迁移已应用",
                    {"from": args.source_version, "to": args.to, "updated": updated, "backup": str(backup)},
                )
        OUTPUT.emit(payload, json_mode=args.json)
        return 0
    except (OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_MIGRATION_FAILED", "迁移失败", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
