# Core：稳定基础协议

Core 是 Kit 的稳定面。项目包、扩展和工具适配器都可以依赖这里，但 Core 不依赖具体技术栈或某个扩展。

| 目录 | 作用 |
| --- | --- |
| `schemas/` | `project.meta` 等项目级契约 |
| `contracts/` | Kit 与项目包、adapter 等跨工具接口约定 |
| `cli/` | gate、pack resolver、context、upgrade、adapter check、contract gate 等稳定命令入口 |

项目包边界见 [`contracts/kit-project-api.md`](contracts/kit-project-api.md)。每个项目包应通过
`python3 .agents/kit/core/cli/contract_gate.py --root .` 校验；该命令只使用标准库，适合
clone 后和 CI 的最早阶段执行。

核心 CLI 的公共模块边界是 `core/cli/` 中登记的命令参数、退出码和 `--json` 输出；统一输出
辅助模块为 `core/cli/output.py`，协议 schema 为 `core/schemas/cli-output.schema.json`。
CLI 内部 Python 函数和目录可以重构，不应被项目包直接导入。

`scripts/` 仍保留为兼容入口；新增集成应优先使用本目录的 CLI 和契约。
