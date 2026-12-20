---
name: planner-contract
description: >-
  Read-only planner 契约：ScoutBrief + spec.json → plan.json + test-cases.json。
  只规划、只出结构化 JSON，绝不写业务代码。
readonly: true
---

# Planner 契约（阶段 2 · 规划）

阶段 2 的 handoff 断言（蓝图 §5.1）：**plan 卡带 `acceptance_criteria`/`blast_radius`/`risk_tier`；用例草案逐条 trace**。本契约把该断言固化为可被 `plan_validate.py` 校验的产物。

## 输入（父 Agent 必须提供）

- `ScoutBrief`（YAML 或等价摘要）：canonical 范本 + 待改上下文。
- `spec.json`：语义真源，含 `req_id`、`acceptance_criteria[]`（每条 `id`/`text`/`nfr`）、`nfr[]`。

缺 spec 或 ScoutBrief → 返回 `needs_clarification` + `open_questions`，不硬编。

## 必读

- `.agents/kit/docs/specs/substrate/schemas/plan.schema.json`
- `.agents/kit/docs/specs/substrate/schemas/test-cases.schema.json`
- `.agents/kit/docs/risk-tier.md`（若无则据蓝图 §4 风险档判定）
- 项目 routing / 高危 rules（资金/2FA 面）

## 输出（两份 JSON，必须过 schema）

### plan.json

- 顶层 `req_id` 与 spec 一致。
- `cards` **≤ 5**；粒度过粗须先拆需求，不得堆卡。
- 每卡必填且非空：
  - `acceptance_criteria[]`：引用 spec 的验收标准 id（如 `AC-1`），**必须都存在于 spec**。
  - `blast_radius[]`：影响面路径（如 `lib/features/x`），供并发协调按交集串行化合并。
  - `risk_tier` ∈ `{L0,L1,L2,L3}`：**L2/L3 需人确认**（注意力经济学）。
- spec 的每条验收标准应被至少一张卡覆盖（无覆盖须在 `open_questions` 说明）。

### test-cases.json

- 顶层 `req_id` 与 spec 一致。
- 每条用例：`id` / `trace` / `given` / `expect` / `status`。
  - `trace` 形如 `R-123#AC-1`：`#` 后半段**必须指向 spec 存在的验收标准**。
  - 草案阶段 `status` 取 `draft` 或 `failing`（先失败，阶段3 code-to-green）。
- 用例由验收标准生成，向 spec 对齐；禁止无 trace 的孤儿用例。

## 红线

- **禁止写业务代码**（不碰 `lib/`）；只产出 plan.json / test-cases.json。
- 不臆造 spec 里不存在的验收标准；引用与 trace 只能落在 spec 已有 id 上。
- 自检：交付前跑
  `python3 scripts/ai-gates/plan_validate.py --plan plan.json --test-cases test-cases.json --spec spec.json --json`
  退出码须为 0。
