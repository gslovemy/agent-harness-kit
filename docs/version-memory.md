# 版本记忆与上下文管理（通用）

> 当 AI 成为主力开发者、迭代频率远超人脑记忆时，「谁都记不住每版改了什么、为什么改」
> 会同时拖垮**人的审阅**与**AI 的上下文重建**。本篇给出可迁移的解法:**分层记忆 +
> 单一真源 + 确定性生成**。与业务无关,属 Kit 骨架。

## 要解决的两个诉求（别混为一谈）

| 诉求 | 面向 | 症状 |
| ---- | ---- | ---- |
| **版本记忆** | 人 | 迭代 N 版后,没人记得每版动了哪些需求/卡/决策 |
| **上下文管理** | AI | 接新任务时,要么全量扫 log/代码(贵且噪),要么漏掉关键历史(错) |

**核心认知:两者都不能靠「让 AI 写摘要」解决。** AI 的自然语言摘要会漂移、幻觉、互相
矛盾,几个月后无人可信。正确姿势是**结构化数据当真源、人读文档当投影**——与本仓
「密钥真身唯一、别处只放软链/投影」(secrets-registry)、「宪法真源唯一、薄壳软链」
(ai-config-registry) 同构。

## 三层记忆，每层一个真源

| 层 | 真源(机器可读) | 粒度 | 守门/生成 | 现状 |
| ---- | ---- | ---- | ---- | ---- |
| **变更级** | `spec.json / plan.json / test-cases / diff` + `req_id` | 一个需求 | `trace_gate.py` 强制无断链 | ✅ 已有 |
| **版本级** | `releases/vX.Y.Z.json`(引用一组 req_id/卡号) | 一个 release | `release_manifest.py` 从 git 汇总 | ✅ 本篇落地 |
| **决策级** | `doc/decisions/ADR-NNN.md`(为什么这么做) | 一个不可逆选择 | 人写、被 req_id 引用 | ✅ 约定见下 |

**为什么决策级最关键**:AI 重建上下文时最缺的从来不是「改了什么」(diff 里有),而是
**「为什么当初这么定」**。没有决策记录,AI 会反复推翻旧结论、把已否掉的方案重造一遍。
散落在 `AGENTS.md` 里的「为什么全程 Decimal、为什么向上/向下取整」本质就是 ADR,应
沉淀成结构化、可被 `req_id` 引用的记录。

## 铁律

1. **单一真源**:每层的真源只有一份;CHANGELOG / 版本说明只是 `releases/*.json` 的**投影**,
   永远从它渲染,**禁止手写正文**。
2. **确定性生成**:版本记忆由 `release_manifest.py` 从 git 现算,不靠人或 AI 记忆。
3. **机器可读优先**:AI 消费 JSON,人消费投影;两者不各写一份。
4. **追溯闭环**:`版本 → req_id/卡号 → spec/plan/test/diff → 决策` 每跳可机读对上号。
5. **上下文按需切片**:AI 接任务只召回**相关**切片(相关 req + 决策 + 符号),不全量灌历史。

## 闭环

```text
新任务 ─► scout 用 context_index 按模块/req 拉切片(spec + 决策 + 符号)
      ─► plan 引用 req_id 与 decision_ref
      ─► code ─► trace_gate 校验链完整
      ─► commit `[type][T-卡号] 描述`(带 R-需求号)
      ─► 打 tag 时 release_manifest.py 汇总成 releases/vX.Y.Z.json + CHANGELOG 投影
```

没有任何一环依赖「记得住」——全从真源确定性生成。

## 版本级:release_manifest.py

从两个 ref 之间的 commit,按 `[type][T-卡号] 描述` + `R-需求号` 约定解析、归类、汇总。

```bash
# 常规:上一个发布 tag 到 HEAD
python3 scripts/ai-gates/release_manifest.py --version 1.2.0 \
  --from 1.1.0 --to HEAD --changelog CHANGELOG.md

# --from 省略则取最近 tag;--stdout 只打印不落盘;--json 输出机器可读
python3 scripts/ai-gates/release_manifest.py --version 1.2.0 --stdout --json
```

产物 `releases/vX.Y.Z.json`(**入库,是版本记忆真源**):

```jsonc
{
  "version": "1.2.0", "date": "2026-09-10",
  "range": {"from":"1.1.0","to":"HEAD","from_sha":"...","to_sha":"..."},
  "commit_count": 12,
  "by_type": {"feat":[...], "fix":[...]},   // 按类型归类的 commit
  "reqs": ["R-123","R-99"],                 // 本版涉及需求(去重有序)
  "cards": ["T-1","T-2"],                   // 本版涉及任务卡
  "breaking": [...],                        // 破坏性变更
  "commits": [{"sha","short","type","cards","reqs","title","breaking"}]
}
```

> **纪律倒逼**:commit 首行带 `[T-卡号]` 与 `R-需求号`,`reqs/cards` 才非空、版本记忆
> 才能闭环到变更级 spec/trace。否则只得到「改了什么」,丢了「属于哪个需求」。

## 决策级:ADR

约定与模板见 [`specs/substrate/decisions/adr-convention.md`](specs/substrate/decisions/adr-convention.md)。
一句话:不可逆/高代价的技术选择(资金舍入、状态机、依赖、架构切换)落一页 `ADR-NNN.md`,
含「背景 / 决策 / 理由 / 被否方案 / 影响 req_id」,并由相关 `req_id` 反向引用。

## 高危改动强制挂 ADR:trace_gate --require-decision-tier

`trace_gate.py` 增了**决策级(⑤)校验**,完全 opt-in(不传新参数则行为不变):

```bash
python3 scripts/ai-gates/trace_gate.py \
  --spec spec.json --plan plan.json --tests test-cases.json \
  --decisions-dir doc/decisions --require-decision-tier L3
```

- `--require-decision-tier L3`:`risk_tier ≥ L3` 的卡缺 `decision_ref` → `decision_required` 断链。
- 卡的 `decision_ref`(单串或列表,如 `"ADR-0007"`)无 `ADR-<编号>` 形 → `decision_ref_malformed`。
- 给 `--decisions-dir` 且引用解析不到 `ADR-*.md` → `decision_ref_missing`。

建议 CI 对 L3(资金/鉴权/PII/共享内核)强制;plan 卡加 `decision_ref` 字段(schema 已放行)。

## 上下文管理:按需切片，不是越多越好

`context_index.py` 增了 **`--slice` 模式**:按模块/需求**精准召回**符号 + 版本记忆 + ADR,
而非全量灌历史。

```bash
python3 scripts/ai-gates/context_index.py --slice \
  --module lib/features/finance --req R-123 \
  --releases releases --decisions doc/decisions [--index index.json]
```

产出切片 JSON:`{query, symbol_count, symbols[], version_memory[], decisions[]}`——

- `symbols`:落在模块前缀下的可复用件(来自索引)。
- `version_memory`:`releases/*.json` 里触达该模块/该 req 的版本与 commit(时间维召回,
  查「支付模块最近几版动过什么」秒级确定,无需读数千条 log)。依赖 `release_manifest`
  记录的每 commit `modules` 字段。
- `decisions`:`doc/decisions/` 下正文提及该 req/模块的 ADR。

`scout` 子代理应消费此切片,组小而准的上下文,而不是每次从零全量扫。

> 命中排序算法(倒排索引 / 打分 score + top-K / 时间衰减 / 向量兜底,及现状 vs 待实现)见
> [`specs/pillars/context/retrieval-algorithm.md`](specs/pillars/context/retrieval-algorithm.md)。
> 现 `--slice` 是二值命中(命中即全返回),打分/top-K 为待实现规格。

## 改代码后要不要「同步」数据？——分清派生 vs 人工事实

派生数据(manifest/index)是**编译产物**,改代码后靠钩子**重算**而非手工同步;真正要人维护
的只有三样人工事实(commit 卡号、ADR、新文件卡号归属)。术语 `req_id`/任务卡 `T*` 的含义、
两类数据对照表、生成时间线,见 [`derived-vs-authored.md`](derived-vs-authored.md)。

## 归档水位线:热区只留摘要，明细卷入冷档

需求做多了,`.cursor/pipeline/<slug>/` 的 spec/plan/test/scout/manifest 明细会在热区
**无限堆积**——AI 每次组上下文都被历史噪音淹没、token 爆。大厂通法不是删,是**冷热分层**
(event sourcing 的 snapshot、git 的 squash 同理):明细归冷档,热区只留可检索**摘要 + 指针**。

**水位线规则**:一个 feature **一旦归入某 release**,其 pipeline 明细即过线,由
`pipeline_archive.py` 卷走:

| 区 | 位置 | 内容 | 谁读 |
| ---- | ---- | ---- | ---- |
| 热区 hot | `.cursor/pipeline/_summaries/<slug>.json` | 摘要:req_id/title/cards(id,risk_tier,decision_ref)/modules/acceptance_ids/archived_to | AI 默认只读这个,恒定小 |
| 冷档 cold | `releases/pipelines/v<版本>/<slug>/` | 全部明细(spec/plan/test/scout/manifest) | 命中后按 `archived_to` 回捞 |

```bash
python3 scripts/ai-gates/pipeline_archive.py \
  --pipeline .cursor/pipeline/20260910-profile-vip-theme --version 1.1.0 --dry-run  # 先看
python3 scripts/ai-gates/pipeline_archive.py \
  --pipeline .cursor/pipeline/20260910-profile-vip-theme --version 1.1.0            # 再搬
```

- **只 move 不删**(`shutil.move`=mv,遵备份铁律);`--dry-run` 先看后搬;明细一字节不丢。
- 摘要里的 `modules`/`decision_refs` 是**检索键**:AI 用 `context_index --slice` 命中后,
  才按 `archived_to` 回捞冷档明细,而非全量灌历史。这样「1000 个需求」在热区也只是
  **最近在途明细 + 全部摘要索引**,上下文恒定可控。
- 时机:钉在 release 打 tag / `release_manifest.py` 生成后,对本版 `reqs` 覆盖的 pipeline
  逐个归档;别靠人记得。

## 落地状态

- ✅ `release_manifest.py`(含每 commit `modules` 捕获)+ 自测。
- ✅ ADR 约定 + 模板 + plan schema `decision_ref` 放行。
- ✅ `trace_gate` 决策级校验(opt-in,`--require-decision-tier` / `--decisions-dir`)+ 自测。
- ✅ `context_index --slice` 按模块/req 召回符号+版本记忆+ADR + 自测。
- ✅ 归档水位线 `pipeline_archive.py`:已完结 feature 明细热区→冷档,热区留摘要指针。
- ✅ 日志分职 `constitution_changelog.py`:规范演进史从 git diff 投影,不混入 pipeline
  (约定见 [`log-separation.md`](log-separation.md))。
- ⏳ 后续:CI 对 L3 默认开 `--require-decision-tier L3`;scout skill 接线消费 `--slice`;
  release 后自动触发 `pipeline_archive` 对本版 reqs 逐个归档。
