# Constitution scan（Kit）

项目实例化：

1. 拷贝 `constitution_scan.py` + `constitution_scan.sh` → `scripts/ai-gates/`
2. 拷贝 `kit/constitution.rules.json.example` → `.agents/<id>/constitution.rules.json`
3. 在 `project.meta.yaml` 声明 `quality_gate.constitution_rules`

```bash
./scripts/ai-gates/constitution_scan.sh
./scripts/ai-gates/constitution_scan.sh --rules .agents/my-app/constitution.rules.json
python3 -m unittest discover -s scripts/ai-gates/tests -v
```

## constitution.rules.json 字段

| 字段 | 说明 |
|------|------|
| `file_glob` | git diff 文件 glob，如 `*.dart` |
| `allow_marker` | 行内豁免注释，默认 `constitution-allow` |
| `rules[].id` | 违规标识 |
| `rules[].pattern` | 单行 regex |
| `rules[].patterns_all` | 全部匹配才违规（AND） |
| `rules[].path_globs` | 可选路径限制，如 `**/features/finance/**` |

C 层发现新规 → 编辑 JSON → 跑 benchmark / CI。
