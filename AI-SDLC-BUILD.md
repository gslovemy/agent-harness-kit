# AI-SDLC 脚手架构建清单（v0.3 首批落地）

> 本文件索引按 [`doc/ai-sdlc-blueprint.md`](../../doc/ai-sdlc-blueprint.md) v0.3 落地的**首批模块**(6 个,并行搭建)。
> 全部纯 stdlib、零依赖、各带 self-test;新门禁为**可用工具**,尚未接入强制 CI(按蓝图 §14 增量落地,采用时再接线)。

## 模块 → 蓝图章节 → 文件 → 运行

| 模块 | 蓝图 § | 关键文件 | 运行 / self-test |
| ---- | ---- | ---- | ---- |
| **M1 Spec 引擎** | §7 阶段1 | `kit/substrate/spec/spec.template.md`·`spec.schema.json`;`scripts/ai-gates/spec_lint.py` | `spec_lint.py <spec.json>`;`unittest test_spec_lint`(17) |
| **M2 Plan 扩展** | §5.1 阶段2 · §7 | `kit/substrate/schemas/plan.schema.json`·`test-cases.schema.json`;`kit/agents/planner-contract.md`;`scripts/ai-gates/plan_validate.py` | `plan_validate.py --plan --test-cases [--spec]`;`unittest test_plan_validate`(10) |
| **M3 场景矩阵** | §6 | `kit/scenarios/golden-paths.md`;`noah-app/scenarios/{matrix,refactor,flutter-upgrade,spike}.md` | 纯文档 |
| **M4 飞轮五能力** | §10 | `scripts/ai-gates/evolve_propose.py`(+kit 副本)新增 `demote/tune/discover/measure` | `evolve_propose.py <cmd> --json`;`unittest test_evolve_extended`(9) |
| **M5 度量+信任** | §3 · §4 | `kit/pillars/metrics.schema.json`;`scripts/ai-gates/metrics.py` | `metrics.py --json [--out]`;`unittest test_metrics`(11) |
| **M6 追溯门禁** | §5.1 · §7 | `kit/substrate/trace/req-id-convention.md`;`scripts/ai-gates/trace_gate.py` | `trace_gate.py --spec --plan --tests`;`unittest test_trace_gate`(20) |

## 共享数据契约(M1/M2/M6 一致,已 e2e 验证)

```text
spec.json      {req_id, goal, scope, risk_tier, domain[], acceptance_criteria[{id,text,nfr}], nfr[{id,text}]}
plan.json      {req_id, cards[{id,title,acceptance_criteria[],blast_radius[],risk_tier}]}   # cards ≤ 5
test-cases.json{req_id, cases[{id, trace:"req_id#AC-id", given, expect, status}]}
```

联跑链路:`spec_lint(spec)` → `plan_validate(plan,test-cases,--spec)` → `trace_gate(spec,plan,tests)`。

## 红线与边界

- **飞轮四新子命令只读输出候选,绝不自动改 `constitution.rules.json`**(字节级验证);写规则仍须人确认。
- 新门禁**未接入强制 CI/commit hook**——需 spec/plan 产物存在才有对象,采用工作流后再接线。
- 度量/信任评分为雏形:`score=(hits−overturns)/(hits+2)`,口径写在 metrics 输出 `basis`。

## 验证快照(汇总时)

- 全量 `unittest discover` : **90 passed**
- 存量 `run_benchmarks` + `check_ai_consistency` : **PASS**(未弄坏)
- 跨模块 e2e:一致集全绿;断链被 `trace_gate` 精确拦下(exit 1)

## 尚未落地(蓝图待建项,后续批次)

编排层并发协调(§5.2)、上下文/MCP 索引(§2)、注意力经济学落地门禁(§4)、用例质量门禁 mutation(§8)、design-to-UI 显式阶段。
