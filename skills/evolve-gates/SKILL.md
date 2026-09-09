---
name: evolve-gates
description: >-
  有界自我进化：把可静态化的审查问题晋升为 constitution 规则。
  禁止自动改 AGENTS.md / constitution.rules.json。触发：自我进化、进化门禁、C→A、晋升规则。
---

# Evolve Gates（通用）

门禁可以**长规则**，但不能让模型自己改宪法。

```text
观察（journal / last-scan.json）
  → 分类：能否写成正则且可复用？
      否 → 留在 review-checklist / 单测
      是 → 写 candidate JSON
  → evolve_propose.py check + scaffold
  → **等人说「确认晋升」**
  → 才改 constitution.rules.json + 晋升表
  → run_benchmarks.sh 必须绿
```

## 禁止

- 未确认就改 `AGENTS.md` / `constitution.rules.json`
- 把一次性、需语境才能判的问题写成正则（误伤）
- 用进化流程改业务代码（那是 feature / bug skill）

## 步骤

1. `python3 scripts/ai-gates/evolve_propose.py summarize`
2. 若有 Review/提测里反复出现、且能 grep 出来的错：复制 `evolution/candidates/_template.json`，填 `id` / `pattern` / `seed_line`
3. `python3 scripts/ai-gates/evolve_propose.py check --from <candidate.json>`
4. 向用户展示规则片段与假 diff；等 **确认晋升**
5. `python3 scripts/ai-gates/evolve_propose.py scaffold --from <candidate.json>`
6. 把片段写入项目包 `constitution.rules.json`；在 review-layers 晋升表加一行
7. `./scripts/ai-gates/run_benchmarks.sh` + `./scripts/ai-config/check_ai_consistency.sh`

方法论：`.agents/kit/docs/evolution.md`、`.agents/kit/docs/review-layers.md`。
