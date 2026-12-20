#!/usr/bin/env python3
"""Compile and link AI-tool adapters for Antigravity, Cursor, Claude Code, and Codex.

Single source of truth lives in `.agents/<project-id>/`.
Rules using standard frontmatter (`scope: always | on_demand`, `description`, `globs`, `tier`)
are compiled deterministically into:
  - Antigravity: `.agents/rules/<name>.md` (`trigger: always_on | model_decision`)
  - Cursor:      `.cursor/rules/<name>.mdc` (`alwaysApply`, `description`, `globs`)
Plain rules without frontmatter keep symlink compatibility.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import os
import re
from pathlib import Path
from typing import Any


GENERATED_PREFIX = "<!-- kit-generated-from:"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load_module("kit_cli_output_adapter_compile", Path(__file__).with_name("output.py"))


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
        Path(__file__).resolve().parents[2] / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if path.is_file():
            return _load_module("kit_resolve_pack_adapter_compile", path)
    raise FileNotFoundError("缺少 resolve_pack.py，无法发现项目包")


def parse_rule_source(text: str) -> tuple[dict[str, Any] | None, str]:
    """Parse optional YAML frontmatter from a rule markdown file (stdlib only)."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    try:
        end_idx = next(i for i, line in enumerate(lines[1:], 1) if line.strip() == "---")
    except StopIteration:
        return None, text

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    block_key: str | None = None
    block_style: str | None = None
    block_chomp: str = ""
    block_lines: list[str] = []

    def _flush_block() -> None:
        nonlocal block_key, block_style, block_chomp, block_lines
        if block_key is None:
            return
        non_empty_indents = [
            len(ln) - len(ln.lstrip(" ")) for ln in block_lines if ln.strip()
        ]
        min_indent = min(non_empty_indents) if non_empty_indents else 0
        stripped_lines = [
            ln[min_indent:] if len(ln) >= min_indent else "" for ln in block_lines
        ]
        while stripped_lines and not stripped_lines[-1].strip():
            stripped_lines.pop()
        if block_style == ">":
            paragraphs: list[str] = []
            buf: list[str] = []
            for ln in stripped_lines:
                if not ln.strip():
                    if buf:
                        paragraphs.append(" ".join(buf))
                        buf = []
                else:
                    buf.append(ln.strip())
            if buf:
                paragraphs.append(" ".join(buf))
            rendered = "\n\n".join(paragraphs)
        else:
            rendered = "\n".join(stripped_lines)
        meta[block_key] = rendered.strip() if block_style == ">" else rendered
        block_key = None
        block_style = None
        block_chomp = ""
        block_lines = []

    for raw in lines[1:end_idx]:
        if block_key is not None:
            if not raw.strip():
                block_lines.append("")
                continue
            if raw[:1] in {" ", "\t"}:
                block_lines.append(raw)
                continue
            _flush_block()
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if current_list_key and re.match(r"^\s+-\s+(.*)$", raw):
            item = re.match(r"^\s+-\s+(.*)$", raw).group(1).strip().strip("'\"")
            meta.setdefault(current_list_key, []).append(item)
            continue
        current_list_key = None
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", raw)
        if not m:
            continue
        key, val = m.group(1), m.group(2).strip()
        block_m = re.match(r"^([>|])([+-])?(?:\s+#.*)?$", val)
        if block_m:
            block_key = key
            block_style = block_m.group(1)
            block_chomp = block_m.group(2) or ""
            block_lines = []
            continue
        if not val:
            current_list_key = key
            meta[key] = []
        elif val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = (
                [part.strip().strip("'\"") for part in inner.split(",") if part.strip()]
                if inner
                else []
            )
        elif val.lower() in {"true", "false"}:
            meta[key] = val.lower() == "true"
        else:
            meta[key] = val.strip("'\"")

    _flush_block()

    body = "\n".join(lines[end_idx + 1 :]).lstrip("\n")
    return meta, body


def normalize_rule_meta(meta: dict[str, Any]) -> dict[str, Any]:
    """Normalize unified / Antigravity / Cursor frontmatter keys."""
    scope = str(meta.get("scope") or "").strip().lower()
    if not scope:
        trigger = str(meta.get("trigger") or "").strip().lower()
        if trigger == "always_on" or meta.get("alwaysApply") is True:
            scope = "always"
        else:
            scope = "on_demand"
    if scope not in {"always", "on_demand"}:
        scope = "on_demand"

    globs_raw = meta.get("globs")
    if isinstance(globs_raw, list):
        globs = [str(g).strip() for g in globs_raw if str(g).strip()]
    elif isinstance(globs_raw, str) and globs_raw.strip():
        globs = [part.strip() for part in globs_raw.split(",") if part.strip()]
    else:
        globs = []

    return {
        "scope": scope,
        "description": str(meta.get("description") or "").strip(),
        "globs": globs,
        "tier": str(meta.get("tier") or "evolvable").strip().lower(),
    }


def _yaml_scalar(value: str) -> str:
    flat = " ".join(value.splitlines()).strip()
    escaped = flat.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _fingerprint(source_rel: str, raw_text: str) -> str:
    digest = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()[:16]
    return f"<!-- kit-generated-from: {source_rel} sha256:{digest} -->"


def compile_antigravity_rule(source_rel: str, raw_text: str) -> str:
    meta, body = parse_rule_source(raw_text)
    if meta is None:
        return f"{_fingerprint(source_rel, raw_text)}\n\n{raw_text}"
    norm = normalize_rule_meta(meta)
    trigger = "always_on" if norm["scope"] == "always" else "model_decision"
    header = ["---", f"trigger: {trigger}"]
    if norm["description"]:
        header.append(f"description: {_yaml_scalar(norm['description'])}")
    if norm["globs"]:
        header.append("globs: " + _yaml_scalar(", ".join(norm["globs"])))
    header.append("---")
    return "\n".join(header) + f"\n\n{_fingerprint(source_rel, raw_text)}\n\n{body.rstrip()}\n"


def compile_cursor_rule(source_rel: str, raw_text: str) -> str | None:
    """Return compiled Cursor `.mdc` text if source has unified/trigger frontmatter; else None (symlink)."""
    meta, body = parse_rule_source(raw_text)
    if meta is None:
        return None
    if "scope" not in meta and "trigger" not in meta:
        # Already native Cursor format or plain frontmatter: preserve symlink compatibility
        return None
    norm = normalize_rule_meta(meta)
    always_apply = "true" if norm["scope"] == "always" else "false"
    header = ["---"]
    if norm["description"]:
        header.append(f"description: {_yaml_scalar(norm['description'])}")
    if norm["globs"]:
        header.append("globs: " + ", ".join(norm["globs"]))
    header.append(f"alwaysApply: {always_apply}")
    header.append("---")
    return "\n".join(header) + f"\n\n{_fingerprint(source_rel, raw_text)}\n\n{body.rstrip()}\n"


def _set_symlink(link_path: Path, target: Path) -> None:
    link_path.parent.mkdir(parents=True, exist_ok=True)
    if link_path.is_symlink() or link_path.is_file():
        link_path.unlink()
    elif link_path.is_dir():
        import shutil
        shutil.rmtree(link_path)
    rel = os.path.relpath(target, link_path.parent)
    os.symlink(rel, link_path)


def _is_kit_generated_file(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    try:
        head = "\n".join(path.read_text(encoding="utf-8", errors="ignore").splitlines()[:30])
    except OSError:
        return False
    return GENERATED_PREFIX in head


def _clean_dir(directory: Path) -> None:
    """只清理符号链接与 Kit 编译生成文件，绝不静默销毁用户手写的无关文件。"""
    directory.mkdir(parents=True, exist_ok=True)
    for child in directory.iterdir():
        if child.name == ".DS_Store":
            continue
        if child.is_symlink() or _is_kit_generated_file(child):
            child.unlink()


def compile_adapters(root: Path, pack: Path) -> dict[str, Any]:
    root = root.resolve()
    pack = pack.resolve()
    if not any((pack / name).is_dir() for name in ("skills", "agents", "rules")):
        raise ValueError(f"项目包缺少 skills/agents/rules 至少一个目录: {pack}")

    summary: dict[str, Any] = {
        "pack": str(pack.relative_to(root)),
        "antigravity_rules": [],
        "cursor_rules": [],
        "links": [],
    }

    # 1. Directory symlinks: Cursor / Claude / Antigravity
    for name in ("skills", "agents"):
        src = pack / name
        if src.is_dir():
            _set_symlink(root / ".cursor" / name, src)
            _set_symlink(root / ".claude" / name, src)
            summary["links"].extend([f".cursor/{name}", f".claude/{name}"])
            if name == "skills":
                _set_symlink(root / ".agents" / "skills", src)
                summary["links"].append(".agents/skills")

    # 2. Rules: Antigravity (.agents/rules/*.md) + Cursor (.cursor/rules/*.mdc)
    cursor_rules_dir = root / ".cursor/rules"
    agy_rules_dir = root / ".agents/rules"
    for rdir in (cursor_rules_dir, agy_rules_dir):
        if rdir.is_symlink():
            rdir.unlink()
    _clean_dir(cursor_rules_dir)
    _clean_dir(agy_rules_dir)

    rules_src = pack / "rules"
    if rules_src.is_dir():
        for src in sorted(rules_src.glob("*.md")):
            source_rel = str(src.relative_to(root))
            if src.name == "README.md":
                _set_symlink(cursor_rules_dir / "README.md", src)
                summary["cursor_rules"].append(".cursor/rules/README.md")
                continue
            raw_text = src.read_text(encoding="utf-8")

            # Cursor rule: compile if unified/trigger frontmatter, else symlink for backward compat
            cursor_out = cursor_rules_dir / f"{src.stem}.mdc"
            compiled_cursor = compile_cursor_rule(source_rel, raw_text)
            if compiled_cursor is not None:
                cursor_out.write_text(compiled_cursor, encoding="utf-8")
            else:
                _set_symlink(cursor_out, src)
            summary["cursor_rules"].append(f".cursor/rules/{src.stem}.mdc")

            # Antigravity rule: always compile to standard trigger frontmatter
            agy_out = agy_rules_dir / src.name
            agy_out.write_text(compile_antigravity_rule(source_rel, raw_text), encoding="utf-8")
            summary["antigravity_rules"].append(f".agents/rules/{src.name}")

    # 3. Cursor hooks
    hooks_dir = root / ".cursor/hooks"
    if hooks_dir.is_symlink():
        hooks_dir.unlink()
    _clean_dir(hooks_dir)
    hooks_src = pack / "hooks"
    if hooks_src.is_dir():
        for src in sorted(hooks_src.iterdir()):
            if not src.is_file():
                continue
            if src.suffix == ".sh":
                try:
                    os.chmod(src, src.stat().st_mode | 0o111)
                except OSError:
                    pass
            _set_symlink(hooks_dir / src.name, src)
            summary["links"].append(f".cursor/hooks/{src.name}")

    # 4. Claude Code entrypoint (先 unlink 软链，绝不沿 CLAUDE.md -> AGENTS.md 覆写目标真源！)
    claude_md = root / "CLAUDE.md"
    if claude_md.is_symlink():
        claude_md.unlink()
    claude_md.write_text("@AGENTS.md\n", encoding="utf-8")
    summary["links"].append("CLAUDE.md")
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile and link four-IDE thin adapters from the project pack SSOT")
    parser.add_argument("--root", default=".")
    parser.add_argument("--check", action="store_true", help="Verify only without writing (delegates to check_adapters)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    if args.check:
        checker = _load_module("kit_check_adapters_delegate", Path(__file__).with_name("check_adapters.py"))
        check_argv = ["--root", str(root)] + (["--json"] if args.json else [])
        return checker.main(check_argv)

    try:
        resolver = _load_resolver(root)
        info = resolver.resolve(root)
        summary = compile_adapters(root, Path(info["pack_path"]))
    except (FileNotFoundError, ValueError, OSError) as exc:
        OUTPUT.emit(
            OUTPUT.result("failed", "KIT_ADAPTERS_COMPILE_FAILED", "Adapter compilation failed", {"errors": [str(exc)]}),
            json_mode=args.json,
        )
        return 1

    OUTPUT.emit(
        OUTPUT.result("passed", "KIT_ADAPTERS_COMPILED", "All four AI IDE adapters compiled", summary),
        json_mode=args.json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
