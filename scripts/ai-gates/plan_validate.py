#!/usr/bin/env python3
"""Plan + test-cases validator (stdlib only).

校验阶段 2 的两份产物,把蓝图 §5.1 的 handoff 断言固化为可跑门禁:
  - plan.json      : cards ≤ 5;每卡 risk_tier 合法、acceptance_criteria 非空、blast_radius 非空。
  - test-cases.json: 每条用例结构完整(id/trace/given/expect/status)。
  - 给定 --spec spec.json 时:每卡引用的 criteria 与每条用例 trace 的 # 后半段,
    都必须指向 spec.acceptance_criteria 中存在的 AC-id(追溯主线不许悬空)。

数据契约(与 spec/test-cases schema 一致):
  spec.json       : {"req_id":"R-123","acceptance_criteria":[{"id":"AC-1",...}], "nfr":[...]}
  plan.json       : {"req_id":"R-123","cards":[{"id","title","acceptance_criteria":[],"blast_radius":[],"risk_tier"}]}
  test-cases.json : {"req_id":"R-123","cases":[{"id","trace":"R-123#AC-1","given","expect","status"}]}

Usage:
  plan_validate.py --plan plan.json --test-cases test-cases.json [--spec spec.json] [--json] [--json-out PATH]

退出码: 0 = 全部通过;1 = 有违规;2 = 用法/文件/JSON 解析错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

MAX_CARDS = 5
VALID_RISK_TIERS = ("L0", "L1", "L2", "L3")
VALID_CASE_STATUS = ("draft", "failing", "passing")


def _load_json(path: str) -> tuple[object | None, str | None]:
    p = Path(path).expanduser()
    if not p.is_file():
        return None, f"文件不存在: {path}"
    try:
        return json.loads(p.read_text(encoding="utf-8")), None
    except json.JSONDecodeError as exc:
        return None, f"JSON 解析失败 ({path}): {exc}"


def _violation(code: str, where: str, msg: str) -> dict:
    return {"code": code, "where": where, "msg": msg}


def trace_ac_id(trace: str) -> str:
    """从 trace 取验收标准 id: 'R-123#AC-1' -> 'AC-1';无 # 则整体视为 id。"""
    return trace.rsplit("#", 1)[-1] if "#" in trace else trace


def collect_spec_ac_ids(spec: object) -> set[str]:
    ids: set[str] = set()
    if isinstance(spec, dict):
        for ac in spec.get("acceptance_criteria") or []:
            if isinstance(ac, dict) and isinstance(ac.get("id"), str):
                ids.add(ac["id"])
    return ids


def validate_plan(plan: object, spec_ac_ids: set[str] | None) -> list[dict]:
    v: list[dict] = []
    if not isinstance(plan, dict):
        return [_violation("plan_not_object", "plan", "plan.json 顶层必须是对象")]

    if not isinstance(plan.get("req_id"), str) or not plan.get("req_id"):
        v.append(_violation("plan_no_req_id", "plan.req_id", "缺 req_id 或为空"))

    cards = plan.get("cards")
    if not isinstance(cards, list) or not cards:
        v.append(_violation("plan_no_cards", "plan.cards", "cards 缺失或为空数组"))
        return v

    if len(cards) > MAX_CARDS:
        v.append(
            _violation(
                "plan_too_many_cards",
                "plan.cards",
                f"cards={len(cards)} 超过上限 {MAX_CARDS};粒度过粗应拆需求",
            )
        )

    for i, card in enumerate(cards):
        where = f"plan.cards[{i}]"
        if not isinstance(card, dict):
            v.append(_violation("card_not_object", where, "卡必须是对象"))
            continue
        cid = card.get("id") if isinstance(card.get("id"), str) else where
        where = f"plan.cards[{cid}]"

        ac = card.get("acceptance_criteria")
        if not isinstance(ac, list) or not ac:
            v.append(
                _violation("card_empty_acceptance", where, "acceptance_criteria 缺失或为空")
            )
            ac = []

        blast = card.get("blast_radius")
        if not isinstance(blast, list) or not blast:
            v.append(
                _violation("card_empty_blast_radius", where, "blast_radius 缺失或为空")
            )

        rt = card.get("risk_tier")
        if rt not in VALID_RISK_TIERS:
            v.append(
                _violation(
                    "card_bad_risk_tier",
                    where,
                    f"risk_tier={rt!r} 非法,须 ∈ {list(VALID_RISK_TIERS)}",
                )
            )

        if spec_ac_ids is not None:
            for ref in ac:
                if isinstance(ref, str) and ref not in spec_ac_ids:
                    v.append(
                        _violation(
                            "card_ac_not_in_spec",
                            where,
                            f"引用的验收标准 {ref!r} 不在 spec 中",
                        )
                    )
    return v


def validate_test_cases(tc: object, spec_ac_ids: set[str] | None) -> list[dict]:
    v: list[dict] = []
    if not isinstance(tc, dict):
        return [_violation("tc_not_object", "test-cases", "test-cases.json 顶层必须是对象")]

    if not isinstance(tc.get("req_id"), str) or not tc.get("req_id"):
        v.append(_violation("tc_no_req_id", "test-cases.req_id", "缺 req_id 或为空"))

    cases = tc.get("cases")
    if not isinstance(cases, list):
        v.append(_violation("tc_no_cases", "test-cases.cases", "cases 缺失或非数组"))
        return v

    for i, case in enumerate(cases):
        where = f"test-cases.cases[{i}]"
        if not isinstance(case, dict):
            v.append(_violation("tc_case_not_object", where, "用例必须是对象"))
            continue
        cid = case.get("id") if isinstance(case.get("id"), str) else where
        where = f"test-cases.cases[{cid}]"

        trace = case.get("trace")
        if not isinstance(trace, str) or not trace:
            v.append(_violation("tc_case_no_trace", where, "缺 trace 或为空"))
            trace = None

        status = case.get("status")
        if status not in VALID_CASE_STATUS:
            v.append(
                _violation(
                    "tc_bad_status",
                    where,
                    f"status={status!r} 非法,须 ∈ {list(VALID_CASE_STATUS)}",
                )
            )

        if spec_ac_ids is not None and trace:
            ac_id = trace_ac_id(trace)
            if ac_id not in spec_ac_ids:
                v.append(
                    _violation(
                        "tc_trace_not_in_spec",
                        where,
                        f"trace {trace!r} 指向的验收标准 {ac_id!r} 不在 spec 中",
                    )
                )
    return v


def result_payload(status: str, violations: list[dict]) -> dict:
    return {"status": status, "count": len(violations), "violations": violations}


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan + test-cases validator")
    parser.add_argument("--plan", required=True, help="plan.json 路径")
    parser.add_argument("--test-cases", required=True, help="test-cases.json 路径")
    parser.add_argument("--spec", default=None, help="spec.json 路径(开启追溯校验)")
    parser.add_argument("--json", action="store_true", help="stdout 输出一行 JSON")
    parser.add_argument("--json-out", default=None, help="把 JSON 结果写到该路径")
    args = parser.parse_args()

    plan, err = _load_json(args.plan)
    if err:
        print(f"[plan_validate] ERROR: {err}", file=sys.stderr)
        return 2
    tc, err = _load_json(args.test_cases)
    if err:
        print(f"[plan_validate] ERROR: {err}", file=sys.stderr)
        return 2

    spec_ac_ids: set[str] | None = None
    if args.spec:
        spec, err = _load_json(args.spec)
        if err:
            print(f"[plan_validate] ERROR: {err}", file=sys.stderr)
            return 2
        spec_ac_ids = collect_spec_ac_ids(spec)

    violations = validate_plan(plan, spec_ac_ids) + validate_test_cases(tc, spec_ac_ids)
    status = "pass" if not violations else "fail"

    if args.json_out:
        out = Path(args.json_out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(result_payload(status, violations), ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )

    if not violations:
        msg = "[plan_validate] PASS"
        if args.json:
            print(msg, file=sys.stderr)
            print(json.dumps(result_payload(status, violations), ensure_ascii=False))
        else:
            print(msg)
        return 0

    print(f"[plan_validate] FAIL — {len(violations)} 处违规:", file=sys.stderr)
    for item in violations:
        print(f"  - {item['code']}  {item['where']}  {item['msg']}", file=sys.stderr)
    if args.json:
        print(json.dumps(result_payload(status, violations), ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(main())
