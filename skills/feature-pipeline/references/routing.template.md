# Routing — 专科优先（模板）

复制到项目包 `skills/<prefix>-feature-pipeline/references/routing.md` 并填写。

命中任一行 → **整包进入对应 skill**，禁止再跑 feature-pipeline。

| 信号 | 去向（填写） |
|------|----------------|
| 设计稿 URL / UI 对稿 | `<design-to-ui-skill>` |
| `$fix_bugs` / bug 排查 | `<bug-triage-skill>` |
| 提测 / QA 走查 | `<qa-handoff-skill>` |
| i18n / 翻译触发词 | `<i18n-skills>` |
| 性能门禁 | `<perf-check-skill>` |

## 流水线兜底

| 信号 | 模式 |
|------|------|
| `$feature` | full 或按 risk_tier |
| 新页 / 新流程 | full |
| 高危域（见 project.meta.yaml l3_triggers） | full + L3 |
| 单模块小改且无专科命中 | lite |

## 软挂载

PlanSpec 可声明 `skills_required`、`gates`（rules 名）、`checklists`（路径，不复制正文）。
