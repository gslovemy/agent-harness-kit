# 代码索引接口约定(Context 支柱 · 可迁移)

> 归属:`.agents/kit`(kit 定接口,项目选实现)。呼应蓝图
> `doc/ai-sdlc-blueprint.md` §2「支柱一 · 上下文与记忆」的"代码语义索引"能力。
> 本文只定**契约**;noah-app 的参考实现是 `scripts/ai-gates/context_index.py`。

## 定位:这是确定性 CLI 接口,不是 MCP

判据只有一条(见 §2「MCP 的适用边界」):**这条边的调用方是不是 LLM/Agent。**

代码索引的**产出**(index.json)会被 agent(Scout / 编码复用检测)消费,但索引的
**构建与查询本身是 code↔code 的确定性 plumbing**:输入固定→输出固定、毫秒级、可单测、
有稳定退出码。因此索引以 **CLI + JSON 契约**暴露,不做 MCP 化——把"一次确定的函数
调用"退化成"让模型猜要不要调"是纯亏。

区分两个面:

| 面 | 谁调 | 形态 |
| ---- | ---- | ---- |
| 索引**构建 / 新鲜度门禁** | 确定性 code(CI / 门禁脚本) | 本 CLI(退出码语义) |
| 索引**产出的消费** | Scout / 编码 agent | 读 index.json,或经一层薄 MCP 把"检索"暴露给 agent |

即便将来给 agent 加"语义检索"的 MCP 入口,**底座仍是这份确定性索引**:MCP 只是
agent↔工具那条缝的适配层,不替代确定性构建。边界细则见 `mcp-boundary.md`。

## 索引要暴露的三类查询

实现可自选存储(JSON 扁平表 / SQLite / 向量库),但至少覆盖:

1. **按符号(by symbol)**:给类/widget/方法名 → 定义位置(path)与 kind。
   用途:复用检测——"要写的 `AmountFormatter` 是否已存在"。
2. **按路径(by path)**:给文件/目录 → 该处导出的可复用件清单。
   用途:Scout 摸邻页、判断模块边界。
3. **按意图(by intent)**:给关键词/语义 → 候选件排序。
   参考实现用子串/kind 过滤近似;升级实现可接语义向量。**意图查询是"尽力而为"
   的召回,不是精确契约**,调用方须容忍噪声。命中排序/打分/top-K 算法见
   [`retrieval-algorithm.md`](retrieval-algorithm.md)。

## 数据契约(index.json)

```jsonc
{
  "generated_at": "2026-09-10T01:00:00Z",   // 人读 ISO-8601 UTC
  "generated_at_epoch": 1757462400.0,        // 机读 epoch,新鲜度比对用
  "scan_root": "/abs/or/rel/root",
  "glob": "lib/**/*.dart",
  "files_scanned": 2481,
  "count": 12345,
  "entries": [
    { "symbol": "AmountFormatter", "kind": "class",  "path": "lib/common/x.dart" },
    { "symbol": "PayPage",         "kind": "widget", "path": "lib/features/pay/pay_page.dart" },
    { "symbol": "fetchBalance",    "kind": "method", "path": "lib/features/pay/repo.dart" }
  ]
}
```

**kind 取值**(可迁移的最小集,语言相关实现可扩展):
`class` / `widget` / `mixin` / `enum` / `extension` / `method`。

`entries` 按 `(path, kind, symbol)` 稳定排序 → 幂等、可 diff、便于人审。

## 供调用方复用的 CLI 契约(参考实现)

```bash
# 构建索引(大仓可 --limit 分片)
python3 scripts/ai-gates/context_index.py --root . --glob 'lib/**/*.dart' --out index.json

# 新鲜度门禁:源比索引新 → 退 1(门禁警示);否则退 0
python3 scripts/ai-gates/context_index.py --freshness index.json
```

**退出码语义(供 CI / 门禁依赖)**:

| 码 | 含义 |
| -- | ---- |
| 0 | 构建成功 / 索引新鲜 |
| 1 | **仅新鲜度模式**:索引过期(源码 mtime 晚于索引生成时间) |
| 2 | 用法错误(root 非目录、index 缺失或不可解析) |

调用方(Scout、编码复用检测、CI 新鲜度门禁)一律依赖**退出码 + JSON stdout**,
不依赖日志文本细节,保证跨实现可替换。

## 新鲜度 SLA(与门禁配合)

- 索引须随代码演进重建;**过期即门禁警示**(退 1),而非静默给 agent 喂陈旧上下文。
- 比对基于 `generated_at_epoch` 与源码文件 `mtime`,带 1s epsilon 吸收同秒精度抖动。
- 触发重建的时机由项目 CI 决定(如 pre-push / 定时任务);kit 只保证"能判过期"。
