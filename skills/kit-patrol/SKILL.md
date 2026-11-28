---
name: kit-patrol
description: "运行或启停可插拔周期性巡检与防劣化自升级引擎（支持手动、GitHub Actions、macOS launchd 与 git post-merge 钩子，不走 Antigravity 定时巡检）。触发词：巡检规范、开启周期巡检、关闭巡检、防劣化检查。"
---

# Kit Patrol（可插拔周期巡检与防劣化入口）

## 1. 安全红线

- 严禁后台直推 `main` 或自动改写 `stable` / `always_on` 底线规则；所有自动修复必须在隔离分支或临时 `git worktree` 中通过四道防劣化棘轮。
- 调度能力完全可插拔：不启用时对仓库零侵入，停用后零残留。

## 2. 常用命令

1. **手动体检 / 自动升级一次**：
   ```bash
   python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only --json
   python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode l1_auto_l2_pr --worktree-isolate --json
   ```
2. **一键启用 / 停用周期驱动**（可选 `github-actions`、`local-launchd`、`git-hook`）：
   ```bash
   python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions
   python3 .agents/kit/extensions/patrol/patrol.py disable --root . --driver github-actions
   ```
3. **失败分支**：若巡检返回 `KIT_PATROL_RATCHET_FAILED`，查看 `.agents/<id>/evolution/patrol-latest.md` 中的 L3 告警与棘轮回滚原因并人工处理。
