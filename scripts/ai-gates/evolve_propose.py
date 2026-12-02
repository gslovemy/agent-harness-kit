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


# --- shared read-only helpers (demote / tune / discover / measure) -----------
# 红线：以下所有辅助只读 journal / constitution.rules.json，绝不写宪法。


def journal_sources(evo: Path, journal: Path) -> list[Path]:
    """归档 journal（按文件名=时间戳排序）+ 末尾追加当前 last-scan.json（最新）。"""
    files = sorted(journal.glob("*.json"))
    last = evo / "last-scan.json"
    if last.is_file():
        files.append(last)
    return files


def load_payloads(paths: list[Path]) -> list[tuple[Path, dict]]:
    """读取一批 json，坏 JSON 优雅跳过。"""
    out: list[tuple[Path, dict]] = []
    for p in paths:
        try:
            out.append((p, json.loads(p.read_text(encoding="utf-8"))))
        except (json.JSONDecodeError, OSError, ValueError):
            continue
    return out


def hit_counter(payloads: list[tuple[Path, dict]]) -> Counter[str]:
    ids: Counter[str] = Counter()
    for _path, payload in payloads:
        for item in payload.get("violations") or []:
            rid = item.get("id")
            if rid:
                ids[rid] += 1
    return ids


def load_rule_ids(info: dict[str, str]) -> list[str]:
    """读取 constitution.rules.json 里的 rule id；缺失/坏 JSON 优雅返回空。"""
    rules_path = Path(info["constitution_rules"])
    if not rules_path.is_file():
        return []
    try:
        cfg = json.loads(rules_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, ValueError):
        return []
    return [r.get("id") for r in (cfg.get("rules") or []) if r.get("id")]


def _load_json_file(path: Path) -> dict:
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def _signature(text: str) -> str:
    """把自由文本归一成聚类签名：小写、数字→#、去标点、取前 8 个词。"""
    t = (text or "").lower()
    t = re.sub(r"\d+", "#", t)
    t = re.sub(r"[^\w\s]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return " ".join(t.split()[:8])


def _emit(as_json: bool, payload: dict, text_lines: list[str]) -> int:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for line in text_lines:
            print(line)
    return 0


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


# --- 飞轮五能力脚手架（只读输出候选；绝不写 constitution.rules.json）---------


def cmd_demote(
    info: dict[str, str], as_json: bool = False, fp_metrics: str | None = None
) -> int:
    """能力②退役：找 journal 零命中的死规则；有度量输入时给高误报候选。"""
    evo, journal, _ = evo_dirs(info)
    payloads = load_payloads(journal_sources(evo, journal))
    counts = hit_counter(payloads)
    rule_ids = load_rule_ids(info)
    if len(payloads) == 0:
        dead = []
        note = "尚无扫描历史（journal_files=0），暂不判定死规则；退役任何规则须人确认，绝不自动改 constitution.rules.json"
    else:
        dead = [
            {"id": rid, "hits": 0, "reason": "journal 零命中：疑似死规则"}
            for rid in rule_ids
            if counts.get(rid, 0) == 0
        ]
        note = "只读候选；退役任何规则须人确认，绝不自动改 constitution.rules.json"
    suspected: list[dict] = []
    if fp_metrics:
        metrics = _load_json_file(Path(fp_metrics))
        for rid, m in metrics.items():
            if not isinstance(m, dict):
                continue
            fired = m.get("fired") or 0
            fp = m.get("false_positive") or 0
            if fired >= 5 and fp / fired >= 0.3:
                suspected.append(
                    {
                        "id": rid,
                        "fired": fired,
                        "false_positive": fp,
                        "fp_rate": round(fp / fired, 3),
                        "reason": "误报率≥0.3：疑似高误报规则",
                    }
                )
        suspected.sort(key=lambda d: d["fp_rate"], reverse=True)
    payload = {
        "command": "demote",
        "total_rules": len(rule_ids),
        "journal_files": len(payloads),
        "dead_rules": dead,
        "suspected_false_positive": suspected,
        "note": note,
    }
    lines = [
        f"[demote] rules={len(rule_ids)} journal={len(payloads)}",
        f"  死规则(零命中): {len(dead)}",
    ]
    for d in dead:
        lines.append(f"    - {d['id']}")
    lines.append(f"  疑似高误报(需度量输入): {len(suspected)}")
    for s in suspected:
        lines.append(f"    - {s['id']}  fp_rate={s['fp_rate']}")
    lines.append("人确认后才可退役；本命令不改宪法。")
    return _emit(as_json, payload, lines)


def cmd_tune(info: dict[str, str], as_json: bool = False) -> int:
    """能力③阈值自调：按 journal 频次给'犯几次才晋升'的纯建议。"""
    evo, journal, _ = evo_dirs(info)
    payloads = load_payloads(journal_sources(evo, journal))
    counts = hit_counter(payloads)
    rule_ids = set(load_rule_ids(info))
    default_threshold = 3
    suggestions = []
    for rid, n in counts.most_common():
        if n >= 5:
            thr = 2
        elif n >= 3:
            thr = 3
        else:
            thr = 4
        suggestions.append(
            {
                "id": rid,
                "hits": n,
                "already_promoted": rid in rule_ids,
                "suggested_threshold": thr,
            }
        )
    payload = {
        "command": "tune",
        "default_threshold": default_threshold,
        "journal_files": len(payloads),
        "suggestions": suggestions,
        "note": "纯阈值建议；是否晋升仍需人确认，绝不自动改 constitution.rules.json",
    }
    lines = [
        f"[tune] default_threshold={default_threshold} journal={len(payloads)}",
    ]
    for s in suggestions:
        flag = "A" if s["already_promoted"] else "C"
        lines.append(
            f"  {s['hits']:4d}  {s['id']}  → 建议阈值 {s['suggested_threshold']} [{flag}]"
        )
    if not suggestions:
        lines.append("  journal 无命中记录，无建议。")
    return _emit(as_json, payload, lines)


def cmd_discover(info: dict[str, str], as_json: bool = False) -> int:
    """能力④场景发现：聚类'反复出现但无正则覆盖'的问题，提议新增 skill/golden-path。"""
    evo, journal, _ = evo_dirs(info)
    payloads = load_payloads(journal_sources(evo, journal))
    rule_ids = set(load_rule_ids(info))
    clusters: dict[str, dict] = {}
    for _path, payload in payloads:
        for item in payload.get("violations") or []:
            rid = item.get("id")
            content = item.get("content") or item.get("message") or ""
            # 已被正则规则覆盖的忽略：这些是可正则问题，不是"难写成正则的新型"
            if rid and rid in rule_ids:
                continue
            if rid:
                key = f"orphan-id:{rid}"
                kind = "orphan-id"
                sample = rid
            else:
                sig = _signature(content)
                if not sig:
                    continue
                key = f"freeform:{sig}"
                kind = "freeform"
                sample = content[:120]
            c = clusters.setdefault(
                key, {"signature": key, "kind": kind, "count": 0, "sample": sample}
            )
            c["count"] += 1
    out = [c for c in clusters.values() if c["count"] >= 2]
    out.sort(key=lambda c: c["count"], reverse=True)
    for c in out:
        c["suggestion"] = "反复出现且无正则覆盖：提议新增 skill / golden-path"
    payload = {
        "command": "discover",
        "journal_files": len(payloads),
        "clusters": out,
        "note": "发现候选；新增 skill/golden-path 须人确认，绝不自动改 constitution.rules.json",
    }
    lines = [f"[discover] journal={len(payloads)} clusters={len(out)}"]
    for c in out:
        lines.append(f"  {c['count']:4d}  [{c['kind']}] {c['signature']}")
    if not out:
        lines.append("  无反复出现的无覆盖问题（≥2 次）。")
    return _emit(as_json, payload, lines)


def cmd_measure(info: dict[str, str], as_json: bool = False) -> int:
    """能力⑤自度量：按时间近似（journal 前/后半段）看已晋升规则复发是否真降低。"""
    evo, journal, _ = evo_dirs(info)
    files = sorted(journal.glob("*.json"))  # 仅带时间戳的归档，稳定排序
    payloads = load_payloads(files)
    rule_ids = load_rule_ids(info)
    n = len(payloads)
    results = []
    boundary = None
    if n < 2:
        for rid in rule_ids:
            results.append(
                {
                    "id": rid,
                    "before": 0,
                    "after": 0,
                    "trend": "insufficient-data",
                    "reduced_recurrence": None,
                }
            )
    else:
        mid = n // 2
        boundary = payloads[mid][0].stem
        first, second = payloads[:mid], payloads[mid:]
        first_counts = hit_counter(first)
        second_counts = hit_counter(second)
        for rid in rule_ids:
            b = first_counts.get(rid, 0)
            a = second_counts.get(rid, 0)
            b_rate = b / len(first) if first else 0.0
            a_rate = a / len(second) if second else 0.0
            if b == 0 and a == 0:
                trend, reduced = "never-fired", None
            elif a_rate < b_rate:
                trend, reduced = "down", True
            elif a_rate > b_rate:
                trend, reduced = "up", False
            else:
                trend, reduced = "flat", False
            results.append(
                {
                    "id": rid,
                    "before": b,
                    "after": a,
                    "before_rate": round(b_rate, 3),
                    "after_rate": round(a_rate, 3),
                    "trend": trend,
                    "reduced_recurrence": reduced,
                }
            )
    payload = {
        "command": "measure",
        "journal_files": n,
        "boundary": boundary,
        "rules": results,
        "note": "eval-of-evals 雏形：前/后半段复发率近似；只读，绝不改宪法",
    }
    lines = [f"[measure] journal={n} boundary={boundary or '(insufficient)'}"]
    for r in results:
        lines.append(
            f"  {r['id']}  {r['before']}→{r['after']}  trend={r['trend']}"
        )
    if not results:
        lines.append("  无规则可度量。")
    return _emit(as_json, payload, lines)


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
    p_dm = sub.add_parser("demote", parents=[common])
    p_dm.add_argument("--json", dest="as_json", action="store_true")
    p_dm.add_argument("--fp-metrics", dest="fp_metrics", default=None)
    p_tn = sub.add_parser("tune", parents=[common])
    p_tn.add_argument("--json", dest="as_json", action="store_true")
    p_ds = sub.add_parser("discover", parents=[common])
    p_ds.add_argument("--json", dest="as_json", action="store_true")
    p_ms = sub.add_parser("measure", parents=[common])
    p_ms.add_argument("--json", dest="as_json", action="store_true")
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
        if args.cmd == "demote":
            return cmd_demote(info, args.as_json, args.fp_metrics)
        if args.cmd == "tune":
            return cmd_tune(info, args.as_json)
        if args.cmd == "discover":
            return cmd_discover(info, args.as_json)
        if args.cmd == "measure":
            return cmd_measure(info, args.as_json)
    except (ValueError, json.JSONDecodeError, re.error) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
