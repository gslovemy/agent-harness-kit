#!/usr/bin/env python3
"""Validate Kit release compatibility without changing the project pack."""
from __future__ import annotations

import argparse
import importlib.util
import re
from pathlib import Path
from typing import Any


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_doctor", Path(__file__).with_name("output.py"))
CONTRACT = _load("kit_contract_gate_doctor", Path(__file__).with_name("contract_gate.py"))
RESOLVER = _load(
    "kit_resolve_pack_doctor",
    Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
)


def _version(value: str) -> tuple[int, int, int]:
    match = re.fullmatch(r"(\d+)\.(\d+)(?:\.(\d+))?", value.strip())
    if not match:
        raise ValueError(f"无效版本号: {value}")
    return int(match.group(1)), int(match.group(2)), int(match.group(3) or 0)


def _compatible(version: str, expression: str) -> bool:
    current = _version(version)
    constraints = re.findall(r"(>=|<=|>|<|=)\s*(\d+\.\d+(?:\.\d+)?)", expression)
    if not constraints:
        raise ValueError(f"无效兼容范围: {expression}")
    for operator, raw in constraints:
        target = _version(raw)
        if operator == ">=" and current < target:
            return False
        if operator == "<=" and current > target:
            return False
        if operator == ">" and current <= target:
            return False
        if operator == "<" and current >= target:
            return False
        if operator == "=" and current != target:
            return False
    return True


def validate(root: Path) -> list[str]:
    kit = root / ".agents/kit"
    if not kit.is_dir():
        kit = root
        api = kit / "core/kit-api.json"
        if not api.is_file():
            return [f"kit-api.json: 文件不存在: {api}"]
        return []
    errors = list(CONTRACT.validate(root))
    try:
        info = RESOLVER.resolve(root)
        meta = RESOLVER.parse_simple_yaml(Path(info["meta_file"]))
    except (FileNotFoundError, OSError) as exc:
        return errors + [f"项目包解析失败: {exc}"]
    kit_meta = meta.get("kit", {})
    version = kit_meta.get("version", "")
    compatibility = kit_meta.get("compatibility", "")
    channel = kit_meta.get("channel", "")
    if not compatibility:
        errors.append("project.meta.yaml: kit.compatibility 必填")
    else:
        try:
            if not _compatible(version, compatibility):
                errors.append(f"项目包版本 {version} 不满足兼容范围 {compatibility}")
        except ValueError as exc:
            errors.append(f"project.meta.yaml: kit.compatibility 无法解析 ({exc})")
    if channel not in {"stable", "beta", "canary"}:
        errors.append("project.meta.yaml: kit.channel 必须是 stable、beta 或 canary")
    extensions = [item for item in kit_meta.get("enabled_extensions", "").split(",") if item]
    for extension in extensions:
        if not (kit / "extensions" / extension).is_dir():
            errors.append(f"kit.enabled_extensions 指向不存在的扩展: {extension}")
    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Kit version contract and project-pack compatibility")
    parser.add_argument("--root", default=".")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    errors = validate(Path(args.root).resolve())
    if errors:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_DOCTOR_FAILED", "Kit compatibility check failed", {"errors": errors}),
            json_mode=args.json,
        )
        return 1
    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_DOCTOR_OK", "Kit compatibility check passed", {"root": str(Path(args.root).resolve())}),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
