#!/usr/bin/env python3
"""One-command repository profiler & Agent Harness Kit bootstrapper.

Usage:
  python3 core/cli/bootstrap.py --root /path/to/repo --auto
  python3 core/cli/bootstrap.py --root . --id my-app --packs universal,frontend-ts --ext patrol
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


KIT_SELF_ROOT = Path(__file__).resolve().parents[2]
RULES_ANCHOR_START = "<!-- KIT:RULES_TABLE:START -->"
RULES_ANCHOR_END = "<!-- KIT:RULES_TABLE:END -->"
SKILLS_ANCHOR_START = "<!-- KIT:SKILLS_TABLE:START -->"
SKILLS_ANCHOR_END = "<!-- KIT:SKILLS_TABLE:END -->"
INSTALL_MANIFEST_NAME = ".kit-install-manifest.json"
PATROL_HOOK_START = "# KIT-PATROL-HOOK:START"
PATROL_HOOK_END = "# KIT-PATROL-HOOK:END"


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


HOTSPOT_IGNORED_PREFIXES = (".agents", ".cursor", ".claude", ".github", "doc", "docs", "logs", "tmp")
HOTSPOT_IGNORED_FILES = {"package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb", "poetry.lock", "uv.lock"}
FRONTEND_UI_FRAMEWORKS = ("react", "vue", "next", "vite", "svelte", "angular", "nuxt", "astro", "tailwindcss", "three")


def _is_noise_hotspot_path(fpath: str) -> bool:
    p = Path(fpath)
    if not p.parts:
        return True
    if p.parts[0] in HOTSPOT_IGNORED_PREFIXES:
        return True
    lower_name = p.name.lower()
    if lower_name in HOTSPOT_IGNORED_FILES or lower_name.endswith((".md", ".mdx", ".lock", ".txt")):
        return True
    return False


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
        elif (root / "bun.lock").is_file() or (root / "bun.lockb").is_file():
            pkg_manager = "bun"
        else:
            pkg_manager = "npm"
        try:
            pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pkg = {}
        scripts = pkg.get("scripts") or {}
        deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
        dependencies = sorted(deps.keys())
        for fw in (
            "react",
            "vue",
            "next",
            "vite",
            "svelte",
            "angular",
            "nuxt",
            "astro",
            "three",
            "vitest",
            "jest",
            "tailwindcss",
            "zustand",
            "playwright",
            "electron",
            "express",
            "fastify",
        ):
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
        # 仅在检测到前端 UI 框架时推荐 frontend-ts，避免误将纯 Node CLI / 后端项目归类为前端 Vite
        if any(fw in frameworks for fw in FRONTEND_UI_FRAMEWORKS):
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
        if (root / "uv.lock").is_file():
            pkg_manager = "uv"
        elif (root / "poetry.lock").is_file():
            pkg_manager = "poetry"
        else:
            pkg_manager = "python3"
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
    elif (root / "Cargo.toml").is_file():
        stack = "Rust"
        pkg_manager = "cargo"
        file_glob = "*.rs"
        code_graph_glob = "src/**/*.rs"
        analyze_cmd = "cargo test"
        frameworks.append("rust")
        commands = {"test": "cargo test", "check": "cargo check"}
    elif (root / "build.gradle").is_file() or (root / "build.gradle.kts").is_file():
        stack = "JVM"
        pkg_manager = "./gradlew" if (root / "gradlew").is_file() else "gradle"
        file_glob = "*.{kt,java}"
        code_graph_glob = "**/*.{kt,java}"
        analyze_cmd = f"{pkg_manager} test"
        frameworks.append("gradle")
        if (root / "build.gradle.kts").is_file() or any(root.glob("**/src/**/*.kt")):
            frameworks.append("kotlin")
        commands = {"test": f"{pkg_manager} test"}
    elif (root / "pom.xml").is_file():
        stack = "JVM"
        pkg_manager = "./mvnw" if (root / "mvnw").is_file() else "mvn"
        file_glob = "*.java"
        code_graph_glob = "src/**/*.java"
        analyze_cmd = f"{pkg_manager} test"
        frameworks.append("maven")
        commands = {"test": f"{pkg_manager} test"}

    top_dirs = sorted(
        p.name
        for p in root.iterdir()
        if p.is_dir() and not p.name.startswith(".") and p.name not in {"node_modules", "dist", "build", "__pycache__", ".venv", "venv"}
    )

    fix_commits = _detect_git_fixes(root)
    hotspot_counter: Counter[str] = Counter()
    for item in fix_commits:
        for fpath in item["files"]:
            if _is_noise_hotspot_path(fpath):
                continue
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
    # 限定替换 kit: 节下的 version 字段（注意 [^\n]* 只替换当前行，避免 DOTALL 吞掉后续段落）
    text = re.sub(
        r'(?m)(^kit:\s*\n(?:^[ \t].*\n)*?^[ \t]+version:\s*)[^\n]*',
        rf'\g<1>"{kit_version}"',
        text,
        count=1,
    )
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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_resolver_module():
    return _load(
        "kit_resolve_pack_bootstrap",
        Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
    )


def _discover_packs(root: Path) -> list[tuple[str, Path]]:
    """使用 resolve_pack.find_meta_files 显式列出所有项目包，区分 0 / 1 / >1 场景。"""
    resolver = _load_resolver_module()
    metas = resolver.find_meta_files(root)
    return [(meta.parent.name, meta.parent) for meta in metas]


def _find_existing_pack(root: Path) -> tuple[str, Path] | None:
    packs = _discover_packs(root)
    if len(packs) == 1:
        return packs[0]
    return None


def _load_manifest(pack_dir: Path) -> dict[str, Any]:
    path = pack_dir / INSTALL_MANIFEST_NAME
    if not path.is_file():
        return {"schema_version": "1", "created_files": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("created_files"), dict):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return {"schema_version": "1", "created_files": {}}


def _save_manifest(pack_dir: Path, manifest: dict[str, Any]) -> None:
    path = pack_dir / INSTALL_MANIFEST_NAME
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _symlink_points_into_pack(link: Path, pack_dir: Path) -> bool:
    """将软链目标相对其父目录归约后判断是否位于 pack_dir 之下（兼容 <pid>/skills、../.agents/<pid>/* 与 macOS /var 软链）。"""
    if not link.is_symlink():
        return False
    raw_target = os.readlink(link)
    normalized = Path(os.path.normpath(os.path.join(str(link.parent), raw_target)))
    pack_resolved = pack_dir.resolve()
    for candidate in (normalized,):
        for base in (pack_resolved, pack_dir):
            try:
                candidate.relative_to(base)
                return True
            except ValueError:
                pass
    try:
        resolved = link.resolve(strict=True)
        resolved.relative_to(pack_resolved)
        return True
    except (FileNotFoundError, OSError, ValueError):
        return False


def _is_kit_generated_file(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    try:
        # 编译产物开头为 YAML frontmatter，kit-generated-from 标记位于 frontmatter 结束之后，检查前 30 行即可覆盖多行 frontmatter
        head = "\n".join(path.read_text(encoding="utf-8", errors="ignore").splitlines()[:30])
    except OSError:
        return False
    return ADAPTER_COMPILER.GENERATED_PREFIX in head


def _is_submodule_kit(root: Path, kit_dir: Path) -> bool:
    if (kit_dir / ".git").exists():
        return True
    gitmodules = root / ".gitmodules"
    if gitmodules.is_file():
        try:
            text = gitmodules.read_text(encoding="utf-8", errors="ignore")
            if ".agents/kit" in text:
                return True
        except OSError:
            pass
    return False


def _kit_managed_script_relpaths(kit_dir: Path) -> list[str]:
    """枚举由 Kit 安装到宿主仓库 scripts/ 下的白名单文件路径（严禁整目录删除）。"""
    rels: list[str] = []
    ai_config_src = kit_dir / "scripts/ai-config"
    if ai_config_src.is_dir():
        for src in sorted(ai_config_src.rglob("*")):
            if not src.is_file() or src.name == ".DS_Store":
                continue
            if src.name == "resolve_pack.shim.py":
                rels.append("scripts/ai-config/resolve_pack.py")
                continue
            if src.name == "resolve_pack.py":
                continue
            rels.append(f"scripts/ai-config/{src.relative_to(ai_config_src).as_posix()}")

    ai_gates_src = kit_dir / "scripts/ai-gates"
    if ai_gates_src.is_dir():
        for src in sorted(ai_gates_src.rglob("*")):
            if not src.is_file() or src.name == ".DS_Store" or src.name.endswith(".template.yml"):
                continue
            if "__pycache__" in src.parts or src.suffix == ".pyc":
                continue
            rels.append(f"scripts/ai-gates/{src.relative_to(ai_gates_src).as_posix()}")

    for ext_dir, dest_prefix in (
        (kit_dir / "extensions/ui-parity/scripts", "scripts/parity"),
        (kit_dir / "extensions/web-handoff/scripts", "scripts/handoff"),
    ):
        if ext_dir.is_dir():
            for src in sorted(ext_dir.rglob("*")):
                if src.is_file() and src.name != ".DS_Store":
                    rels.append(f"{dest_prefix}/{src.relative_to(ext_dir).as_posix()}")

    return sorted(set(rels))


def _remove_pyc_for(py_path: Path, dry_run: bool) -> None:
    pycache = py_path.parent / "__pycache__"
    if not pycache.is_dir():
        return
    stem = py_path.stem
    for pyc in pycache.glob(f"{stem}.*.pyc"):
        if not dry_run:
            try:
                pyc.unlink()
            except OSError:
                pass
    if not dry_run:
        remaining = [p for p in pycache.iterdir() if p.name != ".DS_Store"]
        if not remaining:
            for ds in pycache.glob(".DS_Store"):
                ds.unlink(missing_ok=True)
            try:
                pycache.rmdir()
            except OSError:
                pass


def _prune_empty_dirs(root: Path, candidates: list[Path], dry_run: bool) -> list[str]:
    """自底向上仅清理已清空的空目录（忽略 .DS_Store，非空绝不碰）。"""
    pruned: list[str] = []
    resolved_root = root.resolve()
    ordered = sorted(set(candidates), key=lambda p: len(p.parts), reverse=True)
    for d in ordered:
        try:
            rel = d.resolve().relative_to(resolved_root)
        except ValueError:
            continue
        if not rel.parts or not d.is_dir() or d.is_symlink():
            continue
        # 若目录内只剩空 __pycache__ 也先收口
        pycache = d / "__pycache__"
        if pycache.is_dir() and not [p for p in pycache.iterdir() if p.name != ".DS_Store"]:
            if not dry_run:
                for ds in pycache.glob(".DS_Store"):
                    ds.unlink(missing_ok=True)
                try:
                    pycache.rmdir()
                except OSError:
                    pass
        entries = [p for p in d.iterdir() if p.name != ".DS_Store"]
        if not entries:
            pruned.append(rel.as_posix())
            if not dry_run:
                for ds in d.glob(".DS_Store"):
                    ds.unlink(missing_ok=True)
                try:
                    d.rmdir()
                except OSError:
                    pass
    return pruned


def build_rules_and_skills_tables(root: Path, pack: Path) -> tuple[str, str]:
    """Generate markdown tables for AGENTS.md SSOT routing."""
    pack_rel = pack.relative_to(root).as_posix()
    rule_lines = [
        RULES_ANCHOR_START,
        "| Rule File | Trigger | Tier | Description |",
        "| :--- | :--- | :--- | :--- |",
    ]
    rules_dir = pack / "rules"
    if rules_dir.is_dir():
        for md in sorted(rules_dir.glob("*.md")):
            if md.name == "README.md":
                continue
            meta, _ = ADAPTER_COMPILER.parse_rule_source(md.read_text(encoding="utf-8"))
            norm = ADAPTER_COMPILER.normalize_rule_meta(meta or {})
            desc = " ".join((norm["description"] or md.stem).splitlines()).replace("|", "\\|").strip()
            rule_lines.append(
                f"| [{md.name}]({pack_rel}/rules/{md.name}) | `{norm['scope']}` | `{norm['tier']}` | {desc} |"
            )
    rule_lines.append(RULES_ANCHOR_END)

    skill_lines = [
        SKILLS_ANCHOR_START,
        "| Skill | Path | Purpose |",
        "| :--- | :--- | :--- |",
    ]
    skills_dir = pack / "skills"
    if skills_dir.is_dir():
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            sname = skill_md.parent.name
            if sname.startswith("_"):
                continue
            meta, _ = ADAPTER_COMPILER.parse_rule_source(skill_md.read_text(encoding="utf-8"))
            desc = " ".join(str((meta or {}).get("description") or sname).splitlines()).strip()
            if len(desc) > 90:
                desc = desc[:87] + "..."
            desc = desc.replace("|", "\\|")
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
            text = text.rstrip() + "\n\n## Rules Index\n\n" + rules_block + "\n"
        if SKILLS_ANCHOR_START in text and SKILLS_ANCHOR_END in text:
            text = re.sub(
                re.escape(SKILLS_ANCHOR_START) + r"[\s\S]*?" + re.escape(SKILLS_ANCHOR_END),
                skills_block,
                text,
                count=1,
            )
        else:
            text = text.rstrip() + "\n\n## Skill Routing\n\n" + skills_block + "\n"
        agents_md.write_text(text.rstrip() + "\n", encoding="utf-8")
        return

    cmds = profile.get("commands") or {}
    cmd_str = " | ".join(f"`{v}`" for v in cmds.values()) or "`configure per repo`"
    fws = ", ".join(profile.get("frameworks") or []) or profile.get("stack", "generic")
    ports = ", ".join(profile.get("dev_ports") or []) or "none"
    content = f"""# {project_id} Agent Harness (AGENTS.md)

Single-source routing index shared by **Cursor, Claude Code, Codex, and Antigravity**. Keep this file concise (details live in `.agents/{project_id}/`).

## 1. Project Summary

- **Project Pack (SSOT)**: `.agents/{project_id}/` (compiled to IDE adapters via `adapter_compile.py` — do not hand-edit adapters)
- **Universal Kit**: `.agents/kit/`
- **Tech Stack**: {profile.get("stack", "generic")} ({fws})
- **Commands**: {cmd_str}
- **Local Dev Ports**: {ports}

## 2. Rules Index (Always-On & On-Demand)

{rules_block}

## 3. Skill Routing (Lazy-Loaded)

{skills_block}

## 4. Gates & Maintenance

- Contract & budget checks: `python3 .agents/kit/core/cli/contract_gate.py --root .` / `python3 .agents/kit/core/cli/token_budget_gate.py --root .`
- Gap scanner: `python3 .agents/kit/core/cli/supplement.py scan --root .`
- Recompile IDE adapters: `./scripts/ai-config/link_adapters.sh`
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


def _unique_legacy_path(dest_dir: Path, stem: str, suffix: str) -> Path:
    """生成不冲突的 legacy-* 备份路径，避免二次重名静默覆写前一条已迁移资产。"""
    cand = dest_dir / f"legacy-{stem}{suffix}"
    idx = 2
    while cand.exists() or cand.is_symlink():
        cand = dest_dir / f"legacy-{stem}-{idx}{suffix}"
        idx += 1
    return cand


def _detect_existing_migratable_assets(root: Path) -> list[str]:
    """只读探测宿主仓已有但尚未纳入 .agents/<id>/ 的规则、Skill、Agent 与手写 CLAUDE.md（安装时自动无损迁移）。"""
    found: list[str] = []
    claude_md = root / "CLAUDE.md"
    agents_md = root / "AGENTS.md"
    if agents_md.is_symlink():
        try:
            resolved_a = agents_md.resolve(strict=True)
            if claude_md.is_file() and not claude_md.is_symlink() and resolved_a == claude_md.resolve():
                found.append("AGENTS.md (symlink -> CLAUDE.md; will materialize AGENTS.md and import @AGENTS.md in CLAUDE.md)")
            elif resolved_a.is_file():
                found.append("AGENTS.md (symlink; will materialize real file to protect symlink target)")
        except (FileNotFoundError, OSError):
            found.append("AGENTS.md (broken symlink; will replace)")
    if claude_md.is_symlink():
        try:
            resolved_c = claude_md.resolve(strict=True)
            if agents_md.is_file() and resolved_c == agents_md.resolve():
                found.append("CLAUDE.md (symlink -> AGENTS.md; will replace symlink with '@AGENTS.md' import)")
            elif resolved_c.is_file() and resolved_c.read_text(encoding="utf-8", errors="ignore").strip() != "@AGENTS.md":
                target_desc = "AGENTS.md (merged as SSOT)" if not agents_md.is_file() else ".agents/<id>/CLAUDE.legacy.md (backup)"
                found.append(f"CLAUDE.md (symlink) -> {target_desc}")
        except (FileNotFoundError, OSError):
            found.append("CLAUDE.md (broken symlink; will replace with '@AGENTS.md')")
    elif claude_md.is_file():
        if claude_md.read_text(encoding="utf-8", errors="ignore").strip() != "@AGENTS.md":
            target_desc = "AGENTS.md (merged as SSOT)" if not agents_md.is_file() else ".agents/<id>/CLAUDE.legacy.md (backup)"
            found.append(f"CLAUDE.md -> {target_desc}")
    for rel_dir in (".cursor/rules", ".agents/rules"):
        d = root / rel_dir
        if d.is_dir() and not d.is_symlink():
            for child in sorted(d.iterdir()):
                if child.name in {".DS_Store", "README.md"} or child.suffix.lower() not in {".md", ".mdc"}:
                    continue
                if child.is_file() and not child.is_symlink() and not _is_kit_generated_file(child):
                    found.append(f"{rel_dir}/{child.name} -> .agents/<id>/rules/{child.stem}.md")
    for rel_dir, dest_sub in (
        (".cursor/skills", "skills"),
        (".claude/skills", "skills"),
        (".agents/skills", "skills"),
        (".cursor/agents", "agents"),
        (".claude/agents", "agents"),
    ):
        d = root / rel_dir
        if d.is_dir() and not d.is_symlink():
            items = [p.name for p in sorted(d.iterdir()) if p.name != ".DS_Store"]
            if items:
                found.append(f"{rel_dir}/ ({len(items)} item(s)) -> .agents/<id>/{dest_sub}/")
    return found


def _normalize_migrated_rule_text(raw_text: str, orig_rel: str) -> str:
    """确保迁移自 .cursor/rules/*.mdc 或 .agents/rules/*.md 的既有规则具备合法单行 YAML frontmatter 与非空 description。"""
    meta, body = ADAPTER_COMPILER.parse_rule_source(raw_text)
    if meta is None:
        return (
            "---\n"
            "scope: on_demand\n"
            f"description: {ADAPTER_COMPILER._yaml_scalar(f'Migrated from {orig_rel}')}\n"
            "tier: evolvable\n"
            "---\n\n"
            f"{raw_text.lstrip()}"
        )
    norm = ADAPTER_COMPILER.normalize_rule_meta(meta)
    flat_desc = " ".join((norm["description"] or f"Migrated from {orig_rel}").splitlines()).strip()
    header = [
        "---",
        f"scope: {norm['scope']}",
        f"description: {ADAPTER_COMPILER._yaml_scalar(flat_desc)}",
    ]
    if norm["globs"]:
        header.append(f"globs: {json.dumps(norm['globs'], ensure_ascii=False)}")
    header.append(f"tier: {norm['tier']}")
    header.append("---")
    return "\n".join(header) + "\n\n" + body.lstrip("\n")


def _migrate_existing_repo_assets(root: Path, pack_dir: Path, pid: str) -> tuple[list[str], list[str], bool]:
    """在编译四端薄壳之前，安全无损迁入宿主仓原有规则、Skill、Agent 与自定义 CLAUDE.md，返回 (migrated, exempt_skills, claude_migrated_to_agents)。"""
    migrated: list[str] = []
    exempt_skills: list[str] = []
    claude_migrated_to_agents = False

    # 1. 迁移既有手写 .cursor/rules/*.{md,mdc} 与 .agents/rules/*.{md,mdc}（跳过目录本身为软链，防止误删真源）
    rules_dest = pack_dir / "rules"
    rules_dest.mkdir(parents=True, exist_ok=True)
    for rel_dir in (".cursor/rules", ".agents/rules"):
        d = root / rel_dir
        if not d.is_dir() or d.is_symlink():
            continue
        for child in sorted(d.iterdir()):
            if child.name in {".DS_Store", "README.md"} or child.suffix.lower() not in {".md", ".mdc"}:
                continue
            if not child.is_file() or child.is_symlink() or _is_kit_generated_file(child):
                continue
            dest_path = rules_dest / f"{child.stem}.md"
            if dest_path.exists() or dest_path.is_symlink():
                dest_path = _unique_legacy_path(rules_dest, child.stem, ".md")
            raw_text = child.read_text(encoding="utf-8", errors="ignore")
            dest_path.write_text(_normalize_migrated_rule_text(raw_text, f"{rel_dir}/{child.name}"), encoding="utf-8")
            child.unlink()
            migrated.append(f"{rel_dir}/{child.name} -> .agents/{pid}/rules/{dest_path.name}")

    # 2. 迁移真实目录 .cursor/skills, .claude/skills, .agents/skills, .cursor/agents, .claude/agents（同名不同内容按 legacy-* 备份，绝不静默丢弃！）
    for rel_dir, dest_sub in (
        (".cursor/skills", "skills"),
        (".claude/skills", "skills"),
        (".agents/skills", "skills"),
        (".cursor/agents", "agents"),
        (".claude/agents", "agents"),
    ):
        src_dir = root / rel_dir
        if not src_dir.is_dir() or src_dir.is_symlink():
            continue
        dest_root = pack_dir / dest_sub
        dest_root.mkdir(parents=True, exist_ok=True)
        for item in sorted(src_dir.iterdir()):
            if item.name == ".DS_Store":
                continue
            dest_item = dest_root / item.name
            try:
                if dest_item.exists() and item.resolve() == dest_item.resolve():
                    continue
            except OSError:
                pass
            if item.is_dir():
                if dest_item.exists() and not dest_item.is_dir():
                    dest_item = _unique_legacy_path(dest_root, item.name, "")
                    shutil.copytree(item, dest_item, ignore=shutil.ignore_patterns(".DS_Store"))
                    migrated.append(f"{rel_dir}/{item.name}/ -> .agents/{pid}/{dest_sub}/{dest_item.name}/")
                elif not dest_item.exists():
                    shutil.copytree(item, dest_item, ignore=shutil.ignore_patterns(".DS_Store"))
                    migrated.append(f"{rel_dir}/{item.name}/ -> .agents/{pid}/{dest_sub}/{dest_item.name}/")
                else:
                    # 若目标同名目录已存在（例如与 Kit 内置 skill 同名），备份为 legacy-<name> 避免覆盖用户或 Kit 任一方
                    dest_item = _unique_legacy_path(dest_root, item.name, "")
                    shutil.copytree(item, dest_item, ignore=shutil.ignore_patterns(".DS_Store"))
                    migrated.append(f"{rel_dir}/{item.name}/ -> .agents/{pid}/{dest_sub}/{dest_item.name}/ (renamed to preserve both)")
                skill_md = dest_item / "SKILL.md"
                if dest_sub == "skills" and skill_md.is_file() and skill_md.stat().st_size > 4096:
                    exempt_skills.append(dest_item.name)
            elif item.is_file():
                if not dest_item.exists():
                    shutil.copy2(item, dest_item)
                    migrated.append(f"{rel_dir}/{item.name} -> .agents/{pid}/{dest_sub}/{item.name}")
                elif dest_item.is_file() and _sha256_file(item) == _sha256_file(dest_item):
                    continue
                else:
                    backup_path = _unique_legacy_path(dest_root, item.stem, item.suffix)
                    shutil.copy2(item, backup_path)
                    migrated.append(f"{rel_dir}/{item.name} -> .agents/{pid}/{dest_sub}/{backup_path.name} (preserved alongside Kit file)")

    # 3. 无损迁移自定义 CLAUDE.md 与软链 AGENTS.md（含双向软链 AGENTS.md -> CLAUDE.md 与 CLAUDE.md -> AGENTS.md 安全拆链防自引用！）
    claude_md = root / "CLAUDE.md"
    agents_md = root / "AGENTS.md"
    skip_claude_migration = False
    if agents_md.is_symlink():
        try:
            resolved_a = agents_md.resolve(strict=True)
        except (FileNotFoundError, OSError):
            resolved_a = None
        if resolved_a is not None and claude_md.is_file() and not claude_md.is_symlink() and resolved_a == claude_md.resolve():
            orig_text = resolved_a.read_text(encoding="utf-8", errors="ignore")
            agents_md.unlink()
            if orig_text.strip() != "@AGENTS.md":
                agents_md.write_text(orig_text.rstrip() + "\n", encoding="utf-8")
                claude_migrated_to_agents = True
                migrated.append("AGENTS.md (symlink -> CLAUDE.md; materialized AGENTS.md as SSOT; CLAUDE.md now imports @AGENTS.md)")
            skip_claude_migration = True
        elif resolved_a is not None and resolved_a.is_file():
            orig_text = resolved_a.read_text(encoding="utf-8", errors="ignore")
            agents_md.unlink()
            agents_md.write_text(orig_text.rstrip() + "\n", encoding="utf-8")
            migrated.append("AGENTS.md (symlink; materialized real file before appending Kit routing tables)")
        else:
            agents_md.unlink()

    if skip_claude_migration:
        pass
    elif claude_md.is_symlink():
        try:
            resolved_c = claude_md.resolve(strict=True)
        except (FileNotFoundError, OSError):
            resolved_c = None
        if resolved_c is not None and agents_md.is_file() and resolved_c == agents_md.resolve():
            claude_md.unlink()
            migrated.append("CLAUDE.md (symlink -> AGENTS.md; unlinked safely before writing '@AGENTS.md')")
        elif resolved_c is not None and resolved_c.is_file():
            claude_text = resolved_c.read_text(encoding="utf-8", errors="ignore")
            claude_md.unlink()
            if claude_text.strip() != "@AGENTS.md":
                if not agents_md.is_file():
                    agents_md.write_text(claude_text.rstrip() + "\n", encoding="utf-8")
                    claude_migrated_to_agents = True
                    migrated.append("CLAUDE.md (symlink) -> AGENTS.md (preserved as SSOT; CLAUDE.md now imports @AGENTS.md)")
                else:
                    backup = pack_dir / "CLAUDE.legacy.md"
                    if not backup.exists():
                        backup.write_text(claude_text, encoding="utf-8")
                    migrated.append(f"CLAUDE.md (symlink) -> .agents/{pid}/CLAUDE.legacy.md (backed up before writing @AGENTS.md)")
        else:
            claude_md.unlink()
    elif claude_md.is_file():
        claude_text = claude_md.read_text(encoding="utf-8", errors="ignore")
        if claude_text.strip() != "@AGENTS.md":
            if not agents_md.is_file():
                agents_md.write_text(claude_text.rstrip() + "\n", encoding="utf-8")
                claude_migrated_to_agents = True
                migrated.append("CLAUDE.md -> AGENTS.md (preserved as SSOT; CLAUDE.md now imports @AGENTS.md)")
            else:
                backup = pack_dir / "CLAUDE.legacy.md"
                if not backup.exists():
                    backup.write_text(claude_text, encoding="utf-8")
                migrated.append(f"CLAUDE.md -> .agents/{pid}/CLAUDE.legacy.md (backed up before writing @AGENTS.md)")

    return migrated, sorted(set(exempt_skills)), claude_migrated_to_agents


def _update_token_budget_in_meta(
    meta_file: Path,
    agents_max_bytes: int | None = None,
    exempt_skills: list[str] | None = None,
) -> None:
    """在 project.meta.yaml 的 token_budget 节写入棘轮水位线或存量豁免列表（兼容旧版无 token_budget 节及带引号数字）。"""
    if not meta_file.is_file():
        return
    text = meta_file.read_text(encoding="utf-8")
    if not re.search(r"(?m)^token_budget:\s*$", text):
        text = text.rstrip() + "\n\ntoken_budget:\n  enforce: true\n"
    if agents_max_bytes is not None:
        if re.search(r'(?m)^[ \t]+agents_max_bytes:\s*["\']?\d+["\']?', text):
            text = re.sub(
                r'(?m)(^[ \t]+agents_max_bytes:\s*)["\']?\d+["\']?',
                rf"\g<1>{agents_max_bytes}",
                text,
                count=1,
            )
        else:
            text = re.sub(
                r"(?m)(^token_budget:\s*\n)",
                rf"\g<1>  agents_max_bytes: {agents_max_bytes}\n",
                text,
                count=1,
            )
    if exempt_skills:
        ex_val = ",".join(sorted(set(exempt_skills)))
        if re.search(r"(?m)^[ \t]+exempt_skills:\s*[^\n]*", text):
            text = re.sub(
                r"(?m)(^[ \t]+exempt_skills:\s*)[^\n]*",
                rf'\g<1>"{ex_val}"',
                text,
                count=1,
            )
        else:
            text = re.sub(
                r"(?m)(^token_budget:\s*\n)",
                rf'\g<1>  exempt_skills: "{ex_val}"\n',
                text,
                count=1,
            )
    meta_file.write_text(text, encoding="utf-8")


def _collect_overwrite_warnings(root: Path, pack_dir: Path, selected_packs: list[str] | None = None) -> list[str]:
    """只读检测可能与宿主仓既有非 Kit 文件冲突的路径，在 --dry-run 中提前告警。"""
    warnings: list[str] = []
    claude_md = root / "CLAUDE.md"
    if claude_md.is_file() and claude_md.read_text(encoding="utf-8", errors="ignore").strip() != "@AGENTS.md":
        warnings.append("CLAUDE.md exists with custom content (will be preserved/migrated before writing '@AGENTS.md')")

    for rel_dir in (".cursor/rules", ".agents/rules", ".cursor/hooks"):
        target_dir = root / rel_dir
        if target_dir.is_dir():
            for child in sorted(target_dir.iterdir()):
                if child.name == ".DS_Store":
                    continue
                if not child.is_symlink() and not _is_kit_generated_file(child):
                    action_hint = "will be migrated into .agents/<id>/rules/" if rel_dir != ".cursor/hooks" else "will be preserved alongside Kit hooks"
                    warnings.append(f"{rel_dir}/{child.name} is hand-authored ({action_hint})")

    for rel_link in (".cursor/skills", ".cursor/agents", ".claude/skills", ".claude/agents", ".agents/skills"):
        target = root / rel_link
        if target.exists() and not target.is_symlink():
            warnings.append(f"{rel_link} is a real directory (items will be migrated into .agents/<id>/ before symlinking)")

    if selected_packs and "frontend-ts" in selected_packs:
        dev_wt = root / "scripts/dev_worktree.sh"
        tpl_wt = KIT_SELF_ROOT / "templates/packs/frontend-ts/scripts/dev_worktree.sh"
        if dev_wt.is_file() and tpl_wt.is_file() and _sha256_file(dev_wt) != _sha256_file(tpl_wt):
            warnings.append("scripts/dev_worktree.sh exists with custom content and will be overwritten by frontend-ts pack")

    return warnings


def _resolve_target_pack_or_raise(
    root: Path,
    project_id: str | None,
    update: bool,
    force: bool,
) -> tuple[str, Path, bool]:
    """前置统一校验项目包冲突（确保 --dry-run 与真实 bootstrap 100% 同构，防止意外制造双包残局）。"""
    discovered = _discover_packs(root)
    if len(discovered) > 1 and not project_id:
        ids = ", ".join(p[0] for p in discovered)
        raise FileExistsError(f"Multiple project packs found ({ids}); pass --id <project-id> explicitly")

    discovered_map = dict(discovered)
    existing: tuple[str, Path] | None = None
    if project_id:
        pid_req = slugify_project_id(project_id)
        if pid_req in discovered_map:
            existing = (pid_req, discovered_map[pid_req])
        elif discovered:
            ids = ", ".join(p[0] for p in discovered)
            raise FileExistsError(
                f"Repository already has project pack ({ids}); refusing to create a second pack '{pid_req}' "
                f"(use --id {discovered[0][0]} --update to update the existing pack)"
            )
        else:
            cand_pack = root / ".agents" / pid_req
            if cand_pack.exists():
                existing = (pid_req, cand_pack)
    elif len(discovered) == 1:
        existing = discovered[0]

    pid = existing[0] if existing else slugify_project_id(project_id or root.name)
    pack_dir = existing[1] if existing else (root / ".agents" / pid)
    pack_existed = pack_dir.exists()
    if pack_existed and not force and not update:
        raise FileExistsError(
            f"Project pack already exists: {pack_dir} (pass --update for safe incremental sync or --force to refresh)"
        )
    return pid, pack_dir, pack_existed


def plan_bootstrap_repo(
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
    """只读推演安装或增量更新计划（绝不建目录、绝不写任何字节）。"""
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {root}")

    pid, pack_dir, pack_existed = _resolve_target_pack_or_raise(root, project_id, update=update, force=force)

    profile = profile_repo(root)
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

    valid_exts = [e for e in selected_exts if (KIT_SELF_ROOT / "extensions" / e).is_dir()]
    selected_skills = _resolve_selected_skills(
        KIT_SELF_ROOT,
        skills,
        valid_exts,
        existing_pack_dir=pack_dir if (pack_existed and update) else None,
    )
    kit_version = (KIT_SELF_ROOT / "VERSION").read_text(encoding="utf-8").strip()

    will_create: list[str] = []
    will_update: list[str] = []
    will_preserve: list[str] = []

    def _classify(rel: str, always_update: bool = False) -> None:
        target = root / rel
        if target.exists() or target.is_symlink():
            if always_update:
                will_update.append(rel)
            else:
                will_preserve.append(rel)
        else:
            will_create.append(rel)

    kit_dest = root / ".agents/kit"
    if not (kit_dest.exists() or kit_dest.is_symlink()):
        will_create.append(f".agents/kit ({kit_mode})")
    elif _is_submodule_kit(root, kit_dest):
        will_preserve.append(".agents/kit (git submodule)")
    elif update or force:
        will_update.append(f".agents/kit ({kit_mode})")
    else:
        will_preserve.append(".agents/kit")

    _classify(f".agents/{pid}/project.meta.yaml", always_update=(update or force))
    _classify(f".agents/{pid}/constitution.rules.json", always_update=False)
    _classify("AGENTS.md", always_update=True)
    _classify("CLAUDE.md", always_update=True)
    _classify(".cursor/rules/", always_update=True)
    _classify(".agents/rules/", always_update=True)
    _classify(".claude/skills", always_update=True)
    _classify("scripts/ai-config/", always_update=True)
    _classify("scripts/ai-gates/", always_update=True)
    _classify(".github/CODEOWNERS", always_update=False)
    _classify(".github/workflows/pr-gate.yml", always_update=False)
    _classify(".github/workflows/skill-tests.yml", always_update=False)
    if "frontend-ts" in selected_packs:
        _classify("scripts/dev_worktree.sh", always_update=True)
    if "ui-parity" in valid_exts or "ui-parity" in selected_skills:
        _classify("scripts/parity/", always_update=True)
    if "web-handoff" in valid_exts or "web-handoff" in selected_skills:
        _classify("scripts/handoff/", always_update=True)

    return {
        "dry_run": True,
        "action": "update" if pack_existed else "install",
        "project_id": pid,
        "pack_rel": f".agents/{pid}",
        "kit_version": kit_version,
        "selected_packs": selected_packs,
        "selected_skills": selected_skills,
        "enabled_extensions": valid_exts,
        "profile": profile,
        "will_create": will_create,
        "will_update": will_update,
        "will_preserve": will_preserve,
        "will_migrate": _detect_existing_migratable_assets(root),
        "overwrite_warnings": _collect_overwrite_warnings(root, pack_dir, selected_packs=selected_packs),
    }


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
    dry_run: bool = False,
) -> dict[str, Any]:
    if dry_run:
        return plan_bootstrap_repo(
            root=root,
            project_id=project_id,
            packs=packs,
            extensions=extensions,
            skills=skills,
            kit_mode=kit_mode,
            auto=auto,
            force=force,
            update=update,
        )

    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)

    # 在任何写盘动作之前先校验项目包冲突（防止报错后留下半拉子 .agents/kit 污染或双包残局）
    pid, pack_dir, pack_existed = _resolve_target_pack_or_raise(root, project_id, update=update, force=force)

    # 快照安装前尚不存在的共享路径与已受管未手改文件，用于极简安装清单（保护用户既有文件不被误删）
    tracked_shared_files = [
        "AGENTS.md",
        ".github/CODEOWNERS",
        ".github/workflows/pr-gate.yml",
        ".github/workflows/skill-tests.yml",
        "scripts/dev_worktree.sh",
    ]
    pre_existing_shared = {rel for rel in tracked_shared_files if (root / rel).exists() or (root / rel).is_symlink()}
    existing_manifest = _load_manifest(pack_dir) if pack_existed else {"schema_version": "1", "created_files": {}}
    existing_created: dict[str, str] = dict(existing_manifest.get("created_files") or {})
    unmodified_managed: set[str] = set()
    for rel, recorded_hash in existing_created.items():
        p = root / rel
        if p.is_file() and not p.is_symlink() and _sha256_file(p) == recorded_hash:
            unmodified_managed.add(rel)
    pre_existing_ext_files: set[str] = set()
    for rel_dir in ("scripts/parity", "scripts/handoff"):
        d = root / rel_dir
        if d.is_dir():
            for f in d.rglob("*"):
                if f.is_file() or f.is_symlink():
                    pre_existing_ext_files.add(f.relative_to(root).as_posix())

    profile = profile_repo(root)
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
        raise RuntimeError(f"install_into_repo.sh failed: {res.stderr or res.stdout}")

    # 3. Create or incrementally update project pack
    generic_tpl = kit_dir / "templates/generic"
    if not pack_existed:
        shutil.copytree(generic_tpl, pack_dir, ignore=shutil.ignore_patterns(".DS_Store"))
    else:
        # --update 场景下若缺少基座骨架文件（如空目录或旧版缺 manifest.json），只补缺失项不覆盖已有定制
        for tpl_item in generic_tpl.rglob("*"):
            if tpl_item.name in {".DS_Store", "project.meta.yaml.example"}:
                continue
            dest_item = pack_dir / tpl_item.relative_to(generic_tpl)
            if tpl_item.is_dir():
                dest_item.mkdir(parents=True, exist_ok=True)
            elif not dest_item.exists():
                dest_item.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(tpl_item, dest_item)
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
    # 仅在全新初始化时拷贝示例 benchmarks，防止 --update 向已定制规则的存量仓重注示例用例导致 CI 失败
    if (not pack_existed) and (kit_dir / "benchmarks/cases").is_dir():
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

    # 3.5 安全无损迁入宿主仓原有规则、Skill、Agent 与自定义 CLAUDE.md（零销毁）
    migrated_assets, migrated_exempt_skills, claude_migrated_to_agents = _migrate_existing_repo_assets(root, pack_dir, pid)
    if claude_migrated_to_agents:
        # 原 CLAUDE.md 迁入为 AGENTS.md，标记为非纯 Kit 新建，防止后续 --purge-pack 误删用户原稿
        pre_existing_shared.add("AGENTS.md")

    # Write repo-profile.json and rule-tiers.json
    (pack_dir / "repo-profile.json").write_text(
        json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    sync_rule_tiers(pack_dir)

    # 4. Render / sync thin-shell AGENTS.md
    sync_agents_md_tables(root, pack_dir, profile, pid)

    # 4.5 棘轮水位线：若宿主仓原有 AGENTS.md/CLAUDE.md 追加路由表后超默认 8192 B，自动锁定向上取整的棘轮上限（只降不升），避免首次接入被历史长度误杀
    notes: list[str] = []
    agents_md = root / "AGENTS.md"
    fresh_meta = _read_existing_meta(pack_dir)
    tb_cfg = dict(fresh_meta.get("token_budget") or {})
    cur_agents_cap = int(str(tb_cfg.get("agents_max_bytes") or "8192").strip() or "8192")
    existing_exempt = [s.strip() for s in str(tb_cfg.get("exempt_skills") or "").split(",") if s.strip()]
    merged_exempt = sorted(set(existing_exempt + migrated_exempt_skills))
    new_agents_cap: int | None = None
    # 仅在首次接入（not pack_existed）或刚迁入 CLAUDE.md 时初始化棘轮水位线，防止后续 --update 自动抬高上限违背“只降不升”原则
    if agents_md.is_file() and ("AGENTS.md" in pre_existing_shared) and (not pack_existed or claude_migrated_to_agents):
        actual_agents_bytes = agents_md.stat().st_size
        if actual_agents_bytes > cur_agents_cap:
            new_agents_cap = ((actual_agents_bytes + 512 + 1023) // 1024) * 1024
            notes.append(
                f"Existing AGENTS.md is {actual_agents_bytes} B after indexing; set ratchet cap token_budget.agents_max_bytes={new_agents_cap} (trim over time)."
            )
    if migrated_exempt_skills:
        notes.append(
            f"Migrated oversized legacy skill(s) added to token_budget.exempt_skills: {', '.join(migrated_exempt_skills)}"
        )
    if new_agents_cap is not None or merged_exempt:
        _update_token_budget_in_meta(meta_file, agents_max_bytes=new_agents_cap, exempt_skills=merged_exempt or None)
        fresh_meta = _read_existing_meta(pack_dir)
        tb_cfg = dict(fresh_meta.get("token_budget") or {})

    # 5. Compile four-runtime adapters
    adapter_summary = ADAPTER_COMPILER.compile_adapters(root, pack_dir)

    # 记录极简安装清单（新建或更新前未手改的托管文件同步刷新 hash，用户既有文件绝不纳入新建清单）
    created_map: dict[str, str] = dict(existing_created)
    for rel in tracked_shared_files:
        fpath = root / rel
        if fpath.is_file() and not fpath.is_symlink() and (rel not in pre_existing_shared or rel in unmodified_managed):
            created_map[rel] = _sha256_file(fpath)
    for rel_dir in ("scripts/parity", "scripts/handoff"):
        d = root / rel_dir
        if d.is_dir():
            for f in sorted(d.rglob("*")):
                if f.is_file() and not f.is_symlink():
                    rel = f.relative_to(root).as_posix()
                    if rel not in pre_existing_ext_files or rel in unmodified_managed:
                        created_map[rel] = _sha256_file(f)
    manifest_payload: dict[str, Any] = {
        "schema_version": "1",
        "created_files": created_map,
        "claude_migrated_to_agents": bool(
            claude_migrated_to_agents or existing_manifest.get("claude_migrated_to_agents")
        ),
    }
    _save_manifest(pack_dir, manifest_payload)

    # 6. Run self-checks (使用 project.meta.yaml 中的真实 token_budget 配置)
    doctor_errors = DOCTOR.validate(root)
    contract_errors = CONTRACT_GATE.validate(root)
    tb_report = TOKEN_GATE.evaluate(root, pack=pack_dir, budget_cfg=tb_cfg or {"enforce": "true"}, check_kit_skills=False)
    all_errors = doctor_errors + contract_errors + tb_report.get("errors", [])

    return {
        "project_id": pid,
        "pack_rel": f".agents/{pid}",
        "kit_version": kit_version,
        "installed_packs": installed_packs,
        "installed_skills": selected_skills,
        "installed_scripts": installed_scripts,
        "enabled_extensions": valid_exts,
        "migrated_assets": migrated_assets,
        "notes": notes,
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


def _strip_agents_kit_blocks(text: str) -> str:
    cleaned = re.sub(
        r"(?m)(?:^##\s*(?:Rules 索引|Rules Index)\s*\n+)?"
        + re.escape(RULES_ANCHOR_START)
        + r"[\s\S]*?"
        + re.escape(RULES_ANCHOR_END)
        + r"\n?",
        "",
        text,
    )
    cleaned = re.sub(
        r"(?m)(?:^##\s*(?:Skill 路由分发层|Skill Routing)\s*\n+)?"
        + re.escape(SKILLS_ANCHOR_START)
        + r"[\s\S]*?"
        + re.escape(SKILLS_ANCHOR_END)
        + r"\n?",
        "",
        cleaned,
    )
    if cleaned == text:
        return text
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return (cleaned + "\n") if cleaned else ""


def _plist_matches_root(plist_path: Path, root: Path) -> bool:
    """精确解析 plist WorkingDirectory == str(root)，杜绝前缀子串跨克隆误杀。"""
    try:
        data = plistlib.loads(plist_path.read_bytes())
        if isinstance(data, dict) and "WorkingDirectory" in data:
            return str(data["WorkingDirectory"]).rstrip("/") == str(root).rstrip("/")
    except Exception:
        pass
    text = plist_path.read_text(encoding="utf-8", errors="ignore")
    return f"<string>{root}</string>" in text


def _disable_patrol_in_meta(meta_path: Path, dry_run: bool) -> bool:
    if not meta_path.is_file():
        return False
    text = meta_path.read_text(encoding="utf-8")
    updated, count = re.subn(
        r"(?m)(^patrol:\s*\n(?:^[ \t].*\n)*?^[ \t]+enabled:\s*)true\b",
        r"\g<1>false",
        text,
        count=1,
    )
    if count > 0 and updated != text:
        if not dry_run:
            meta_path.write_text(updated, encoding="utf-8")
        return True
    return False


def uninstall_repo(
    root: Path,
    project_id: str | None = None,
    purge_pack: bool = False,
    dry_run: bool = False,
    launchd_dir: Path | None = None,
) -> dict[str, Any]:
    """安全可逆卸载 Agent Harness Kit（严格遵守九条防误删红线）。"""
    root = root.resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Target directory does not exist: {root}")

    # 红线 1：自杀防线，严禁对独立 Kit 源仓自身执行卸载
    if root == KIT_SELF_ROOT.resolve() or (root / "kit.layout.json").is_file():
        raise PermissionError("Refusing to uninstall inside the standalone agent-harness-kit repository itself")

    # 红线 2：使用 find_meta_files 显式区分 0 / 1 / >1 个项目包
    discovered = _discover_packs(root)
    if len(discovered) > 1 and not project_id:
        ids = ", ".join(p[0] for p in discovered)
        raise ValueError(f"Multiple project packs found ({ids}); pass --id <project-id> explicitly before uninstalling")

    pack_dir: Path | None = None
    pid: str | None = None
    if project_id:
        pid = slugify_project_id(project_id)
        cand = root / ".agents" / pid
        if cand.is_dir():
            pack_dir = cand
    elif len(discovered) == 1:
        pid, pack_dir = discovered[0]

    kit_dir = root / ".agents/kit"
    # 仅当 .agents/kit 为完整 Kit 目录（含 kit.layout.json）时引用它，否则回退 KIT_SELF_ROOT 防止残缺目录漏删托管脚本
    kit_ref = kit_dir if (kit_dir / "kit.layout.json").is_file() else KIT_SELF_ROOT
    manifest = _load_manifest(pack_dir) if pack_dir else {"schema_version": "1", "created_files": {}}
    created_map: dict[str, str] = manifest.get("created_files") or {}

    removed: list[str] = []
    stripped_blocks: list[str] = []
    preserved: list[str] = []
    manual_steps: list[str] = []
    prune_candidates: list[Path] = []
    patrol_cleaned = False

    def _record_remove(rel: str, target: Path) -> None:
        removed.append(rel)
        if not dry_run:
            if target.is_symlink() or target.is_file():
                target.unlink(missing_ok=True)
            elif target.is_dir():
                shutil.rmtree(target)

    # 1. 先清理四端薄壳适配层（在 --purge-pack 删包之前，防止软链断裂）
    if pack_dir is not None:
        for rel_link in (".agents/skills", ".cursor/skills", ".cursor/agents", ".claude/skills", ".claude/agents"):
            link = root / rel_link
            if link.is_symlink():
                if _symlink_points_into_pack(link, pack_dir):
                    _record_remove(rel_link, link)
                    prune_candidates.append(link.parent)
            elif link.exists():
                preserved.append(f"{rel_link} (real directory, not a Kit symlink)")

    for rel_dir in (".agents/rules", ".cursor/rules", ".cursor/hooks"):
        target_dir = root / rel_dir
        if not target_dir.is_dir():
            continue
        prune_candidates.append(target_dir)
        prune_candidates.append(target_dir.parent)
        for child in sorted(target_dir.iterdir()):
            if child.name == ".DS_Store":
                continue
            child_rel = f"{rel_dir}/{child.name}"
            if pack_dir is not None and child.is_symlink() and _symlink_points_into_pack(child, pack_dir):
                _record_remove(child_rel, child)
            elif _is_kit_generated_file(child):
                _record_remove(child_rel, child)
            else:
                preserved.append(f"{child_rel} (user-authored)")

    # CLAUDE.md：仅内容精确为 @AGENTS.md 时删除
    claude_md = root / "CLAUDE.md"
    if claude_md.is_file() and not claude_md.is_symlink():
        if claude_md.read_text(encoding="utf-8", errors="ignore").strip() == "@AGENTS.md":
            _record_remove("CLAUDE.md", claude_md)
        else:
            preserved.append("CLAUDE.md (custom user content)")

    # 2. 清理 Git hooks（仅普通 git 仓 .git 为目录时，保护 worktree 共享 hooks 与用户自写 hooks）
    git_dir = root / ".git"
    if git_dir.is_dir():
        for hname in ("pre-commit", "pre-push"):
            hook = git_dir / "hooks" / hname
            if hook.is_file() and not hook.is_symlink():
                htext = hook.read_text(encoding="utf-8", errors="ignore")
                if ("KIT_AI_HOOK" in htext or "NOAH_AI" in htext) and "scripts/ai-gates/" in htext:
                    _record_remove(f".git/hooks/{hname}", hook)
                else:
                    preserved.append(f".git/hooks/{hname} (user hook)")

        # Patrol post-merge hook 区块只读探测与安全剥离
        post_merge = git_dir / "hooks" / "post-merge"
        if post_merge.is_file():
            pm_text = post_merge.read_text(encoding="utf-8", errors="ignore")
            if PATROL_HOOK_START in pm_text and PATROL_HOOK_END in pm_text:
                cleaned = re.sub(
                    r"\n?" + re.escape(PATROL_HOOK_START) + r"[\s\S]*?" + re.escape(PATROL_HOOK_END) + r"\n?",
                    "\n",
                    pm_text,
                ).strip()
                if cleaned in {"", "#!/usr/bin/env bash", "#!/usr/bin/env bash\nset -euo pipefail"}:
                    _record_remove(".git/hooks/post-merge", post_merge)
                else:
                    stripped_blocks.append(".git/hooks/post-merge (stripped kit-patrol block)")
                    if not dry_run:
                        post_merge.write_text(cleaned + "\n", encoding="utf-8")
                patrol_cleaned = True

    # Patrol workflow, logs & macOS LaunchAgent（严格解析 WorkingDirectory == root 防止跨克隆误杀）
    patrol_wf = root / ".github/workflows/kit-patrol.yml"
    if patrol_wf.is_file():
        _record_remove(".github/workflows/kit-patrol.yml", patrol_wf)
        prune_candidates.extend([patrol_wf.parent, patrol_wf.parent.parent])
        patrol_cleaned = True

    patrol_logs = root / ".agents/kit-patrol-logs"
    if patrol_logs.is_dir() and not patrol_logs.is_symlink():
        _record_remove(".agents/kit-patrol-logs", patrol_logs)
        prune_candidates.append(patrol_logs.parent)
        patrol_cleaned = True

    if pid:
        target_launchd = launchd_dir or (Path.home() / "Library/LaunchAgents")
        plist = target_launchd / f"com.kit.patrol.{pid}.plist"
        if plist.is_file():
            if _plist_matches_root(plist, root):
                removed.append(str(plist))
                patrol_cleaned = True
                if not dry_run:
                    if launchd_dir is None and sys.platform == "darwin":
                        subprocess.run(["launchctl", "unload", str(plist)], capture_output=True, check=False)
                    plist.unlink(missing_ok=True)
            else:
                preserved.append(f"{plist} (belongs to another checkout)")

    if patrol_cleaned and not purge_pack and pack_dir is not None:
        if _disable_patrol_in_meta(pack_dir / "project.meta.yaml", dry_run=dry_run):
            stripped_blocks.append(f".agents/{pid}/project.meta.yaml (set patrol.enabled=false)")

    # 3. 白名单逐个删除 Kit 托管脚本（严禁整目录 rmtree 共享目录）
    for rel in _kit_managed_script_relpaths(kit_ref):
        target = root / rel
        if not (target.is_file() or target.is_symlink()):
            continue
        if target.is_symlink():
            preserved.append(f"{rel} (custom symlink)")
            continue
        if rel == "scripts/ai-config/resolve_pack.py":
            text = target.read_text(encoding="utf-8", errors="ignore")
            if "Shim: implementation" not in text:
                preserved.append(f"{rel} (not a Kit shim)")
                continue
        if rel.startswith(("scripts/parity/", "scripts/handoff/")):
            # 仅当与 manifest 一致或与 Kit 源文件逐字节一致时删除，保护用户预存或修改过的同名文件
            ext_sub = (
                kit_ref / "extensions/ui-parity/scripts" / rel.removeprefix("scripts/parity/")
                if rel.startswith("scripts/parity/")
                else kit_ref / "extensions/web-handoff/scripts" / rel.removeprefix("scripts/handoff/")
            )
            curr_hash = _sha256_file(target)
            tpl_hash = _sha256_file(ext_sub) if ext_sub.is_file() else ""
            if curr_hash != created_map.get(rel) and (not tpl_hash or curr_hash != tpl_hash):
                preserved.append(f"{rel} (pre-existing or modified by user)")
                continue
        _record_remove(rel, target)
        if target.suffix == ".py":
            _remove_pyc_for(target, dry_run=dry_run)
        cur = target.parent
        while cur != root and cur != cur.parent:
            prune_candidates.append(cur)
            cur = cur.parent

    # scripts/dev_worktree.sh（仅当与 manifest 一致或与 Kit 模板字节一致时删除）
    dev_wt = root / "scripts/dev_worktree.sh"
    dev_wt_tpl = kit_ref / "templates/packs/frontend-ts/scripts/dev_worktree.sh"
    if dev_wt.is_file():
        curr_hash = _sha256_file(dev_wt)
        tpl_hash = _sha256_file(dev_wt_tpl) if dev_wt_tpl.is_file() else ""
        if curr_hash == created_map.get("scripts/dev_worktree.sh") or (tpl_hash and curr_hash == tpl_hash):
            _record_remove("scripts/dev_worktree.sh", dev_wt)
            prune_candidates.append(dev_wt.parent)
        else:
            preserved.append("scripts/dev_worktree.sh (modified by user)")

    # .github/workflows/{pr-gate,skill-tests}.yml（仅当未修改且与 manifest 或模板字节一致时删除）
    for wf_name, tpl_name in (
        ("pr-gate.yml", "pr-gate.workflow.template.yml"),
        ("skill-tests.yml", "skill-tests.workflow.template.yml"),
    ):
        wf_rel = f".github/workflows/{wf_name}"
        wf_path = root / wf_rel
        tpl_path = kit_ref / "scripts/ai-gates" / tpl_name
        if wf_path.is_file():
            curr_hash = _sha256_file(wf_path)
            tpl_hash = _sha256_file(tpl_path) if tpl_path.is_file() else ""
            if curr_hash == created_map.get(wf_rel) or (tpl_hash and curr_hash == tpl_hash):
                _record_remove(wf_rel, wf_path)
                prune_candidates.extend([wf_path.parent, wf_path.parent.parent])
            else:
                preserved.append(f"{wf_rel} (modified by user)")

    # .github/CODEOWNERS：默认不删；仅 --purge-pack 且 manifest 证明由 Kit 新建并一字未改时安全清理
    codeowners = root / ".github/CODEOWNERS"
    if codeowners.is_file():
        is_unmodified_kit_co = (
            ".github/CODEOWNERS" in created_map
            and _sha256_file(codeowners) == created_map[".github/CODEOWNERS"]
        )
        if purge_pack and is_unmodified_kit_co:
            _record_remove(".github/CODEOWNERS", codeowners)
            prune_candidates.append(codeowners.parent)
        elif is_unmodified_kit_co:
            manual_steps.append("Review .github/CODEOWNERS (kept by default; pass --purge-pack to remove unmodified Kit template)")
        else:
            manual_steps.append("Review .github/CODEOWNERS manually (user-owned or modified; not deleted)")

    # 4. AGENTS.md 与项目包处理
    agents_md = root / "AGENTS.md"
    if purge_pack:
        claude_slot_free = (not (root / "CLAUDE.md").exists()) or ("CLAUDE.md" in removed)
        if agents_md.is_file():
            curr_hash = _sha256_file(agents_md)
            if "AGENTS.md" in created_map and curr_hash == created_map["AGENTS.md"]:
                _record_remove("AGENTS.md", agents_md)
            else:
                text = agents_md.read_text(encoding="utf-8", errors="ignore")
                stripped = _strip_agents_kit_blocks(text)
                if manifest.get("claude_migrated_to_agents") and claude_slot_free:
                    # 原项目仅有 CLAUDE.md、安装时迁入为 AGENTS.md：--purge-pack 时对称还原回 CLAUDE.md（--dry-run 同样准确预览）
                    stripped_blocks.append("AGENTS.md -> CLAUDE.md (restored original CLAUDE.md without Kit tables)")
                    if not dry_run:
                        (root / "CLAUDE.md").write_text(stripped, encoding="utf-8")
                        agents_md.unlink(missing_ok=True)
                    preserved.append("CLAUDE.md (restored from migrated AGENTS.md)")
                    claude_slot_free = False
                else:
                    if stripped != text:
                        stripped_blocks.append("AGENTS.md (stripped Kit routing tables; user content preserved)")
                        if not dry_run:
                            agents_md.write_text(stripped, encoding="utf-8")
                    preserved.append("AGENTS.md (user-authored or modified)")

        if pack_dir is not None and pack_dir.is_dir():
            # 若原项目同时有 AGENTS.md 与手写 CLAUDE.md，删包前先对称还原 CLAUDE.legacy.md 防止销毁
            legacy_claude = pack_dir / "CLAUDE.legacy.md"
            if legacy_claude.is_file() and claude_slot_free:
                stripped_blocks.append(f".agents/{pid}/CLAUDE.legacy.md -> CLAUDE.md (restored original custom CLAUDE.md)")
                if not dry_run:
                    shutil.copy2(legacy_claude, root / "CLAUDE.md")
                preserved.append("CLAUDE.md (restored from CLAUDE.legacy.md)")
            if (pack_dir / "secrets.local.env").is_file():
                manual_steps.append(f"Warning: .agents/{pid}/secrets.local.env will be removed by --purge-pack")
            _record_remove(f".agents/{pid}", pack_dir)
            prune_candidates.append(pack_dir.parent)
    else:
        if agents_md.is_file():
            preserved.append("AGENTS.md (kept by default; pass --purge-pack to strip Kit tables)")
        if pack_dir is not None:
            preserved.append(f".agents/{pid}/ (project pack kept by default; pass --purge-pack to remove)")

    # 5. 最后一步处理 .agents/kit（避免提前删掉自身依赖；严格保护 submodule 与 symlink 目标）
    if kit_dir.is_symlink():
        _record_remove(".agents/kit (symlink)", kit_dir)
        prune_candidates.append(kit_dir.parent)
    elif kit_dir.is_dir():
        if _is_submodule_kit(root, kit_dir):
            preserved.append(".agents/kit (git submodule — not removed automatically)")
            manual_steps.append(
                "Remove git submodule manually: git submodule deinit -f .agents/kit && git rm -f .agents/kit && rm -rf .git/modules/.agents/kit"
            )
        else:
            _record_remove(".agents/kit", kit_dir)
            prune_candidates.append(kit_dir.parent)

    # 6. 自底向上清理已清空的空目录
    pruned_dirs = _prune_empty_dirs(root, prune_candidates, dry_run=dry_run)

    return {
        "dry_run": dry_run,
        "purge_pack": purge_pack,
        "project_id": pid,
        "will_remove" if dry_run else "removed": removed,
        "will_strip_blocks" if dry_run else "stripped_blocks": stripped_blocks,
        "preserved_modified_files": preserved,
        "pruned_empty_dirs": pruned_dirs,
        "manual_steps": manual_steps,
    }


def _print_dry_run_human(result: dict[str, Any]) -> None:
    prof = result["profile"]
    cmds = ", ".join(f"{k}={v}" for k, v in (prof.get("commands") or {}).items()) or "none detected"
    fws = ", ".join(prof.get("frameworks") or []) or "none"
    print(f"DRY-RUN Preview: {result['project_id']} ({result['action']}, Kit v{result['kit_version']})")
    print(f"  Stack        : {prof.get('stack', 'generic')} | pkg_manager={prof.get('package_manager') or 'none'} | frameworks={fws}")
    print(f"  Commands     : {cmds}")
    hotspots = prof.get("recent_fix_hotspots") or []
    if hotspots:
        hs = ", ".join(f"{h['scope']} ({h['count']} fixes)" for h in hotspots[:5])
        print(f"  Fix Hotspots : {hs}")
    print(f"  Packs        : {', '.join(result['selected_packs']) or 'none'}")
    print(f"  Skills ({len(result['selected_skills'])})   : {', '.join(result['selected_skills'])}")
    if result.get("will_migrate"):
        print("  Auto-Migrate (existing repo assets preserved into SSOT):")
        for item in result["will_migrate"]:
            print(f"    + {item}")
    if result.get("will_create"):
        print(f"  Will Create ({len(result['will_create'])}): {', '.join(result['will_create'])}")
    if result.get("will_update"):
        print(f"  Will Update ({len(result['will_update'])}): {', '.join(result['will_update'])}")
    if result.get("will_preserve"):
        print(f"  Will Preserve ({len(result['will_preserve'])}): {', '.join(result['will_preserve'])}")
    if result.get("overwrite_warnings"):
        print("  Notices:")
        for w in result["overwrite_warnings"]:
            print(f"    ! {w}")
    print("No files were created or modified.")


def _print_bootstrap_human(result: dict[str, Any]) -> None:
    adapters = result.get("adapters") or {}
    print(f"OK: Bootstrapped {result['project_id']} (Kit v{result['kit_version']}, pack={result['pack_rel']})")
    print(
        f"  Adapters : {len(adapters.get('cursor_rules') or [])} Cursor rules, "
        f"{len(adapters.get('antigravity_rules') or [])} Antigravity rules, "
        f"{len(adapters.get('links') or [])} IDE symlinks + CLAUDE.md"
    )
    if result.get("migrated_assets"):
        print("  Migrated Existing Assets (zero loss):")
        for m in result["migrated_assets"]:
            print(f"    + {m}")
    if result.get("notes"):
        print("  Notes:")
        for n in result["notes"]:
            print(f"    * {n}")


def _print_uninstall_human(result: dict[str, Any]) -> None:
    dry = result["dry_run"]
    items = result.get("will_remove" if dry else "removed") or []
    stripped = result.get("will_strip_blocks" if dry else "stripped_blocks") or []
    preserved = result.get("preserved_modified_files") or []
    manual = result.get("manual_steps") or []
    header = "DRY-RUN Uninstall Preview (no files modified)" if dry else "OK: Agent Harness Kit uninstalled safely"
    print(f"{header} — project={result.get('project_id') or 'unknown'}, purge_pack={result['purge_pack']}")
    label = "Will Remove" if dry else "Removed"
    preview = ", ".join(items[:8]) + (f", ... (+{len(items) - 8} more)" if len(items) > 8 else "")
    print(f"  {label} ({len(items)}): {preview or 'nothing'}")
    if stripped:
        print("  Updated In-Place:")
        for s in stripped:
            print(f"    ~ {s}")
    if preserved:
        print(f"  Preserved User Files ({len(preserved)}):")
        for p in preserved[:10]:
            print(f"    - {p}")
        if len(preserved) > 10:
            print(f"    - ... (+{len(preserved) - 10} more)")
    if manual:
        print("  Manual Steps:")
        for m in manual:
            print(f"    > {m}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Profile a repository and install, update, dry-run, or uninstall Agent Harness Kit"
    )
    parser.add_argument("--root", default=".", help="Target repository root directory")
    parser.add_argument("--id", dest="project_id", default=None, help="Project pack ID (defaults to repo directory name)")
    parser.add_argument("--auto", action="store_true", help="Auto-detect stack and recommend packs/extensions")
    parser.add_argument("--packs", default=None, help="Comma-separated rule packs (e.g. universal,frontend-ts)")
    parser.add_argument("--ext", default=None, help="Comma-separated extensions (e.g. patrol,ui-parity,web-handoff)")
    parser.add_argument("--skills", default=None, help="Comma-separated skills (all | core | name1,name2)")
    parser.add_argument("--mode", choices=("copy", "symlink"), default="copy", help="How to install .agents/kit")
    parser.add_argument("--force", action="store_true", help="Refresh project pack metadata when it already exists")
    parser.add_argument("--update", action="store_true", help="Safe incremental update (preserves custom rules, skills & constitution)")
    parser.add_argument("--dry-run", action="store_true", help="Read-only preview without creating or modifying any files")
    parser.add_argument("--uninstall", action="store_true", help="Safely remove Kit-managed adapters, scripts, and .agents/kit")
    parser.add_argument("--purge-pack", action="store_true", help="With --uninstall, also remove .agents/<project-id>/ and strip AGENTS.md Kit tables")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON output")
    args = parser.parse_args(argv)

    if args.purge_pack and not args.uninstall:
        OUTPUT.emit(
            OUTPUT.result(
                "failed",
                "KIT_BOOTSTRAP_INVALID_ARGS",
                "--purge-pack requires --uninstall",
                {"errors": ["--purge-pack cannot be used without --uninstall"]},
            ),
            json_mode=args.json,
        )
        return 1

    if args.uninstall and (args.update or args.force):
        OUTPUT.emit(
            OUTPUT.result(
                "failed",
                "KIT_BOOTSTRAP_INVALID_ARGS",
                "--uninstall cannot be combined with --update or --force",
                {"errors": ["--uninstall is mutually exclusive with --update and --force"]},
            ),
            json_mode=args.json,
        )
        return 1

    if args.uninstall:
        try:
            result = uninstall_repo(
                root=Path(args.root),
                project_id=args.project_id,
                purge_pack=args.purge_pack,
                dry_run=args.dry_run,
            )
        except PermissionError as exc:
            OUTPUT.emit(
                OUTPUT.result("failed", "KIT_UNINSTALL_REFUSED", "Uninstall refused", {"errors": [str(exc)]}),
                json_mode=args.json,
            )
            return 1
        except (FileNotFoundError, ValueError, OSError) as exc:
            OUTPUT.emit(
                OUTPUT.result("failed", "KIT_UNINSTALL_FAILED", "Uninstall failed", {"errors": [str(exc)]}),
                json_mode=args.json,
            )
            return 1
        code = "KIT_UNINSTALL_DRY_RUN" if args.dry_run else "KIT_UNINSTALL_OK"
        msg = "Uninstall dry-run preview ready (no files modified)" if args.dry_run else "Agent Harness Kit uninstalled safely"
        if args.json:
            OUTPUT.emit(OUTPUT.result("passed", code, msg, result), json_mode=True)
        else:
            _print_uninstall_human(result)
        return 0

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
            dry_run=args.dry_run,
        )
    except FileNotFoundError as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_TARGET_NOT_FOUND", "Target repository not found", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1
    except FileExistsError as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_CONFLICT", "Project pack already exists", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1
    except (RuntimeError, OSError, ValueError) as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_FAILED", "Bootstrap failed", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1

    if args.dry_run:
        if args.json:
            OUTPUT.emit(
                OUTPUT.result(
                    "passed",
                    "KIT_BOOTSTRAP_DRY_RUN",
                    f"Read-only dry-run preview for {result['project_id']} (no files written)",
                    result,
                ),
                json_mode=True,
            )
        else:
            _print_dry_run_human(result)
        return 0

    if not result["checks"]["passed"]:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_BOOTSTRAP_CHECK_FAILED", "Bootstrap completed with failing self-checks", result),
            json_mode=args.json,
        )
        return 1

    if args.json:
        OUTPUT.emit(
            OUTPUT.result("passed", "KIT_BOOTSTRAP_OK", f"Project {result['project_id']} bootstrapped and adapters verified", result),
            json_mode=True,
        )
    else:
        _print_bootstrap_human(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
