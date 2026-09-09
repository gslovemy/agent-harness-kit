# risk_tier（通用人工触点）

用于 feature-pipeline Plan 阶段；**不确定则升档**。

| tier | 典型信号 | Plan 行为 |
|------|----------|-----------|
| **L0** | 文案、单测、注释、纯样式（非高危域） | 自动过 |
| **L1** | 单模块内改动、无新对外接口 | 自动过 + 摘要 |
| **L2** | 新页/新流程、改 API 层、跨模块 | **必须人确认** |
| **L3** | 资金/鉴权/PII、改共享内核 `common/` | 必须人确认 + 读高危 rule |

项目包在 `project.meta.yaml` 的 `risk_tier.l3_triggers` 列出 L3 关键词与必挂 rules。
