---
name: feature-pipeline
description: >-
  有界功能流水线：Scout→Plan→Code→三层 Review。门禁优先（quality_gate）。
  触发：$feature、按流水线、侦察规划编码。专科 skill 优先分流。
---

# Feature Pipeline（通用骨架）

有界编排：**Scout → Plan → Code → Review(A/B/C)**。  
质量天花板是确定性门禁（`scripts/ai-gates/quality_gate.sh`），Agent 只在门禁之上填空。

编码宪法：根目录 `AGENTS.md`。可静态规则以 quality_gate / constitution_scan 为准，**LLM 审查不替代门禁**。

Kit 契约：`.agents/kit/schemas/`。项目实例在 `.agents/<project-id>/skills/`。

## 触发

- `$feature` / `按流水线` / `侦察规划编码`
- 新页、新流程、跨模块、且未命中专科入口

## 专科优先

先读项目包内 `references/routing.md`（由 `routing.template.md` 实例化）。命中 → **整包移交**。

## 阶段

```text
1. Routing
2. Scout  → Task(scout) → .cursor/pipeline/<run_id>/scout.yaml
3. Plan   → Task(planner) → plan.yaml
4. Confirm: L0/L1 自动；L2/L3 等人确认（见 kit/docs/risk-tier.md）
5. Code   → task_cards（≤5）；挂载 skills_required
6. Gate   → quality_gate.sh；失败 revise ≤2
7. Review C → ReuseCheck
8. 可选 → qa-handoff（用户要提测时）
```

## 失败语义

| status | 含义 |
|--------|------|
| `needs_clarification` | 缺输入 |
| `blocked` | 等人 / gate 超限 / 缺证据 |
| `revise` | 只修清单，不扩 scope |

## 产物目录

`.cursor/pipeline/<run_id>/` — gitignore，会话结束删除。
