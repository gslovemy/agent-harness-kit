# req_id 追溯约定 — 一根主线贯穿 spec → plan → test → diff

> 蓝图 §7「Spec 前置 + 追溯单一真源」的落地约定。一个需求一个 `req_id`,自 spec 起
> 无断点地串到 plan、test-cases、diff,末端由 `trace_gate.py` 强制校验。可迁移,不含业务。

## 为什么要一根主线

门禁能判形式(有没有魔法色),判不了语义(手续费算对没)。语义正确性的前置抓手是
**追溯链**:让「需求 → 验收标准 → 任务卡 → 用例 → 代码改动」每一跳都能对上号。链一旦断
(用例指向不存在的验收标准、卡引用漂移、diff 说不清属于哪张卡),就意味着有一个环节脱离了
单一真源,后续人审与门禁都失去锚点。`trace_gate.py` 就是这根主线的守门人。

```text
req_id ─► spec.json(acceptance_criteria / nfr)
       ─► plan.json(每卡 acceptance_criteria 引用 spec 标准)
       ─► test-cases.json(每条 trace = req_id#标准id)
       ─► git diff(change-manifest 声明卡号)
       ─► gate(结果)
```

**spec 是唯一 canonical**:用例由验收标准生成、代码向验收标准对齐;其它文档只引用,不另立真源。

## req_id 格式

- 形如 `R-<编号>`,例:`R-123`。全大写前缀 `R-` + 短横 + 编号,编号用需求系统单号(Meegle/issue)。
- **全链路唯一锚点**:spec.json / plan.json / test-cases.json / change-manifest.json 的顶层
  `req_id` 必须**逐字相等**。大小写、前后缀都算,`R-123` ≠ `r-123` ≠ `R-0123`。
- 一个需求一个 req_id;需求拆分应各自建 spec 与独立 req_id,不共用。

## 各层的引用规则

| 层 | 文件 | 引用什么 | 规则 |
| ---- | ---- | ---- | ---- |
| 需求 | `spec.json` | 定义 `acceptance_criteria[].id`(AC-n)、`nfr[].id`(NFR-n) | id 在本 spec 内唯一;AC/NFR 各自成集,是**被引用的真源** |
| 规划 | `plan.json` | 每张 `cards[].acceptance_criteria` 列 spec 的标准 id | 所列 id **必须存在**于 spec 的 AC∪NFR;非空 |
| 用例 | `test-cases.json` | 每条 `cases[].trace` = `req_id#标准id` | `#` 前须等于 `req_id`;`#` 后须是 spec 存在的 AC/NFR id |
| 代码 | `change-manifest.json` | 声明本次 diff 属于哪些 `cards[].id` | 所列卡号**必须存在**于 plan;见下 |

### 验收标准 id(AC-n / NFR-n)

- `AC-1`、`AC-2`…功能性验收标准;`NFR-1`…非功能(性能/安全/兼容)。
- 一条只断言一件事,含分支就拆多条,便于逐条 trace。
- **NFR 也是可 trace 目标**:用例或任务卡可指向 `NFR-1`(如「全程 Decimal」),门禁把
  AC 与 NFR 合成同一「可引用标准集」校验,故 `R-123#NFR-1` 是合法 trace。

### 用例 trace 指针 `req_id#标准id`

- 形如 `R-123#AC-1`:`#` 前是 req_id(与 spec 一致),`#` 后是 spec 存在的标准 id。
- 断链的三种典型:`#` 前 req_id 写错(`trace_req_mismatch`)、`#` 后标准不存在
  (`trace_ac_missing`)、根本没有 `#`(`trace_malformed`)。
- 用例 `status` 走 `draft → failing → passing` 生命周期,与 trace 校验正交(门禁只看链,不看状态)。

## diff 如何声明所属任务卡

diff 本身不带结构化元数据,需一个显式关联物。两种等价方式(择一或并用):

1. **提交信息带卡号**(轻量,人读友好):commit message 首行含 `[T-1]`,如
   `[feat][T-1] 提交按钮余额校验`。适合单卡改动;多卡或跨文件时表达力有限。
2. **`change-manifest.json`**(结构化,门禁直接吃):本次改动集中声明属于哪些卡。两种形态:

   ```jsonc
   // 形态 A:整批 diff 关联一组卡
   { "req_id": "R-123", "cards": ["T-1", "T-2"] }

   // 形态 B:分文件声明(便于并发协调按 blast_radius 归并)
   {
     "req_id": "R-123",
     "changes": [
       { "path": "lib/features/finance/submit.dart", "cards": ["T-1"] },
       { "path": "lib/features/finance/round.dart",  "cards": ["T-2"] }
     ]
   }
   ```

   `trace_gate.py --manifest change-manifest.json` 会校验:manifest 声明的每个卡号都存在于
   plan;manifest 顶层 `req_id`(若给)须与 spec 一致。**卡号漂移**(diff 说属于 plan 里没有的
   `T-9`)即 `diff_card_missing` 断链。

> 建议:CI/pre-push 阶段生成或校验 manifest。手工维护时把它放需求工作目录(与 spec.json 同级),
> 随 diff 一起走评审,让「这批代码到底实现哪张卡」有据可查。

## 门禁调用(trace_gate.py)

```bash
python3 scripts/ai-gates/trace_gate.py \
  --spec spec.json --plan plan.json --tests test-cases.json \
  [--manifest change-manifest.json] [--json] [--json-out out/trace.json]
```

校验四项,任一断链即 `FAIL` 并列出断点:

1. **req_id 一致**:`plan.req_id == spec.req_id == test-cases.req_id`(有 manifest 再并入)。
2. **卡引用真实**:每张卡的 `acceptance_criteria` 都在 spec 的 AC∪NFR 内。
3. **用例 trace 有效**:每条 `trace` 的 req 前缀对得上、标准 id 在 spec 内。
4. **diff 卡号真实**(给 manifest 时):声明的卡号都在 plan 内。

退出码:`0` 链完整 · `1` 有断链 · `2` 用法/IO 错(缺文件、坏 JSON、缺 req_id)。
`--json` 时 stdout 输出 `{"status","count","breaks":[{"kind","where","detail"}]}`,人读文本走 stderr。

## 铁律

1. **spec 是标准的唯一真源**,plan/test/diff 只能**引用**,不得另定义标准 id。
2. **改标准先改 spec**:要动 AC/NFR,先在 spec 增删,再同步 plan 引用与用例 trace;顺序反了必断链。
3. **拆需求拆 req_id**:一个 spec 一个 req_id,不把两个需求塞进一条主线。
4. **manifest 随 diff 走**:代码改动交付时让「属于哪张卡」可机读,别只靠记忆或口头。
