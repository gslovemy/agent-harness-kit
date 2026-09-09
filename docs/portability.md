# Kit 可迁移约定（给其它仓库）

其它团队**不要复制整个业务仓**。只带走 Kit + 通用脚本，再在本仓建项目包。

## 和大厂对齐的可复用层

| 层 | 做什么 | 不写死 |
| ---- | ---- | ---- |
| 项目包发现 | `resolve_pack.py` 读 `.agents/<id>/project.meta.yaml` | 项目名 / 语言 |
| 薄壳 | `link_adapters.sh` 按包路径软链 | `noah-app` |
| 门禁 | `constitution_scan` + `quality_gate` 的 `analyze_cmd` | `flutter analyze` |
| 评测 | `run_benchmarks.sh` + 可选 `benchmarks/extra.sh` | 业务 case |
| CI 模板 | `pr-gate` / `skill-tests` workflow 模板 | 工具链 setup |
| 进化 | `evolve_propose.py` 只做 journal/脚手架 | 自动改 AGENTS.md |
| 一致性 | kit.version；有 Plugin 才比 AGENTS 正文 | 必须装 Cursor Plugin |
| Plugin | `sync_plugin.sh` 读包内 `mcp.plugin.json` | Lark / Lokalise / 业务 MCP |

业务 rules / 资金 / i18n / 真机 UDID **留在项目包**，不进 Kit。

## 新仓库 5 步

```bash
# 1. 接入 kit（submodule 或 tarball，见 SUBMODULE.md）
git submodule add git@github.com:gslovemy/agent-workflow-kit.git .agents/kit

# 2. 安装通用脚本到本仓 scripts/
.agents/kit/scripts/install_into_repo.sh

# 3. 建项目包（会拷示例 constitution + example bench case）
./scripts/ai-config/init_project_pack.sh my-app

# 4. 改 AGENTS.md / rules / analyze_cmd 后建薄壳
./scripts/ai-config/link_adapters.sh

# 5. 跑通门禁
./scripts/ai-config/check_ai_consistency.sh
./scripts/ai-gates/run_benchmarks.sh
./scripts/ai-gates/quality_gate.sh --skip-analyze
```

多包并存（monorepo）：

```bash
AGENTS_PROJECT_ID=my-app ./scripts/ai-config/link_adapters.sh
# 或
AGENTS_PACK=.agents/my-app ./scripts/ai-gates/quality_gate.sh
```

## analyze_cmd

`analyze_scoped` 必须在 meta 里显式写；未写则默认 `false`（不会因命令行里出现 `flutter analyze` 自动打开）。

`project.meta.yaml`：

```yaml
quality_gate:
  file_glob: "*.ts"                 # 或 *.dart / *.{ts,tsx}
  analyze_cmd: "npm test -- --run"  # skip / none / 空 = 只跑 constitution
  analyze_scoped: false             # true 时把变更文件追加到 analyze_cmd
```

## MCP / Plugin（项目包拥有）

| 文件 | 谁写 |
| ---- | ---- |
| `.agents/<id>/mcp.plugin.json` | 本仓库 MCP 清单（可用 `${VAR}`） |
| `.agents/<id>/plugin.variables.json` | Cursor Plugin Configure 变量（可空） |
| `scripts/ai-config/sync_plugin.sh` | 只拷贝 / 可选 `--with-secrets` 替换占位 |

没有 `mcp.plugin.json` 时生成空 `mcpServers`，不发明飞书/Swagger。

仓库 `scripts/ai-config/resolve_pack.py` **必须是 shim**；实现只在 `.agents/kit/scripts/ai-config/resolve_pack.py`。`install_into_repo.sh` 会写入 shim，不会用 kit 实现覆盖。

## 不要做的

- 把 `noah-app`、Flutter、Lokalise、真机 UDID 写进 kit 脚本
- 在 `.cursor/rules` 手写正文（只允许软链）
- 假设必须有 Cursor Plugin（没有则 consistency 跳过 plugin 检查）
- 用 `scripts/` 下的 shim 覆盖 kit 里的 `resolve_pack.py`
