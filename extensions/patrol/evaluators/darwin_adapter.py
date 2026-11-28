#!/usr/bin/env python3
"""Skill anti-degradation ratchet evaluator (structural + pluggable darwin blind judge).

Ensures any automated Skill update strictly improves or preserves quality without regressions.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any


SOFT_WORDING_RE = re.compile(r"(建议可以考虑|视情况而定|灵活把握|根据情况自行决定|可以考虑)")
STEP_RE = re.compile(r"(?m)^\s*(?:\d+\.|Step\s+\d+|##\s*\d+)")
FAILURE_BRANCH_RE = re.compile(r"(失败|报错|异常|回滚|兜底|fallback|error|fail|不通过)", re.IGNORECASE)
BLACKLIST_RE = re.compile(r"(禁止|严禁|不要做|反例|红线|never|do not|forbidden)", re.IGNORECASE)
CHECKPOINT_RE = re.compile(r"(CHECKPOINT|STOP|🔴|人工确认|用户确认|显式确认)", re.IGNORECASE)
RUNTIME_LOCK_RE = re.compile(r"(Cursor\s+only|Claude\s+Code\s+only|仅限\s*Claude\s*Code|仅限\s*Cursor)", re.IGNORECASE)


def score_skill_structural(text: str, max_bytes: int = 4096) -> dict[str, Any]:
    """Deterministic 100-point rubric inspired by SkillLens + Kit thin-shell budget."""
    size = len(text.encode("utf-8"))
    dims: dict[str, float] = {}

    # 1. Frontmatter (15)
    has_fm = text.startswith("---\n") and "\n---" in text[4:]
    has_name = bool(re.search(r"(?m)^name:\s*\S+", text))
    has_desc = bool(re.search(r"(?m)^description:\s*\S+", text))
    dims["frontmatter"] = 15.0 if (has_fm and has_name and has_desc) else (7.0 if has_fm else 0.0)

    # 2. Thin-shell budget (20)
    if size <= max_bytes:
        dims["thin_shell_budget"] = 20.0
    elif size <= int(max_bytes * 1.25):
        dims["thin_shell_budget"] = 10.0
    else:
        dims["thin_shell_budget"] = 0.0

    # 3. Workflow clarity (15)
    steps = len(STEP_RE.findall(text))
    dims["workflow_clarity"] = min(15.0, steps * 5.0)

    # 4. Failure mode encoding (15)
    dims["failure_modes"] = 15.0 if FAILURE_BRANCH_RE.search(text) else 0.0

    # 5. Anti-pattern / blacklist (15)
    dims["blacklist"] = 15.0 if BLACKLIST_RE.search(text) else 0.0

    # 6. Explicit checkpoints & actionable specificity (10)
    soft_hits = len(SOFT_WORDING_RE.findall(text))
    cp_score = 5.0 if CHECKPOINT_RE.search(text) else 2.0
    spec_score = max(0.0, 5.0 - soft_hits * 2.0)
    dims["specificity_and_checkpoints"] = cp_score + spec_score

    # 7. Runtime neutrality (10)
    dims["runtime_neutrality"] = 0.0 if RUNTIME_LOCK_RE.search(text) else 10.0

    total = round(sum(dims.values()), 2)
    return {"total": total, "bytes": size, "dimensions": dims}


def evaluate_skill_change(
    before_text: str,
    after_text: str,
    mode: str = "structural",
    prompts_path: Path | None = None,
    min_delta: float = 0.0,
    max_bytes: int = 4096,
) -> dict[str, Any]:
    """Compare before/after Skill text. Returns accepted=False on any regression."""
    before = score_skill_structural(before_text, max_bytes=max_bytes)
    after = score_skill_structural(after_text, max_bytes=max_bytes)
    regressions = [
        k for k in before["dimensions"] if after["dimensions"][k] < before["dimensions"][k]
    ]
    delta = round(after["total"] - before["total"], 2)
    degraded = False

    if mode == "darwin":
        eval_cmd = os.environ.get("KIT_DARWIN_EVAL_CMD", "").strip()
        if eval_cmd:
            cmd = shlex.split(eval_cmd)
            if prompts_path and prompts_path.is_file():
                cmd.extend(["--prompts", str(prompts_path)])
            proc = subprocess.run(
                cmd,
                input=json.dumps({"before": before_text, "after": after_text}, ensure_ascii=False),
                text=True,
                capture_output=True,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                try:
                    ext = json.loads(proc.stdout)
                    ext_delta = float(ext.get("delta", 0.0))
                    ext_reg = list(ext.get("regressions") or [])
                    req_delta = max(min_delta, 2.0)
                    accepted = (ext_delta >= req_delta) and not ext_reg and not regressions
                    return {
                        "mode": "darwin",
                        "before_score": ext.get("before_score", before["total"]),
                        "after_score": ext.get("after_score", after["total"]),
                        "delta": ext_delta,
                        "regressions": sorted(set(regressions + ext_reg)),
                        "accepted": accepted,
                        "degraded_to_structural": False,
                    }
                except (ValueError, json.JSONDecodeError):
                    degraded = True
            else:
                degraded = True
        else:
            degraded = True

    accepted = (delta >= min_delta) and not regressions and after["dimensions"]["thin_shell_budget"] >= 20.0
    return {
        "mode": "structural",
        "before_score": before["total"],
        "after_score": after["total"],
        "delta": delta,
        "regressions": regressions,
        "accepted": accepted,
        "degraded_to_structural": degraded,
    }
