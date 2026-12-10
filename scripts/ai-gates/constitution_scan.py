#!/usr/bin/env python3
"""Diff ratchet constitution scan — rules from JSON (stdlib only).

Usage:
  constitution_scan.py [--base REF] [--staged] [--rules PATH] [--json] [--json-out PATH]

Rules file default resolution:
  1. --rules
  2. CONSTITUTION_RULES env
  3. resolve_pack.py → project.meta.yaml quality_gate.constitution_rules
  4. ./constitution.rules.json
  5. .agents/kit/constitution.rules.json.example
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def repo_root() -> Path:
    root = Path(__file__).resolve().parents[2]
    if root.name == "kit" and root.parent.name == ".agents":
        return root.parent.parent
    return root


def _try_resolve_pack(root: Path) -> Path | None:
    for loc in (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
    ):
        if not loc.is_file():
            continue
        loaded = importlib.util.spec_from_file_location("kit_resolve_pack", loc)
        if loaded is None or loaded.loader is None:
            continue
        mod = importlib.util.module_from_spec(loaded)
        try:
            loaded.loader.exec_module(mod)
            info = mod.resolve(root)
        except Exception:
            continue
        cand = Path(info.get("constitution_rules") or "")
        if cand.is_file():
            return cand
    return None


def resolve_rules_path(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("CONSTITUTION_RULES")
    if env:
        return Path(env).expanduser()
    root = repo_root()
    found = _try_resolve_pack(root)
    if found is not None:
        return found
    for candidate in (
        root / "constitution.rules.json",
    ):
        if candidate.is_file():
            return candidate
    return root / ".agents/kit/constitution.rules.json.example"


def load_rules(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def git_diff(base: str | None, staged: bool, file_glob: str) -> str:
    root = repo_root()
    if staged:
        cmd = ["git", "diff", "--cached", "-U0", "--diff-filter=ACMR", "--", file_glob]
    elif base:
        cmd = ["git", "diff", f"{base}...HEAD", "-U0", "--diff-filter=ACMR", "--", file_glob]
    else:
        cmd = ["git", "diff", "HEAD", "-U0", "--diff-filter=ACMR", "--", file_glob]
    return subprocess.check_output(cmd, cwd=root, text=True, stderr=subprocess.DEVNULL)


def parse_added_lines(diff_text: str) -> list[tuple[str, int, str]]:
    file = ""
    new_line = 0
    out: list[tuple[str, int, str]] = []
    for raw in diff_text.splitlines():
        if raw.startswith("+++ b/"):
            file = raw[6:]
            new_line = 0
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            new_line = int(m.group(1)) if m else 0
        elif raw.startswith("+") and not raw.startswith("+++") and file:
            out.append((file, new_line, raw[1:]))
            new_line += 1
        elif raw.startswith(" ") and file and new_line > 0:
            new_line += 1
    return out


def glob_to_regex(pattern: str) -> re.Pattern[str]:
    p = pattern.replace("\\", "/")
    parts: list[str] = ["^"]
    i = 0
    while i < len(p):
        if p[i : i + 3] == "**/":
            parts.append("(?:.*/)?")
            i += 3
        elif p[i : i + 2] == "**":
            parts.append(".*")
            i += 2
        elif p[i] == "*":
            parts.append("[^/]*")
            i += 1
        elif p[i] == "?":
            parts.append("[^/]")
            i += 1
        else:
            parts.append(re.escape(p[i]))
            i += 1
    parts.append("$")
    return re.compile("".join(parts))


def path_matches(path: str, globs: list[str] | None) -> bool:
    if not globs:
        return True
    norm = path.replace("\\", "/")
    for g in globs:
        if glob_to_regex(g).search(norm):
            return True
    return False


def line_matches_rule(content: str, rule: dict) -> bool:
    if "pattern" in rule:
        return re.search(rule["pattern"], content) is not None
    patterns = rule.get("patterns_all") or []
    if patterns:
        return all(re.search(p, content) for p in patterns)
    return False


def collect_violations(diff_text: str, cfg: dict) -> list[dict]:
    allow_marker = cfg.get("allow_marker", "constitution-allow")
    rule_list = cfg.get("rules") or []
    violations: list[dict] = []
    for file, line, content in parse_added_lines(diff_text):
        if allow_marker in content:
            continue
        trimmed = content.lstrip()
        for rule in rule_list:
            rid = rule.get("id", "rule")
            globs = rule.get("path_globs")
            if not path_matches(file, globs):
                continue
            if line_matches_rule(trimmed, rule):
                violations.append(
                    {
                        "id": rid,
                        "file": file,
                        "line": line,
                        "content": trimmed,
                    }
                )
    return violations


def format_violation(item: dict) -> str:
    return f"{item['id']}  {item['file']}:{item['line']}  {item['content']}"


def result_payload(status: str, violations: list[dict]) -> dict:
    return {"status": status, "count": len(violations), "violations": violations}


def emit_json(status: str, violations: list[dict]) -> None:
    print(json.dumps(result_payload(status, violations), ensure_ascii=False))


def write_json_out(path: str | None, status: str, violations: list[dict]) -> None:
    if not path:
        return
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result_payload(status, violations), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Constitution diff ratchet scan")
    parser.add_argument("--base", default=None)
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--rules", default=None, help="Path to constitution.rules.json")
    parser.add_argument(
        "--diff-file",
        default=None,
        help="Use this unified diff instead of git (for benchmarks)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit one-line JSON on stdout (human text stays on stderr)",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="Write JSON payload to this path (also used by evolve journal)",
    )
    args = parser.parse_args()

    rules_path = resolve_rules_path(args.rules)
    if not rules_path.is_file():
        print(f"[constitution_scan] ERROR: rules not found: {rules_path}", file=sys.stderr)
        return 2

    cfg = load_rules(rules_path)
    file_glob = cfg.get("file_glob", "*")
    allow_marker = cfg.get("allow_marker", "constitution-allow")

    if args.diff_file:
        diff_out = Path(args.diff_file).read_text(encoding="utf-8")
    else:
        try:
            diff_out = git_diff(args.base, args.staged, file_glob)
        except subprocess.CalledProcessError:
            diff_out = ""

    if not diff_out.strip():
        msg = f"[constitution_scan] PASS (no diff for {file_glob})"
        if args.json:
            print(msg, file=sys.stderr)
            emit_json("pass", [])
        else:
            print(msg)
        write_json_out(args.json_out, "pass", [])
        return 0

    violations = collect_violations(diff_out, cfg)

    if not violations:
        msg = "[constitution_scan] PASS (no new violations in diff)"
        if args.json:
            print(msg, file=sys.stderr)
            emit_json("pass", [])
        else:
            print(msg)
        write_json_out(args.json_out, "pass", [])
        return 0

    print(
        f"[constitution_scan] FAIL — new violations ({len(violations)}), rules={rules_path}:",
        file=sys.stderr,
    )
    for item in violations:
        print(f"  - {format_violation(item)}", file=sys.stderr)
    print(file=sys.stderr)
    print(
        f"Fix the lines, or add // {allow_marker}: <reason> on the same line if intentional.",
        file=sys.stderr,
    )
    print("Ratchet: legacy violations outside this diff are ignored.", file=sys.stderr)
    if args.json:
        emit_json("fail", violations)
    write_json_out(args.json_out, "fail", violations)
    return 1


if __name__ == "__main__":
    sys.exit(main())
