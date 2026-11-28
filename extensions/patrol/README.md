# Patrol 可插拔周期性巡检与防劣化自升级扩展

本扩展为 `agent-workflow-kit` 的**完全可选插件**（默认关闭，不启用零副作用，**不依赖 Antigravity 定时任务**）。

## 核心机制

1. **五项体检**：Kit 上游版本漂移、Token/SSOT/死链退化、四端适配漂移、仓库依赖与高频 fix 缺口、死规则/复发趋势（`demote` + `measure`）。
2. **四道防劣化硬棘轮**：
   - 棘轮 1：`token_budget_gate`（Skill ≤ 4 KB、`always_on` 红线、路由表 SSOT、无死链）
   - 棘轮 2：`contract_gate` + `check_adapters` + `benchmarks` 回归
   - 棘轮 3：Skill 质量盲测棘轮（`evaluators/darwin_adapter.py`，支持纯确定性 `structural` 或外部 `darwin` 盲测，退步自动回滚）
   - 棘轮 4：后验复发率追踪（`evolve_propose measure`）
3. **三级执行策略**：`L1` 机械修复自动执行、`L2` 隔离分支/PR 有界升级、`L3` 底线宪法只告警不自动修改。
4. **完全可插拔驱动**：
   - 手动：`python3 .agents/kit/extensions/patrol/patrol.py run --root .`
   - GitHub Actions：`patrol.py enable --driver github-actions` / `disable`
   - 本机 macOS launchd：`patrol.py enable --driver local-launchd` / `disable`（独立 `git worktree` 隔离，绝不干扰当前工作区）
   - Git `post-merge` 计数钩子：`patrol.py enable --driver git-hook` / `disable`
