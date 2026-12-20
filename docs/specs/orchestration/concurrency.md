# 并发协调 · 多 Agent 并行进主干（通用）

> 对应蓝图 [`ai-sdlc-blueprint.md`](../archive/ai-sdlc-blueprint.md) §5.2。未来最痛的不是「AI 写不出」，
> 而是**多个 Agent 并行产出如何协调进主干**。本文把五个问题各自的机制写清，并给出 kit 侧
> 的确定性脚手架 [`scripts/ai-gates/merge_queue.py`](../../../scripts/ai-gates/merge_queue.py)
> 如何用 `blast_radius` 串行化合并。
>
> 定位：这是**规模化的合并经济学**。对标 Google 大规模 presubmit/TAP、Meta 的 stacked diffs
> 与合并队列——本质都是「把稀缺的集成/人审预算，花在真正会相互影响的改动之间」。

---

## 0. 一句话

每个任务在**隔离 worktree** 里各自跑完契约链（§5.1 阶段=验证契约），到了**合并**这一步才由
一个**只算不执行**的合并队列，按各卡 `blast_radius` 决定：谁和谁冲突、谁先过墙、谁要加契约测试、
合并后再跑一次集成门禁兜「各自绿、合起来红」。

---

## 1. 五个问题 × 机制

| # | 问题 | 机制 | 落点 |
| - | ---- | ---- | ---- |
| ① | **隔离** | 每任务独立 worktree/分支，契约链（编译/门禁/用例）各自跑，互不写脏对方工作树 | git worktree 约定（§2） |
| ② | **语义去重** | 两 Agent 各造相似 widget → 在 spec/plan 层用追溯主线 + 上下文索引发现重复意图，合并任务 | `merge_queue.py --dedup`（§4） |
| ③ | **依赖** | A 改接口、B 依赖之 → plan 阶段标 `blast_radius` 交集，串行化或加契约测试 | `merge_queue.py` 依赖对（§3） |
| ④ | **合并顺序** | 按 `blast_radius` 串行化：无交集并行成波，冲突落不同波；高影响面优先过墙 | `merge_queue.py` 并行波（§3） |
| ⑤ | **集成一致性** | 合并后跑一次集成门禁，防「各自绿、合起来红」 | 集成门禁（§5） |

---

## 2. 隔离：worktree 约定

- **一任务一 worktree**：`git worktree add ../wt-<task_id> <branch>`，Agent 只在自己的树里改、编译、跑门禁。
- 契约链各自独立：编译 + `quality_gate.sh` + 分层用例都在隔离树内跑到绿，**才**进合并队列。
- 隔离让「A 的半成品」不污染「B 的门禁信号」，是并发协调的地基。
- 合并队列脚手架**只读只算**，绝不替 Agent 动 worktree/分支——执行永远是人或上层编排的显式动作。

---

## 3. 合并队列：用 `blast_radius` 串行化

`merge_queue.py` 读多张 plan 卡/任务的 `{id, blast_radius[]}`，离线算出冲突、顺序、依赖对。

### 3.1 冲突判定 —— 逐段前缀，不是字符串前缀

两条影响面路径切成 segment 序列（`lib/features/pay` → `('lib','features','pay')`）；**一方是另一方
的逐段前缀**即「重叠」。两任务只要各有一条路径重叠，就是**冲突对**（改到同一片区域，不能并行合并）。

- `lib/a` 与 `lib/ab`：段 `a` ≠ `ab` → **不**重叠（纯字符串前缀会误判，这里按段比对避免）。
- `lib/a` 与 `lib/a/b`：`('lib','a')` 是 `('lib','a','b')` 的前缀 → **重叠**（真祖先关系）。

### 3.2 串行化顺序 —— 高影响面优先 + 并行波

对冲突图做**确定性贪心染色**：按「高影响面优先」的固定顺序逐个放入第一个不与其冲突的并行波。

- 同一波内两两不冲突 → **可并行合并**；冲突的任务被推到后一波 → **串行**。
- 波按顺序即合并顺序：高影响面先过墙、低影响面随后批量。
- **高影响面**排序键（确定/可复现）：① 触及路径数越多越优先 → ② 最小 segment 深度越小（越宽，如 `lib/common`）越优先 → ③ `id` 升序兜底。打乱输入顺序，串行序不变。

### 3.3 依赖对（契约测试）

每个冲突对同时产出一条**依赖对**：给出共享**边界路径**，建议「合并前加契约测试或串行化」。
含祖先关系（一方路径包含另一方）标 `kind=interface`——最像「A 改接口、B 依赖之」，契约测试价值最高；
仅同层同路径标 `kind=same-area`。

### 3.4 用法

```bash
# 队列模式：冲突对 + 并行波 + 依赖对
merge_queue.py tasks.json --json
cat plan.json | merge_queue.py --json          # 也吃 plan.json(带 cards) / plan 列表 / stdin

# 输出要点
#   conflict_pairs      冲突对(含 shared 边界与 relation)
#   parallel_groups     并行波：group 顺序=合并顺序，波内可并行
#   serialized_order    展平后的串行序
#   contract_test_pairs 依赖对：boundary + kind + reason
```

退出码：**0 = 正常**（即使有冲突/重复，也只在输出标注，不失败——合并队列是规划器，不是拦截门禁）；
**2 = 用法/文件/JSON/输入结构非法**。

---

## 4. 语义去重（`--dedup`）

给多任务的 `title`/意图文本，用**简单归一签名**检测疑似重复意图，呼应「两 Agent 各造相似 widget → 合并任务」。

- 归一：小写 → 切词 → 去通用停用词（`create/add/build/新建/创建/组件/widget…`）；ASCII 整词入签名。
- CJK 无空格标题：整段退回**字符 bigram** 入签名（不保留整段 token，避免稀释）。
- 相似度：token 集 **Jaccard**，`>= --dedup-threshold`（默认 0.6）即列为疑似重复。
- 松紧可调：阈值调高只留高度雷同，调低宽召回；签名去噪保证「create X」「build X」同签名，而
  `pay page` / `kyc page` 这类不同意图不误合。

```bash
merge_queue.py tasks.json --dedup --json
merge_queue.py tasks.json --dedup --dedup-threshold 0.8 --json
```

去重是**规划期提示**：命中只是「疑似」，最终合并/拆分由人或上层编排在 spec/plan 层裁定（配合追溯主线 +
上下文索引确认是否真重复）。

---

## 5. 集成一致性 —— 防「各自绿、合起来红」

隔离让每个任务**各自绿**，但合起来可能因跨卡耦合而红。防线：

1. 合并队列按 §3 串行化，冲突对之间**先加契约测试 / 先串行**，缩小「合起来才暴露」的面。
2. 每完成一波合并，对合并结果**跑一次集成门禁**（编译 + `quality_gate.sh` + 集成/E2E 用例），绿了才放下一波。
3. 集成门禁红 → 回退该波、按依赖对补契约测试，重排队。

---

## 6. 与大厂对标

| 本文机制 | 对应 |
| ---- | ---- |
| worktree 隔离 + 各自契约链 | Meta stacked diffs 的独立 diff / Google 每 CL 独立 presubmit |
| `blast_radius` 冲突图 + 串行化并行波 | 合并队列（merge queue）的批量与串行经济学 |
| 依赖对加契约测试 | Google TAP 的受影响目标重跑 / 接口契约测试 |
| 合并后集成门禁 | presubmit→postsubmit 的「合起来再验一次」 |
| `--dedup` 语义去重 | 规模化 code review 前的重复意图收敛 |

**边界（勿过度）**：合并队列是**确定性 code↔code 基质件**（毫秒级、可测），**不 MCP 化**；它只算不执行，
真正合并/拆分/回退由人或上层编排显式决定。随并行 Agent 成常态再全量启用（蓝图 §14 第 6 刀）。
