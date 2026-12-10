#!/usr/bin/env python3
"""Pluggable scheduling drivers for Kit Patrol (zero Antigravity scheduler dependency).

Supported drivers:
  - github-actions : `.github/workflows/kit-patrol.yml` (creates isolated PR, never pushes main)
  - local-launchd  : macOS LaunchAgent plist running patrol in isolated git worktree
  - git-hook       : `.git/hooks/post-merge` counter hook triggering every N merges
"""
from __future__ import annotations

import os
import re
import stat
import subprocess
from pathlib import Path
from typing import Any


HOOK_START = "# KIT-PATROL-HOOK:START"
HOOK_END = "# KIT-PATROL-HOOK:END"


def _set_patrol_enabled_in_meta(meta_path: Path, enabled: bool) -> None:
    if not meta_path.is_file():
        return
    text = meta_path.read_text(encoding="utf-8")
    val = "true" if enabled else "false"
    if re.search(r"(?ms)^patrol:\s*\n(?:^[ \t].*\n)*?^[ \t]+enabled:", text):
        updated = re.sub(
            r"(?ms)(^patrol:\s*\n(?:^[ \t].*\n)*?^[ \t]+enabled:\s*)(true|false)",
            rf"\g<1>{val}",
            text,
            count=1,
        )
    elif re.search(r"(?m)^patrol:\s*$", text):
        updated = re.sub(r"(?m)^patrol:\s*$", f"patrol:\n  enabled: {val}", text, count=1)
    else:
        updated = text.rstrip() + f"\n\npatrol:\n  enabled: {val}\n  mode: \"l1_auto_l2_pr\"\n  skill_eval: \"structural\"\n"
    meta_path.write_text(updated, encoding="utf-8")


def _github_workflow_content(schedule_cron: str, mode: str) -> str:
    return f"""name: kit-patrol

on:
  schedule:
    - cron: '{schedule_cron}'
  workflow_dispatch:

concurrency:
  group: kit-patrol-${{{{ github.ref }}}}
  cancel-in-progress: true

permissions:
  contents: write
  pull-requests: write

jobs:
  patrol:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 50
      - name: Initialize .agents/kit submodule
        env:
          KIT_SUBMODULE_TOKEN: ${{{{ secrets.KIT_SUBMODULE_TOKEN }}}}
        run: |
          set -euo pipefail
          if [[ ! -f .agents/kit/extensions/patrol/patrol.py ]]; then
            if [[ -n "${{KIT_SUBMODULE_TOKEN:-}}" ]]; then
              AUTH_B64="$(printf 'x-access-token:%s' "$KIT_SUBMODULE_TOKEN" | base64 | tr -d '\\n')"
              GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c "http.https://github.com/.extraheader=AUTHORIZATION: basic ${{AUTH_B64}}" submodule update --init --recursive || echo "::warning::未能拉取私有子模块 .agents/kit，请配置 Secrets KIT_SUBMODULE_TOKEN。"
            else
              GIT_TERMINAL_PROMPT=0 git -c credential.helper= submodule update --init --recursive || echo "::warning::未能拉取私有子模块 .agents/kit，请配置 Secrets KIT_SUBMODULE_TOKEN。"
            fi
          fi
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Run Kit Patrol ({mode})
        run: |
          set -euo pipefail
          if [[ ! -f .agents/kit/extensions/patrol/patrol.py ]]; then
            echo "::warning::.agents/kit/extensions/patrol/patrol.py 不可用，跳过本次巡检。"
            printf '{{"status":"skipped","data":{{"branch":""}}}}\\n' > /tmp/patrol-result.json
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode {mode} --create-branch --json > /tmp/patrol-result.json
          cat /tmp/patrol-result.json
      - name: Open Pull Request if patrol created a branch
        env:
          GH_TOKEN: ${{{{ secrets.GITHUB_TOKEN }}}}
        run: |
          set -euo pipefail
          BRANCH="$(python3 -c 'import json; d=json.load(open("/tmp/patrol-result.json")); print(d.get("data",{{}}).get("branch",""))')"
          if [[ -n "$BRANCH" ]]; then
            git push -u origin "$BRANCH"
            gh pr create --head "$BRANCH" --title "chore(kit-patrol): periodic rule/skill health upgrade" --body "Automated by agent-workflow-kit patrol (all anti-degradation ratchets passed)."
          fi
"""


def _launchd_plist_content(label: str, root: Path, mode: str) -> str:
    script = root / ".agents/kit/extensions/patrol/patrol.py"
    log_dir = root / ".agents/kit-patrol-logs"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>{label}</string>
  <key>ProgramArguments</key>
  <array>
    <string>/usr/bin/python3</string>
    <string>{script}</string>
    <string>run</string>
    <string>--root</string>
    <string>{root}</string>
    <string>--mode</string>
    <string>{mode}</string>
    <string>--worktree-isolate</string>
  </array>
  <key>WorkingDirectory</key>
  <string>{root}</string>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key>
    <integer>1</integer>
    <key>Hour</key>
    <integer>9</integer>
    <key>Minute</key>
    <integer>0</integer>
  </dict>
  <key>StandardOutPath</key>
  <string>{log_dir}/patrol.out.log</string>
  <key>StandardErrorPath</key>
  <string>{log_dir}/patrol.err.log</string>
</dict>
</plist>
"""


def enable_driver(
    root: Path,
    project_id: str,
    meta_path: Path,
    driver: str,
    schedule_cron: str = "0 9 * * 1",
    mode: str = "l1_auto_l2_pr",
    git_merge_interval: int = 10,
    launchd_dir: Path | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    artifacts: list[str] = []

    if driver == "github-actions":
        wf = root / ".github/workflows/kit-patrol.yml"
        wf.parent.mkdir(parents=True, exist_ok=True)
        wf.write_text(_github_workflow_content(schedule_cron, mode), encoding="utf-8")
        artifacts.append(str(wf.relative_to(root)))

    elif driver == "local-launchd":
        label = f"com.kit.patrol.{project_id}"
        target_dir = launchd_dir or (Path.home() / "Library/LaunchAgents")
        target_dir.mkdir(parents=True, exist_ok=True)
        plist = target_dir / f"{label}.plist"
        plist.write_text(_launchd_plist_content(label, root, mode), encoding="utf-8")
        artifacts.append(str(plist))
        if launchd_dir is None and os.uname().sysname == "Darwin":
            subprocess.run(["launchctl", "unload", str(plist)], capture_output=True, check=False)
            subprocess.run(["launchctl", "load", str(plist)], capture_output=True, check=False)

    elif driver == "git-hook":
        hooks_dir = root / ".git/hooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)
        hook = hooks_dir / "post-merge"
        counter_file = f".agents/{project_id}/evolution/.patrol-merge-count"
        snippet = f"""{HOOK_START}
KIT_PATROL_COUNT_FILE="{counter_file}"
KIT_PATROL_N=0
if [[ -f "$KIT_PATROL_COUNT_FILE" ]]; then
  KIT_PATROL_N="$(cat "$KIT_PATROL_COUNT_FILE" 2>/dev/null || echo 0)"
fi
KIT_PATROL_N=$((KIT_PATROL_N + 1))
mkdir -p "$(dirname "$KIT_PATROL_COUNT_FILE")"
if [[ "$KIT_PATROL_N" -ge {git_merge_interval} ]]; then
  echo 0 > "$KIT_PATROL_COUNT_FILE"
  python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only >/dev/null 2>&1 &
else
  echo "$KIT_PATROL_N" > "$KIT_PATROL_COUNT_FILE"
fi
{HOOK_END}
"""
        if hook.is_file():
            existing = hook.read_text(encoding="utf-8")
            if HOOK_START in existing and HOOK_END in existing:
                updated = re.sub(
                    re.escape(HOOK_START) + r"[\s\S]*?" + re.escape(HOOK_END) + r"\n?",
                    snippet,
                    existing,
                )
            else:
                updated = existing.rstrip() + "\n\n" + snippet
        else:
            updated = "#!/usr/bin/env bash\nset -euo pipefail\n\n" + snippet
        hook.write_text(updated, encoding="utf-8")
        hook.chmod(hook.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        artifacts.append(".git/hooks/post-merge")
    else:
        raise ValueError(f"不支持的巡检驱动: {driver}（可选 github-actions / local-launchd / git-hook）")

    _set_patrol_enabled_in_meta(meta_path, True)
    return {"driver": driver, "enabled": True, "artifacts": artifacts}


def disable_driver(
    root: Path,
    project_id: str,
    meta_path: Path,
    driver: str,
    launchd_dir: Path | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    removed: list[str] = []

    if driver == "github-actions":
        wf = root / ".github/workflows/kit-patrol.yml"
        if wf.is_file():
            wf.unlink()
            removed.append(".github/workflows/kit-patrol.yml")

    elif driver == "local-launchd":
        label = f"com.kit.patrol.{project_id}"
        target_dir = launchd_dir or (Path.home() / "Library/LaunchAgents")
        plist = target_dir / f"{label}.plist"
        if launchd_dir is None and os.uname().sysname == "Darwin" and plist.is_file():
            subprocess.run(["launchctl", "unload", str(plist)], capture_output=True, check=False)
        if plist.is_file():
            plist.unlink()
            removed.append(str(plist))

    elif driver == "git-hook":
        hook = root / ".git/hooks/post-merge"
        if hook.is_file():
            text = hook.read_text(encoding="utf-8")
            if HOOK_START in text and HOOK_END in text:
                cleaned = re.sub(
                    r"\n?" + re.escape(HOOK_START) + r"[\s\S]*?" + re.escape(HOOK_END) + r"\n?",
                    "\n",
                    text,
                ).strip()
                if cleaned in {"", "#!/usr/bin/env bash", "#!/usr/bin/env bash\nset -euo pipefail"}:
                    hook.unlink()
                else:
                    hook.write_text(cleaned + "\n", encoding="utf-8")
                removed.append(".git/hooks/post-merge(kit-patrol)")
    else:
        raise ValueError(f"不支持的巡检驱动: {driver}")

    _set_patrol_enabled_in_meta(meta_path, False)
    return {"driver": driver, "enabled": False, "removed": removed}
