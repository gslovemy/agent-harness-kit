---
name: kit-bootstrap
description: "一键初始化项目 AI 工程规范：自动探测仓库技术栈/命令/端口，装配项目包、通用规则包、薄壳 AGENTS.md 与四端适配层并过门禁自检。触发词：一键初始化规范、bootstrap、搭建项目AI规范。"
---

# Kit Bootstrap（一键冷启动入口）

## 1. 核心红线

- 严禁手写 `.cursor/`、`.claude/` 或 `.agents/rules/` 适配薄壳；所有真源必须落在 `.agents/<project-id>/`。
- 初始化完成后必须保证 `doctor`、`contract_gate`、`token_budget_gate` 与 `check_adapters` 全部通过。

## 2. 标准执行流程

1. **执行一键初始化**：
   ```bash
   python3 .agents/kit/core/cli/bootstrap.py --root . --auto --json
   ```
   按需指定参数：`--id <project-id>`、`--packs universal,frontend-ts`、`--ext patrol,ui-parity`、`--mode copy|symlink`。
2. **复核画像与命令**：检查 `.agents/<id>/repo-profile.json` 与 `project.meta.yaml` 中的 `analyze_cmd`、`dev_ports` 是否符合实际环境。
3. **跑通回归基线**：
   ```bash
   ./scripts/ai-gates/run_benchmarks.sh
   ```
4. **失败分支**：若 `token_budget_gate` 或 `contract_gate` 报错，先按 `errors` 逐条修正后再交付，严禁跳过门禁。
