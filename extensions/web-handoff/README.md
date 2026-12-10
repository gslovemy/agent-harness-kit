# Web Handoff 省 Token 网页版接力扩展

本扩展沉淀自 WebULab 的本地 ↔ 网页大模型混合接力流水线，适用于需要批量生成首版模块或集中修复大量视觉/交互缺陷的场景。

## 内置脚本（`scripts/`）

- `pack-for-web.mjs`：支持 `--scope` / `--src` / `--doc` / `--allow` / `--check-cmd` 参数化打包规格、源码、差异摘要与三联拼图（兼容 `--lab`）
- `apply-handoff.mjs`：从剪贴板或文件解析 `=== FILE: ... ===` 多文件块，按 `--allow` 路径白名单与敏感路径护栏校验后一键落盘并执行 `--check-cmd` 验证
