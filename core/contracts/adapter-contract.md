# Adapter Contract

适配器是 Kit 与 Cursor、Claude Code、Codex 或 CI 入口之间的薄层。适配器必须满足：

1. 只负责路径发现、参数转发和格式适配，不复制 Kit 规则正文。
2. 项目包通过 `project.meta.yaml` 发现；禁止把 `noah-app` 等项目名写死在通用实现中。
3. 解析失败必须返回非零退出码，并说明缺失或冲突的项目包。
4. 同一功能必须有一个真源；工具目录只能是生成物、shim 或软链接。
5. 适配器升级不得改变 Core 契约；如需改变，先升级 `project.meta` 或契约版本。

当前兼容入口：

- `scripts/ai-config/resolve_pack.py` → pack resolver
- `scripts/ai-config/link_adapters.sh` → 工具适配器链接
- `scripts/ai-gates/quality_gate.sh` → gate CLI
