# Core：稳定基础协议

Core 是 Kit 的稳定面。项目包、扩展和工具适配器都可以依赖这里，但 Core 不依赖具体技术栈或某个扩展。

| 目录 | 作用 |
| --- | --- |
| `schemas/` | `project.meta` 等项目级契约 |
| `contracts/` | adapter 等跨工具接口约定 |
| `cli/` | gate、pack resolver、context、upgrade、adapter check 等稳定命令入口 |

`scripts/` 仍保留为兼容入口；新增集成应优先使用本目录的 CLI 和契约。
