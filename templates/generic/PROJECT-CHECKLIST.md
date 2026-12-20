# 项目 AI 包补全清单

> 复制本文件到 `.agents/<project-id>/PROJECT-CHECKLIST.md`，逐项勾选。  
> 状态：`[ ]` 未做 · `[~]` 进行中 · `[x]` 已完成 · `[-]` 不适用

**项目 ID**：`<project-id>`  
**最后更新**：YYYY-MM-DD

---

## 0. 骨架与真源

| # | 项 | 状态 | 说明 / 路径 |
|---|-----|------|-------------|
| 0.1 | 根 `AGENTS.md` 已写 | [ ] | 技术栈、纪律、术语表、索引 |
| 0.2 | 项目包目录 | [ ] | `.agents/<project-id>/` |
| 0.3 | `project.meta.yaml` | [ ] | 见同目录 example |
| 0.4 | Kit 已接入（可选 submodule） | [ ] | `.agents/kit/` |
| 0.5 | `link_adapters.sh` 自动发现本包 | [ ] | 无需改脚本里的项目名；多包设 `AGENTS_PROJECT_ID` |
| 0.6 | 薄壳软链可用 | [ ] | `.cursor/skills` `.claude/skills` `CLAUDE.md` |
| 0.7 | `.gitignore` 白名单项目包 | [ ] | 密钥文件排除 |

---

## 1. 编码宪法（AGENTS.md）

| # | 项 | 状态 | 说明 |
|---|-----|------|------|
| 1.1 | 技术栈表 | [ ] | 路由 / 状态 / 网络 / … |
| 1.2 | 通用纪律 | [ ] | 最小 diff、新建文件入库、禁止假装完成 |
| 1.3 | 模块隔离约定 | [ ] | 默认改哪些目录 |
| 1.4 | 提交规范 | [ ] | commit type、默认不自动 commit |
| 1.5 | 证据门禁 | [ ] | UI / 联调 / 测试各要什么证据 |
| 1.6 | 术语表 | [ ] | 用户说法 → Skill / 脚本 |
| 1.7 | 密钥不写进 AGENTS | [ ] | 只写路径 |

---

## 2. Rules（`.agents/<id>/rules/`）

| # | 项 | 状态 | 文件 |
|---|-----|------|------|
| 2.1 | rules 索引 README | [ ] | `rules/README.md` |
| 2.2 | 始终生效：QA 设备/环境 | [ ] | 如 `device-qa.md` |
| 2.3 | 始终生效：新建文件入库 | [ ] | 如 `git-stage-new-*.md` |
| 2.4 | 始终生效：工单/协作 | [ ] | 如 meegle/jira 注释规范 |
| 2.5 | 按需：高危流程 | [ ] | 资金 / 鉴权 / PII |
| 2.6 | 按需：领域计算 | [ ] | 金额 / 精度 / 舍入 |
| 2.7 | 按需：枚举与常量 | [ ] | 禁止魔法字符串 |
| 2.8 | 按需：性能热路径 | [ ] | |
| 2.9 | 按需：实时数据 / WS | [ ] | |
| 2.10 | 按需：mock 数据 | [ ] | |
| 2.11 | 按需：接口监控 | [ ] | |
| 2.12 | 按需：交付校验汇总 | [ ] | `validation.md` |
| 2.13 | AGENTS 索引与 rules 一致 | [ ] | 两处同步 |

---

## 3. Skills

| # | 项 | 状态 | 路径 |
|---|-----|------|------|
| 3.1 | feature-pipeline | [ ] | routing / project-map / scout-brief / plan-spec |
| 3.2 | bug-triage | [ ] | mode 分流 + 工单工具 |
| 3.3 | qa-handoff | [ ] | review-checklist / issue-entry |
| 3.4 | design-to-ui（若有） | [ ] | 设计稿 / 对稿 / 设备 |
| 3.5 | api-contract（若有） | [ ] | Swagger / 抓包 |
| 3.6 | i18n register + translate（若有） | [ ] | 事务脚本 + 测试 |
| 3.7 | perf-check（若有） | [ ] | |
| 3.8 | git-commit-pro / arch-de-entropy（通用） | [ ] | 分层规范提交与显式全仓架构降熵治理 |
| 3.9 | Skill 名与 AGENTS 术语表一致 | [ ] | |

---

## 4. Agents

| # | 项 | 状态 | 文件 |
|---|-----|------|------|
| 4.1 | scout | [ ] | `agents/scout.md` 或 `<project>-scout.md` |
| 4.2 | planner | [ ] | `agents/planner.md` |
| 4.3 | 专科 translator（若有） | [ ] | 如 i18n-translator |

---

## 5. 确定性门禁

| # | 项 | 状态 | 路径 |
|---|-----|------|------|
| 5.1 | constitution_scan（JSON 规则） | [ ] | `constitution.rules.json` |
| 5.2 | quality_gate 编排 | [ ] | + analyze/lint 命令 |
| 5.3 | project.meta 声明 analyze_cmd | [ ] | |
| 5.4 | PR workflow pr-gate | [ ] | `.github/workflows/` |
| 5.5 | required check 已启用 | [ ] | GitHub/GitLab 设置 |
| 5.6 | C→A 飞轮登记 | [ ] | review-layers 晋升记录 |

---

## 6. Hooks

| # | 项 | 状态 | 说明 |
|---|-----|------|------|
| 6.1 | postToolUse：新建文件 auto-stage | [ ] | fail-open |
| 6.2 | 受管文件编辑提醒 | [ ] | 如 i18n arb |
| 6.3 | hooks.json 已注册 | [ ] | `.cursor/hooks.json` |

---

## 7. MCP 与密钥

| # | 项 | 状态 | 说明 |
|---|-----|------|------|
| 7.1 | MCP 清单 | [ ] | 写 `.agents/<id>/mcp.plugin.json`（无则空清单） |
| 7.2 | Plugin 变量 | [ ] | `plugin.variables.json`；无 secret 入库 |
| 7.3 | secrets.local.env.example | [ ] | 项目包内 |
| 7.4 | Team Plugin variables（若用 Cursor） | [ ] | sync_plugin.sh |
| 7.5 | 换机 export/import 测过 | [ ] | |

---

## 8. 团队分发（可选）

| # | 项 | 状态 | 说明 |
|---|-----|------|------|
| 8.1 | Cursor Plugin / Marketplace | [ ] | `plugins/<id>/` |
| 8.2 | sync_plugin.sh 与项目包同步 | [ ] | |
| 8.3 | 新人 onboarding 文档 | [ ] | clone → link_adapters |

---

## 9. 评测与迭代（可选）

| # | 项 | 状态 | 说明 |
|---|-----|------|------|
| 9.1 | Skill 单测（如 i18n runner） | [ ] | CI 跑 unittest |
| 9.2 | mini-benchmark | [ ] | `benchmarks/cases/` + run_local.sh |
| 9.3 | gate 失败分类统计 | [ ] | |

---

## 10. 迁移检查（发版 / 换仓前）

- [ ] `AGENTS.md` + `.agents/<id>/` + `scripts/ai-gates/` 在同一 commit
- [ ] 无 secret 进 git
- [ ] `link_adapters.sh` 在新 clone 跑通
- [ ] `PROJECT-CHECKLIST.md` 与本包实际一致

---

## 附：与 Kit 差异记录

| Kit 路径 | 本项目覆盖 | 备注 |
|----------|------------|------|
| kit/skills/feature-pipeline | | |
| kit/agents/scout.md | | |
