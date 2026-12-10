---
name: kit-supplement
description: "一键自动扫描规范缺口与踩坑台账，按 A(静态正则)/B(按需Rule)/C(薄壳Skill) 三轨起草、过体积/SSOT门禁校验并同步 AGENTS.md 与四端薄壳。触发词：补充规则、补充skill、沉淀踩坑、kit supplement。"
---

# Kit Supplement（三轨自动补充规则与 Skill）

## 1. 分流铁律与安全红线

- **优先低成本轨道**：能用正则/脚本静态判定 → **A 轨**；跨任务硬约束/边界 → **B 轨**（默认 `scope: on_demand`）；多步骤流程/领域 SOP → **C 轨**（`SKILL.md ≤ 4 KB`，细则放 `references/*.md`）。
- **🔴 CHECKPOINT**：凡涉及 `scope: always` 或 `tier: stable` 的底线规则变更，必须向用户展示 Diff 并获显式确认后，才允许传 `--approve-stable` 落盘。

## 2. 执行步骤

1. **扫描缺口与退化**：
   ```bash
   python3 .agents/kit/core/cli/supplement.py scan --root . --json
   ```
2. **按轨道生成脚手架**：
   - **A 轨（静态正则门禁）**：建议携带 `--pattern`、`--seed-line`、`--seed-file` 与 `--path-glob`（限定源码目录防误伤文档/CLI）：
     ```bash
     python3 .agents/kit/core/cli/supplement.py scaffold --root . --track A --id <slug> --desc "<说明>" \
       --pattern '<regex>' --seed-line '<违规示例行>' --seed-file 'src/example.ts' --path-glob 'src/**/*.ts' --json
     ```
     > ⚠️ A 轨脚手架仅生成 `evolution/candidates/<slug>.json` 与 `benchmarks/cases/*-<slug>/`；**经人工审阅确认后**将规则写入 `.agents/<id>/constitution.rules.json`，并跑 `./.agents/kit/scripts/ai-gates/run_benchmarks.sh` 验证生效。
   - **B 轨（按需 Rule）**：支持 `--globs`、`--scope`、`--tier`：
     ```bash
     python3 .agents/kit/core/cli/supplement.py scaffold --root . --track B --id <slug> --desc "<说明>" --globs 'src/**/*.ts,src/**/*.tsx' --json
     ```
   - **C 轨（薄壳 Skill）**：
     ```bash
     python3 .agents/kit/core/cli/supplement.py scaffold --root . --track C --id <slug> --desc "<触发词与职责>" --json
     ```
3. **结合项目事实填充内容**：精读热点代码与历史 fix diff，补齐可执行步骤、失败分支与反例；C 轨保持 `SKILL.md ≤ 4 KB`（细则拆至 `references/*.md`）。
4. **同步并跑通门禁**：
   ```bash
   python3 .agents/kit/core/cli/supplement.py apply --root . --json
   ./.agents/kit/scripts/ai-gates/quality_gate.sh --skip-analyze --json
   ./.agents/kit/scripts/ai-gates/run_benchmarks.sh
   ```
   若门禁未通过，必须先修复全部报错（如超 4 KB 拆分到 `references/`、补齐 `description` 或修复死链）再复跑，严禁带病提交。
