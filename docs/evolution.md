# 有界自我进化（Kit）

「自我进化」= 把 **反复出现、能机器判定** 的问题，从「LLM 再看一遍」变成「脚本直接红」。

这 **不是** Agent 自动改 `AGENTS.md`。资金/鉴权项目里，无人确认的规则变更比漏检更危险。

## 能自动做的

| 步 | 谁做 | 产出 |
| ---- | ---- | ---- |
| 观察 | `quality_gate` 写 `evolution/last-scan.json`；失败归档 `evolution/journal/` | 命中了哪些 **已有** A 层规则 |
| 汇总 | `evolve_propose.py summarize` | 频次；待审 candidate 列表 |
| 脚手架 | `evolve_propose.py scaffold` | 评测用 `seed.diff` + `expect.json` |
| 回归 | `run_benchmarks.sh` | 新规则真的会红、旧规则没坏 |

## 必须人确认的

- 新 `pattern` 会不会误伤邻页 / 测试夹具
- 是否该用 `path_globs` 收窄
- 最终写入 `constitution.rules.json` 与晋升表

## 不要进化的

- 架构口味、要不要复用某组件（留 C 层）
- 一次性需求、只出现一次的笔误
- 密钥、MCP、设备 UDID 等项目事实

## 命令

```bash
python3 scripts/ai-gates/evolve_propose.py summarize
python3 scripts/ai-gates/evolve_propose.py check --from .agents/<id>/evolution/candidates/foo.json
python3 scripts/ai-gates/evolve_propose.py scaffold --from .agents/<id>/evolution/candidates/foo.json
```

触发词见 skill `evolve-gates`（项目包可命名为 `*-evolve-gates`）。
