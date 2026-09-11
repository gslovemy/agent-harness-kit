# 架构：Kit + 项目包 + 工具适配层

## 数据流

```mermaid
flowchart TB
  subgraph Sources["真源（进 git）"]
    AGENTS["AGENTS.md"]
    Pack[".agents/&lt;project-id&gt;/"]
    Kit[".agents/kit/（参考）"]
    Gates["scripts/ai-gates/"]
  end
  subgraph Adapters["薄壳（软链，勿手改）"]
    Cursor[".cursor/skills agents rules"]
    Claude[".claude/skills agents"]
    CLAUDEmd["CLAUDE.md → @AGENTS.md"]
  end
  subgraph Tools["工具"]
    C["Cursor"]
    CC["Claude Code"]
    X["Codex / 其它"]
  end
  AGENTS --> C & CC & X
  Pack --> Cursor & Claude
  link["link_adapters.sh"] --> Adapters
  Gates --> C & CC
```

## 职责划分

| 放哪里 | 放什么 | 不放什么 |
|--------|--------|----------|
| `AGENTS.md` | 技术栈、通用纪律、术语表、Skill 索引 | 长流程正文、密钥 |
| `.agents/<id>/rules/` | 领域细则、按需触发 | 重复抄 AGENTS 全文 |
| `.agents/<id>/skills/` | 工作流 SKILL.md + references | 通用方法论（放 kit/docs） |
| `.agents/<id>/agents/` | Subagent 人设 | 业务代码 |
| `.agents/kit/` | 可复用骨架与清单模板 | 项目 UDID、Swagger URL |
| `scripts/ai-gates/` | 可执行门禁 | LLM prompt |

## AGENTS.md 推荐章节

1. 真源路径表（宪法 / 项目包 / 薄壳）
2. 技术栈表
3. 通用纪律（最小 diff、新建文件入库、证据门禁）
4. 领域章节（或指向 rules/）
5. 术语表（用户说法 → Skill / 动作）
6. 始终生效 rules 索引
7. 按需 rules 索引
8. Skill 索引
9. 密钥与 MCP（只写路径，不写 secret）

## 专科分流（任何项目）

在 `skills/feature-pipeline/references/routing.md` 维护：

- 命中专科 → **整包移交**，不跑通用流水线
- 未命中 → Scout → Plan → Code → Gate → Review

## 审查三层

见 [review-layers.md](review-layers.md)。原则：**LLM 不替代可静态规则**。

零件对照（每个目录的作用与设计原因）：[kit-parts.md](kit-parts.md)。

## 迁移清单

整包迁移：`AGENTS.md` + `.agents/<id>/` + `scripts/ai-gates/` + `scripts/ai-config/` + `.github/workflows/pr-gate.yml`（若有）。

换机：`export_ai_config.sh` → 新机器 `import_ai_config.sh` → `link_adapters.sh`。
