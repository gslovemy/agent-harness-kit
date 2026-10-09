# Kit / Project Pack API Contract

`Kit` 提供跨项目稳定能力，项目包提供领域差异。项目包可以扩展，但不能改变下面的字段语义。

## 1. `project.meta.yaml`

必需顶层段：`project`、`adapters`、`quality_gate`、`kit`。

| 段 | 必需字段 | 约束 |
| --- | --- | --- |
| `project` | `id` | 与 `.agents/<id>/` 目录名一致；小写 kebab-case |
| `adapters` | `link_script` | 可执行的适配层重建入口；`claude_import` 指向根宪法 |
| `quality_gate` | `gate_script`、`constitution_rules` | gate 是确定性入口；规则路径必须存在 |
| `kit` | `version`、`path` | `version` 必须等于 `.agents/kit/VERSION` |

完整字段 schema：`core/schemas/project-meta.schema.json`。

## 2. `constitution.rules.json`

顶层必须有 `version`、`file_glob`、`allow_marker`、`rules`。每条规则必须有稳定 `id`，并且至少有 `pattern` 或 `patterns_all`。扫描器只读取新增 diff 行，退出码 `0` 表示通过，非 `0` 表示阻断。

Schema：`core/schemas/constitution-rules.schema.json`。

## 3. Quality Gate CLI

```bash
scripts/ai-gates/quality_gate.sh [--skip-analyze] [--base REF] [--staged]
```

- `0`：constitution scan 和项目 analyze 均通过；
- 非 `0`：配置错误、规则违规或 analyze 失败；
- `--skip-analyze` 只能用于无源码改动或已由上游完成 analyze 的场景，不能伪装成完整验证。

## 4. Skill 输入输出

Skill 以 Markdown frontmatter 提供 `name` 和 `description`。统一调用输入包含 `task`、`project_id`、`changed_paths`，可选 `mode`；统一结果必须包含 `status`、`summary`、`tests`、`artifacts`。`status` 只能是 `passed`、`failed`、`blocked`。

机器 schema：`core/schemas/skill-contract.schema.json`。

## 5. Hook 参数

Hook 从 stdin 接收 JSON：`tool_name` + `tool_input`；输出 JSON：`additional_context`。Hook 必须声明 fail-open 或 fail-closed 语义；提示型 Hook 默认 fail-open，安全门禁不得只依赖 Hook。

机器 schema：`core/schemas/hook-contract.schema.json`。

## 6. Evolution 目录

```text
evolution/
├── manifest.json          目录契约版本
├── last-scan.json         最近一次扫描（生成物，可不入库）
├── journal/*.json         失败归档（生成物，可不入库）
└── candidates/
    ├── _template.json     提案模板
    └── *.json              待人工确认的候选规则
```

Schema：`core/schemas/evolution-layout.schema.json`。Evolution 只能提案，不能未经人工确认直接修改宪法或项目代码。

## 7. CLI 输出协议

稳定 CLI 支持 `--json` 时，输出必须符合 `core/schemas/cli-output.schema.json`：

```json
{
  "protocol_version": "1",
  "status": "passed|failed|blocked",
  "code": "UPPER_SNAKE_CASE",
  "message": "人类可读说明",
  "data": {}
}
```

退出码仍是自动化门禁的第一判断：`0` 表示 `passed`，非 `0` 表示 `failed` 或
`blocked`。文本输出只是兼容的人类界面，不属于机器接口。

## 8. Python 模块边界

项目包只依赖 `core/cli/` 中登记的 CLI 入口和其 JSON 协议，不导入 Kit 内部模块。
`core/cli/output.py` 是唯一公共输出辅助模块；其余 Python 文件的函数、类和内部路径均视为
实现细节，可以在保持 CLI 参数、退出码和 `--json` 字段兼容的前提下重构。

## 9. 发布与升级协议

项目包的 `kit` 段必须声明：

- `version`：当前 Kit 版本；
- `compatibility`：兼容范围，例如 `>=0.4.0 <0.5.0`；
- `channel`：`stable`、`beta` 或 `canary`；
- `enabled_extensions`：以逗号分隔的可选扩展名；
- `features`：实验能力开关，默认关闭。

升级顺序固定为：`doctor` → `migrate --dry-run` → `migrate --apply` →
`run_compatibility_tests.sh` → 项目 `quality_gate`。迁移会保存备份，失败时使用
`migrate --rollback <备份目录>` 恢复。

规则分层由项目包的 `rule_policy.file` 指向 JSON 文件：稳定规则不能被项目静默覆盖，
可演进规则允许项目扩展，实验规则必须显式开启。契约门禁会检查三类规则不重复归类。

## 10. 代码图与自动化系统

项目包的 `platform` 段声明四个自动化输入：

- `impact_map`：模块路径和风险等级；
- `test_map`：模块到测试范围的映射；
- `ownership`：CODEOWNERS 兼容的所有权规则；
- `code_graph_glob`：代码图扫描范围。

四个确定性命令分别负责：

```bash
python3 scripts/ai-gates/code_graph.py --out /tmp/code-graph.json
python3 scripts/ai-gates/impact_check.py --graph /tmp/code-graph.json --changed <paths> --map <impact-map>
python3 scripts/ai-gates/test_select.py --impact <impact.json> --map <test-map>
python3 scripts/ai-gates/ownership_check.py --codeowners .github/CODEOWNERS --changed <paths>
```

代码图当前是 Dart import/export 的确定性静态近似；未解析依赖会进入 `unresolved`，不会被
静默当成无影响。没有模块映射或命中高风险层级时，测试选择必须回退到全量测试。
