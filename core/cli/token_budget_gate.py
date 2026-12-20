#!/usr/bin/env python3
"""Enforce Token budget, thin-shell Skill routing, SSOT consistency, and runtime neutrality.

Zero third-party dependencies (Python stdlib only).
Checks:
  1. Every SKILL.md stays <= skill_max_bytes (default 4096 B).
  2. Always-on rules stay <= always_on_max_count (default 3) and <= always_on_max_bytes (default 8192 B).
  3. On-demand rules declare non-empty `description`.
  4. AGENTS.md indexes all project rules & skills (SSOT) with zero dead local markdown links.
  5. SKILL.md internal relative links (references/*.md, scripts/*) exist.
  6. Runtime neutrality scan flags hard tool-lockout phrasing in skills.
"""
from __future__ import annotations

import argparse
import importlib.util
import re
from pathlib import Path
from typing import Any


DEFAULT_SKILL_MAX_BYTES = 4096
DEFAULT_ALWAYS_ON_MAX_COUNT = 3
DEFAULT_ALWAYS_ON_MAX_BYTES = 8192
DEFAULT_AGENTS_MAX_BYTES = 8192

RUNTIME_LOCK_PATTERN = re.compile(
    r"(Cursor\s+only|Claude\s+Code\s+only|仅限\s*Claude\s*Code|仅限\s*Cursor|只能在\s*Claude\s*Code|~/\.claude/skills/[a-z])",
    re.IGNORECASE,
)
MD_LINK_PATTERN = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_token_budget", Path(__file__).with_name("output.py"))
COMPILER = _load("kit_adapter_compiler_token_budget", Path(__file__).with_name("adapter_compile.py"))


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
        Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if path.is_file():
            return _load("kit_resolve_pack_token_budget", path)
    raise FileNotFoundError("缺少 resolve_pack.py")


def _int_opt(cfg: dict[str, str], key: str, default: int) -> int:
    raw = str(cfg.get(key, "")).strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _check_relative_links(md_path: Path, root: Path, errors: list[str]) -> None:
    text = md_path.read_text(encoding="utf-8")
    # 扫描链接前移除围栏代码块（``` 与 ~~~）及行内反引号，避免误判示例文本
    cleaned = re.sub(r"```[\s\S]*?```", "", text)
    cleaned = re.sub(r"~~~[\s\S]*?~~~", "", cleaned)
    cleaned = re.sub(r"`[^`\n]+`", "", cleaned)
    resolved_root = root.resolve()
    for match in MD_LINK_PATTERN.finditer(cleaned):
        href = match.group(1).strip()
        if not href or href.startswith(("#", "http://", "https://", "mailto:", "file://")):
            continue
        # 剥离 GFM 可选链接标题，如 path.md "title"
        href = href.split()[0].strip("<>")
        target_part = href.split("#", 1)[0].split("?", 1)[0].strip()
        if not target_part or "<" in target_part or ">" in target_part:
            continue
        if target_part.startswith("/"):
            candidate = (resolved_root / target_part.lstrip("/")).resolve()
        else:
            candidate = (md_path.parent / target_part).resolve()
        rel_md = _safe_rel(md_path, resolved_root)
        try:
            candidate.relative_to(resolved_root)
        except ValueError:
            errors.append(f"Broken link (escapes repo root): {rel_md} -> '{target_part}'")
            continue
        if not candidate.exists():
            errors.append(f"Broken link: {rel_md} references missing path '{target_part}'")


def _safe_rel(path: Path, root: Path) -> str:
    try:
        return str(path.resolve().relative_to(root.resolve()))
    except ValueError:
        return str(path)


def evaluate(
    root: Path,
    pack: Path | None = None,
    budget_cfg: dict[str, str] | None = None,
    check_kit_skills: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    cfg = budget_cfg or {}
    skill_max = _int_opt(cfg, "skill_max_bytes", DEFAULT_SKILL_MAX_BYTES)
    always_max_count = _int_opt(cfg, "always_on_max_count", DEFAULT_ALWAYS_ON_MAX_COUNT)
    always_max_bytes = _int_opt(cfg, "always_on_max_bytes", DEFAULT_ALWAYS_ON_MAX_BYTES)
    agents_max_bytes = _int_opt(cfg, "agents_max_bytes", DEFAULT_AGENTS_MAX_BYTES)
    exempt_skills = {
        s.strip()
        for s in str(cfg.get("exempt_skills", "")).split(",")
        if s.strip()
    }

    errors: list[str] = []
    warnings: list[str] = []
    metrics: dict[str, Any] = {
        "skill_max_bytes": skill_max,
        "always_on_max_count": always_max_count,
        "always_on_max_bytes": always_max_bytes,
        "skills": [],
        "always_on_rules": [],
        "on_demand_rules": [],
    }

    # Collect Skill files
    skill_roots: list[Path] = []
    if pack and (pack / "skills").is_dir():
        skill_roots.append(pack / "skills")
    if check_kit_skills:
        kit_skills = (root / ".agents/kit/skills") if (root / ".agents/kit/skills").is_dir() else (root / "skills")
        if kit_skills.is_dir() and kit_skills not in skill_roots:
            skill_roots.append(kit_skills)

    pack_skill_names: list[str] = []
    for sroot in skill_roots:
        for skill_md in sorted(sroot.glob("*/SKILL.md")):
            sname = skill_md.parent.name
            if sname.startswith("_"):
                continue
            size = skill_md.stat().st_size
            rel = _safe_rel(skill_md, root)
            metrics["skills"].append({"name": sname, "path": rel, "bytes": size})
            if pack and sroot == pack / "skills":
                pack_skill_names.append(sname)
            if size > skill_max and sname not in exempt_skills:
                errors.append(
                    f"Skill size exceeds budget: {rel} ({size} B > cap {skill_max} B); move details into references/*.md"
                )
            _check_relative_links(skill_md, root, errors)
            body_text = skill_md.read_text(encoding="utf-8")
            for idx, line in enumerate(body_text.splitlines(), 1):
                if RUNTIME_LOCK_PATTERN.search(line) and "禁止" not in line and "例" not in line:
                    warnings.append(f"Runtime neutrality warning: {rel}:{idx} contains single-IDE lock-in phrasing")

    # Collect Rule files (only when pack is present)
    pack_rule_names: list[str] = []
    always_bytes_total = 0
    if pack and (pack / "rules").is_dir():
        for rule_md in sorted((pack / "rules").glob("*.md")):
            if rule_md.name == "README.md":
                continue
            pack_rule_names.append(rule_md.name)
            raw = rule_md.read_text(encoding="utf-8")
            size = rule_md.stat().st_size
            rel = _safe_rel(rule_md, root)
            meta, _ = COMPILER.parse_rule_source(raw)
            norm = COMPILER.normalize_rule_meta(meta or {})
            entry = {"name": rule_md.name, "path": rel, "bytes": size, **norm}
            if norm["scope"] == "always":
                metrics["always_on_rules"].append(entry)
                always_bytes_total += size
            else:
                metrics["on_demand_rules"].append(entry)
                if not norm["description"]:
                    errors.append(f"On-demand rule missing description: {rel}")

    if len(metrics["always_on_rules"]) > always_max_count:
        errors.append(
            f"Always-on rule count exceeds budget: {len(metrics['always_on_rules'])} > cap {always_max_count}"
        )
    if always_bytes_total > always_max_bytes:
        errors.append(
            f"Always-on rule total bytes exceed budget: {always_bytes_total} B > cap {always_max_bytes} B"
        )

    # Check AGENTS.md SSOT coverage when pack exists
    agents_md = root / "AGENTS.md"
    if pack:
        if not agents_md.is_file():
            errors.append("Missing root AGENTS.md routing index")
        else:
            agents_size = agents_md.stat().st_size
            metrics["agents_md_bytes"] = agents_size
            if agents_size > agents_max_bytes:
                errors.append(
                    f"AGENTS.md size exceeds budget: {agents_size} B > cap {agents_max_bytes} B; keep thin routing shell"
                )
            agents_text = agents_md.read_text(encoding="utf-8")
            for rname in pack_rule_names:
                stem = Path(rname).stem
                if rname not in agents_text and stem not in agents_text:
                    errors.append(f"SSOT missing entry: rule '{rname}' is not indexed in AGENTS.md")
            for sname in pack_skill_names:
                if sname not in agents_text:
                    errors.append(f"SSOT missing entry: skill '{sname}' is not indexed in AGENTS.md")
            _check_relative_links(agents_md, root, errors)

    # 独立 Kit 仓自检模式下，复用相对链接检查覆盖根目录 README/SUBMODULE 及 core/extensions/docs（跳过历史归档目录）
    if check_kit_skills and pack is None and (root / "kit.layout.json").is_file():
        doc_targets: list[Path] = []
        for pattern in ("README*.md", "SUBMODULE*.md"):
            doc_targets.extend(sorted(root.glob(pattern)))
        for subdir in ("core", "extensions", "docs"):
            base = root / subdir
            if not base.is_dir():
                continue
            for md_file in sorted(base.rglob("*.md")):
                rel_posix = md_file.relative_to(root).as_posix()
                if rel_posix.startswith("docs/specs/archive/"):
                    continue
                doc_targets.append(md_file)
        metrics["checked_doc_files"] = len(doc_targets)
        for doc_file in doc_targets:
            _check_relative_links(doc_file, root, errors)

    return {
        "passed": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "metrics": metrics,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Skill/Rule token budgets, SSOT routing, and relative links")
    parser.add_argument("--root", default=".", help="Repository root directory")
    parser.add_argument("--kit-self", action="store_true", help="Validate standalone Kit skills and documentation links")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    pack: Path | None = None
    budget_cfg: dict[str, str] = {}
    if not args.kit_self:
        try:
            resolver = _load_resolver(root)
            info = resolver.resolve(root)
            pack = Path(info["pack_path"])
            meta = resolver.parse_simple_yaml(Path(info["meta_file"]))
            budget_cfg = meta.get("token_budget", {})
        except FileNotFoundError:
            if (root / "kit.layout.json").is_file():
                args.kit_self = True
            else:
                OUTPUT.emit(
                    OUTPUT.result("failed", "KIT_TOKEN_BUDGET_NO_PACK", "Project pack not found", {"errors": ["Missing .agents/<id>/project.meta.yaml"]}),
                    json_mode=args.json,
                )
                return 1

    report = evaluate(root, pack=pack, budget_cfg=budget_cfg, check_kit_skills=args.kit_self or (root / ".agents/kit/skills").is_dir())
    if not report["passed"]:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_TOKEN_BUDGET_FAILED", "Token budget or SSOT gate failed", report),
            json_mode=args.json,
        )
        return 1
    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_TOKEN_BUDGET_OK", "Token budget and SSOT gate passed", report),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
