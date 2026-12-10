---
name: web-handoff
description: >-
  本地与网页大模型混合接力工作流：将上下文、源码、差异摘要与对比图打包交给网页端生成或批量修复，再安全白名单落盘并验证。触发词：web-handoff、打包接力、接收网页版代码。
---

# 网页大模型混合接力工作流（Web Handoff）

> 适用于首版模块生成与批量缺陷修复：把重文本建档/首版编码/批量修复交由长上下文网页模型处理，本地聚焦采集、安全落盘与验证闭环。完整流程与提示词模板见 [references/handoff-full.md](references/handoff-full.md)。

## 1. 四阶段接力闭环

1. **阶段 1（本地基线采集）**：准备目标模块的规格文档、参考截图或接口契约。
2. **阶段 2（上下文打包）**：使用 `pack-for-web.mjs` 压缩冗余样式/日志并导出 `00_prompt.md`、`01_context_bundle.md` 与 `02_screenshots/`。
3. **阶段 3（白名单落盘与验证）**：复制网页端回复，通过 `apply-handoff.mjs` 做严格路径白名单校验、`--dry-run` 预览、落盘并执行项目测试/构建命令。
4. **阶段 4（回本地精细收尾）**：主体结构与验证通过率收敛至 ~90% 后切回本地 Agent 做最终细节微调与独立验收。

## 2. 核心命令与安全护栏

```bash
# 打包（支持自定义源码/文档目录、检查命令与白名单范围）
node scripts/handoff/pack-for-web.mjs --scope <scopeId> --src <srcDir> --doc <docDir> [--mode auto|init|fix] [--run-check]

# 预览并按白名单校验落盘
pbpaste | node scripts/handoff/apply-handoff.mjs --allow "<prefix1>,<prefix2>" --dry-run
pbpaste | node scripts/handoff/apply-handoff.mjs --allow "<prefix1>,<prefix2>" --check-cmd "<test && build>" --verify
```

- **白名单硬红线**：未配置 `--allow`（或兼容模式 `--lab <id>`）时禁止盲写；默认拦截 `..` 路径穿越、绝对路径以及 `.git/`、`.env*` 等敏感路径。
- **零省略输出**：要求网页端输出完整文件内容（`=== FILE: <path> === ... === END FILE ===`），严禁 `// ... 其余代码省略` 占位。
