#!/usr/bin/env python3
"""Coverage / mutation quality gate — 用例质量门禁(纯 stdlib 脚手架).

蓝图 §8「测试分层 + 用例生命周期」的落地:门禁不只看「用例跑没跑过」,还看
**用例质量**——防 AI 生成的用例镜像代码而非验证规格(同义反复)。两把尺:
  ① 覆盖增量:新增/改动文件的行覆盖率 < 阈值(默认 0.8)→ 失败(新代码没被测到)。
  ② 变异得分:killed/total < 阈值(默认 0.6)→ 失败(用例杀不死变异 = 断言太弱)。
说明见 .agents/kit/docs/specs/substrate/testing/test-quality.md。

读一份「覆盖/变异报告」JSON(schema 见下),按阈值判定。报告缺失时**优雅跳过**
(退 0)——因为工作流尚未采用时无对象可判,这是**过渡态**;采用后应传
`--require-report` 让「缺报告」由静默放行变为失败(见文档「防永久绕过」)。

报告 schema(自定义,兼容 lcov 摘要思路):
  {
    "req_id": "R-123",                 # 可选,便于追溯
    "files": [
      {"path": "lib/features/x.dart",  # 文件路径
       "covered": 80, "total": 100,    # 命中行 / 可覆盖行
       "changed": true}                # 可选:本次 diff 新增/改动
    ],
    "mutation": {"killed": 30, "total": 50}   # 可选;缺该字段则跳过变异判定
  }

评判范围:
  - 覆盖:若有文件标了 "changed": true,只评这些「新增/改动文件」;否则评全部
    files(视为报告方已自行圈定范围)。total<=0 的文件无可覆盖行,跳过不算失败。
  - 变异:整份报告一个 mutation 分数;缺 mutation 或 total<=0 → 跳过变异判定。

Usage:
  coverage_gate.py [--report PATH] [--min-coverage 0.8] [--min-mutation 0.6]
                   [--require-report] [--json] [--json-out PATH]

报告路径解析:--report → COVERAGE_REPORT 环境变量 → (无则视为「未提供」跳过)。

Exit codes:
  0  通过 / 跳过(报告缺失且未 --require-report,或无可判对象)
  1  失败(覆盖不足 / 变异不足 / --require-report 但报告缺失)
  2  用法或输入错(阈值越界、坏 JSON、顶层非对象、报告存在但读失败)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

EPS = 1e-9  # 浮点边界:ratio 恰等于阈值算通过


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def resolve_report_path(explicit: str | None) -> Path | None:
    """--report → COVERAGE_REPORT env → None(未提供)。"""
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("COVERAGE_REPORT")
    if env:
        return Path(env).expanduser()
    return None


def load_report(path: Path | None) -> tuple[dict | None, str]:
    """读并解析报告。返回 (report, status)。

    status ∈ {"ok", "missing", "error"}:
      - missing:未提供路径,或路径不存在 → 交由调用方决定跳过/强制。
      - error :文件存在但读失败 / 坏 JSON / 顶层非对象 → 退出码 2。
    """
    if path is None or not path.exists():
        return None, "missing"
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None, "error"
    if raw.strip() == "":
        return None, "error"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, "error"
    if not isinstance(data, dict):
        return None, "error"
    return data, "ok"


def _as_number(value: object) -> float | None:
    if isinstance(value, bool):  # bool 是 int 子类,业务上不该当数字
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _coverage_scope(files: list) -> list[dict]:
    """有文件标 changed=true → 只评这些;否则评全部(报告方已圈定范围)。"""
    valid = [f for f in files if isinstance(f, dict)]
    changed = [f for f in valid if f.get("changed") is True]
    return changed if changed else valid


def evaluate(report: dict, min_coverage: float, min_mutation: float) -> tuple[str, dict]:
    """纯函数判定。返回 (status, details);status ∈ {"pass","fail"}。

    details = {
      "coverage": {"evaluated": n, "failures": [...], "aggregate": ratio|None},
      "mutation": {"score": r|None, "evaluated": bool, "failure": {...}|None},
    }
    """
    files = report.get("files")
    files = files if isinstance(files, list) else []
    scope = _coverage_scope(files)

    cov_failures: list[dict] = []
    sum_cov = 0.0
    sum_tot = 0.0
    for f in scope:
        total = _as_number(f.get("total"))
        if total is None or total <= 0:
            continue  # 无可覆盖行,不作数
        covered = _as_number(f.get("covered")) or 0.0
        covered = max(0.0, min(covered, total))  # 夹紧到 [0,total],防脏数据
        ratio = covered / total
        sum_cov += covered
        sum_tot += total
        if ratio + EPS < min_coverage:
            cov_failures.append(
                {
                    "path": f.get("path", "?"),
                    "covered": covered,
                    "total": total,
                    "ratio": round(ratio, 4),
                    "threshold": min_coverage,
                }
            )
    aggregate = round(sum_cov / sum_tot, 4) if sum_tot > 0 else None

    mutation = report.get("mutation")
    mut_score: float | None = None
    mut_evaluated = False
    mut_failure: dict | None = None
    if isinstance(mutation, dict):
        mtotal = _as_number(mutation.get("total"))
        if mtotal is not None and mtotal > 0:
            mkilled = _as_number(mutation.get("killed")) or 0.0
            mkilled = max(0.0, min(mkilled, mtotal))
            mut_score = round(mkilled / mtotal, 4)
            mut_evaluated = True
            if (mkilled / mtotal) + EPS < min_mutation:
                mut_failure = {
                    "killed": mkilled,
                    "total": mtotal,
                    "score": mut_score,
                    "threshold": min_mutation,
                }

    status = "fail" if (cov_failures or mut_failure) else "pass"
    details = {
        "coverage": {
            "evaluated": len([f for f in scope if isinstance(f, dict)]),
            "scored": int(sum_tot > 0),
            "aggregate": aggregate,
            "failures": cov_failures,
        },
        "mutation": {
            "evaluated": mut_evaluated,
            "score": mut_score,
            "failure": mut_failure,
        },
    }
    return status, details


def _emit_json(payload: dict, to_stdout: bool) -> None:
    line = json.dumps(payload, ensure_ascii=False)
    if to_stdout:
        print(line)


def write_json_out(path: str | None, payload: dict) -> None:
    if not path:
        return
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Coverage / mutation quality gate (用例质量门禁)"
    )
    parser.add_argument("--report", default=None, help="覆盖/变异报告 JSON 路径")
    parser.add_argument(
        "--min-coverage",
        type=float,
        default=0.8,
        help="新增/改动文件行覆盖率下限(默认 0.8)",
    )
    parser.add_argument(
        "--min-mutation",
        type=float,
        default=0.6,
        help="变异得分(killed/total)下限(默认 0.6);报告缺 mutation 则跳过该判定",
    )
    parser.add_argument(
        "--require-report",
        action="store_true",
        help="报告缺失即失败(退 1);工作流采用覆盖后应开启,防「无报告永久绕过」",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="stdout 输出一行 JSON(人读文本走 stderr)",
    )
    parser.add_argument("--json-out", default=None, help="把 JSON 结果写到此路径")
    args = parser.parse_args(argv)

    # 阈值越界 → 用法错
    for name, val in (("--min-coverage", args.min_coverage), ("--min-mutation", args.min_mutation)):
        if not (0.0 <= val <= 1.0):
            msg = f"[coverage_gate] ERROR: {name} 须在 [0,1],得到 {val}"
            print(msg, file=sys.stderr)
            payload = {"status": "error", "error": msg}
            _emit_json(payload, args.json)
            write_json_out(args.json_out, payload)
            return 2

    path = resolve_report_path(args.report)
    report, load_status = load_report(path)

    if load_status == "error":
        msg = f"[coverage_gate] ERROR: 报告存在但无法解析: {path}"
        print(msg, file=sys.stderr)
        payload = {"status": "error", "report": str(path), "error": "unreadable-or-bad-json"}
        _emit_json(payload, args.json)
        write_json_out(args.json_out, payload)
        return 2

    if load_status == "missing":
        if args.require_report:
            msg = "[coverage_gate] FAIL — 未提供覆盖报告,但已 --require-report(采用态强制)"
            print(msg, file=sys.stderr)
            payload = {"status": "fail", "reason": "report-missing-but-required"}
            _emit_json(payload, args.json)
            write_json_out(args.json_out, payload)
            return 1
        msg = "[coverage_gate] SKIP — 未提供覆盖报告 → 跳过(退 0)。工作流采用覆盖后请传 --require-report。"
        if args.json:
            print(msg, file=sys.stderr)
        else:
            print(msg)
        payload = {"status": "skip", "reason": "no-report"}
        _emit_json(payload, args.json)
        write_json_out(args.json_out, payload)
        return 0

    status, details = evaluate(report, args.min_coverage, args.min_mutation)
    payload = {
        "status": status,
        "report": str(path),
        "req_id": report.get("req_id"),
        "min_coverage": args.min_coverage,
        "min_mutation": args.min_mutation,
        "details": details,
    }

    if status == "pass":
        cov = details["coverage"]
        mut = details["mutation"]
        cov_note = f"覆盖 agg={cov['aggregate']}(评 {cov['evaluated']} 文件)"
        mut_note = f"变异 {mut['score']}" if mut["evaluated"] else "变异未提供(跳过)"
        msg = f"[coverage_gate] PASS — {cov_note};{mut_note}"
        if args.json:
            print(msg, file=sys.stderr)
        else:
            print(msg)
        _emit_json(payload, args.json)
        write_json_out(args.json_out, payload)
        return 0

    print("[coverage_gate] FAIL — 用例质量未达阈值:", file=sys.stderr)
    for f in details["coverage"]["failures"]:
        print(
            f"  - 覆盖不足 {f['path']}: {f['ratio']} < {f['threshold']} "
            f"({int(f['covered'])}/{int(f['total'])})",
            file=sys.stderr,
        )
    mf = details["mutation"]["failure"]
    if mf:
        print(
            f"  - 变异不足: {mf['score']} < {mf['threshold']} "
            f"({int(mf['killed'])}/{int(mf['total'])})",
            file=sys.stderr,
        )
    print(
        "补测:覆盖增量证明新代码被执行,变异证明断言真能抓错;两者都不足 = 用例可能同义反复。",
        file=sys.stderr,
    )
    _emit_json(payload, args.json)
    write_json_out(args.json_out, payload)
    return 1


if __name__ == "__main__":
    sys.exit(main())
