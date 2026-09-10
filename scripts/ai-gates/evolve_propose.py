#!/usr/bin/env python3
"""Bounded AI evolution: journal gate JSON, scaffold bench cases. Never writes constitution.rules.json."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


def _load_resolve(root: Path):
    here = Path(__file__).resolve()
    scripts = here.parent.parent
    cands = [
        scripts.parent / ".agents/kit/scripts/ai-config/resolve_pack.py",
        scripts / "ai-config/resolve_pack.py",
    ]
    loc = next((p for p in cands if p.is_file()), None)
    if loc is None:
        raise SystemExit("FAIL: cannot find resolve_pack.py")
    text_head = loc.read_text(encoding="utf-8")[:120]
    if "Shim: implementation" in text_head:
        kit = scripts.parent / ".agents/kit/scripts/ai-config/resolve_pack.py"
        if kit.is_file():
            loc = kit
    import importlib.util

    spec = importlib.util.spec_from_file_location("kit_resolve_pack", loc)
    if spec is None or spec.loader is None:
        raise SystemExit("FAIL: cannot load resolve_pack.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.resolve(root)


def evo_dirs(info: dict[str, str]) -> tuple[Path, Path, Path]:
    pack = Path(info["pack_path"])
    evo = pack / "evolution"
    journal = evo / "journal"
    candidates = evo / "candidates"
    evo.mkdir(parents=True, exist_ok=True)
    journal.mkdir(parents=True, exist_ok=True)
    candidates.mkdir(parents=True, exist_ok=True)
    return evo, journal, candidates


def cmd_archive_last(info: dict[str, str]) -> int:
    evo, journal, _ = evo_dirs(info)
    last = evo / "last-scan.json"
    if not last.is_file():
        return 0
    payload = json.loads(last.read_text(encoding="utf-8"))
    if payload.get("status") != "fail":
        return 0
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    dest = journal / f"{stamp}.json"
    shutil.copy2(last, dest)
    print(f"[evolve] archived {dest.name} count={payload.get('count', 0)}")
    return 0


def cmd_summarize(info: dict[str, str]) -> int:
    evo, journal, candidates = evo_dirs(info)
    ids: Counter[str] = Counter()
    files = sorted(journal.glob("*.json"))
    last = evo / "last-scan.json"
    sources = list(files)
    if last.is_file():
        sources.append(last)
    for path in sources:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        for item in payload.get("violations") or []:
            rid = item.get("id")
            if rid:
                ids[rid] += 1
    print("last-scan:", last if last.is_file() else "(none)")
    print("journal files:", len(files))
    if not ids:
        print("no violation ids recorded")
    else:
        print("hit counts (already-A rules firing):")
        for rid, n in ids.most_common():
            print(f"  {n:4d}  {rid}")
    cand_files = sorted(p for p in candidates.glob("*.json") if p.name != "_template.json")
    print("candidates:", len(cand_files))
    for p in cand_files:
        try:
            body = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            print(f"  {p.name}  (invalid json)")
            continue
        print(f"  {p.name}  status={body.get('status', '?')}  id={body.get('id', '?')}")
    print(
        "Next: draft a candidate JSON, then:\n"
        "  python3 scripts/ai-gates/evolve_propose.py check --from <file>\n"
        "  python3 scripts/ai-gates/evolve_propose.py scaffold --from <file>\n"
        "Human must confirm before editing constitution.rules.json."
    )
    return 0


def load_candidate(path: Path) -> dict:
    body = json.loads(path.read_text(encoding="utf-8"))
    rid = (body.get("id") or "").strip()
    pattern = body.get("pattern") or ""
    seed_line = body.get("seed_line") or ""
    seed_file = body.get("seed_file") or "src/example.ts"
    if not rid or not re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", rid):
        raise ValueError("id 必须是 kebab-case（小写字母/数字/连字符）")
    if not pattern:
        raise ValueError("缺少 pattern")
    re.compile(pattern)
    if not seed_line:
        raise ValueError("缺少 seed_line（评测假 diff 的新增行）")
    body["id"] = rid
    body["pattern"] = pattern
    body["seed_line"] = seed_line
    body["seed_file"] = seed_file
    body.setdefault("path_globs", [])
    body.setdefault("expect", "fail")
    return body


def cmd_check(info: dict[str, str], cand_path: Path) -> int:
    body = load_candidate(cand_path)
    rules_path = Path(info["constitution_rules"])
    existing: set[str] = set()
    if rules_path.is_file():
        cfg = json.loads(rules_path.read_text(encoding="utf-8"))
        existing = {r.get("id") for r in (cfg.get("rules") or []) if r.get("id")}
    if body["id"] in existing:
        print(f"FAIL: id 已存在于 constitution.rules.json: {body['id']}", file=sys.stderr)
        return 1
    print(f"OK candidate {body['id']}  pattern compiles, id unused")
    snippet = {
        "id": body["id"],
        "comment": body.get("rationale") or "C→A proposed",
        "pattern": body["pattern"],
    }
    globs = body.get("path_globs") or []
    if globs:
        snippet["path_globs"] = globs
    print("constitution.rules.json 片段（确认后再手工/Agent 写入）:")
    print(json.dumps(snippet, ensure_ascii=False, indent=2))
    return 0


def next_case_dir(cases: Path, rid: str) -> Path:
    existing = [p for p in cases.iterdir() if p.is_dir() and p.name != "_template"]
    numbered = []
    for p in existing:
        m = re.match(r"^(\d+)-", p.name)
        if m:
            numbered.append(int(m.group(1)))
        if p.name.endswith(f"-{rid}") or p.name == rid:
            raise ValueError(f"已有 case 目录: {p.name}")
    n = (max(numbered) if numbered else 0) + 1
    return cases / f"{n:02d}-{rid}"


def cmd_scaffold(info: dict[str, str], cand_path: Path) -> int:
    body = load_candidate(cand_path)
    cases = Path(info["cases_dir"])
    cases.mkdir(parents=True, exist_ok=True)
    dest = next_case_dir(cases, body["id"])
    dest.mkdir(parents=False)
    seed_file = body["seed_file"]
    seed_line = body["seed_line"]
    if not seed_line.startswith("+"):
        added = "+" + seed_line.lstrip()
    else:
        added = seed_line
    diff = f"""+++ b/{seed_file}
@@ -1 +1,2 @@
{added}
"""
    (dest / "seed.diff").write_text(diff, encoding="utf-8")
    expect = {
        "constitution_scan": body.get("expect") or "fail",
        "violation_ids": [body["id"]],
    }
    (dest / "expect.json").write_text(
        json.dumps(expect, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"OK scaffold {dest}")
    print("仍须：1) 人确认 2) 把规则写入 constitution.rules.json 3) ./scripts/ai-gates/run_benchmarks.sh")
    return 0


def main(argv: list[str] | None = None) -> int:
    # --root 放公共父 parser，主命令与子命令都继承，允许 `--root` 出现在子命令前或后
    # （quality_gate.sh 调 `archive-last --root <ROOT>`，参数在子命令之后）。
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=None)
    parser = argparse.ArgumentParser(
        description="Propose C→A promotions (human-gated)", parents=[common]
    )
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summarize", parents=[common])
    sub.add_parser("archive-last", parents=[common])
    p_check = sub.add_parser("check", parents=[common])
    p_check.add_argument("--from", dest="cand", required=True)
    p_sc = sub.add_parser("scaffold", parents=[common])
    p_sc.add_argument("--from", dest="cand", required=True)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve() if args.root else Path.cwd()
    try:
        info = _load_resolve(root)
    except Exception as exc:  # noqa: BLE001
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    try:
        if args.cmd == "summarize":
            return cmd_summarize(info)
        if args.cmd == "archive-last":
            return cmd_archive_last(info)
        if args.cmd == "check":
            return cmd_check(info, Path(args.cand))
        if args.cmd == "scaffold":
            rc = cmd_check(info, Path(args.cand))
            if rc != 0:
                return rc
            return cmd_scaffold(info, Path(args.cand))
    except (ValueError, json.JSONDecodeError, re.error) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
