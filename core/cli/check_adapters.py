#!/usr/bin/env python3
"""Validate generated AI-tool adapters against the project-pack source of truth."""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path


OUTPUT_SOURCE = Path(__file__).with_name("output.py")
OUTPUT_SPEC = importlib.util.spec_from_file_location("kit_cli_output_adapters", OUTPUT_SOURCE)
if OUTPUT_SPEC is None or OUTPUT_SPEC.loader is None:
    raise RuntimeError(f"无法加载 CLI 输出模块: {OUTPUT_SOURCE}")
OUTPUT = importlib.util.module_from_spec(OUTPUT_SPEC)
OUTPUT_SPEC.loader.exec_module(OUTPUT)


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if not path.is_file():
            continue
        spec = importlib.util.spec_from_file_location("kit_resolve_pack", path)
        if spec is None or spec.loader is None:
            continue
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    raise FileNotFoundError("缺少 resolve_pack.py，无法发现项目包")


def _check_link(root: Path, rel: str, expected: Path, errors: list[str]) -> None:
    path = root / rel
    if not path.is_symlink():
        errors.append(f"缺少适配软链或不是软链: {rel}")
        return
    try:
        actual = path.resolve(strict=True)
    except FileNotFoundError:
        errors.append(f"适配软链断链: {rel}")
        return
    if actual != expected.resolve():
        errors.append(f"适配软链目标错误: {rel} -> {actual}（期望 {expected}）")


def _check_directory_links(
    root: Path,
    directory: str,
    source: Path,
    errors: list[str],
) -> None:
    target = root / directory
    _check_link(root, directory, source, errors)


def validate(root: Path, pack: Path) -> list[str]:
    errors: list[str] = []
    if not pack.is_dir():
        return [f"项目包不存在: {pack}"]
    if not any((pack / name).is_dir() for name in ("skills", "agents", "rules")):
        errors.append(f"项目包缺少 skills/agents/rules 至少一个目录: {pack}")

    claude = root / "CLAUDE.md"
    if not claude.is_file() or claude.read_text(encoding="utf-8") != "@AGENTS.md\n":
        errors.append("CLAUDE.md 缺失或不是唯一入口 '@AGENTS.md'")

    for name in ("skills", "agents"):
        source = pack / name
        if source.is_dir():
            _check_directory_links(root, f".cursor/{name}", source, errors)
            _check_directory_links(root, f".claude/{name}", source, errors)

    rules_source = pack / "rules"
    rules_dir = root / ".cursor/rules"
    expected_rules: set[str] = set()
    if rules_source.is_dir():
        for source in sorted(rules_source.glob("*.md")):
            output = "README.md" if source.name == "README.md" else f"{source.stem}.mdc"
            expected_rules.add(output)
            _check_link(root, f".cursor/rules/{output}", source, errors)
    if rules_dir.is_dir():
        actual_rules = {
            path.name
            for path in rules_dir.iterdir()
            if path.name != ".DS_Store"
        }
        for stale in sorted(actual_rules - expected_rules):
            errors.append(f"适配层存在陈旧规则: .cursor/rules/{stale}")
    elif expected_rules:
        errors.append("缺少适配目录: .cursor/rules")

    hooks_source = pack / "hooks"
    hooks_dir = root / ".cursor/hooks"
    expected_hooks: set[str] = set()
    if hooks_source.is_dir():
        for source in sorted(hooks_source.iterdir()):
            if not source.is_file():
                continue
            expected_hooks.add(source.name)
            _check_link(root, f".cursor/hooks/{source.name}", source, errors)
    if hooks_dir.is_dir():
        actual_hooks = {
            path.name for path in hooks_dir.iterdir() if path.name != ".DS_Store"
        }
        for stale in sorted(actual_hooks - expected_hooks):
            errors.append(f"适配层存在陈旧 hook: .cursor/hooks/{stale}")
    elif expected_hooks:
        errors.append("缺少适配目录: .cursor/hooks")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查 AI 工具适配层是否来自项目包真源")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true", help="emit stable JSON output")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        resolver = _load_resolver(root)
        info = resolver.resolve(root)
        errors = validate(root, Path(info["pack_path"]))
    except (FileNotFoundError, ValueError) as exc:
        if args.json:
            OUTPUT.emit(
                OUTPUT.result("failed", "KIT_ADAPTERS_INVALID", "无法解析项目包", {"errors": [str(exc)]}),
                json_mode=True,
            )
        else:
            print(f"FAIL: {exc}")
        return 1
    if errors:
        if args.json:
            OUTPUT.emit(
                OUTPUT.result(
                    "failed",
                    "KIT_ADAPTERS_INVALID",
                    "AI 适配层不完整或与真源不一致",
                    {"errors": errors, "repair": "./scripts/ai-config/link_adapters.sh"},
                ),
                json_mode=True,
            )
        else:
            print("FAIL: AI 适配层不完整或与真源不一致:")
            for error in errors:
                print(f"  - {error}")
            print("请运行 ./scripts/ai-config/link_adapters.sh 重新生成")
        return 1
    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_ADAPTERS_OK", "AI 适配层与真源一致", {"pack": info["pack_rel"]}),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
