#!/usr/bin/env python3
"""Traceability gate — enforce the spec→plan→test→diff single source of truth.

蓝图 §7「追溯单一真源」的强制门禁:一个 req_id 必须无断点地贯穿
spec(验收标准)→ plan(卡引用标准)→ test-cases(每条 trace)→ diff(卡号)。
任一断链即拦下,列出断点。门禁只判形式追溯链是否完整,不判语义对错。

Usage:
  trace_gate.py --spec spec.json --plan plan.json --tests test-cases.json \\
                [--manifest change-manifest.json] [--json] [--json-out PATH]

Data contract(与 M1/M2 schema 一致):
  spec.json         {"req_id","acceptance_criteria":[{"id",...}],"nfr":[{"id",...}]}
  plan.json         {"req_id","cards":[{"id","acceptance_criteria":[...],...}]}
  test-cases.json   {"req_id","cases":[{"id","trace":"R-123#AC-1",...}]}
  change-manifest   {"req_id","cards":[...]}  或  {"changes":[{"path","cards":[...]}]}

Exit codes:
  0  追溯链完整
  1  存在断链(spec↔plan↔test↔diff 任一断点)
  2  用法/IO 错误(缺文件、坏 JSON、缺 req_id 等)

stdlib only. 约定与命名细则见 .agents/kit/docs/specs/substrate/trace/req-id-convention.md。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# trace 指针形如 R-123#AC-1:group1=req_id 前缀,group2=# 后的标准 id。
TRACE_RE = re.compile(r"^(?P<req>[^#]+)#(?P<crit>.+)$")


class GateError(Exception):
    """用法/IO 层错误(退出码 2),区别于业务断链(退出码 1)。"""


def load_json(path_str: str, label: str) -> dict:
    path = Path(path_str).expanduser()
    if not path.is_file():
        raise GateError(f"{label} 文件不存在: {path}")
    try:
        with path.open(encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        raise GateError(f"{label} JSON 解析失败 ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise GateError(f"{label} 顶层须为对象 ({path}),实际为 {type(data).__name__}")
    return data


def as_list(value: object) -> list:
    """只接受真正的 list;字符串/None/其它一律当空,避免 for c in "T-1" 逐字符误迭代。"""
    return value if isinstance(value, list) else []


def id_set(items: object) -> set[str]:
    """从 [{"id":..}, ..] 或 ["AC-1", ..] 提取 id 集合,忽略无 id 项。"""
    out: set[str] = set()
    if not isinstance(items, list):
        return out
    for it in items:
        if isinstance(it, dict):
            i = it.get("id")
            if isinstance(i, str) and i:
                out.add(i)
        elif isinstance(it, str) and it:
            out.add(it)
    return out


def require_req_id(doc: dict, label: str) -> str:
    rid = doc.get("req_id")
    if not isinstance(rid, str) or not rid:
        raise GateError(f"{label} 缺少非空 req_id 字段")
    return rid


def manifest_card_refs(manifest: dict) -> list[tuple[str, str]]:
    """从 manifest 收集声明的卡号引用,返回 [(卡号, 来源描述)]。

    支持两种形态:
      顶层 cards: {"cards":["T-1","T-2"]}
      分文件 changes: {"changes":[{"path":"lib/x","cards":["T-1"]}]}
    """
    refs: list[tuple[str, str]] = []
    for card in as_list(manifest.get("cards")):
        if isinstance(card, str) and card:
            refs.append((card, "manifest.cards"))
    for change in as_list(manifest.get("changes")):
        if not isinstance(change, dict):
            continue
        where = change.get("path") or "manifest.changes"
        for card in as_list(change.get("cards")):
            if isinstance(card, str) and card:
                refs.append((card, str(where)))
    return refs


def collect_breaks(
    spec: dict,
    plan: dict,
    tests: dict,
    manifest: dict | None,
) -> list[dict]:
    """返回全部断链;空列表表示追溯链完整。每项含 kind/where/detail。"""
    breaks: list[dict] = []

    spec_req = require_req_id(spec, "spec")
    plan_req = require_req_id(plan, "plan")
    tests_req = require_req_id(tests, "test-cases")

    # ① req_id 一致性:plan == spec == test-cases(有 manifest 再并入)
    if plan_req != spec_req:
        breaks.append(
            {
                "kind": "req_id_mismatch",
                "where": "plan.req_id",
                "detail": f"plan.req_id={plan_req} 与 spec.req_id={spec_req} 不一致",
            }
        )
    if tests_req != spec_req:
        breaks.append(
            {
                "kind": "req_id_mismatch",
                "where": "test-cases.req_id",
                "detail": f"test-cases.req_id={tests_req} 与 spec.req_id={spec_req} 不一致",
            }
        )
    if manifest is not None:
        man_req = manifest.get("req_id")
        if isinstance(man_req, str) and man_req and man_req != spec_req:
            breaks.append(
                {
                    "kind": "req_id_mismatch",
                    "where": "manifest.req_id",
                    "detail": f"manifest.req_id={man_req} 与 spec.req_id={spec_req} 不一致",
                }
            )

    # spec 侧可被引用的标准全集:验收标准 ∪ NFR(用例/卡均可指向 NFR 这类横切条目)
    ac_ids = id_set(spec.get("acceptance_criteria"))
    nfr_ids = id_set(spec.get("nfr"))
    criteria_ids = ac_ids | nfr_ids

    # ② 每张卡引用的 acceptance_criteria 都须存在于 spec
    plan_card_ids: set[str] = set()
    for card in as_list(plan.get("cards")):
        if not isinstance(card, dict):
            continue
        cid = card.get("id") or "<无卡号>"
        plan_card_ids.add(cid)
        for ac in as_list(card.get("acceptance_criteria")):
            if ac not in criteria_ids:
                breaks.append(
                    {
                        "kind": "card_ac_missing",
                        "where": f"plan.card {cid}",
                        "detail": f"卡 {cid} 引用的验收标准 {ac} 不存在于 spec",
                    }
                )

    # ③ 每条 test-case 的 trace(R#AC)须:req_id 前缀对得上 + 标准存在于 spec
    for case in as_list(tests.get("cases")):
        if not isinstance(case, dict):
            continue
        tcid = case.get("id") or "<无用例号>"
        trace = case.get("trace")
        if not isinstance(trace, str) or not trace:
            breaks.append(
                {
                    "kind": "trace_malformed",
                    "where": f"test-case {tcid}",
                    "detail": f"用例 {tcid} 缺少 trace 字段",
                }
            )
            continue
        m = TRACE_RE.match(trace)
        if not m:
            breaks.append(
                {
                    "kind": "trace_malformed",
                    "where": f"test-case {tcid}",
                    "detail": f"用例 {tcid} 的 trace={trace!r} 不符合 'req_id#标准id' 形式",
                }
            )
            continue
        trace_req = m.group("req")
        trace_crit = m.group("crit")
        if trace_req != spec_req:
            breaks.append(
                {
                    "kind": "trace_req_mismatch",
                    "where": f"test-case {tcid}",
                    "detail": f"用例 {tcid} trace 前缀 {trace_req} 与 spec.req_id={spec_req} 不一致",
                }
            )
        if trace_crit not in criteria_ids:
            breaks.append(
                {
                    "kind": "trace_ac_missing",
                    "where": f"test-case {tcid}",
                    "detail": f"用例 {tcid} trace 指向的标准 {trace_crit} 不存在于 spec",
                }
            )

    # ④ 给 manifest 时:diff 声明的卡号都须存在于 plan
    if manifest is not None:
        for card_ref, src in manifest_card_refs(manifest):
            if card_ref not in plan_card_ids:
                breaks.append(
                    {
                        "kind": "diff_card_missing",
                        "where": f"manifest ({src})",
                        "detail": f"diff 声明的卡号 {card_ref} 不存在于 plan",
                    }
                )

    return breaks


def result_payload(status: str, breaks: list[dict]) -> dict:
    return {"status": status, "count": len(breaks), "breaks": breaks}


def emit_json(status: str, breaks: list[dict]) -> None:
    print(json.dumps(result_payload(status, breaks), ensure_ascii=False))


def write_json_out(path: str | None, status: str, breaks: list[dict]) -> None:
    if not path:
        return
    out = Path(path).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result_payload(status, breaks), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="追溯强制门禁 spec→plan→test→diff")
    parser.add_argument("--spec", required=True, help="spec.json 路径")
    parser.add_argument("--plan", required=True, help="plan.json 路径")
    parser.add_argument("--tests", required=True, help="test-cases.json 路径")
    parser.add_argument(
        "--manifest",
        default=None,
        help="可选 change-manifest.json,声明 diff 关联的任务卡号",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="stdout 输出单行 JSON(人读文本走 stderr)",
    )
    parser.add_argument(
        "--json-out",
        default=None,
        help="把 JSON 结果写入该路径(供 evolve/journal 归档)",
    )
    args = parser.parse_args()

    try:
        spec = load_json(args.spec, "spec")
        plan = load_json(args.plan, "plan")
        tests = load_json(args.tests, "test-cases")
        manifest = load_json(args.manifest, "manifest") if args.manifest else None
        breaks = collect_breaks(spec, plan, tests, manifest)
    except GateError as exc:
        print(f"[trace_gate] ERROR: {exc}", file=sys.stderr)
        if args.json:
            emit_json("error", [])
        write_json_out(args.json_out, "error", [])
        return 2

    if not breaks:
        msg = "[trace_gate] PASS — 追溯链完整 (spec↔plan↔test" + (
            "↔diff)" if manifest is not None else ")"
        )
        if args.json:
            print(msg, file=sys.stderr)
            emit_json("pass", [])
        else:
            print(msg)
        write_json_out(args.json_out, "pass", [])
        return 0

    print(f"[trace_gate] FAIL — 追溯断链 ({len(breaks)}):", file=sys.stderr)
    for item in breaks:
        print(f"  - [{item['kind']}] {item['where']}: {item['detail']}", file=sys.stderr)
    print(file=sys.stderr)
    print(
        "修复断点:令 req_id 一致 / 卡引用真实 AC / 用例 trace 指向 spec 存在的标准 / diff 卡号在 plan 内。",
        file=sys.stderr,
    )
    if args.json:
        emit_json("fail", breaks)
    write_json_out(args.json_out, "fail", breaks)
    return 1


if __name__ == "__main__":
    sys.exit(main())
