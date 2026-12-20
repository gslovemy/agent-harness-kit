#!/usr/bin/env python3
"""Spec lint — validate a spec.json against the AI-SDLC stage-1 handoff contract.

stdlib only. See .agents/kit/docs/specs/substrate/spec/spec.schema.json for the shape and
doc/ai-sdlc-blueprint.md §5.1 / §7 for the contract:
  阶段1「需求」handoff:spec 必须有验收标准 + 风险面;资金域(domain 含 finance)必须带 NFR。

Shared contract (M1/M2/M6):
  {"req_id","goal","scope","risk_tier","domain":[...],
   "acceptance_criteria":[{"id","text","nfr"}],"nfr":[{"id","text"}]}

Fails (exit 1) if any of:
  - acceptance_criteria 缺失或为空
  - risk_tier(风险面) 缺失或为空
  - scope 缺失或为空
  - domain 含 "finance" 但 nfr 缺失或为空

Usage:
  spec_lint.py SPEC.json [--json]
  spec_lint.py -            # read spec.json from stdin

Exit codes:
  0  通过
  1  失败(spec 可解析但不合规,列出缺失项)
  2  用法错 / 输入错(参数缺失、文件不存在、非法 JSON、顶层非对象)
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _is_empty(value: object) -> bool:
    """None、空串、纯空白串、空 list/dict 都算「缺失」。"""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, dict, tuple, set)):
        return len(value) == 0
    return False


def _missing_list(value: object) -> bool:
    """契约里必须是「非空数组」的字段:非 list(如误写成字符串)或空 → 算缺失。"""
    return not isinstance(value, list) or len(value) == 0


def check_spec(spec: dict) -> list[dict]:
    """返回缺失项列表(空列表=合规)。每项 {"field","msg"}。"""
    missing: list[dict] = []

    if _missing_list(spec.get("acceptance_criteria")):
        missing.append(
            {
                "field": "acceptance_criteria",
                "msg": "缺少验收标准 acceptance_criteria(至少 1 条,须为数组)",
            }
        )

    if _is_empty(spec.get("risk_tier")):
        missing.append(
            {
                "field": "risk_tier",
                "msg": "缺少风险面 risk_tier(如 L0/L1/L2/L3)",
            }
        )

    if _is_empty(spec.get("scope")):
        missing.append({"field": "scope", "msg": "缺少范围 scope"})

    domain = spec.get("domain")
    if isinstance(domain, str):
        domain_list = [domain]
    elif isinstance(domain, list):
        domain_list = domain
    else:
        domain_list = []
    if "finance" in domain_list and _missing_list(spec.get("nfr")):
        missing.append(
            {
                "field": "nfr",
                "msg": "资金域(domain 含 finance)必须带 NFR,nfr 不可为空",
            }
        )

    return missing


def load_spec(path_arg: str) -> tuple[dict | None, str | None]:
    """读取并解析 spec。返回 (spec, error)。error 非 None 时为输入错(退出码 2)。"""
    try:
        if path_arg == "-":
            raw = sys.stdin.read()
        else:
            p = Path(path_arg).expanduser()
            if not p.is_file():
                return None, f"文件不存在: {path_arg}"
            raw = p.read_text(encoding="utf-8")
    except OSError as exc:
        return None, f"读取失败: {exc}"

    if raw.strip() == "":
        return None, "输入为空,不是合法 spec.json"

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, f"非法 JSON: {exc}"

    if not isinstance(data, dict):
        return None, "spec 顶层必须是 JSON 对象"

    return data, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Lint a spec.json against the AI-SDLC stage-1 handoff contract",
    )
    parser.add_argument("spec", help="Path to spec.json ('-' for stdin)")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit one-line JSON on stdout (human text stays on stderr)",
    )
    args = parser.parse_args(argv)

    spec, err = load_spec(args.spec)
    if err is not None:
        payload = {"status": "error", "spec": args.spec, "error": err, "missing": []}
        if args.json:
            print(f"[spec_lint] ERROR: {err}", file=sys.stderr)
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print(f"[spec_lint] ERROR: {err}", file=sys.stderr)
        return 2

    missing = check_spec(spec)
    status = "pass" if not missing else "fail"
    payload = {
        "status": status,
        "spec": args.spec,
        "req_id": spec.get("req_id"),
        "missing": missing,
    }

    if not missing:
        msg = "[spec_lint] PASS — 验收标准/风险面齐备"
        if args.json:
            print(msg, file=sys.stderr)
            print(json.dumps(payload, ensure_ascii=False))
        else:
            print(msg)
        return 0

    print(f"[spec_lint] FAIL — 缺失 {len(missing)} 项:", file=sys.stderr)
    for item in missing:
        print(f"  - {item['field']}: {item['msg']}", file=sys.stderr)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False))
    return 1


if __name__ == "__main__":
    sys.exit(main())
