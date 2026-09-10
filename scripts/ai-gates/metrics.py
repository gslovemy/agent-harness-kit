#!/usr/bin/env python3
"""Process metrics + Agent trust scoring (pillar 2 · eval & observability).

Reads the project pack's evolution archive (journal/*.json + last-scan.json) —
READ-ONLY, never writes those — aggregates gate hits per rule.id, and derives a
simple, explainable trust score per rule track for pillar 3 (attention economics).

Missing data (no pack / no evolution dir / empty journal) → empty structure, exit 0.
Corrupt JSON files are skipped, not fatal.

Usage:
  metrics.py [--root DIR] [--evolution-dir DIR] [--json] [--out PATH]

Trust score (per rule track):
  score = (hits - overturns) / (hits + SMOOTHING)   ∈ [0, 1)
  - overturns = human-overturned / false-positive hits (only when journal
    violations carry an annotation field; absent today → 0, a placeholder cadre).
  - SMOOTHING shrinks low-volume tracks toward 0 (few samples ⇒ less confidence),
    so "fires often & never overturned" ⇒ high trust, "noisy / rarely seen" ⇒ low.

Exit codes: 0 ok (incl. graceful empty), 2 unexpected error.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

# Laplace-style smoothing: a fresh single-hit rule scores ~1/(1+k), not a naive 1.
# k=2 keeps 1 hit ≈ 0.33, 10 hits ≈ 0.83, 50 hits ≈ 0.96 (all with 0 overturns).
SMOOTHING = 2

# Violation-level annotation keys that mark a hit as human-overturned / false positive.
_OVERTURN_FLAGS = ("overturned", "false_positive", "fp")


def _load_resolve(root: Path) -> dict | None:
    """Best-effort project-pack resolution (same discovery as evolve_propose).

    Returns the resolve() info dict, or None if resolve_pack is unavailable or
    fails — callers treat None as "no pack" and fall back to an empty run.
    """
    here = Path(__file__).resolve()
    scripts = here.parent.parent
    cands = [
        scripts.parent / ".agents/kit/scripts/ai-config/resolve_pack.py",
        scripts / "ai-config/resolve_pack.py",
    ]
    loc = next((p for p in cands if p.is_file()), None)
    if loc is None:
        return None
    import importlib.util

    spec = importlib.util.spec_from_file_location("kit_resolve_pack", loc)
    if spec is None or spec.loader is None:
        return None
    try:
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.resolve(root)
    except Exception:  # noqa: BLE001 — missing/ambiguous pack is a soft failure
        return None


def resolve_evolution_dir(root: Path, explicit: str | None) -> Path | None:
    """Locate the evolution dir. --evolution-dir wins; else pack_path/evolution."""
    if explicit:
        return Path(explicit).expanduser()
    info = _load_resolve(root)
    if not info or not info.get("pack_path"):
        return None
    return Path(info["pack_path"]) / "evolution"


def _iter_source_files(evo: Path) -> tuple[list[Path], bool]:
    """Journal archives (sorted) + last-scan.json if present."""
    journal = evo / "journal"
    files = sorted(journal.glob("*.json")) if journal.is_dir() else []
    last = evo / "last-scan.json"
    last_present = last.is_file()
    if last_present:
        files.append(last)
    return files, last_present


def _is_overturned(item: dict) -> bool:
    """True when a violation carries a human-overturn / false-positive annotation."""
    for key in _OVERTURN_FLAGS:
        if item.get(key) is True:
            return True
    if str(item.get("status", "")).lower() == "overturned":
        return True
    return False


def gather(evo: Path | None) -> dict:
    """Aggregate hits/overturns/files per rule.id. Corrupt JSON skipped."""
    hits: Counter[str] = Counter()
    overturns: Counter[str] = Counter()
    files_by_rule: dict[str, set[str]] = defaultdict(set)
    parsed = 0
    skipped = 0
    last_present = False
    evo_str = ""

    if evo is not None and evo.is_dir():
        evo_str = str(evo)
        sources, last_present = _iter_source_files(evo)
        for path in sources:
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                skipped += 1
                continue
            if not isinstance(payload, dict):
                skipped += 1
                continue
            parsed += 1
            for item in payload.get("violations") or []:
                if not isinstance(item, dict):
                    continue
                rid = item.get("id")
                if not rid:
                    continue
                hits[rid] += 1
                if _is_overturned(item):
                    overturns[rid] += 1
                fpath = item.get("file")
                if fpath:
                    files_by_rule[rid].add(fpath)

    # last-scan.json counts as a source file but should not inflate "journal_files".
    journal_parsed = parsed - (1 if last_present else 0)
    if journal_parsed < 0:
        journal_parsed = 0

    return {
        "evolution_dir": evo_str,
        "journal_files": journal_parsed,
        "last_scan_present": last_present,
        "skipped_files": skipped,
        "hits": hits,
        "overturns": overturns,
        "files_by_rule": files_by_rule,
    }


def trust_score(hits: int, overturns: int) -> float:
    """Confidence-discounted precision in [0, 1). See module docstring."""
    if hits <= 0:
        return 0.0
    true_hits = hits - overturns
    if true_hits < 0:
        true_hits = 0
    return round(true_hits / (hits + SMOOTHING), 4)


def _basis(hits: int, overturns: int) -> str:
    return (
        f"score=(hits-overturns)/(hits+{SMOOTHING}); "
        f"hits={hits}, overturns={overturns}; "
        "平滑常数惩罚低样本，推翻数拉低分值，∈[0,1)。"
    )


def build_report(agg: dict) -> dict:
    hits: Counter[str] = agg["hits"]
    overturns: Counter[str] = agg["overturns"]
    files_by_rule: dict[str, set[str]] = agg["files_by_rule"]

    rules = []
    trust = []
    for rid, n in hits.most_common():  # hits desc, stable
        ov = overturns.get(rid, 0)
        rules.append(
            {
                "id": rid,
                "hits": n,
                "overturns": ov,
                "true_hits": max(n - ov, 0),
                "distinct_files": len(files_by_rule.get(rid, ())),
            }
        )
        trust.append(
            {
                "track": rid,
                "score": trust_score(n, ov),
                "hits": n,
                "overturns": ov,
                "basis": _basis(n, ov),
            }
        )
    trust.sort(key=lambda t: (-t["score"], t["track"]))

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": {
            "evolution_dir": agg["evolution_dir"],
            "journal_files": agg["journal_files"],
            "last_scan_present": agg["last_scan_present"],
            "skipped_files": agg["skipped_files"],
        },
        "rules": rules,
        "totals": {
            "captured": sum(hits.values()),
            "rules_tracked": len(hits),
            "overturns": sum(overturns.values()),
        },
        "trust": trust,
    }


def print_human(report: dict) -> None:
    src = report["source"]
    tot = report["totals"]
    where = src["evolution_dir"] or "(none — no pack / evolution dir)"
    print(f"[metrics] evolution: {where}")
    print(
        f"[metrics] journal_files={src['journal_files']} "
        f"last_scan={src['last_scan_present']} skipped={src['skipped_files']}"
    )
    print(
        f"[metrics] captured={tot['captured']} "
        f"rules_tracked={tot['rules_tracked']} overturns={tot['overturns']}"
    )
    if not report["rules"]:
        print("[metrics] no gate hits recorded — empty structure")
        return
    print("[metrics] hit distribution (rule.id  hits/overturns  files):")
    for r in report["rules"]:
        print(
            f"  {r['hits']:4d}/{r['overturns']:<3d}  {r['distinct_files']:3d}f  {r['id']}"
        )
    print("[metrics] trust scores (track  score):")
    for t in report["trust"]:
        print(f"  {t['score']:.4f}  {t['track']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Process metrics + Agent trust scoring (pillar 2)"
    )
    parser.add_argument("--root", default=None, help="Repo root for pack resolution")
    parser.add_argument(
        "--evolution-dir",
        default=None,
        help="Explicit evolution dir (overrides pack resolution; for tests/CI)",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON on stdout")
    parser.add_argument("--out", default=None, help="Write metrics.json to this path")
    args = parser.parse_args(argv)

    try:
        root = Path(args.root).resolve() if args.root else Path.cwd()
        evo = resolve_evolution_dir(root, args.evolution_dir)
        agg = gather(evo)
        report = build_report(agg)
    except Exception as exc:  # noqa: BLE001
        print(f"[metrics] ERROR: {exc}", file=sys.stderr)
        return 2

    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        print(f"[metrics] wrote {out}", file=sys.stderr)

    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        print_human(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
