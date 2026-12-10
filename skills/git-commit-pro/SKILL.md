---
name: git-commit-pro
description: >-
  规范化 Git 变更审查与洋葱分层提交工作流。在执行 git commit、拆分大提交或撰写带验证证据的中文 Commit Message 时触发。
---

# Git 规范化审查与洋葱分层提交

> 完整模板示例与操作细则见 [references/commit-full.md](references/commit-full.md)。

## 1. 提交前四项必检门禁

1. **变更盘点**：执行 `git status --short` 与 `git diff --stat`，确认无临时文件、日志、构建产物或敏感凭据（`.env`、密钥、token）。
2. **残留物扫描**：清除调试日志、临时截图、占位测试数据与误入库大文件。
3. **验证门禁**：提交前确认项目对应的测试、类型检查/静态分析与构建命令已真实运行通过，并如实写入 Commit 正文。
4. **安全红线**：未经用户明确确认，严禁执行 `git push --force`、`git reset --hard` 或在未授权时自动 commit。

## 2. 洋葱分层提交原则（由内向外独立提交）

严禁将不同架构层级混入单个大 Commit，须按依赖顺序由内向外逐层拆分：
1. **内层**：数据模型 / 类型定义 / Schema / 核心纯逻辑；
2. **中层**：可复用组件 / 服务适配 / 基础工具与脚本；
3. **外层**：页面组装 / 接口路由 / 样式与入口接线；
4. **验证层**：单元测试、契约测试、基准回归报告与验收证据；
5. **最外层**：`.agents/` 规范、Skill 与工程文档。

> 依赖顺序自内向外：被依赖的内层必须先于外层提交，确保任意提交节点检出后均可独立通过验证。

## 3. Commit Message 规范

- **标题行**：`<type>(<scope>): <50字以内简体中文动词短语>`（常用 `feat` / `fix` / `refactor` / `docs` / `test` / `chore`；若项目启用 Kit 追溯链可按需附 `[T-卡号]` 或 `R-需求号`）；严禁 `"update"` / `"wip"` / `"fix bug"` 等模糊标题。
- **正文结构**（空一行后编写）：按模块列出核心改动、规范/文档沉淀（如有）与真实执行的验证证据；完整模板见 [references/commit-full.md](references/commit-full.md)。
