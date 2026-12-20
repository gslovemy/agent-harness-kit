#!/usr/bin/env python3
"""Three-track Rule & Skill gap scanner, scaffolder, validator, and applier.

Tracks:
  A - Static regex gate (`constitution.rules.json` candidate + benchmark seed)
  B - On-demand Markdown Rule (`.agents/<id>/rules/<slug>.md`, default experimental)
  C - Thin-shell Skill (`.agents/<id>/skills/<slug>/SKILL.md` <= 4KB + references + test-prompts)

Subcommands:
  scan      Diagnose stack drift, git fix hotspots, pending pitfalls, and token/SSOT degradation
  scaffold  Generate a compliant A/B/C artifact with bounded-evolution guardrails
  validate  Run token_budget_gate + contract_gate + check_adapters
  apply     Sync AGENTS.md tables, rule-tiers.json, repo-profile.json, and four-runtime adapters
"""
from __future__ import annotations

import argparse
import contextlib
import importlib.util
import io
import json
import re
from pathlib import Path
from typing import Any


SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

HOTSPOT_IGNORED_PREFIXES = (".agents", ".cursor", ".claude", ".github", "doc", "docs", "logs", "tmp")

DEPENDENCY_HINTS: dict[str, dict[str, str]] = {
    "three": {"track": "C", "slug": "3d-lookdev", "reason": "Detected Three.js dependency; consider adding a 3D PBR/lighting & camera verification Skill"},
    "i18next": {"track": "C", "slug": "i18n-discipline", "reason": "Detected i18next dependency; consider adding a bilingual dictionary & overflow verification Skill"},
    "prisma": {"track": "B", "slug": "prisma-migration-safety", "reason": "Detected Prisma dependency; consider adding a database migration & rollback safety Rule"},
    "playwright": {"track": "C", "slug": "e2e-verification", "reason": "Detected Playwright dependency; consider adding an end-to-end browser verification Skill"},
    "fastapi": {"track": "B", "slug": "api-contract-safety", "reason": "Detected FastAPI dependency; consider adding an API schema & error-code contract Rule"},
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_supplement", Path(__file__).with_name("output.py"))
BOOTSTRAP = _load("kit_bootstrap_in_supplement", Path(__file__).with_name("bootstrap.py"))
ADAPTER_COMPILER = _load("kit_adapter_in_supplement", Path(__file__).with_name("adapter_compile.py"))
CHECK_ADAPTERS = _load("kit_check_adapters_in_supplement", Path(__file__).with_name("check_adapters.py"))
TOKEN_GATE = _load("kit_token_gate_in_supplement", Path(__file__).with_name("token_budget_gate.py"))
CONTRACT_GATE = _load("kit_contract_gate_in_supplement", Path(__file__).with_name("contract_gate.py"))


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
        Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if path.is_file():
            return _load("kit_resolve_pack_supplement", path)
    raise FileNotFoundError("缺少 resolve_pack.py")


def _parse_pending_pitfalls(pitfalls_path: Path) -> list[dict[str, str]]:
    if not pitfalls_path.is_file():
        return []
    pending: list[dict[str, str]] = []
    for raw in pitfalls_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.startswith("|") or line.startswith("| ---") or line.startswith("| :---") or line.startswith("| ID"):
            continue
        cols = [c.strip() for c in line.strip("|").split("|")]
        if len(cols) >= 5 and cols[4].lower() == "pending":
            pending.append(
                {
                    "id": cols[0],
                    "module": cols[1],
                    "summary": cols[2],
                    "track": cols[3].upper() if cols[3].upper() in {"A", "B", "C"} else "B",
                }
            )
    return pending


def scan_gaps(root: Path) -> dict[str, Any]:
    root = root.resolve()
    resolver = _load_resolver(root)
    info = resolver.resolve(root)
    pack = Path(info["pack_path"])
    meta = resolver.parse_simple_yaml(Path(info["meta_file"]))

    current_profile = BOOTSTRAP.profile_repo(root)
    prev_profile_path = pack / "repo-profile.json"
    prev_profile = (
        json.loads(prev_profile_path.read_text(encoding="utf-8"))
        if prev_profile_path.is_file()
        else {}
    )

    existing_rules = {p.stem for p in (pack / "rules").glob("*.md") if p.name != "README.md"} if (pack / "rules").is_dir() else set()
    existing_skills = {p.parent.name for p in (pack / "skills").glob("*/SKILL.md")} if (pack / "skills").is_dir() else set()
    all_existing_names = " ".join(sorted(existing_rules | existing_skills)).lower()

    gaps: list[dict[str, Any]] = []

    # 1. Dependency / framework drift
    prev_deps = set(prev_profile.get("dependencies") or [])
    curr_deps = set(current_profile.get("dependencies") or [])
    new_deps = sorted(curr_deps - prev_deps)
    existing_all = existing_rules | existing_skills
    for dep, hint in DEPENDENCY_HINTS.items():
        if dep in curr_deps or dep in (current_profile.get("frameworks") or []):
            slug = hint["slug"]
            covered_by_slug = any(
                name == slug or name.endswith(f"-{slug}") or slug in name
                for name in existing_all
            )
            if not covered_by_slug and dep not in all_existing_names:
                gaps.append(
                    {
                        "source": "stack_drift",
                        "track": hint["track"],
                        "suggested_id": slug,
                        "reason": hint["reason"],
                        "is_new_dependency": dep in new_deps,
                    }
                )

    # 2. Recent git fix hotspots (>= 3 fixes in same code scope; ignore doc/meta directories)
    for hotspot in current_profile.get("recent_fix_hotspots") or []:
        scope = str(hotspot["scope"])
        top_seg = Path(scope).parts[0] if Path(scope).parts else scope
        if top_seg in HOTSPOT_IGNORED_PREFIXES or scope.endswith(".md"):
            continue
        if hotspot["count"] >= 3:
            slug = BOOTSTRAP.slugify_project_id(f"guard-{scope}")
            if slug not in existing_rules:
                gaps.append(
                    {
                        "source": "git_fix_hotspot",
                        "track": "B",
                        "suggested_id": slug,
                        "reason": f"Scope {scope} had {hotspot['count']} recent fix commits; consider adding a regression Rule or static gate",
                    }
                )

    # 3. Pending structured pitfalls
    for pit in _parse_pending_pitfalls(pack / "evolution/pitfalls.md"):
        slug = BOOTSTRAP.slugify_project_id(f"{pit['module']}-{pit['id']}")
        gaps.append(
            {
                "source": "pitfalls_ledger",
                "track": pit["track"],
                "suggested_id": slug,
                "reason": f"[{pit['id']}] {pit['summary']}",
            }
        )

    # 4. Token budget & SSOT degradation
    tb_report = TOKEN_GATE.evaluate(
        root, pack=pack, budget_cfg=meta.get("token_budget", {}), check_kit_skills=False
    )
    degradations = list(tb_report.get("errors", []))
    adapter_errors = CHECK_ADAPTERS.validate(root, pack)

    return {
        "project_id": info["project_id"],
        "pack_rel": info["pack_rel"],
        "new_dependencies": new_deps,
        "gaps": gaps,
        "degradations": degradations,
        "adapter_errors": adapter_errors,
        "needs_action": bool(gaps or degradations or adapter_errors),
    }


def _normalize_glob_args(raw_globs: list[str] | None) -> list[str]:
    out: list[str] = []
    for item in raw_globs or []:
        for part in str(item).split(","):
            val = part.strip()
            if val and val not in out:
                out.append(val)
    return out


def scaffold_item(
    root: Path,
    track: str,
    slug: str,
    title: str | None = None,
    description: str | None = None,
    scope: str = "on_demand",
    tier: str = "experimental",
    globs: list[str] | None = None,
    pattern: str | None = None,
    seed_line: str | None = None,
    seed_file: str = "src/example.ts",
    path_globs: list[str] | None = None,
    approve_stable: bool = False,
) -> dict[str, Any]:
    if not SLUG_RE.match(slug):
        raise ValueError(f"slug must be kebab-case: {slug}")
    if (scope == "always" or tier == "stable") and not approve_stable:
        raise PermissionError(
            "Safety guardrail: creating an always-on or stable rule requires explicit human confirmation via --approve-stable"
        )

    root = root.resolve()
    resolver = _load_resolver(root)
    info = resolver.resolve(root)
    pack = Path(info["pack_path"])
    created: list[str] = []
    notes: list[str] = []
    next_steps: list[str] = []

    track = track.upper()
    display_title = title or slug.replace("-", " ").title()
    desc = description or f"针对 {display_title} 场景的专项工程约束与执行规范。"

    if track == "A":
        cand_dir = pack / "evolution/candidates"
        cand_dir.mkdir(parents=True, exist_ok=True)
        cand_path = cand_dir / f"{slug}.json"
        if cand_path.exists():
            raise FileExistsError(f"A 轨候选规则已存在: {cand_path}")
        norm_path_globs = _normalize_glob_args(path_globs)
        cand_body = {
            "id": slug,
            "status": "proposed",
            "rationale": desc,
            "pattern": pattern or f"TODO_REGEX_FOR_{slug.upper().replace('-', '_')}",
            "path_globs": norm_path_globs,
            "seed_file": seed_file,
            "seed_line": seed_line or f"// TODO: triggering line for {slug}",
            "expect": "fail",
        }
        cand_path.write_text(json.dumps(cand_body, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        created.append(str(cand_path.relative_to(root)))

        # Scaffold benchmark case if pattern is concrete (capture stdout to keep --json clean)
        if pattern and seed_line:
            evolve_path = root / ".agents/kit/scripts/ai-gates/evolve_propose.py"
            if not evolve_path.is_file():
                evolve_path = Path(__file__).resolve().parents[2] / "scripts/ai-gates/evolve_propose.py"
            evolve = _load("kit_evolve_in_supplement", evolve_path)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                evolve.cmd_scaffold(info, cand_path)
            captured = buf.getvalue().strip()
            if captured:
                notes.append(captured)
            created.append(f"{info['pack_rel']}/benchmarks/cases/*-{slug}/")

        next_steps.append(
            f"Review {cand_path.relative_to(root)}, merge the rule into {info['pack_rel']}/constitution.rules.json, and run ./.agents/kit/scripts/ai-gates/run_benchmarks.sh"
        )

    elif track == "B":
        rules_dir = pack / "rules"
        rules_dir.mkdir(parents=True, exist_ok=True)
        rule_path = rules_dir / f"{slug}.md"
        if rule_path.exists():
            raise FileExistsError(f"B 轨规则已存在: {rule_path}")
        norm_globs = _normalize_glob_args(globs)
        globs_line = f"globs: {json.dumps(norm_globs, ensure_ascii=False)}\n" if norm_globs else ""
        rule_text = f"""---
scope: {scope}
description: "{desc}"
{globs_line}tier: {tier}
---

# {display_title}

1. **核心约束**：明确不可违背的工程红线与边界条件。
2. **失败与异常处理**：当校验不通过或出现冲突时，先定位根因，严禁静默绕过。
3. **验证证据**：改动完成后必须产出可复现的测试或检查证据。
"""
        rule_path.write_text(rule_text, encoding="utf-8")
        created.append(str(rule_path.relative_to(root)))

    elif track == "C":
        skill_dir = pack / "skills" / slug
        if skill_dir.exists():
            raise FileExistsError(f"C 轨 Skill 已存在: {skill_dir}")
        (skill_dir / "references").mkdir(parents=True, exist_ok=True)
        skill_md = skill_dir / "SKILL.md"
        skill_text = f"""---
name: {slug}
description: "{desc}"
---

# {display_title}（薄壳路由入口）

> 本文件仅保留触发边界、红线与阶段路由（硬性上限 ≤ 4 KB），详细步骤按需读取 `references/`。

## 1. 适用边界与红线

- **何时触发**：{desc}
- **禁止事项**：严禁跳过前置检查、严禁省略验收证据、严禁在无依据时猜测结论。

## 2. 阶段路由表

| 阶段 | 动作 | 按需参考 |
| :--- | :--- | :--- |
| Step 1 | 前置调研与约束核对 | [references/workflow.md](references/workflow.md) |
| Step 2 | 实施与最小 Diff 变更 | [references/workflow.md](references/workflow.md) |
| Step 3 | 独立验证与收尾交付 | [references/workflow.md](references/workflow.md) |
"""
        skill_md.write_text(skill_text, encoding="utf-8")
        ref_md = skill_dir / "references/workflow.md"
        ref_md.write_text(
            f"# {display_title} 详细执行手册\n\n## Step 1：前置核对\n\n- 明确输入、约束与失败分支处理方式。\n\n## Step 2：执行细则\n\n- 给出具体可执行命令与检查点（🔴 CHECKPOINT）。\n\n## Step 3：验证标准\n\n- 列出必须通过的测试与验收标准。\n",
            encoding="utf-8",
        )
        prompts_json = skill_dir / "test-prompts.json"
        prompts_json.write_text(
            json.dumps(
                [
                    {
                        "id": 1,
                        "prompt": f"请按 {slug} 规范完成典型任务并给出验证证据。",
                        "expected": "严格按阶段路由执行、覆盖失败分支且输出可复现验收结果。",
                    }
                ],
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        created.extend(
            [
                str(skill_md.relative_to(root)),
                str(ref_md.relative_to(root)),
                str(prompts_json.relative_to(root)),
            ]
        )
    else:
        raise ValueError(f"不支持的轨道: {track}（仅支持 A / B / C）")

    res: dict[str, Any] = {"track": track, "slug": slug, "created": created}
    if notes:
        res["scaffold_notes"] = notes
    if next_steps:
        res["next_steps"] = next_steps
    return res


def validate_pack(root: Path) -> dict[str, Any]:
    root = root.resolve()
    resolver = _load_resolver(root)
    info = resolver.resolve(root)
    pack = Path(info["pack_path"])
    meta = resolver.parse_simple_yaml(Path(info["meta_file"]))

    tb_report = TOKEN_GATE.evaluate(
        root, pack=pack, budget_cfg=meta.get("token_budget", {}), check_kit_skills=False
    )
    contract_errors = CONTRACT_GATE.validate(root)
    adapter_errors = CHECK_ADAPTERS.validate(root, pack)
    all_errors = tb_report.get("errors", []) + contract_errors + adapter_errors
    return {
        "passed": len(all_errors) == 0,
        "token_budget_errors": tb_report.get("errors", []),
        "contract_errors": contract_errors,
        "adapter_errors": adapter_errors,
        "warnings": tb_report.get("warnings", []),
        "errors": all_errors,
    }


def apply_sync(root: Path) -> dict[str, Any]:
    root = root.resolve()
    resolver = _load_resolver(root)
    info = resolver.resolve(root)
    pack = Path(info["pack_path"])
    pid = info["project_id"]

    profile = BOOTSTRAP.profile_repo(root)
    (pack / "repo-profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tiers = BOOTSTRAP.sync_rule_tiers(pack)
    BOOTSTRAP.sync_agents_md_tables(root, pack, profile, pid)
    adapters = ADAPTER_COMPILER.compile_adapters(root, pack)
    validation = validate_pack(root)
    return {
        "project_id": pid,
        "rule_tiers": tiers,
        "adapters": adapters,
        "validation": validation,
        "passed": validation["passed"],
    }


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".")
    common.add_argument("--json", action="store_true")

    parser = argparse.ArgumentParser(description="Three-track Rule/Skill gap scanner, scaffolder, validator, and adapter sync", parents=[common])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("scan", parents=[common])
    sub.add_parser("validate", parents=[common])
    sub.add_parser("apply", parents=[common])

    sc = sub.add_parser("scaffold", parents=[common])
    sc.add_argument("--track", choices=("A", "B", "C", "a", "b", "c"), required=True)
    sc.add_argument("--id", dest="slug", required=True)
    sc.add_argument("--title", default=None)
    sc.add_argument("--desc", default=None)
    sc.add_argument("--scope", choices=("on_demand", "always"), default="on_demand")
    sc.add_argument("--tier", choices=("experimental", "evolvable", "stable"), default="experimental")
    sc.add_argument("--globs", action="append", default=None, help="Track B on-demand path globs (comma-separated or repeatable)")
    sc.add_argument("--pattern", default=None)
    sc.add_argument("--seed-line", default=None)
    sc.add_argument("--seed-file", default="src/example.ts")
    sc.add_argument("--path-glob", dest="path_globs", action="append", default=None, help="Track A rule path globs (e.g. src/**/*.ts, repeatable)")
    sc.add_argument("--approve-stable", action="store_true")

    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        if args.cmd == "scan":
            data = scan_gaps(root)
            OUTPUT.emit(OUTPUT.result("passed", "KIT_SUPPLEMENT_SCANNED", "Gap and degradation scan completed", data), json_mode=args.json)
            return 0
        if args.cmd == "scaffold":
            data = scaffold_item(
                root=root,
                track=args.track,
                slug=args.slug,
                title=args.title,
                description=args.desc,
                scope=args.scope,
                tier=args.tier,
                globs=args.globs,
                pattern=args.pattern,
                seed_line=args.seed_line,
                seed_file=args.seed_file,
                path_globs=args.path_globs,
                approve_stable=args.approve_stable,
            )
            OUTPUT.emit(OUTPUT.result("passed", "KIT_SUPPLEMENT_SCAFFOLDED", f"Scaffolded Track {data['track']}: {data['slug']}", data), json_mode=args.json)
            return 0
        if args.cmd == "validate":
            data = validate_pack(root)
            code = "KIT_SUPPLEMENT_VALID" if data["passed"] else "KIT_SUPPLEMENT_INVALID"
            status = "passed" if data["passed"] else "failed"
            OUTPUT.emit(OUTPUT.result(status, code, "Pack validation passed" if data["passed"] else "Pack validation failed", data), json_mode=args.json)
            return 0 if data["passed"] else 1
        if args.cmd == "apply":
            data = apply_sync(root)
            code = "KIT_SUPPLEMENT_APPLIED" if data["passed"] else "KIT_SUPPLEMENT_APPLY_INVALID"
            status = "passed" if data["passed"] else "failed"
            OUTPUT.emit(OUTPUT.result(status, code, "Synced AGENTS.md, rule-tiers, and four-IDE adapters" if data["passed"] else "Validation failed after sync", data), json_mode=args.json)
            return 0 if data["passed"] else 1
    except PermissionError as exc:
        OUTPUT.emit(OUTPUT.result("failed", "KIT_SUPPLEMENT_APPROVAL_REQUIRED", str(exc), {"errors": [str(exc)]}), json_mode=args.json)
        return 2
    except (FileNotFoundError, FileExistsError, ValueError, OSError) as exc:
        OUTPUT.emit(OUTPUT.result("failed", "KIT_SUPPLEMENT_FAILED", str(exc), {"errors": [str(exc)]}), json_mode=args.json)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
