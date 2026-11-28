---
scope: on_demand
description: "新增、修改或优化任何 Skill、Rule 或 AGENTS.md 路由文档时强制激活：约束省 Token、严禁一次性加载、强制薄壳路由与 SSOT。"
tier: stable
---

# Skill 与 Rule 省 Token 治理与薄壳路由规范

1. **常驻规则极简红线**：新增或拆分规则默认必须使用 `scope: on_demand`，并撰写精准、互斥的 `description`；`scope: always` 仅保留全仓不可让渡的底层底线（默认总数 ≤ 3 条、总字节 ≤ 8 KB）。
2. **薄壳路由 + 分阶段懒加载**：每个 `SKILL.md` 必须作为薄壳入口（上限 **≤ 4 KB**），仅保留触发边界、核心红线与阶段路由表；长流程清单、阈值细表与踩坑示例拆分到同目录 `references/*.md` 按需读取。
3. **单一事实来源（SSOT）**：新增或调整 Rule / Skill 后，必须同步更新根 `AGENTS.md` 索引表并运行 `adapter_compile.py` 刷新四端薄壳；同一份阈值或命令只在一处维护。
4. **大产物先压缩再审**：禁止直接全量读取兆级审计 JSON 或批量原图；先压缩/拼图定位异常再查看原件。
5. **变更必过门禁**：每次调整规则或 Skill 后，必须运行 `token_budget_gate.py` 与 `check_adapters.py` 确认全绿。
