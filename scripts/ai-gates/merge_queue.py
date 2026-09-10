#!/usr/bin/env python3
"""合并队列脚手架(stdlib only,只算不执行)。

把蓝图 §5.2「并发协调」的合并经济学固化为一个可跑的规划器:读多张 plan 卡/
任务的 {id, blast_radius[]} 列表,离线算出——

  ① 冲突对   : 两任务 blast_radius 有「路径前缀交集」→ 改到同一片区域,不能并行合并。
  ② 串行化顺序: 无交集的任务分到同一并行波(wave,可并行合并);冲突的任务落到不同波
                (串行);波按「高影响面优先」排序,先过墙。
  ③ 依赖对   : 冲突对同时标为「合并前应加契约测试」的边界(呼应「A 改接口、B 依赖之」)。

另有 --dedup 模式:给多任务的 title/意图文本,用简单归一签名(去噪 + token Jaccard,
CJK 退回字符 bigram)检测**疑似重复意图**,呼应「两 Agent 各造相似 widget → 合并任务」。

本脚本**只读只算**,绝不真的动 git 分支/worktree;它产出规划建议,执行由人/上层编排决定。

—— 前缀交集判定(重要,防误判)——
  路径按 '/' 切成 segment 序列,'lib/a' → ('lib','a')。两路径「重叠」当且仅当一方的
  segment 序列是另一方的**逐段前缀**。故 'lib/a' 与 'lib/ab' **不**重叠(段 'a' ≠ 'ab'),
  而 'lib/a' 与 'lib/a/b' 重叠。纯字符串前缀会把 lib/a~lib/ab 误判,这里按段比对避免。

数据契约(输入,允许以下任一,可多文件/可 stdin):
  - 任务列表 : [{"id":"T-1","blast_radius":["lib/features/pay"], "title":"..."}]
  - 单个 plan : {"req_id":"R-1","cards":[{"id","blast_radius":[...],"title":...}]}
  - plan 列表 : [ {plan}, {plan} ]  (多张 plan 一起排队)

Usage:
  merge_queue.py [INPUT ...] [--json] [--json-out PATH]
  merge_queue.py --dedup [INPUT ...] [--dedup-threshold 0.6] [--json]
  cat tasks.json | merge_queue.py --json          # 无位置参数则读 stdin

退出码: 0 = 正常(即使有冲突/重复,只标注不失败);2 = 用法/文件/JSON/输入结构非法。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

DEFAULT_DEDUP_THRESHOLD = 0.6

# 归一签名去噪:通用动作/量词词,去掉后「create login widget」与「build login widget」同签名。
_STOPWORDS = {
    # 英文通用动作/冠词/介词
    "a", "an", "the", "to", "of", "for", "and", "or", "with", "on", "in",
    "add", "adds", "added", "create", "creates", "created", "creating",
    "build", "builds", "new", "make", "makes", "impl", "implement", "implements",
    "update", "updates", "support", "page", "widget", "component", "view",
    # 中文通用动作/量词(整词,配合 CJK bigram 兜底)
    "新增", "新建", "创建", "添加", "实现", "支持", "更新", "页面", "组件", "控件",
}

_TOKEN_SPLIT = re.compile(r"[^0-9a-zA-Z一-鿿]+")


# --------------------------------------------------------------------------- #
# 输入加载与归一
# --------------------------------------------------------------------------- #
class InputError(Exception):
    """输入结构非法 → 退出码 2。"""


def _load_json(path: str) -> object:
    if path == "-":
        try:
            return json.loads(sys.stdin.read())
        except json.JSONDecodeError as exc:
            raise InputError(f"stdin JSON 解析失败: {exc}") from exc
    p = Path(path).expanduser()
    if not p.is_file():
        raise InputError(f"文件不存在: {path}")
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise InputError(f"JSON 解析失败 ({path}): {exc}") from exc


def _iter_cards(obj: object):
    """把「任务列表 / 单 plan / plan 列表」统一成一串 card dict。"""
    if isinstance(obj, dict):
        if isinstance(obj.get("cards"), list):  # 单个 plan
            yield from obj["cards"]
        else:  # 单个裸任务
            yield obj
        return
    if isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict) and isinstance(item.get("cards"), list):
                yield from item["cards"]  # plan 列表
            else:
                yield item  # 任务列表
        return
    raise InputError("顶层结构须为对象或数组")


def normalize_path(raw: str) -> tuple[str, ...]:
    """'lib/features/pay/' -> ('lib','features','pay');去空段与 '.'。"""
    return tuple(seg for seg in raw.strip().strip("/").split("/") if seg not in ("", "."))


def load_tasks(inputs: list[str], *, require_blast: bool) -> list[dict]:
    """合并所有输入源为任务列表;做结构校验,非法即 InputError。"""
    raw_cards: list[object] = []
    for src in inputs:
        raw_cards.extend(_iter_cards(_load_json(src)))

    tasks: list[dict] = []
    seen_ids: set[str] = set()
    for idx, card in enumerate(raw_cards):
        if not isinstance(card, dict):
            raise InputError(f"任务[{idx}] 不是对象")
        tid = card.get("id")
        if not isinstance(tid, str) or not tid:
            raise InputError(f"任务[{idx}] 缺 id 或 id 非字符串")
        if tid in seen_ids:
            raise InputError(f"任务 id 重复: {tid!r}")
        seen_ids.add(tid)

        norm_paths: list[tuple[str, ...]] = []
        blast = card.get("blast_radius")
        if require_blast:
            if not isinstance(blast, list) or not blast:
                raise InputError(f"任务 {tid!r} 缺 blast_radius 或为空")
            for b in blast:
                if not isinstance(b, str) or not b.strip():
                    raise InputError(f"任务 {tid!r} 的 blast_radius 含非法路径: {b!r}")
                np = normalize_path(b)
                if np and np not in norm_paths:
                    norm_paths.append(np)
            if not norm_paths:
                raise InputError(f"任务 {tid!r} 的 blast_radius 归一后为空")

        tasks.append(
            {
                "id": tid,
                "title": card.get("title") if isinstance(card.get("title"), str) else "",
                "blast_radius": [b for b in blast if isinstance(b, str)]
                if isinstance(blast, list)
                else [],
                "_paths": norm_paths,
            }
        )
    return tasks


# --------------------------------------------------------------------------- #
# 队列模式:冲突 / 串行化 / 依赖对
# --------------------------------------------------------------------------- #
def seg_overlap(a: tuple[str, ...], b: tuple[str, ...]) -> bool:
    """一方 segment 序列是另一方逐段前缀 → 重叠。空序列不与任何路径重叠。"""
    if not a or not b:
        return False
    n = min(len(a), len(b))
    return a[:n] == b[:n]


def _pair_boundaries(t1: dict, t2: dict) -> list[dict]:
    """返回两任务间所有重叠的路径边界(供冲突/契约测试用)。"""
    out: list[dict] = []
    seen: set[tuple] = set()
    for pa in t1["_paths"]:
        for pb in t2["_paths"]:
            if not seg_overlap(pa, pb):
                continue
            # 边界 = 较短(祖先)的那条;等长即相等
            boundary = pa if len(pa) <= len(pb) else pb
            relation = "equal" if pa == pb else "ancestor"
            key = (boundary, relation, pa, pb)
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "a_path": "/".join(pa),
                    "b_path": "/".join(pb),
                    "boundary": "/".join(boundary),
                    "relation": relation,
                }
            )
    return out


def _impact_key(task: dict) -> tuple:
    """高影响面优先排序键(升序排序下越靠前=影响面越大):
      1) 触及路径数越多越优先(-count);
      2) 最小 segment 深度越小(越宽,如 'lib')越优先(min_depth);
      3) id 升序兜底,保证确定/可复现。
    """
    paths = task["_paths"]
    count = len(paths)
    min_depth = min((len(p) for p in paths), default=0)
    return (-count, min_depth, task["id"])


def build_queue(tasks: list[dict]) -> dict:
    ordered = sorted(tasks, key=_impact_key)

    # 冲突对 + 依赖(契约测试)对
    conflict_pairs: list[dict] = []
    contract_pairs: list[dict] = []
    conflict_set: set[frozenset] = set()
    for t1, t2 in combinations(ordered, 2):
        boundaries = _pair_boundaries(t1, t2)
        if not boundaries:
            continue
        conflict_set.add(frozenset((t1["id"], t2["id"])))
        conflict_pairs.append({"a": t1["id"], "b": t2["id"], "shared": boundaries})
        # 依赖对:同一批边界,建议合并前加契约测试;有 ancestor 关系更像「改接口/依赖之」
        has_ancestor = any(b["relation"] == "ancestor" for b in boundaries)
        contract_pairs.append(
            {
                "a": t1["id"],
                "b": t2["id"],
                "boundary": sorted({b["boundary"] for b in boundaries}),
                "kind": "interface" if has_ancestor else "same-area",
                "reason": "blast_radius 交集,合并前加契约测试或串行化",
            }
        )

    # 串行化:按影响面顺序贪心染色成并行波(同波内两两不冲突)
    waves: list[list[dict]] = []
    for task in ordered:  # ordered 已是高影响面优先
        placed = False
        for wave in waves:
            if all(
                frozenset((task["id"], other["id"])) not in conflict_set for other in wave
            ):
                wave.append(task)
                placed = True
                break
        if not placed:
            waves.append([task])

    parallel_groups = [[t["id"] for t in wave] for wave in waves]
    serialized_order = [tid for group in parallel_groups for tid in group]

    return {
        "mode": "queue",
        "task_count": len(tasks),
        "has_conflicts": bool(conflict_pairs),
        "conflict_pairs": conflict_pairs,
        "parallel_groups": parallel_groups,
        "serialized_order": serialized_order,
        "contract_test_pairs": contract_pairs,
    }


# --------------------------------------------------------------------------- #
# dedup 模式:疑似重复意图
# --------------------------------------------------------------------------- #
_CJK = re.compile(r"[一-鿿]")


def signature(text: str) -> set[str]:
    """归一签名:小写 → 切词。
      - ASCII 词:去通用停用词后整词入签名。
      - CJK 词(无空格,整段成一 token):**退回字符 bigram** 入签名(不保留整段,避免
        整段 token 稀释 Jaccard);单字则整字入签名。
    """
    sig: set[str] = set()
    for tok in (t for t in _TOKEN_SPLIT.split(text.lower()) if t):
        if _CJK.search(tok):
            if len(tok) >= 2:
                sig.update(tok[i : i + 2] for i in range(len(tok) - 1))
            else:
                sig.add(tok)
        elif tok not in _STOPWORDS:
            sig.add(tok)
    return sig


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    return inter / union if union else 0.0


def build_dedup(tasks: list[dict], threshold: float) -> dict:
    sigs = {t["id"]: signature(t["title"]) for t in tasks}
    dupes: list[dict] = []
    for t1, t2 in combinations(sorted(tasks, key=lambda t: t["id"]), 2):
        sim = round(_jaccard(sigs[t1["id"]], sigs[t2["id"]]), 3)
        if sim >= threshold:
            shared = sorted(sigs[t1["id"]] & sigs[t2["id"]])
            dupes.append(
                {
                    "a": t1["id"],
                    "b": t2["id"],
                    "similarity": sim,
                    "shared_tokens": shared,
                }
            )
    dupes.sort(key=lambda d: (-d["similarity"], d["a"], d["b"]))
    return {
        "mode": "dedup",
        "task_count": len(tasks),
        "threshold": threshold,
        "has_duplicates": bool(dupes),
        "suspected_duplicates": dupes,
    }


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def _print_queue_human(result: dict) -> None:
    print(f"[merge_queue] {result['task_count']} 任务", file=sys.stderr)
    if result["has_conflicts"]:
        print(f"  冲突对 {len(result['conflict_pairs'])}(需串行/契约测试):", file=sys.stderr)
        for cp in result["conflict_pairs"]:
            bs = ", ".join(sorted({b["boundary"] for b in cp["shared"]}))
            print(f"    {cp['a']} × {cp['b']}  @ {bs}", file=sys.stderr)
    else:
        print("  无冲突,全部可并行", file=sys.stderr)
    print(f"  并行波({len(result['parallel_groups'])}):", file=sys.stderr)
    for i, group in enumerate(result["parallel_groups"]):
        print(f"    wave{i}: {', '.join(group)}", file=sys.stderr)


def _print_dedup_human(result: dict) -> None:
    print(
        f"[merge_queue --dedup] {result['task_count']} 任务, 阈值 {result['threshold']}",
        file=sys.stderr,
    )
    if result["has_duplicates"]:
        for d in result["suspected_duplicates"]:
            print(f"    疑似重复 {d['a']} × {d['b']}  sim={d['similarity']}", file=sys.stderr)
    else:
        print("  未发现疑似重复意图", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="合并队列脚手架(只算不执行)")
    parser.add_argument("inputs", nargs="*", help="任务/plan JSON 文件;缺省读 stdin")
    parser.add_argument("--dedup", action="store_true", help="切换到疑似重复意图检测模式")
    parser.add_argument(
        "--dedup-threshold",
        type=float,
        default=DEFAULT_DEDUP_THRESHOLD,
        help=f"dedup Jaccard 阈值(默认 {DEFAULT_DEDUP_THRESHOLD})",
    )
    parser.add_argument("--json", action="store_true", help="stdout 输出一行 JSON")
    parser.add_argument("--json-out", default=None, help="把 JSON 结果写到该路径")
    args = parser.parse_args(argv)

    if args.dedup and not (0.0 < args.dedup_threshold <= 1.0):
        print("[merge_queue] ERROR: --dedup-threshold 须在 (0,1]", file=sys.stderr)
        return 2

    inputs = args.inputs or ["-"]
    try:
        tasks = load_tasks(inputs, require_blast=not args.dedup)
        result = (
            build_dedup(tasks, args.dedup_threshold)
            if args.dedup
            else build_queue(tasks)
        )
    except InputError as exc:
        print(f"[merge_queue] ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    if args.dedup:
        _print_dedup_human(result)
    else:
        _print_queue_human(result)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
