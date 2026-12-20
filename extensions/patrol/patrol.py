#!/usr/bin/env python3
"""Pluggable periodic patrol & ratchet-guarded self-upgrade engine for Agent Harness Kit.

Never modifies `main` directly and never auto-edits `stable` / `always_on` constitution rules.
Supports manual invocation, GitHub Actions, macOS launchd (isolated worktree), and git post-merge hook.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


KIT_ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"无法加载模块: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


OUTPUT = _load("kit_cli_output_patrol", KIT_ROOT / "core/cli/output.py")
SUPPLEMENT = _load("kit_supplement_patrol", KIT_ROOT / "core/cli/supplement.py")
UPGRADE = _load("kit_upgrade_patrol", KIT_ROOT / "core/cli/upgrade.py")
TOKEN_GATE = _load("kit_token_gate_patrol", KIT_ROOT / "core/cli/token_budget_gate.py")
CONTRACT_GATE = _load("kit_contract_gate_patrol", KIT_ROOT / "core/cli/contract_gate.py")
CHECK_ADAPTERS = _load("kit_check_adapters_patrol", KIT_ROOT / "core/cli/check_adapters.py")
DRIVERS = _load("kit_patrol_drivers", Path(__file__).with_name("drivers.py"))
EVALUATOR = _load("kit_patrol_darwin", Path(__file__).parent / "evaluators/darwin_adapter.py")


def _load_resolver(root: Path):
    candidates = (
        root / ".agents/kit/scripts/ai-config/resolve_pack.py",
        root / "scripts/ai-config/resolve_pack.py",
        KIT_ROOT / "scripts/ai-config/resolve_pack.py",
    )
    for path in candidates:
        if path.is_file():
            return _load("kit_resolve_pack_patrol", path)
    raise FileNotFoundError("缺少 resolve_pack.py")


def _run_evolve_readonly(root: Path, subcmd: str) -> dict[str, Any]:
    evolve_py = root / ".agents/kit/scripts/ai-gates/evolve_propose.py"
    if not evolve_py.is_file():
        evolve_py = KIT_ROOT / "scripts/ai-gates/evolve_propose.py"
    if not evolve_py.is_file():
        return {}
    proc = subprocess.run(
        ["python3", str(evolve_py), subcmd, "--root", str(root), "--json"],
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return {}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {}


def _render_report_md(report: dict[str, Any]) -> str:
    lines = [
        f"# Kit Patrol 巡检报告（{report['generated_at']}）",
        "",
        f"- **项目包**：`{report['project_id']}`（模式：`{report['mode']}`）",
        f"- **Kit 版本**：项目 `{report['kit_version_meta']}` / 当前 Kit `{report['kit_version_current']}`",
        f"- **隔离分支**：`{report.get('branch') or '未创建（只读或无修复）'}`",
        f"- **棘轮门禁结果**：`{'PASS' if report['ratchet_passed'] else 'ROLLED_BACK'}`",
        "",
        "## L1 · 机械确定性发现与修复",
    ]
    for item in report["l1_actions"] or ["（无）"]:
        lines.append(f"- {item}")
    lines.extend(["", "## L2 · 有界增量与 Skill 升级"])
    for item in report["l2_actions"] or ["（无）"]:
        lines.append(f"- {item}")
    lines.extend(["", "## L3 · 底线与退化告警（需人工确认）"])
    for item in report["l3_alerts"] or ["（无）"]:
        lines.append(f"- {item}")
    return "\n".join(lines) + "\n"


def _apply_upgrades_in_workspace(
    work_root: Path,
    mode: str,
    skill_eval: str,
) -> dict[str, Any]:
    resolver = _load_resolver(work_root)
    info = resolver.resolve(work_root)
    pack = Path(info["pack_path"])
    meta_path = Path(info["meta_file"])
    meta = resolver.parse_simple_yaml(meta_path)

    kit_ver_file = work_root / ".agents/kit/VERSION"
    current_kit_ver = (
        kit_ver_file.read_text(encoding="utf-8").strip()
        if kit_ver_file.is_file()
        else UPGRADE.default_kit_version()
    )
    declared_ver = info.get("kit_version_meta") or ""

    scan = SUPPLEMENT.scan_gaps(work_root)
    demote = _run_evolve_readonly(work_root, "demote")
    measure = _run_evolve_readonly(work_root, "measure")

    l1_actions: list[str] = []
    l2_actions: list[str] = []
    l3_alerts: list[str] = []
    changed = False

    # Classify L3 alerts (never auto-edit; match both English and legacy Chinese messages)
    for err in scan["degradations"]:
        if any(
            k in err
            for k in (
                "Always-on rule",
                "Skill size exceeds budget",
                "常驻规则",
                "Skill 体积超标",
            )
        ):
            l3_alerts.append(err)
    if (demote.get("journal_files") or 0) >= 2:
        for dead in demote.get("dead_rules") or []:
            l3_alerts.append(f"Dead rule candidate (zero hits): {dead['id']} — human confirmation required to retire")
    for rule_m in measure.get("rules") or []:
        if rule_m.get("trend") == "up":
            l3_alerts.append(f"Recurrence trend rising: {rule_m['id']} ({rule_m['before']}->{rule_m['after']}) — review rule effectiveness")

    # Execute L1 deterministic repairs if mode != report_only
    if mode in {"l1_auto", "l1_auto_l2_pr"}:
        if declared_ver and declared_ver != current_kit_ver:
            if UPGRADE.update_version(meta_path, current_kit_ver):
                l1_actions.append(f"Synced kit.version: {declared_ver} -> {current_kit_ver}")
                changed = True

        needs_ssot_or_adapter = bool(scan["adapter_errors"]) or any(
            ("SSOT missing entry" in e or "SSOT 漏登记" in e) for e in scan["degradations"]
        )
        if needs_ssot_or_adapter:
            SUPPLEMENT.apply_sync(work_root)
            l1_actions.append("Recompiled four-IDE adapters and synced AGENTS.md + rule-tiers.json")
            changed = True
    else:
        if declared_ver and declared_ver != current_kit_ver:
            l1_actions.append(f"[report-only] kit.version drift: {declared_ver} -> {current_kit_ver}")
        for err in scan["adapter_errors"]:
            l1_actions.append(f"[report-only] adapter drift: {err}")

    # Execute L2 bounded experimental scaffolds when mode == l1_auto_l2_pr
    ratchet_evals: list[dict[str, Any]] = []
    if mode == "l1_auto_l2_pr":
        for gap in scan["gaps"]:
            if gap["source"] == "stack_drift" and gap["track"] in {"B", "C"}:
                try:
                    sc = SUPPLEMENT.scaffold_item(
                        root=work_root,
                        track=gap["track"],
                        slug=gap["suggested_id"],
                        description=gap["reason"],
                        scope="on_demand",
                        tier="experimental",
                    )
                    # Ratchet 3: Evaluate new skill quality before accepting
                    if gap["track"] == "C":
                        skill_path = pack / "skills" / gap["suggested_id"] / "SKILL.md"
                        ev = EVALUATOR.evaluate_skill_change(
                            before_text="",
                            after_text=skill_path.read_text(encoding="utf-8"),
                            mode=skill_eval,
                            prompts_path=pack / "skills" / gap["suggested_id"] / "test-prompts.json",
                        )
                        ratchet_evals.append({"slug": gap["suggested_id"], **ev})
                        if not ev["accepted"]:
                            shutil.rmtree(pack / "skills" / gap["suggested_id"], ignore_errors=True)
                            l2_actions.append(f"[ratchet rollback] New skill {gap['suggested_id']} failed quality gate (score={ev['after_score']})")
                            continue
                    SUPPLEMENT.apply_sync(work_root)
                    l2_actions.append(f"Scaffolded Track {gap['track']} experimental item: {gap['suggested_id']} ({', '.join(sc['created'])})")
                    changed = True
                except (FileExistsError, ValueError, PermissionError) as exc:
                    l2_actions.append(f"[skipped] {gap['suggested_id']}: {exc}")
    else:
        for gap in scan["gaps"]:
            l2_actions.append(f"[report-only] Track {gap['track']} `{gap['suggested_id']}`: {gap['reason']}")

    # Ratchets 1 & 2: Final deterministic verification
    post_val = SUPPLEMENT.validate_pack(work_root)
    ratchet_passed = post_val["passed"] or mode == "report_only"

    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project_id": info["project_id"],
        "mode": mode,
        "skill_eval": skill_eval,
        "kit_version_meta": declared_ver,
        "kit_version_current": current_kit_ver,
        "changed": changed,
        "l1_actions": l1_actions,
        "l2_actions": l2_actions,
        "l3_alerts": l3_alerts,
        "ratchet_evals": ratchet_evals,
        "post_validation": post_val,
        "ratchet_passed": ratchet_passed,
        "branch": "",
    }


def run_patrol(
    root: Path,
    mode: str | None = None,
    skill_eval: str | None = None,
    create_branch: bool = False,
    worktree_isolate: bool = False,
) -> dict[str, Any]:
    root = root.resolve()
    resolver = _load_resolver(root)
    info = resolver.resolve(root)
    pack = Path(info["pack_path"])
    meta = resolver.parse_simple_yaml(Path(info["meta_file"]))
    patrol_cfg = meta.get("patrol", {})

    eff_mode = mode or patrol_cfg.get("mode") or "report_only"
    eff_eval = skill_eval or patrol_cfg.get("skill_eval") or "structural"
    branch_prefix = patrol_cfg.get("branch_prefix") or "chore/kit-patrol"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    branch_name = f"{branch_prefix}-{stamp}"

    if worktree_isolate and (root / ".git").exists() and eff_mode != "report_only":
        with tempfile.TemporaryDirectory(prefix="kit-patrol-wt-") as tmp_wt:
            wt_path = Path(tmp_wt) / "wt"
            add = subprocess.run(
                ["git", "worktree", "add", "-b", branch_name, str(wt_path), "HEAD"],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
            if add.returncode != 0:
                raise RuntimeError(f"创建隔离 worktree 失败: {add.stderr}")
            try:
                report = _apply_upgrades_in_workspace(wt_path, eff_mode, eff_eval)
                if report["changed"] and report["ratchet_passed"]:
                    subprocess.run(["git", "add", "-A"], cwd=wt_path, check=False)
                    commit = subprocess.run(
                        ["git", "commit", "-m", f"chore(kit-patrol): automated {eff_mode} upgrade"],
                        cwd=wt_path,
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    if commit.returncode == 0:
                        report["branch"] = branch_name
                else:
                    subprocess.run(["git", "branch", "-D", branch_name], cwd=root, capture_output=True, check=False)
            finally:
                subprocess.run(["git", "worktree", "remove", "--force", str(wt_path)], cwd=root, capture_output=True, check=False)
    else:
        if create_branch and (root / ".git").exists() and eff_mode != "report_only":
            subprocess.run(["git", "checkout", "-b", branch_name], cwd=root, check=True, capture_output=True)
        report = _apply_upgrades_in_workspace(root, eff_mode, eff_eval)
        if create_branch and report["changed"] and report["ratchet_passed"] and (root / ".git").exists():
            subprocess.run(["git", "add", "-A"], cwd=root, check=False)
            commit = subprocess.run(
                ["git", "commit", "-m", f"chore(kit-patrol): automated {eff_mode} upgrade"],
                cwd=root,
                text=True,
                capture_output=True,
                check=False,
            )
            if commit.returncode == 0:
                report["branch"] = branch_name

    # Persist latest report inside evolution dir
    evo_dir = pack / "evolution"
    evo_dir.mkdir(parents=True, exist_ok=True)
    (evo_dir / "patrol-latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (evo_dir / "patrol-latest.md").write_text(_render_report_md(report), encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=".")
    common.add_argument("--json", action="store_true")

    parser = argparse.ArgumentParser(description="Kit 可插拔周期性巡检与防劣化自升级引擎", parents=[common])
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run", parents=[common])
    p_run.add_argument("--mode", choices=("report_only", "l1_auto", "l1_auto_l2_pr"), default=None)
    p_run.add_argument("--skill-eval", choices=("off", "structural", "darwin"), default=None)
    p_run.add_argument("--create-branch", action="store_true")
    p_run.add_argument("--worktree-isolate", action="store_true")

    p_en = sub.add_parser("enable", parents=[common])
    p_en.add_argument("--driver", choices=("github-actions", "local-launchd", "git-hook"), required=True)
    p_en.add_argument("--mode", choices=("report_only", "l1_auto", "l1_auto_l2_pr"), default="l1_auto_l2_pr")
    p_en.add_argument("--launchd-dir", default=None)

    p_dis = sub.add_parser("disable", parents=[common])
    p_dis.add_argument("--driver", choices=("github-actions", "local-launchd", "git-hook"), required=True)
    p_dis.add_argument("--launchd-dir", default=None)

    p_st = sub.add_parser("status", parents=[common])
    p_st.add_argument("--launchd-dir", default=None)
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    try:
        resolver = _load_resolver(root)
        info = resolver.resolve(root)
        meta_path = Path(info["meta_file"])
        meta = resolver.parse_simple_yaml(meta_path)
        patrol_cfg = meta.get("patrol", {})

        if args.cmd == "status":
            launchd_dir = Path(args.launchd_dir) if args.launchd_dir else (Path.home() / "Library/LaunchAgents")
            launchd_plist = launchd_dir / f"com.kit.patrol.{info['project_id']}.plist"
            data = {
                "project_id": info["project_id"],
                "patrol_config": patrol_cfg,
                "drivers": {
                    "github-actions": (root / ".github/workflows/kit-patrol.yml").is_file(),
                    "local-launchd": launchd_plist.is_file(),
                    "git-hook": (root / ".git/hooks/post-merge").is_file()
                    and DRIVERS.HOOK_START in (root / ".git/hooks/post-merge").read_text(encoding="utf-8", errors="ignore"),
                },
            }
            OUTPUT.emit(OUTPUT.result("passed", "KIT_PATROL_STATUS", "Patrol status retrieved", data), json_mode=args.json)
            return 0

        if args.cmd == "enable":
            data = DRIVERS.enable_driver(
                root=root,
                project_id=info["project_id"],
                meta_path=meta_path,
                driver=args.driver,
                schedule_cron=patrol_cfg.get("schedule_cron") or "0 9 * * 1",
                mode=args.mode,
                git_merge_interval=int(patrol_cfg.get("git_merge_interval") or "10"),
                launchd_dir=Path(args.launchd_dir) if args.launchd_dir else None,
            )
            OUTPUT.emit(OUTPUT.result("passed", "KIT_PATROL_ENABLED", f"Enabled patrol driver: {args.driver}", data), json_mode=args.json)
            return 0

        if args.cmd == "disable":
            data = DRIVERS.disable_driver(
                root=root,
                project_id=info["project_id"],
                meta_path=meta_path,
                driver=args.driver,
                launchd_dir=Path(args.launchd_dir) if args.launchd_dir else None,
            )
            OUTPUT.emit(OUTPUT.result("passed", "KIT_PATROL_DISABLED", f"Disabled patrol driver: {args.driver}", data), json_mode=args.json)
            return 0

        if args.cmd == "run":
            report = run_patrol(
                root=root,
                mode=args.mode,
                skill_eval=args.skill_eval,
                create_branch=args.create_branch,
                worktree_isolate=args.worktree_isolate,
            )
            status = "passed" if report["ratchet_passed"] else "failed"
            code = "KIT_PATROL_OK" if report["ratchet_passed"] else "KIT_PATROL_RATCHET_FAILED"
            OUTPUT.emit(OUTPUT.result(status, code, "Patrol run completed", report), json_mode=args.json)
            return 0 if report["ratchet_passed"] else 1
    except (FileNotFoundError, ValueError, RuntimeError, OSError) as exc:
        OUTPUT.emit(OUTPUT.result("failed", "KIT_PATROL_FAILED", str(exc), {"errors": [str(exc)]}), json_mode=args.json)
        return 1
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
