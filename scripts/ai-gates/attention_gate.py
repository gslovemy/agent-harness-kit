#!/usr/bin/env python3
"""Attention-economics review gate (pillar 3 · stdlib only).

把蓝图 §4 的『审查深度 = f(风险档 L0-L3, 信任档 T0-T3)』固化为可跑门禁:
稀缺的人审是预算,按 风险 × 信任 投放到刀刃上。

输入:
  --risk L0|L1|L2|L3                 需求/改动的风险档(必填)
  信任来源(二选一):
    --trust <0..1>                   直接给信任评分(来自支柱二 metrics)
    --metrics metrics.json --track <id>
                                     从 metrics.py 产物的 trust[] 里按 track 取 score
  --domain finance,2fa               可选;命中红线域强制深审
  --json                             stdout 输出一行 JSON

信任分箱(半开区间,自洽无缝无叠):
  score < 0.5        → T0
  0.5 <= score < 0.7 → T1
  0.7 <= score < 0.9 → T2
  score >= 0.9       → T3

决策矩阵(§4 四象限):
                 低风险 L0/L1            高风险 L2/L3
  高信任 T2/T3   自动放行 / 抽样验证      人审边界 + 门禁(light_review)
  低信任 T0/T1   门禁 + 轻审(light)      深审 + 强制人确认(deep_review)

红线(绝不因高信任降级):
  - risk == L3         → 永远 deep_review
  - domain 含 finance / 2fa(资金 / 2FA)→ 永远 deep_review
  无视任何信任分,红线优先于矩阵求值。

退出码: 0 = 已给出决策(含 deep_review,决策不是失败);2 = 输入非法/文件解析错。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VALID_RISK_TIERS = ("L0", "L1", "L2", "L3")

# 资金 / 2FA 类改动:蓝图红线,永远深审,不因高信任降级。
RED_LINE_DOMAINS = frozenset({"finance", "2fa"})

# 抽样比例:自动放行只做低比例漂移抽检(非阻塞);抽样验证按信任档给阻塞抽检比例。
AUDIT_DRIFT_RATE = 0.05
SAMPLE_RATE_BY_TIER = {"T3": 0.1, "T2": 0.25}


def trust_tier(score: float) -> str:
    """把 [0,1] 信任评分分箱到 T0-T3(半开区间,边界归上一档)。"""
    if score < 0.5:
        return "T0"
    if score < 0.7:
        return "T1"
    if score < 0.9:
        return "T2"
    return "T3"


def _is_high_trust(tier: str) -> bool:
    return tier in ("T2", "T3")


def _is_low_risk(risk: str) -> bool:
    return risk in ("L0", "L1")


def score_from_metrics(payload: object, track: str) -> tuple[float, str]:
    """从 metrics.py 产物的 trust[] 里按 track 取 score。

    找不到 track → 冷启动按最不信任处理(0.0 → T0),保守偏深审,
    返回一句说明,绝不静默当高信任。
    """
    if isinstance(payload, dict):
        for item in payload.get("trust") or []:
            if isinstance(item, dict) and item.get("track") == track:
                sc = item.get("score")
                # bool 是 int 子类,须显式排除,避免 score=true 被当 1.0 误升信任。
                if isinstance(sc, (int, float)) and not isinstance(sc, bool):
                    if 0.0 <= float(sc) <= 1.0:
                        return float(sc), f"metrics track={track!r} score={float(sc)}"
                break
    return 0.0, f"metrics track={track!r} 未找到评分 → 冷启动按 T0(0.0)保守处理"


def decide(risk: str, score: float, domains: frozenset[str]) -> dict:
    """核心矩阵求值。红线先判,命中即 deep_review,无视信任。"""
    tier = trust_tier(score)
    hit_domains = sorted(domains & RED_LINE_DOMAINS)

    # ---- 红线:任何信任都不能绕过 ----
    if risk == "L3":
        return {
            "decision": "deep_review",
            "reason": f"红线:risk=L3 高风险 → 强制深审 + 人确认(信任 {tier} 不降级)",
            "risk_tier": risk,
            "trust_tier": tier,
            "trust_score": round(score, 4),
            "red_line": True,
            "red_line_cause": "risk_L3",
            "domains_hit": hit_domains,
        }
    if hit_domains:
        return {
            "decision": "deep_review",
            "reason": (
                f"红线:命中资金/2FA 域 {hit_domains} → 强制深审 + 人确认"
                f"(信任 {tier} 不降级)"
            ),
            "risk_tier": risk,
            "trust_tier": tier,
            "trust_score": round(score, 4),
            "red_line": True,
            "red_line_cause": "domain",
            "domains_hit": hit_domains,
        }

    # ---- 非红线:风险 × 信任 四象限 ----
    high_trust = _is_high_trust(tier)
    low_risk = _is_low_risk(risk)
    base = {
        "risk_tier": risk,
        "trust_tier": tier,
        "trust_score": round(score, 4),
        "red_line": False,
        "red_line_cause": None,
        "domains_hit": hit_domains,
    }

    if high_trust and low_risk:
        # 高信任 + 低风险:自动放行 / 抽样验证。
        if tier == "T3" and risk == "L0":
            return {
                "decision": "auto_pass",
                "sample_rate": AUDIT_DRIFT_RATE,
                "reason": (
                    f"高信任 {tier} + 低风险 {risk} → 自动放行;"
                    f"背景漂移抽检 {AUDIT_DRIFT_RATE:.0%} 反哺信任(非阻塞)"
                ),
                **base,
            }
        rate = SAMPLE_RATE_BY_TIER[tier]
        return {
            "decision": "sample",
            "sample_rate": rate,
            "reason": (
                f"高信任 {tier} + 低风险 {risk} → 抽样验证 {rate:.0%}(阻塞抽检子集);"
                "抽检结果反哺信任评分防漂移"
            ),
            **base,
        }

    if high_trust and not low_risk:
        # 高信任 + 高风险(L2,L3 已被红线拦):人审边界 + 门禁。
        return {
            "decision": "light_review",
            "reason": f"高信任 {tier} + 高风险 {risk} → 人审边界(意图/高歧义处)+ 门禁",
            **base,
        }

    if not high_trust and low_risk:
        # 低信任 + 低风险:门禁 + 轻审。
        return {
            "decision": "light_review",
            "reason": f"低信任 {tier} + 低风险 {risk} → 门禁 + 轻审",
            **base,
        }

    # 低信任 + 高风险(L2):深审 + 强制人确认。
    return {
        "decision": "deep_review",
        "reason": f"低信任 {tier} + 高风险 {risk} → 深审 + 强制人确认",
        **base,
    }


def _resolve_score(args: argparse.Namespace) -> tuple[float | None, str, str | None]:
    """确定信任评分来源。返回 (score, source_note, err)。err 非空 = 输入非法。"""
    has_trust = args.trust is not None
    has_metrics = args.metrics is not None or args.track is not None

    if has_trust and has_metrics:
        return None, "", "信任来源冲突:--trust 与 --metrics/--track 只能二选一"
    if not has_trust and not has_metrics:
        return None, "", "必须提供信任来源:--trust <0..1> 或 --metrics <path> --track <id>"

    if has_trust:
        sc = args.trust
        if not (0.0 <= sc <= 1.0):
            return None, "", f"--trust={sc} 越界,须 ∈ [0,1]"
        return float(sc), f"--trust={sc}", None

    # metrics 路径
    if not args.metrics or not args.track:
        return None, "", "--metrics 与 --track 必须成对提供"
    p = Path(args.metrics).expanduser()
    if not p.is_file():
        return None, "", f"metrics 文件不存在: {args.metrics}"
    try:
        payload = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, "", f"metrics JSON 解析失败 ({args.metrics}): {exc}"
    score, note = score_from_metrics(payload, args.track)
    return score, note, None


def _parse_domains(raw: str | None) -> frozenset[str]:
    if not raw:
        return frozenset()
    return frozenset(d.strip().lower() for d in raw.split(",") if d.strip())


def print_human(result: dict, source_note: str) -> None:
    print(f"[attention] source: {source_note}")
    print(
        f"[attention] risk={result['risk_tier']} trust={result['trust_tier']}"
        f"(score={result['trust_score']}) domains_hit={result['domains_hit']}"
    )
    flag = " (RED-LINE)" if result.get("red_line") else ""
    print(f"[attention] decision: {result['decision']}{flag}")
    if "sample_rate" in result:
        print(f"[attention] sample_rate: {result['sample_rate']}")
    print(f"[attention] reason: {result['reason']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Attention-economics review gate (风险 × 信任 → 复审深度)"
    )
    parser.add_argument("--risk", required=True, help="风险档 L0|L1|L2|L3")
    parser.add_argument("--trust", type=float, default=None, help="信任评分 0..1")
    parser.add_argument("--metrics", default=None, help="metrics.py 产物 JSON 路径")
    parser.add_argument("--track", default=None, help="metrics trust[] 里的 track id")
    parser.add_argument("--domain", default=None, help="逗号分隔域,如 finance,2fa")
    parser.add_argument("--json", action="store_true", help="stdout 输出一行 JSON")
    args = parser.parse_args(argv)

    risk = args.risk.strip().upper()
    if risk not in VALID_RISK_TIERS:
        print(
            f"[attention] ERROR: --risk={args.risk!r} 非法,须 ∈ {list(VALID_RISK_TIERS)}",
            file=sys.stderr,
        )
        return 2

    score, source_note, err = _resolve_score(args)
    if err:
        print(f"[attention] ERROR: {err}", file=sys.stderr)
        return 2
    assert score is not None  # err is None ⇒ score set

    domains = _parse_domains(args.domain)
    result = decide(risk, score, domains)
    result["source"] = source_note

    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print_human(result, source_note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
