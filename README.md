# Agent Workflow Kit（通用骨架）

与业务无关的可复用 AI 工程化骨架。任意项目：**复制 kit → 新建项目包 → 按清单补全**。

## 三层结构

```text
.agents/
├── kit/                      ← 本目录：通用，跨项目/version 独立演进
├── <project-id>/             ← 项目包：规则 / skill / agent / 密钥占位（如 noah-app）
└── README.md                 ← 命名空间说明

仓库根/
├── AGENTS.md                 ← 项目宪法（每个仓库一份）
├── scripts/ai-gates/         ← 从 kit 拷贝后按项目改 analyze / 规则
└── scripts/ai-config/        ← link_adapters / sync_plugin / 迁移
```

| 层 | 路径 | 谁维护 | 迁移 |
|----|------|--------|------|
| **Kit** | `.agents/kit/` | 平台 / 多项目共用 | submodule 或 periodic copy |
| **项目包** | `.agents/<project-id>/` | 单仓库团队 | `export_ai_config.sh` 整包 |
| **工具薄壳** | `.cursor/` `.claude/` `CLAUDE.md` | 脚本生成，禁止手改 | `link_adapters.sh` |

Cursor / Claude Code / Codex 均读 **根 `AGENTS.md` + 项目包**；kit 供对照与新建项目，不直接链到工具目录。

## Kit 目录

| 路径 | 内容 |
|------|------|
| `docs/` | 方法论：Review 三层、risk_tier、架构说明 |
| `schemas/` | ScoutBrief / PlanSpec YAML 契约 |
| `skills/` | 通用 skill 骨架（`feature-pipeline` / `bug-triage` / `qa-handoff`） |
| `agents/` | 通用 subagent（scout / planner） |
| `hooks/` | 可参数化 hook 模板 |
| `constitution.rules.json.example` | 门禁规则 JSON 模板（项目包拷贝为 `constitution.rules.json`） |
| `benchmarks/` | mini-benchmark 说明 |
| `SUBMODULE.md` | submodule / tarball 接入 |
| `scripts/ai-gates/` | constitution_scan 安装说明 |
| `project-pack.template/` | **新项目检查清单 + 空目录结构** |

## 导出 / Submodule

独立仓：https://github.com/gslovemy/agent-workflow-kit

```bash
./scripts/ai-config/export_kit.sh          # tarball → 其它仓库
git submodule add git@github.com:gslovemy/agent-workflow-kit.git .agents/kit
# 详见 SUBMODULE.md
```

## 新项目（5 步）

```bash
# 1. 复制项目包模板
cp -R .agents/kit/project-pack.template .agents/my-app

# 2. 填 project.meta.yaml、PROJECT-CHECKLIST.md
# 3. 写根 AGENTS.md（可参考 kit/docs/architecture.md）
# 4. 从 kit 拷贝并定制 skills/agents/rules；跑 link_adapters
./scripts/ai-config/init_project_pack.sh my-app   # 若已有脚本

# 5. 从 kit/scripts/ai-gates 安装门禁到 scripts/ai-gates/
```

## 与 noah-app 的关系

- **noah-app** 是 kit 的 Flutter 交易 App **实例化**；skill 名带 `noah-` 前缀、rules 含资金/行情等领域规则。
- kit 内 skill 用中性名（`feature-pipeline`）；项目包可 fork 重命名或 extends 引用 kit 文档。
- 改 kit 不自动改 noah-app；项目包 `PROJECT-CHECKLIST.md` 记录与 kit 的差异与同步点。

## 版本

Kit 语义版本见 `kit/VERSION`（仅 kit 自身变更时 bump）。
