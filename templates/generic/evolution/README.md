# evolution/

| 文件 | 入库 | 说明 |
| ---- | ---- | ---- |
| `last-scan.json` | 否 | 最近一次 quality_gate 扫描 |
| `journal/*.json` | 否 | 失败归档（频次） |
| `candidates/*.json` | 提案可入库 | 待晋升规则；`_template.json` 为模板 |

`python3 scripts/ai-gates/evolve_propose.py summarize`
