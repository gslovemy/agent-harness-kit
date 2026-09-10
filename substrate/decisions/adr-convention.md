# ADR 决策记录约定 — 记「为什么」，让 AI 不推翻旧结论

> 版本记忆三层的**决策级**(变更级 `trace`、版本级 `release_manifest` 之外的第三根)。
> 蓝图 §7 追溯闭环的补全:diff 记「改了什么」,ADR 记「为什么当初这么定」。可迁移,不含业务。

## 为什么要 ADR

门禁判形式、trace 判链、release 记版本,但都答不出**「为什么选 A 不选 B」**。AI 重建
上下文时最缺的就是这个:没有决策记录,它会反复推翻已定结论、把否掉的方案重造一遍、
在评审里就同一问题来回拉锯。ADR 把**不可逆/高代价的选择**冻结成一页可引用记录,让后续
的人与 AI 都站在同一个「为什么」上。

## 什么该写 ADR（写不可逆的，不写琐碎的）

**该写**:资金舍入方向、金额类型选型(为何全程 Decimal)、状态机设计、鉴权/2FA 链路、
关键依赖引入或替换、架构切换、跨模块契约、性能取舍(降档策略)。

**不该写**:一次性 bug 修复、文案、纯样式、可轻易回退的实现细节——这些 diff 与 commit
已足够。判据:**这个选择若三个月后被 AI 无意推翻,会造成资损/返工/回归吗?** 会,就写。

## 位置与命名

- 目录:业务仓 `doc/decisions/`(ADR 属项目,不进 Kit;Kit 只放本约定与模板)。
- 文件:`ADR-<四位序号>-<短横标题>.md`,如 `ADR-0007-amount-decimal-rounding.md`。
- 序号全局递增、不复用;`superseded`(被取代)不删旧文,新 ADR 里注明取代关系。

## 模板

见 [`ADR-template.md`](ADR-template.md)。固定字段(缺一不可):

| 字段 | 写什么 |
| ---- | ---- |
| **状态** | `proposed` / `accepted` / `superseded by ADR-NNN` |
| **背景 Context** | 面临什么问题、约束、触发因素 |
| **决策 Decision** | 最终选了什么(祈使句,一句话说清) |
| **理由 Rationale** | 为什么这么选 |
| **被否方案 Alternatives** | 考虑过哪些、为何否掉(**最有价值,别省**) |
| **影响 req_id** | 关联的 `R-需求号`(反向可追溯);无则写 `-` |
| **后果 Consequences** | 带来的正/负面影响、后续约束 |

## 与追溯闭环的关系

- ADR 由 `req_id` **反向引用**:spec/plan 可在字段里写 `decision_ref: ADR-0007`
  (plan schema 已放行该字段)。
- 规划(蓝图):高危改动(资金/2FA/状态机)的 plan 卡**须**挂 `decision_ref`,由
  `trace_gate.py --require-decision-tier L3 --decisions-dir doc/decisions` 强制校验
  (见 [version-memory.md](../../docs/version-memory.md))。
- 散落在 `AGENTS.md` 的历史「为什么」应逐步沉淀为 ADR,宪法只留可门禁化的**规则**,
  「为什么」归 ADR。

## 铁律

1. **只冻结不可逆选择**:别把 ADR 写成日报;琐碎决定留给 commit。
2. **被否方案必写**:ADR 的核心价值是「为什么不选 B」,省了它 AI 照样会重造 B。
3. **不删旧 ADR**:决策变更用新 ADR + `superseded by`,保留决策演进史。
4. **一 ADR 一决策**:多个独立选择拆多篇,便于被不同 req_id 精确引用。
