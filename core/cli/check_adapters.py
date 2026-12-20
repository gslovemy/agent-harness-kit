#!/usr/bin/env python3
"""Validate generated AI-tool adapters against the project-pack source of truth.

Supports both legacy symlink mode and v0.5 compiled four-runtime adapters
(Antigravity + Cursor + Claude Code + Codex).
"""
from __future__ import annotations

import argparse
import importlib.util
from pathlib import Path


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_adapters", Path(__file__).with_name("output.py"))
COMPILER = _load("kit_adapter_compiler_check", Path(__file__).with_name("adapter_compile.py"))


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
        Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if path.is_file():
            return _load("kit_resolve_pack_check_adapters", path)
    raise FileNotFoundError("Missing resolve_pack.py; cannot discover project pack")


def _check_link(root: Path, rel: str, expected: Path, errors: list[str]) -> None:
    path = root / rel
    if not path.is_symlink():
        errors.append(f"Missing or non-symlink adapter: {rel}")
        return
    try:
        actual = path.resolve(strict=True)
    except FileNotFoundError:
        errors.append(f"Broken adapter symlink: {rel}")
        return
    if actual != expected.resolve():
        errors.append(f"Wrong adapter symlink target: {rel} -> {actual} (expected {expected})")


def _check_directory_links(root: Path, directory: str, source: Path, errors: list[str]) -> None:
    _check_link(root, directory, source, errors)


def _check_compiled_or_link(
    root: Path,
    rel: str,
    source: Path,
    expected_compiled: str | None,
    errors: list[str],
) -> None:
    path = root / rel
    if expected_compiled is None:
        _check_link(root, rel, source, errors)
        return
    if path.is_symlink():
        # Legacy symlink mode remains accepted for backward compatibility
        _check_link(root, rel, source, errors)
        return
    if not path.is_file():
        errors.append(f"Missing compiled adapter rule: {rel}")
        return
    actual = path.read_text(encoding="utf-8")
    if actual != expected_compiled:
        errors.append(f"Compiled adapter out of sync with SSOT (hand-edited or stale): {rel}")


def validate(root: Path, pack: Path) -> list[str]:
    errors: list[str] = []
    if not pack.is_dir():
        return [f"Project pack does not exist: {pack}"]
    if not any((pack / name).is_dir() for name in ("skills", "agents", "rules")):
        errors.append(f"Project pack missing skills/agents/rules directories: {pack}")

    claude = root / "CLAUDE.md"
    if not claude.is_file() or claude.read_text(encoding="utf-8") != "@AGENTS.md\n":
        errors.append("CLAUDE.md is missing or does not equal '@AGENTS.md'")

    for name in ("skills", "agents"):
        source = pack / name
        if source.is_dir():
            _check_directory_links(root, f".cursor/{name}", source, errors)
            _check_directory_links(root, f".claude/{name}", source, errors)
            if name == "skills" and (root / ".agents/skills").exists():
                _check_directory_links(root, ".agents/skills", source, errors)

    rules_source = pack / "rules"
    cursor_rules_dir = root / ".cursor/rules"
    agy_rules_dir = root / ".agents/rules"
    expected_cursor: set[str] = set()
    expected_agy: set[str] = set()

    if rules_source.is_dir():
        for source in sorted(rules_source.glob("*.md")):
            source_rel = str(source.relative_to(root))
            if source.name == "README.md":
                expected_cursor.add("README.md")
                _check_link(root, ".cursor/rules/README.md", source, errors)
                continue
            raw_text = source.read_text(encoding="utf-8")
            cursor_name = f"{source.stem}.mdc"
            expected_cursor.add(cursor_name)
            expected_agy.add(source.name)

            compiled_cursor = COMPILER.compile_cursor_rule(source_rel, raw_text)
            _check_compiled_or_link(
                root, f".cursor/rules/{cursor_name}", source, compiled_cursor, errors
            )

            # Validate Antigravity rules when `.agents/rules` exists (v0.5+)
            if agy_rules_dir.is_dir():
                compiled_agy = COMPILER.compile_antigravity_rule(source_rel, raw_text)
                _check_compiled_or_link(
                    root, f".agents/rules/{source.name}", source, compiled_agy, errors
                )

    if cursor_rules_dir.is_dir():
        actual_rules = {
            p.name
            for p in cursor_rules_dir.iterdir()
            if p.name != ".DS_Store" and (p.is_symlink() or COMPILER._is_kit_generated_file(p))
        }
        for stale in sorted(actual_rules - expected_cursor):
            errors.append(f"Stale adapter rule: .cursor/rules/{stale}")
    elif expected_cursor:
        errors.append("Missing adapter directory: .cursor/rules")

    if agy_rules_dir.is_dir():
        actual_agy = {
            p.name
            for p in agy_rules_dir.iterdir()
            if p.name != ".DS_Store" and (p.is_symlink() or COMPILER._is_kit_generated_file(p))
        }
        for stale in sorted(actual_agy - expected_agy):
            errors.append(f"Stale Antigravity adapter rule: .agents/rules/{stale}")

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
            p.name
            for p in hooks_dir.iterdir()
            if p.name != ".DS_Store" and (p.is_symlink() or COMPILER._is_kit_generated_file(p))
        }
        for stale in sorted(actual_hooks - expected_hooks):
            errors.append(f"Stale adapter hook: .cursor/hooks/{stale}")
    elif expected_hooks:
        errors.append("Missing adapter directory: .cursor/hooks")

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify AI IDE adapters match the project pack SSOT")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true", help="Emit stable JSON output")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    try:
        resolver = _load_resolver(root)
        info = resolver.resolve(root)
        errors = validate(root, Path(info["pack_path"]))
    except (FileNotFoundError, ValueError) as exc:
        if args.json:
            OUTPUT.emit(
                OUTPUT.result("failed", "KIT_ADAPTERS_INVALID", "Unable to resolve project pack", {"errors": [str(exc)]}),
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
                    "AI adapters are out of sync with the project pack SSOT",
                    {"errors": errors, "repair": "./scripts/ai-config/link_adapters.sh"},
                ),
                json_mode=True,
            )
        else:
            print("FAIL: AI adapters are out of sync with the project pack SSOT:")
            for error in errors:
                print(f"  - {error}")
            print("Run ./scripts/ai-config/link_adapters.sh to recompile.")
        return 1
    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_ADAPTERS_OK", "AI adapters are in sync with project pack SSOT", {"pack": info["pack_rel"]}),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
