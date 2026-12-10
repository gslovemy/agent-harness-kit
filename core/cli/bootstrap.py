#!/usr/bin/env python3
"""One-command repository profiler & Agent Workflow Kit bootstrapper.

Usage:
  python3 core/cli/bootstrap.py --root /path/to/repo --auto
  python3 core/cli/bootstrap.py --root . --id my-app --packs universal,frontend-ts --ext patrol
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


KIT_SELF_ROOT = Path(__file__).resolve().parents[2]
RULES_ANCHOR_START = "<!-- KIT:RULES_TABLE:START -->"
RULES_ANCHOR_END = "<!-- KIT:RULES_TABLE:END -->"
SKILLS_ANCHOR_START = "<!-- KIT:SKILLS_TABLE:START -->"
SKILLS_ANCHOR_END = "<!-- KIT:SKILLS_TABLE:END -->"


CORE_SKILLS = (
    "feature-pipeline",
    "bug-triage",
    "qa-handoff",
    "evolve-gates",
    "kit-bootstrap",
    "kit-supplement",
)
DEFAULT_EXTRA_SKILLS = ("git-commit-pro", "arch-de-entropy")
EXT_SKILL_MAP = {
    "patrol": "kit-patrol",
    "ui-parity": "ui-parity",
    "web-handoff": "web-handoff",
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_bootstrap", Path(__file__).with_name("output.py"))
ADAPTER_COMPILER = _load("kit_adapter_compile_bootstrap", Path(__file__).with_name("adapter_compile.py"))
TOKEN_GATE = _load("kit_token_gate_bootstrap", Path(__file__).with_name("token_budget_gate.py"))
CONTRACT_GATE = _load("kit_contract_gate_bootstrap", Path(__file__).with_name("contract_gate.py"))
DOCTOR = _load("kit_doctor_bootstrap", Path(__file__).with_name("doctor.py"))


def slugify_project_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.strip().lower()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    if not slug or not re.match(r"^[a-z0-9]", slug):
        slug = "app-" + (slug or "project")
    return slug


def _detect_git_fixes(root: Path, limit: int = 30) -> list[dict[str, Any]]:
    if not (root / ".git").exists():
        return []
    res = subprocess.run(
        ["git", "log", f"-n{limit}", "--grep=^fix", "--grep=^revert", "--pretty=format:%h\t%s", "--name-only"],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        return []
    entries: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for line in res.stdout.splitlines():
        if "\t" in line:
            sha, subj = line.split("\t", 1)
            cur = {"sha": sha.strip(), "subject": subj.strip(), "files": []}
            entries.append(cur)
        elif line.strip() and cur is not None:
            cur["files"].append(line.strip())
    return entries


def profile_repo(root: Path) -> dict[str, Any]:
    """Deterministically inspect target repo tech stack, commands, ports, and recent fix hotspots."""
    root = root.resolve()
    stack = "generic"
    pkg_manager = ""
    file_glob = "*"
    analyze_cmd = "skip"
    analyze_scoped = False
    code_graph_glob = "src/**/*"
    frameworks: list[str] = []
    dependencies: list[str] = []
    dev_ports: list[str] = []
    commands: dict[str, str] = {}
    recommended_packs: list[str] = ["universal"]
    recommended_extensions: list[str] = []

    pkg_json = root / "package.json"
    if pkg_json.is_file():
        stack = "TypeScript"
        file_glob = "*.{ts,tsx,js,jsx}"
        code_graph_glob = "src/**/*.{ts,tsx}"
        if (root / "pnpm-lock.yaml").is_file():
            pkg_manager = "pnpm"
        elif (root / "yarn.lock").is_file():
            pkg_manager = "yarn"
        else:
            pkg_manager = "npm"
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pkg = {}
        scripts = pkg.get("scripts") or {}
        deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
        dependencies = sorted(deps.keys())
        for fw in ("react", "vue", "next", "vite", "three", "vitest", "jest", "tailwindcss", "zustand", "playwright"):
            if fw in deps:
                frameworks.append(fw)
        run_prefix = f"{pkg_manager} run " if pkg_manager == "npm" else f"{pkg_manager} "
        for k in ("dev", "test", "build", "lint", "typecheck", "preview"):
            if k in scripts:
                commands[k] = f"{run_prefix}{k}" if k != "test" or pkg_manager != "npm" else "npm test"
        if "typecheck" in commands:
            analyze_cmd = commands["typecheck"]
        elif "build" in commands:
            analyze_cmd = commands["build"]
        elif "test" in commands:
            analyze_cmd = commands["test"]
        if "vite" in frameworks:
            dev_ports.extend(["5173", "4173"])
        elif "next" in frameworks or "react" in frameworks:
            dev_ports.append("3000")
        recommended_packs.append("frontend-ts")
        if "three" in frameworks:
            recommended_extensions.append("ui-parity")
    elif (root / "pubspec.yaml").is_file():
        stack = "Flutter"
        pkg_manager = "flutter"
        file_glob = "*.dart"
        code_graph_glob = "lib/**/*.dart"
        analyze_cmd = "flutter analyze"
        analyze_scoped = True
        frameworks.append("flutter")
        commands = {"analyze": "flutter analyze", "test": "flutter test"}
    elif (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file():
        stack = "Python"
        pkg_manager = "uv" if (root / "uv.lock").is_file() else "python3"
        file_glob = "*.py"
        code_graph_glob = "**/*.py"
        analyze_cmd = "python3 -m pytest"
        frameworks.append("python")
        commands = {"test": "python3 -m pytest"}
        if (root / "pyproject.toml").is_file():
            py_text = (root / "pyproject.toml").read_text(encoding="utf-8", errors="ignore")
            for fw in ("fastapi", "django", "flask", "pytest", "ruff"):
                if fw in py_text.lower():
                    frameworks.append(fw)
            if any(x in frameworks for x in ("fastapi", "django", "flask")):
                dev_ports.append("8000")
    elif (root / "go.mod").is_file():
        stack = "Go"
        pkg_manager = "go"
        file_glob = "*.go"
        code_graph_glob = "**/*.go"
        analyze_cmd = "go test ./..."
        frameworks.append("go")
        commands = {"test": "go test ./..."}

    top_dirs = sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith(".") and p.name not in {"node_modules", "dist", "build", "__pycache__", ".venv", "venv"}
    )

    fix_commits = _detect_git_fixes(root)
    hotspot_counter: Counter[str] = Counter()
    for item in fix_commits:
        for fpath in item["files"]:
            parts = Path(fpath).parts
            bucket = "/".join(parts[:2]) if len(parts) >= 2 else fpath
            hotspot_counter[bucket] += 1

    return {
        "schema_version": "1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stack": stack,
        "package_manager": pkg_manager,
        "frameworks": sorted(set(frameworks)),
        "dependencies": dependencies,
        "commands": commands,
        "quality_gate": {
            "file_glob": file_glob,
            "analyze_cmd": analyze_cmd,
            "analyze_scoped": analyze_scoped,
            "code_graph_glob": code_graph_glob,
        },
        "dev_ports": sorted(set(dev_ports)),
        "top_dirs": top_dirs,
        "recent_fix_hotspots": [
            {"scope": k, "count": v} for k, v in hotspot_counter.most_common(10)
        ],
        "recommended_packs": sorted(set(recommended_packs)),
        "recommended_extensions": sorted(set(recommended_extensions)),
    }


def _copy_kit_into(kit_src: Path, kit_dest: Path, mode: str, update: bool = False) -> None:
    kit_dest.parent.mkdir(parents=True, exist_ok=True)
    if kit_dest.exists() or kit_dest.is_symlink():
        if kit_dest.resolve() == kit_src.resolve():
            return
        if kit_dest.is_symlink():
            kit_dest.unlink()
        elif not update:
            return
        elif (kit_dest / ".git").exists():
            # submodule 管理的 .agents/kit 由 git 负责升级，不强行覆盖
            return
        else:
            shutil.rmtree(kit_dest)
    if mode == "symlink":
        os.symlink(kit_src.resolve(), kit_dest)
        return
    shutil.copytree(
        kit_src,
        kit_dest,
        ignore=shutil.ignore_patterns(".git", ".DS_Store", "__pycache__", "*.pyc", ".kit-migrations"),
        symlinks=True,
    )


def _read_existing_meta(pack_dir: Path) -> dict[str, Any]:
    meta_file = pack_dir / "project.meta.yaml"
    if not meta_file.is_file():
        return {}
    try:
        resolver = _load("kit_resolve_pack_meta", Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py")
        return resolver.parse_simple_yaml(meta_file)
    except (OSError, RuntimeError, FileNotFoundError):
        return {}


def _merge_project_meta_update(meta_file: Path, kit_version: str, extensions: list[str]) -> None:
    text = meta_file.read_text(encoding="utf-8")
    text = re.sub(r'(^\s+version:\s*).*$', rf'\g<1>"{kit_version}"', text, count=1, flags=re.MULTILINE)
    if re.search(r'^\s+enabled_extensions:\s*.*$', text, flags=re.MULTILINE):
        text = re.sub(
            r'(^\s+enabled_extensions:\s*).*$',
            rf'\g<1>"{",".join(extensions)}"',
            text,
            count=1,
            flags=re.MULTILINE,
        )
    meta_file.write_text(text, encoding="utf-8")


def _resolve_selected_skills(
    kit_dir: Path,
    skills: list[str] | None,
    selected_exts: list[str],
    existing_pack_dir: Path | None = None,
) -> list[str]:
    """解析待安装到项目包的 Kit 通用 Skill 列表（含扩展联动与已有 Kit Skill 增量同步）。"""
    all_kit_skills = sorted(
        p.parent.name for p in (kit_dir / "skills").glob("*/SKILL.md") if not p.parent.name.startswith("_")
    )
    chosen: list[str] = []
    if skills is not None and any(s.lower() == "all" for s in skills):
        chosen.extend(all_kit_skills)
    elif skills is not None and [s.lower() for s in skills] == ["core"]:
        chosen.extend(CORE_SKILLS)
    elif skills is not None:
        chosen.extend(CORE_SKILLS)
        chosen.extend(s for s in skills if s not in chosen)
    else:
        chosen.extend(CORE_SKILLS)
        chosen.extend(DEFAULT_EXTRA_SKILLS)
        # 增量更新时，同步刷新项目包里原本已安装过的同名 Kit Skill
        if existing_pack_dir and (existing_pack_dir / "skills").is_dir():
            for existing_sk in sorted((existing_pack_dir / "skills").glob("*/SKILL.md")):
                sname = existing_sk.parent.name
                if sname in all_kit_skills and sname not in chosen:
                    chosen.append(sname)

    for ext in selected_exts:
        mapped = EXT_SKILL_MAP.get(ext)
        if mapped and mapped not in chosen:
            chosen.append(mapped)

    return [s for s in chosen if (kit_dir / "skills" / s / "SKILL.md").is_file()]


def _install_extension_and_pack_scripts(
    kit_dir: Path,
    root: Path,
    valid_exts: list[str],
    selected_skills: list[str],
    installed_packs: list[str],
) -> list[str]:
    """将已启用扩展与预设包的配套可执行脚本同步到目标仓库 scripts/。"""
    installed: list[str] = []
    if "ui-parity" in valid_exts or "ui-parity" in selected_skills:
        src = kit_dir / "extensions/ui-parity/scripts"
        if src.is_dir():
            dest = root / "scripts/parity"
            shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))
            installed.append("scripts/parity")
    if "web-handoff" in valid_exts or "web-handoff" in selected_skills:
        src = kit_dir / "extensions/web-handoff/scripts"
        if src.is_dir():
            dest = root / "scripts/handoff"
            shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))
            installed.append("scripts/handoff")
    if "frontend-ts" in installed_packs:
        dev_sh = kit_dir / "templates/packs/frontend-ts/scripts/dev_worktree.sh"
        if dev_sh.is_file():
            dest_sh = root / "scripts/dev_worktree.sh"
            dest_sh.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dev_sh, dest_sh)
            dest_sh.chmod(0o755)
            installed.append("scripts/dev_worktree.sh")
    return installed


def _find_existing_pack(root: Path) -> tuple[str, Path] | None:
    try:
        resolver = _load("kit_resolve_pack_bootstrap", Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py")
        info = resolver.resolve(root)
        return str(info["project_id"]), Path(info["pack_path"])
    except (FileNotFoundError, RuntimeError, ValueError):
        return None


def build_rules_and_skills_tables(root: Path, pack: Path) -> tuple[str, str]:
    """Generate markdown tables for AGENTS.md SSOT routing."""
    pack_rel = pack.relative_to(root).as_posix()
    rule_lines = [
        RULES_ANCHOR_START,
        "| 规则文件 | 触发模式 | 层级 | 说明 |",
        "| :--- | :--- | :--- | :--- |",
    ]
    rules_dir = pack / "rules"
    if rules_dir.is_dir():
        for md in sorted(rules_dir.glob("*.md")):
            if md.name == "README.md":
                continue
            meta, _ = ADAPTER_COMPILER.parse_rule_source(md.read_text(encoding="utf-8"))
            norm = ADAPTER_COMPILER.normalize_rule_meta(meta or {})
            desc = norm["description"] or md.stem
            rule_lines.append(
                f"| [{md.name}]({pack_rel}/rules/{md.name}) | `{norm['scope']}` | `{norm['tier']}` | {desc} |"
            )
    rule_lines.append(RULES_ANCHOR_END)

    skill_lines = [
        SKILLS_ANCHOR_START,
        "| Skill | 路径 | 触发与职责 |",
        "| :--- | :--- | :--- |",
    ]
    skills_dir = pack / "skills"
    if skills_dir.is_dir():
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            sname = skill_md.parent.name
            if sname.startswith("_"):
                continue
            meta, _ = ADAPTER_COMPILER.parse_rule_source(skill_md.read_text(encoding="utf-8"))
            desc = str((meta or {}).get("description") or sname).replace("\n", " ").strip()
            if len(desc) > 90:
                desc = desc[:87] + "..."
            skill_lines.append(
                f"| `{sname}` | [{sname}/SKILL.md]({pack_rel}/skills/{sname}/SKILL.md) | {desc} |"
            )
    skill_lines.append(SKILLS_ANCHOR_END)
    return "\n".join(rule_lines), "\n".join(skill_lines)


def sync_agents_md_tables(root: Path, pack: Path, profile: dict[str, Any], project_id: str) -> None:
    agents_md = root / "AGENTS.md"
    rules_block, skills_block = build_rules_and_skills_tables(root, pack)
    if agents_md.is_file():
        text = agents_md.read_text(encoding="utf-8")
        if RULES_ANCHOR_START in text and RULES_ANCHOR_END in text:
            text = re.sub(
                re.escape(RULES_ANCHOR_START) + r"[\s\S]*?" + re.escape(RULES_ANCHOR_END),
                rules_block,
                text,
                count=1,
            )
        else:
            text = text.rstrip() + "\n\n## Rules 索引\n\n" + rules_block + "\n"
        if SKILLS_ANCHOR_START in text and SKILLS_ANCHOR_END in text:
            text = re.sub(
                re.escape(SKILLS_ANCHOR_START) + r"[\s\S]*?" + re.escape(SKILLS_ANCHOR_END),
                skills_block,
                text,
                count=1,
            )
        else:
            text = text.rstrip() + "\n\n## Skill 路由分发层\n\n" + skills_block + "\n"
        agents_md.write_text(text.rstrip() + "\n", encoding="utf-8")
        return

    cmds = profile.get("commands") or {}
    cmd_str = " ｜ ".join(f"`{v}`" for v in cmds.values()) or "`按项目约定执行`"
    fws = ", ".join(profile.get("frameworks") or []) or profile.get("stack", "generic")
    ports = ", ".join(profile.get("dev_ports") or []) or "无"
    content = f"""# {project_id} Agent 工程总控（AGENTS.md）

本文件为 **Antigravity / Cursor / Claude Code / Codex** 四端共用的唯一路由总控（薄壳入口，严禁堆砌长流程正文）。

## 1. 项目基础信息

- **项目包真源**：`.agents/{project_id}/`（由 `adapter_compile.py` 同步生成四端薄壳，禁止手改适配层）
- **通用 Kit**：`.agents/kit/`
- **技术栈**：{profile.get("stack", "generic")}（{fws}）
- **常用命令**：{cmd_str}
- **本地开发端口**：{ports}

## 2. Rules 优先级与按需触发

{rules_block}

## 3. 任务意图 → Skill 路由分发层（按需懒加载）

{skills_block}

## 4. 工程门禁与补充维护

- 一键巡检与门禁：`python3 .agents/kit/core/cli/contract_gate.py --root .`、`python3 .agents/kit/core/cli/token_budget_gate.py --root .`
- 一键自动补充 Rule / Skill：`python3 .agents/kit/core/cli/supplement.py scan --root .`
- 重建四端薄壳：`./scripts/ai-config/link_adapters.sh`
"""
    agents_md.write_text(content, encoding="utf-8")


def sync_rule_tiers(pack: Path) -> dict[str, Any]:
    tiers_path = pack / "rule-tiers.json"
    tiers: dict[str, list[str]] = {"stable": [], "evolvable": [], "experimental": []}
    rules_dir = pack / "rules"
    if rules_dir.is_dir():
        for md in sorted(rules_dir.glob("*.md")):
            if md.name == "README.md":
                continue
            meta, _ = ADAPTER_COMPILER.parse_rule_source(md.read_text(encoding="utf-8"))
            norm = ADAPTER_COMPILER.normalize_rule_meta(meta or {})
            tier = norm["tier"] if norm["tier"] in tiers else "evolvable"
            tiers[tier].append(md.stem)
    payload = {"version": 1, **tiers}
    tiers_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def _render_project_meta(
    template_text: str,
    project_id: str,
    kit_version: str,
    profile: dict[str, Any],
    extensions: list[str],
) -> str:
    text = template_text.replace("<project-id>", project_id)
    qg = profile["quality_gate"]
    replacements = [
        (r'(^\s+stack:\s*).*$', rf'\g<1>"{profile["stack"]}"'),
        (r'(^\s+file_glob:\s*).*$', rf'\g<1>"{qg["file_glob"]}"'),
        (r'(^\s+analyze_cmd:\s*).*$', rf'\g<1>"{qg["analyze_cmd"]}"'),
        (r'(^\s+analyze_scoped:\s*).*$', rf'\g<1>{"true" if qg["analyze_scoped"] else "false"}'),
        (r'(^\s+version:\s*).*$', rf'\g<1>"{kit_version}"'),
        (r'(^\s+enabled_extensions:\s*).*$', rf'\g<1>"{",".join(extensions)}"'),
        (r'(^\s+code_graph_glob:\s*).*$', rf'\g<1>"{qg["code_graph_glob"]}"'),
        (r'(^\s+dev_ports:\s*).*$', rf'\g<1>"{",".join(profile.get("dev_ports") or [])}"'),
    ]
    for pattern, repl in replacements:
        text = re.sub(pattern, repl, text, count=1, flags=re.MULTILINE)
    return text


def bootstrap_repo(
    root: Path,
    project_id: str | None = None,
    packs: list[str] | None = None,
    extensions: list[str] | None = None,
    skills: list[str] | None = None,
    kit_mode: str = "copy",
    auto: bool = True,
    force: bool = False,
    update: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    existing = _find_existing_pack(root) if (update or force) and not project_id else None
    pid = existing[0] if existing else slugify_project_id(project_id or root.name)
    profile = profile_repo(root)

    pack_dir = existing[1] if existing else (root / ".agents" / pid)
    pack_existed = pack_dir.exists()
    existing_meta = _read_existing_meta(pack_dir) if pack_existed else {}
    prior_exts = [
        e.strip()
        for e in str((existing_meta.get("kit") or {}).get("enabled_extensions", "")).split(",")
        if e.strip()
    ]

    selected_packs = list(packs) if packs is not None else (profile["recommended_packs"] if auto else ["universal"])
    if extensions is not None:
        selected_exts = list(dict.fromkeys([*(prior_exts if (update and not force) else []), *extensions]))
    elif update and prior_exts:
        selected_exts = list(dict.fromkeys([*prior_exts, *(profile["recommended_extensions"] if auto else [])]))
    else:
        selected_exts = profile["recommended_extensions"] if auto else []

    # 1. Install or update Kit into .agents/kit
    kit_dir = root / ".agents/kit"
    _copy_kit_into(KIT_SELF_ROOT, kit_dir, mode=kit_mode, update=update or force)
    kit_version = (kit_dir / "VERSION").read_text(encoding="utf-8").strip()

    # 2. Install repo scripts (shim-safe)
    install_sh = kit_dir / "scripts/install_into_repo.sh"
    res = subprocess.run(
        ["bash", str(install_sh)],
        env={**os.environ, "INSTALL_ROOT": str(root)},
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(f"install_into_repo.sh 失败: {res.stderr or res.stdout}")

    # 3. Create or incrementally update project pack
    if pack_existed and not force and not update:
        raise FileExistsError(f"项目包已存在: {pack_dir}（传入 --update 增量更新或 --force 刷新配置）")
    generic_tpl = kit_dir / "templates/generic"
    if not pack_existed:
        shutil.copytree(generic_tpl, pack_dir, ignore=shutil.ignore_patterns(".DS_Store"))
    for subdir in ("skills", "agents", "hooks", "rules", "benchmarks/cases", "evolution/journal", "evolution/candidates"):
        (pack_dir / subdir).mkdir(parents=True, exist_ok=True)

    # Copy constitution, agents, selected skills, hooks, example benchmarks
    if not (pack_dir / "constitution.rules.json").is_file():
        const_data = json.loads((kit_dir / "constitution.rules.json.example").read_text(encoding="utf-8"))
        # JS/TS 项目默认将 example-no-console 限定在 src/**，避免误杀 scripts/ CLI 工具与 Markdown 文档
        if profile.get("stack") in {"TypeScript", "JavaScript"}:
            for rule in const_data.get("rules", []):
                if rule.get("id") == "example-no-console" and not rule.get("path_globs"):
                    rule["path_globs"] = ["src/**/*.ts", "src/**/*.tsx", "src/**/*.js", "src/**/*.jsx"]
        (pack_dir / "constitution.rules.json").write_text(
            json.dumps(const_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if (kit_dir / "agents").is_dir():
        shutil.copytree(kit_dir / "agents", pack_dir / "agents", dirs_exist_ok=True)

    selected_skills = _resolve_selected_skills(
        kit_dir,
        skills,
        selected_exts,
        existing_pack_dir=pack_dir if (pack_existed and update) else None,
    )
    for sk in selected_skills:
        src_sk = kit_dir / "skills" / sk
        if src_sk.is_dir():
            shutil.copytree(src_sk, pack_dir / "skills" / sk, dirs_exist_ok=True)
    if (kit_dir / "hooks").is_dir():
        shutil.copytree(kit_dir / "hooks", pack_dir / "hooks", dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))
    if (kit_dir / "benchmarks/cases").is_dir():
        shutil.copytree(kit_dir / "benchmarks/cases", pack_dir / "benchmarks/cases", dirs_exist_ok=True, ignore=shutil.ignore_patterns(".DS_Store"))

    # Install selected preset packs (templates/packs/<name>); in update-only mode only add packs if explicitly passed or missing rules
    installed_packs: list[str] = []
    apply_packs = (not update) or (packs is not None) or (not pack_existed)
    for pack_name in selected_packs:
        pdir = kit_dir / "templates/packs" / pack_name
        if not pdir.is_dir():
            continue
        if apply_packs and (pdir / "rules").is_dir():
            for rfile in sorted((pdir / "rules").glob("*.md")):
                shutil.copy2(rfile, pack_dir / "rules" / rfile.name)
        pit_tpl = pdir / "pitfalls.template.md"
        if pit_tpl.is_file() and not (pack_dir / "evolution/pitfalls.md").is_file():
            shutil.copy2(pit_tpl, pack_dir / "evolution/pitfalls.md")
        installed_packs.append(pack_name)

    # Validate extensions exist & sync extension/pack scripts
    valid_exts = [e for e in selected_exts if (kit_dir / "extensions" / e).is_dir()]
    installed_scripts = _install_extension_and_pack_scripts(kit_dir, root, valid_exts, selected_skills, installed_packs)

    # Render project.meta.yaml (preserve user customizations in --update mode, only sync version & enabled_extensions)
    meta_example = pack_dir / "project.meta.yaml.example"
    meta_file = pack_dir / "project.meta.yaml"
    if (not update) or force or (not meta_file.is_file()):
        tpl_text = (generic_tpl / "project.meta.yaml.example").read_text(encoding="utf-8")
        rendered_meta = _render_project_meta(tpl_text, pid, kit_version, profile, valid_exts)
        meta_file.write_text(rendered_meta, encoding="utf-8")
    elif update and meta_file.is_file():
        _merge_project_meta_update(meta_file, kit_version, valid_exts)
    if meta_example.is_file():
        meta_example.unlink()

    # Replace <project-id> in checklist/README
    for fname in ("PROJECT-CHECKLIST.md", "README.md"):
        fpath = pack_dir / fname
        if fpath.is_file():
            fpath.write_text(fpath.read_text(encoding="utf-8").replace("<project-id>", pid), encoding="utf-8")

    # Ensure CODEOWNERS exists
    codeowners = root / ".github/CODEOWNERS"
    if not codeowners.is_file() and (generic_tpl / "CODEOWNERS.example").is_file():
        codeowners.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(generic_tpl / "CODEOWNERS.example", codeowners)

    # Write repo-profile.json and rule-tiers.json
    (pack_dir / "repo-profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    sync_rule_tiers(pack_dir)

    # 4. Render / sync thin-shell AGENTS.md
    sync_agents_md_tables(root, pack_dir, profile, pid)

    # 5. Compile four-runtime adapters
    adapter_summary = ADAPTER_COMPILER.compile_adapters(root, pack_dir)

    # 6. Run self-checks
    doctor_errors = DOCTOR.validate(root)
    contract_errors = CONTRACT_GATE.validate(root)
    tb_report = TOKEN_GATE.evaluate(root, pack=pack_dir, budget_cfg={"enforce": "true"}, check_kit_skills=False)
    all_errors = doctor_errors + contract_errors + tb_report.get("errors", [])

    return {
        "project_id": pid,
        "pack_rel": f".agents/{pid}",
        "kit_version": kit_version,
        "installed_packs": installed_packs,
        "installed_skills": selected_skills,
        "installed_scripts": installed_scripts,
        "enabled_extensions": valid_exts,
        "profile": profile,
        "adapters": adapter_summary,
        "checks": {
            "doctor_errors": doctor_errors,
            "contract_errors": contract_errors,
            "token_budget_errors": tb_report.get("errors", []),
            "passed": len(all_errors) == 0,
        },
        "errors": all_errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="一键探测仓库画像并初始化或增量更新 Agent Workflow Kit 项目包与四端适配层")
    parser.add_argument("--root", default=".", help="目标仓库根目录")
    parser.add_argument("--id", dest="project_id", default=None, help="项目包 ID（默认取目录名）")
    parser.add_argument("--auto", action="store_true", help="自动按仓库画像推荐规则包与扩展")
    parser.add_argument("--packs", default=None, help="逗号分隔规则预设包，如 universal,frontend-ts")
    parser.add_argument("--ext", default=None, help="逗号分隔启用扩展，如 patrol,ui-parity,web-handoff")
    parser.add_argument("--skills", default=None, help="逗号分隔通用 Skill（如 all / core / git-commit-pro,arch-de-entropy,ui-parity,web-handoff）")
    parser.add_argument("--mode", choices=("copy", "symlink"), default="copy", help="安装 .agents/kit 方式")
    parser.add_argument("--force", action="store_true", help="项目包已存在时强制刷新配置")
    parser.add_argument("--update", action="store_true", help="安全增量更新已有项目包（保留既有业务规则、自定义 Skill 与宪法）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    packs = [p.strip() for p in args.packs.split(",") if p.strip()] if args.packs is not None else None
    exts = [e.strip() for e in args.ext.split(",") if e.strip()] if args.ext is not None else None
    skills = [s.strip() for s in args.skills.split(",") if s.strip()] if args.skills is not None else None

    try:
        result = bootstrap_repo(
            root=Path(args.root),
            project_id=args.project_id,
            packs=packs,
            extensions=exts,
            skills=skills,
            kit_mode=args.mode,
            auto=args.auto or (packs is None),
            force=args.force,
            update=args.update,
        )
    except (FileExistsError, RuntimeError, OSError, ValueError) as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_FAILED", "一键初始化失败", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1

    if not result["checks"]["passed"]:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_CHECK_FAILED", "初始化完成但自检未通过", result),
            json_mode=args.json,
        )
        return 1

    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_BOOTSTRAP_OK", f"项目 {result['project_id']} 一键初始化与四端适配通过", result),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
