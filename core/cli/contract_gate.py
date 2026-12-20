#!/usr/bin/env python3
"""Validate the stable Kit ↔ project-pack API boundary.

This gate intentionally uses only the Python standard library so a fresh clone
can validate its project pack before installing project dependencies.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any


OUTPUT_SOURCE = Path(__file__).resolve().with_name("output.py")
OUTPUT_SPEC = importlib.util.spec_from_file_location("kit_cli_output", OUTPUT_SOURCE)
if OUTPUT_SPEC is None or OUTPUT_SPEC.loader is None:
    raise RuntimeError(f"无法加载 CLI 输出模块: {OUTPUT_SOURCE}")
OUTPUT = importlib.util.module_from_spec(OUTPUT_SPEC)
OUTPUT_SPEC.loader.exec_module(OUTPUT)


def _load_resolver(root: Path):
    source = root / ".agents/kit/scripts/ai-config/resolve_pack.py"
    if not source.is_file():
        source = root / "scripts/ai-config/resolve_pack.py"
    spec = importlib.util.spec_from_file_location("kit_resolve_pack_contract", source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 resolver: {source}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_json(path: Path, label: str, errors: list[str]) -> dict[str, Any] | None:
    if not path.is_file():
        errors.append(f"{label}: 文件不存在: {path}")
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"{label}: 不是有效 JSON: {path} ({exc})")
        return None
    if not isinstance(value, dict):
        errors.append(f"{label}: 顶层必须是 object: {path}")
        return None
    return value


def validate_constitution(path: Path) -> list[str]:
    errors: list[str] = []
    value = _load_json(path, "constitution.rules.json", errors)
    if value is None:
        return errors
    if not isinstance(value.get("version"), int) or isinstance(value.get("version"), bool):
        errors.append("constitution.rules.json: version 必须是整数")
    for field in ("file_glob", "allow_marker"):
        if not isinstance(value.get(field), str) or not value[field].strip():
            errors.append(f"constitution.rules.json: {field} 必须是非空字符串")
    rules = value.get("rules")
    if not isinstance(rules, list) or not rules:
        errors.append("constitution.rules.json: rules 必须是非空数组")
        return errors
    for index, rule in enumerate(rules):
        prefix = f"constitution.rules.json: rules[{index}]"
        if not isinstance(rule, dict):
            errors.append(f"{prefix} 必须是 object")
            continue
        if not isinstance(rule.get("id"), str) or not rule["id"].strip():
            errors.append(f"{prefix}.id 必须是非空字符串")
        has_pattern = isinstance(rule.get("pattern"), str) and bool(rule["pattern"].strip())
        patterns = rule.get("patterns_all")
        has_patterns = isinstance(patterns, list) and bool(patterns) and all(
            isinstance(item, str) and item.strip() for item in patterns
        )
        if not (has_pattern or has_patterns):
            errors.append(f"{prefix} 必须提供 pattern 或非空 patterns_all")
        path_globs = rule.get("path_globs")
        if path_globs is not None and (
            not isinstance(path_globs, list)
            or not all(isinstance(item, str) and item.strip() for item in path_globs)
        ):
            errors.append(f"{prefix}.path_globs 必须是字符串数组")
    return errors


def validate_skill(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return [f"skill {path}: 无法读取 ({exc})"]
    if not lines or lines[0].strip() != "---":
        return [f"skill {path}: 缺少 YAML frontmatter"]
    try:
        end = next(index for index, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration:
        return [f"skill {path}: frontmatter 未闭合"]
    fields: dict[str, str] = {}
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if match:
            fields[match.group(1)] = match.group(2).strip().strip("'\"")
    for field in ("name", "description"):
        if not fields.get(field):
            errors.append(f"skill {path}: frontmatter 缺少非空 {field}")
    return errors


def _require_path(root: Path, errors: list[str], label: str, raw: str | None) -> None:
    if not raw:
        errors.append(f"project.meta.yaml: 缺少 {label}")
        return
    path = Path(raw)
    if not path.is_absolute():
        path = root / path
    if not path.is_file():
        errors.append(f"project.meta.yaml: {label} 不存在: {path}")


def validate(root: Path) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    kit = root / ".agents/kit"
    api_path = kit / "core/kit-api.json"
    api = _load_json(api_path, "kit-api.json", errors)
    if api is None:
        return errors
    if api.get("api_version") != "1":
        errors.append("kit-api.json: api_version 必须为 1")
    for name, rel in {**api.get("schemas", {}), **api.get("commands", {})}.items():
        if not isinstance(rel, str) or not (kit / rel).is_file():
            errors.append(f"kit-api.json: {name} 指向不存在的 Kit 文件: {rel}")
    contracts = kit / "core/contracts/kit-project-api.md"
    if not contracts.is_file():
        errors.append(f"稳定 API 文档不存在: {contracts}")

    try:
        resolver = _load_resolver(root)
        info = resolver.resolve(root)
        meta = resolver.parse_simple_yaml(Path(info["meta_file"]))
    except (FileNotFoundError, OSError, RuntimeError) as exc:
        errors.append(f"项目包解析失败: {exc}")
        return errors

    pack = Path(info["pack_path"])
    project = meta.get("project", {})
    kit_meta = meta.get("kit", {})
    quality = meta.get("quality_gate", {})
    adapters = meta.get("adapters", {})
    rule_policy = meta.get("rule_policy", {})
    platform = meta.get("platform", {})
    if project.get("id") != pack.name:
        errors.append(f"project.meta.yaml: project.id 必须与项目包目录一致 ({pack.name})")
    kit_version = kit_meta.get("version")
    version_file = kit / "VERSION"
    expected_version = version_file.read_text(encoding="utf-8").strip() if version_file.is_file() else ""
    if not kit_version:
        errors.append("project.meta.yaml: kit.version 必填")
    elif expected_version and kit_version != expected_version:
        errors.append(f"project.meta.yaml: kit.version={kit_version} 与 Kit VERSION={expected_version} 不一致")
    kit_path = kit_meta.get("path")
    if kit_path and (root / kit_path).resolve() != kit.resolve():
        errors.append(f"project.meta.yaml: kit.path 必须指向 .agents/kit ({kit})")
    elif not kit_path:
        errors.append("project.meta.yaml: kit.path 必填")
    _require_path(root, errors, "adapters.link_script", adapters.get("link_script"))
    _require_path(root, errors, "quality_gate.gate_script", quality.get("gate_script"))
    _require_path(root, errors, "quality_gate.constitution_script", quality.get("constitution_script"))
    policy_path = rule_policy.get("file")
    _require_path(root, errors, "rule_policy.file", policy_path)
    if policy_path:
        policy = _load_json(root / policy_path, "rule-tiers", errors)
        if policy is not None:
            if policy.get("version") != 1:
                errors.append("rule-tiers: version 必须为 1")
            tiers = ("stable", "evolvable", "experimental")
            for tier in tiers:
                if not isinstance(policy.get(tier), list) or not all(
                    isinstance(item, str) and item.strip() for item in policy[tier]
                ):
                    errors.append(f"rule-tiers: {tier} 必须是字符串数组")
            values = [item for tier in tiers for item in policy.get(tier, [])]
            if len(values) != len(set(values)):
                errors.append("rule-tiers: 同一规则不能同时属于多个层级")
    for field in ("impact_map", "test_map", "ownership"):
        _require_path(root, errors, f"platform.{field}", platform.get(field))

    constitution = Path(info["constitution_rules"])
    errors.extend(validate_constitution(constitution))
    for skill_root in (kit / "skills", pack / "skills"):
        if skill_root.is_dir():
            for skill in sorted(skill_root.glob("*/SKILL.md")):
                errors.extend(validate_skill(skill))

    hooks = pack / "hooks"
    if hooks.is_dir() and not any(hooks.glob("*.sh")):
        errors.append(f"项目包 hooks 目录没有可执行 hook: {hooks}")
    evolution = pack / "evolution"
    manifest = _load_json(evolution / "manifest.json", "evolution manifest", errors)
    if manifest:
        if manifest.get("version") != 1:
            errors.append("evolution manifest: version 必须为 1")
        paths = manifest.get("paths")
        if not isinstance(paths, dict) or paths != {
            "last_scan": "last-scan.json",
            "journal": "journal",
            "candidates": "candidates",
        }:
            errors.append("evolution manifest: paths 必须声明稳定的 last_scan/journal/candidates")
    for relative in ("README.md", "candidates/_template.json", "journal"):
        path = evolution / relative
        if not path.exists():
            errors.append(f"evolution 目录缺少 {relative}: {path}")

    token_budget = meta.get("token_budget", {})
    if str(token_budget.get("enforce", "")).strip().lower() == "true":
        tbg_path = Path(__file__).with_name("token_budget_gate.py")
        if tbg_path.is_file():
            tbg_spec = importlib.util.spec_from_file_location("kit_token_budget_in_contract", tbg_path)
            if tbg_spec is not None and tbg_spec.loader is not None:
                tbg_mod = importlib.util.module_from_spec(tbg_spec)
                tbg_spec.loader.exec_module(tbg_mod)
                tb_report = tbg_mod.evaluate(root, pack=pack, budget_cfg=token_budget, check_kit_skills=False)
                errors.extend(tb_report.get("errors", []))
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Kit ↔ project-pack API contract")
    parser.add_argument("--root", default=".", help="repository root")
    parser.add_argument("--json", action="store_true", help="emit stable JSON output")
    args = parser.parse_args(argv)
    errors = validate(Path(args.root))
    if errors:
        payload = OUTPUT.result(
            "failed",
            "KIT_CONTRACT_INVALID",
            "Kit and project-pack contract validation failed",
            {"errors": errors},
        )
        if args.json:
            OUTPUT.emit(payload, json_mode=True)
        else:
            for error in errors:
                print(f"FAIL: {error}", file=sys.stderr)
        return 1
    OUTPUT.emit(
        OUTPUT.result(
            "passed",
            "KIT_CONTRACT_OK",
            "Kit and project-pack contract validation passed",
            {"root": str(Path(args.root).resolve())},
        ),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
