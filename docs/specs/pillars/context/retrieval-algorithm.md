# 上下文检索与命中算法（Context 支柱 · 可迁移）

> 归属 `.agents/kit`。回答「需求做多了,pipeline/release/ADR 数据堆积,AI 怎么**命中**相关
> 那几条、而不是全量灌历史」。参考实现是 `context_index.py --slice`;本文定**算法契约**,
> 并标注现状(已实现的二值命中 vs 待实现的打分/top-K)。与「归档水位线」互补:水位线管
> **存哪**(热/冷),本文管**取哪**(命中排序)。

## 核心原则:不是"AI 去搜"，是"当前任务的键反查倒排索引"

命中的触发点**不在 AI 主动想起来搜**,而在流程**强制**从当前改动/任务派生 query:

- **Scout 阶段**:需求 → 抽它要碰的 `module` / 相似 `req` → `--slice` 召回这些键命中的历史。
- **编码时**:diff 出现某文件 → 反查该 `path`/`module` → 命中相关 ADR / 版本记忆。
- **门禁时**:`trace_gate` 按 `req_id`/`decision_ref` **精确**命中,零模糊。

结构化数据的检索,95% 靠**确定性键匹配**,向量只是最后 5% 的兜底。别一上来就上向量库。

## 三层检索（从笨到聪明，前两层覆盖绝大多数）

### 第 1 层：倒排索引（把 JSON 拍平成可查的键→记录表）

给每条 release/ADR/pipeline 摘要打上**可命中的键**,建反向表:

```text
module:lib/common/theme   → [v1.1.0, ADR-0001, R-DEMO-PROFILE-VIP]
path:colors.dart          → [R-DEMO-PROFILE-VIP/T1]
adr:ADR-0001              → [20260910-profile-vip-theme]
req:R-DEMO-PROFILE-VIP    → [v1.1.0, ADR-0001, ...]
```

键来源(现有数据天然带):release 的 `modules`/`reqs`/`cards`,ADR 的「影响 req_id」,
pipeline 摘要的 `modules`/`decision_refs`,change-manifest 的 `path`。

> **前提纪律**:commit 带 `[R-xxx]`/`T*`,`release_manifest` 的 `reqs/cards` 才非空,
> 键才建得出来。空键 = 检索失效。

### 第 2 层：键匹配命中 + 打分 + top-K（本文重点）

从当前任务派生 query(module/req/paths),按键命中候选,再**打分排序、只取 top-K**,
其余降级为一行指针(标题 + `archived_to`),不塞进上下文。打分公式(信号强度加权):

```text
score(候选) =
    路径精确命中数 × 5      # path:colors.dart 命中，最强信号
  + 同 ADR/decision_ref × 4 # 命中同一决策
  + 模块重叠数     × 3      # module 前缀重叠
  + breaking       × 10     # 破坏性变更优先浮出
  + 时间衰减项              # 越近越高：decay = 1 / (1 + 版本距今数)
```

- **top-K**(建议 K=5):按 score 降序取前 K 进上下文;**其余只留指针**。这保证「模块热度高」
  (如 `lib/common/theme` 被 50 个需求碰过)时上下文仍恒定,不被历史淹没。
- **时间衰减**保证默认只看近期;要翻旧账时显式放大 K 或指定 `--req`。

### 第 3 层：向量语义兜底（暂不需要，别过度设计）

仅当 query 是**自然语言**、且第 2 层键匹配召回为空时才兜底。例:「上次那个把提现手续费改成
向上取整的决策」——无精确 module 命中,才用 embedding 在 ADR 库语义搜。ADR/需求到**几百上千
条**时再上;现在纯属过度设计。底座仍是第 1 层确定性索引,向量只是 agent↔工具那条缝的适配。

## 命中逻辑一句话

> **不是「AI 去搜历史」,是「当前改动/需求的键,反查倒排索引,按相关性打分取 top-K」。**
> 键匹配(module/path/req/adr)覆盖 95%,时间衰减保证只看近期,top-K 保证上下文恒定。

## 现状 vs 待实现（诚实标注）

| 能力 | 现状 |
| ---- | ---- |
| 按 module/req **二值命中**(命中即返回) | ✅ `context_index.py --slice` 已实现 |
| 召回 符号 + 版本记忆 + ADR 三类切片 | ✅ 已实现(`symbols/version_memory/decisions`) |
| **打分 score + top-K 截断 + 指针降级** | ⏳ 待实现(本文第 2 层规格) |
| 倒排索引按 `path`/`adr` 键反查 | ⏳ 待实现(现按 module 前缀 + req 线性扫) |
| 向量语义兜底 | ⏳ 不做,除非 ADR/需求量级到几百上千 |

> 升级 `--slice` 时:在 `build_slice` 后加 `score_and_topk(candidates, k)`,把 `version_memory`
> 从「全量命中」改为「打分排序 + 前 K + 其余降级为 `{version, title, archived_to}` 指针」。
> 契约不变(仍 JSON stdout),只是 `version_memory` 多出 `score` 字段并被截断。
