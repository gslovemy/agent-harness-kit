# SDLC 产物约定 + 门禁接入

> 定义 spec/plan/test-cases 三产物**放哪、怎么被门禁强制**。配套脚本:`scripts/ai-gates/sdlc_gate.sh`(编排 spec_lint + plan_validate + trace_gate)。

## 产物目录约定

每个需求一个目录,按 `req_id` 命名:

```text
.agents/<pack>/sdlc/<req_id>/
  ├─ spec.json          # 阶段1 产物(必需),schema: docs/specs/substrate/spec/spec.schema.json
  ├─ plan.json          # 阶段2 产物,schema: docs/specs/substrate/schemas/plan.schema.json
  └─ test-cases.json    # 阶段2 用例草案,schema: docs/specs/substrate/schemas/test-cases.schema.json
```

示例:`.agents/<project-id>/sdlc/<req_id>/`。`req_id` 全链路逐字相等(见 `docs/specs/substrate/trace/req-id-convention.md`)。

## 门禁如何强制(非破坏式)

`sdlc_gate.sh` 扫产物目录:

| 产物状态 | 门禁动作 |
| ---- | ---- |
| **无 `sdlc/` 目录或空** | **跳过,退 0**(工作流未采用,不影响现有提交/CI) |
| 仅 `spec.json` | 跑 `spec_lint`(验收标准/风险面/资金域 NFR) |
| 齐 spec+plan+test-cases | 追加 `plan_validate`(含追溯)+ `trace_gate`(spec↔plan↔test 断链拦截) |

**采用节奏**:团队开始为某需求写 spec/plan 时,把三产物放进 `sdlc/<req_id>/`,门禁自动对其强制;未写的需求不受影响。这实现"接入即强制、未采用不破坏"。

## 接入位置

- **CI(GitHub)**:`.github/workflows/pr-gate.yml` 的 `pr-gate` job 有 `SDLC gate` 步骤,PR/push 时跑。
- **本机**:`./scripts/ai-gates/sdlc_gate.sh` 手动跑;或按需接进 pre-push。
- **默认不进 pre-commit 热路径**(避免每次提交扫全部 req),CI + 手动即可。

## 与追溯主线的关系

`sdlc_gate` 是 §7 追溯单一真源、§5.1 阶段契约的**执行器**:让"spec 为真源、用例由验收标准生成、代码向其对齐"从文档约定变成可拦截的门禁。
