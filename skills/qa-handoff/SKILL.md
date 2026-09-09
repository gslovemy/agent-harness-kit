---
name: qa-handoff
description: >-
  提测入口：Review → QA 走查 → 总 Gate。触发：提测检查、准备提测、代码审查（提测语境）。
---

# QA Handoff（通用骨架）

三阶段按序；用户只要某一阶段则只跑该阶段。

```text
阶段 1 Review → 阶段 2 QA 走查 → 用户确认 → 修复 → 阶段 3 总 Gate
```

## 阶段 1 Review

0. 有源码改动 → `./scripts/ai-gates/quality_gate.sh`
1. 暂存区 / 新建文件已 add
2. 改动范围对照影响面
3. P0/P1 清单（见 `references/review-checklist.template.md`）
4. P0 未清零 → 不可「可提测」

## 阶段 2 QA

- 需用例 + 环境；逐条留证据（截图 / 抓包 / 日志）
- 失败先入 issue 文档，不直接改代码

## 阶段 3 总 Gate

汇总 Review + QA + gate 结果。

项目实例：`.agents/<project-id>/skills/*-qa-handoff/`。
