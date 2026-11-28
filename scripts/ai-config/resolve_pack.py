#!/usr/bin/env python3
"""Discover the project pack (.agents/<id>/) without hardcoding a project name.

Resolution order:
  1. AGENTS_PACK (absolute or repo-relative path)
  2. AGENTS_PROJECT_ID (must match .agents/<id>/project.meta.yaml)
  3. Unique .agents/*/project.meta.yaml (skips kit / *template*)
  4. Fail if zero or multiple packs

Usage:
  python3 resolve_pack.py                 # JSON
  python3 resolve_pack.py --export-shell  # KEY=value for eval
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path


SKIP_DIR_NAMES = {"kit", "rules", "skills", "agents", "hooks"}


def _output_module():
    source = Path(__file__).resolve().parents[2] / "core/cli/output.py"
    spec = importlib.util.spec_from_file_location("kit_cli_output_resolver", source)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载 CLI 输出模块: {source}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def repo_root_from_here() -> Path:
    here = Path(__file__).resolve()
    # .../.agents/kit/scripts/ai-config/resolve_pack.py → repo
    # or .../scripts/ai-config/resolve_pack.py → repo
    for parent in here.parents:
        if (parent / ".agents").is_dir() or (parent / "AGENTS.md").is_file():
            return parent
    return here.parents[4] if len(here.parents) >= 5 else here.parents[-1]


def parse_simple_yaml(path: Path) -> dict[str, dict[str, str]]:
    """Two-level YAML-ish: section keys + indented scalar values. Stdlib only."""
    sections: dict[str, dict[str, str]] = {}
    current: str | None = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if re.match(r"^[A-Za-z_][\w-]*:\s*$", raw):
            current = raw.split(":", 1)[0].strip()
            sections.setdefault(current, {})
            continue
        if current and raw[:1] in " \t":
            m = re.match(r"^\s+([A-Za-z_][\w-]*):\s*(.*)$", raw)
            if not m:
                continue
            key, val = m.group(1), m.group(2).strip()
            if val.startswith("#"):
                val = ""
            if " #" in val:
                val = val.split(" #", 1)[0].rstrip()
            val = val.strip().strip("'\"")
            sections[current][key] = val
    return sections


def find_meta_files(root: Path) -> list[Path]:
    agents = root / ".agents"
    if not agents.is_dir():
        return []
    found: list[Path] = []
    for child in sorted(agents.iterdir()):
        if not child.is_dir():
            continue
        name = child.name
        if name in SKIP_DIR_NAMES or "template" in name:
            continue
        meta = child / "project.meta.yaml"
        if meta.is_file():
            found.append(meta)
    return found


def _rel_to_root(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _first_plugin_mdc(root: Path, project_id: str) -> str:
    plugin_dir = root / "plugins" / project_id / "rules"
    if not plugin_dir.is_dir():
        return ""
    exact = plugin_dir / f"00-{project_id}-agents.mdc"
    if exact.is_file():
        return str(exact)
    matches = sorted(plugin_dir.glob("00-*-agents.mdc"))
    return str(matches[0]) if matches else ""


def resolve(root: Path | None = None) -> dict[str, str]:
    root = (root or repo_root_from_here()).resolve()
    env_pack = os.environ.get("AGENTS_PACK", "").strip()
    env_id = os.environ.get("AGENTS_PROJECT_ID", "").strip()

    meta: Path | None = None
    if env_pack:
        pack = Path(env_pack).expanduser()
        if not pack.is_absolute():
            pack = root / pack
        cand = pack / "project.meta.yaml"
        if not cand.is_file():
            raise FileNotFoundError(f"AGENTS_PACK 下没有 project.meta.yaml: {cand}")
        meta = cand
    else:
        metas = find_meta_files(root)
        if env_id:
            metas = [m for m in metas if m.parent.name == env_id]
            if not metas:
                raise FileNotFoundError(
                    f"AGENTS_PROJECT_ID={env_id} 但 .agents/{env_id}/project.meta.yaml 不存在"
                )
        if not metas:
            raise FileNotFoundError(
                "未找到 .agents/<id>/project.meta.yaml。"
                "设置 AGENTS_PACK 或 AGENTS_PROJECT_ID，或先跑 init_project_pack.sh"
            )
        if len(metas) > 1:
            ids = ", ".join(m.parent.name for m in metas)
            raise FileNotFoundError(
                f"发现多个项目包（{ids}）。设置 AGENTS_PROJECT_ID 或 AGENTS_PACK"
            )
        meta = metas[0]

    pack = meta.parent
    project_id = pack.name
    sections = parse_simple_yaml(meta)
    qg = sections.get("quality_gate", {})
    kit = sections.get("kit", {})
    project = sections.get("project", {})
    ci = sections.get("ci", {})

    constitution = qg.get("constitution_rules") or str(
        pack / "constitution.rules.json"
    )
    file_glob = qg.get("file_glob") or "*"
    analyze_cmd = qg.get("analyze_cmd") or ""
    analyze_scoped = qg.get("analyze_scoped") or "false"

    plugin_mdc = ci.get("plugin_agents_mdc") or _first_plugin_mdc(root, project_id)
    kit_version = kit.get("version") or ""

    return {
        "root": str(root),
        "pack_path": str(pack),
        "pack_rel": _rel_to_root(pack, root),
        "project_id": project.get("id") or project_id,
        "meta_file": str(meta),
        "constitution_rules": str(
            (root / constitution).resolve()
            if not Path(constitution).is_absolute()
            else Path(constitution)
        ),
        "file_glob": file_glob,
        "analyze_cmd": analyze_cmd,
        "analyze_scoped": analyze_scoped,
        "kit_version_meta": kit_version,
        "plugin_mdc": plugin_mdc,
        "benchmarks_dir": str(pack / "benchmarks"),
        "cases_dir": str(pack / "benchmarks" / "cases"),
    }


def export_shell(info: dict[str, str]) -> str:
    lines = []
    for key, val in info.items():
        lines.append(f"{key.upper()}={json.dumps(val)}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Resolve .agents/<id> project pack")
    parser.add_argument("--export-shell", action="store_true")
    parser.add_argument("--root", default=None)
    parser.add_argument("--json", action="store_true", help="emit stable JSON output")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else None
    try:
        info = resolve(root)
    except FileNotFoundError as exc:
        if args.json:
            output = _output_module()
            output.emit(
                output.result("failed", "KIT_PACK_NOT_FOUND", str(exc), {"errors": [str(exc)]}),
                json_mode=True,
            )
            return 1
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    if args.json:
        output = _output_module()
        output.emit(
            output.result("passed", "KIT_PACK_RESOLVED", "项目包解析成功", {"pack": info}),
            json_mode=True,
        )
        return 0
    if args.export_shell:
        print(export_shell(info))
    else:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
