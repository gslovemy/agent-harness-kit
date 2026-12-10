# Agent Workflow Kit（通用骨架）

与业务无关的可复用 AI 工程化骨架。任意项目：**复制 kit → 新建项目包 → 按清单补全**。人读总览见仓库 [doc/ai-engineering-quickstart.md](../../doc/ai-engineering-quickstart.md)。

## 三层结构

```text
.agents/
├── kit/                      ← 本目录：通用，跨项目/version 独立演进
├── <project-id>/             ← 项目包：规则 / skill / agent / 密钥占位（如 noah-app）
└── README.md                 ← 命名空间说明

仓库根/
├── AGENTS.md                 ← 项目宪法（每个仓库一份）
├── scripts/ai-gates/         ← 从 kit 安装；analyze_cmd 在项目包 meta
└── scripts/ai-config/        ← 薄壳；resolve_pack.py 是 shim
```

| 层 | 路径 | 谁维护 | 迁移 |
|----|------|--------|------|
| **Kit** | `.agents/kit/` | 平台 / 多项目共用 | submodule 或 periodic copy |
| **项目包** | `.agents/<project-id>/` | 单仓库团队 | `export_ai_config.sh` 整包 |
| **工具薄壳** | `.cursor/` `.claude/` `CLAUDE.md` | 脚本生成，禁止手改 | `link_adapters.sh` |

Cursor / Claude Code / Codex 均读 **根 `AGENTS.md` + 项目包**；kit 供对照与新建项目，不直接链到工具目录。

## Kit 功能目录

Kit 按稳定性和可选性拆成三层：

```text
kit/
├── core/                 稳定基础协议
│   ├── project.meta schema
│   ├── gate CLI
│   ├── pack resolver
│   └── adapter contract
├── extensions/           可选能力
│   ├── sdlc-trace
│   ├── evolution
│   ├── benchmarks
│   ├── metrics
│   └── review-orchestration
└── templates/            新项目模板
    ├── Flutter
    ├── TypeScript
    ├── Python
    └── generic
```

功能目录的机器可读定义见 [`kit.layout.json`](kit.layout.json)。旧的 `scripts/`、`benchmarks/` 等路径暂时保留为兼容来源；`project-pack.template/` 是指向 `templates/generic/` 的兼容软链接。

## 兼容目录

| 路径 | 内容 |
|------|------|
| `core/` | 稳定协议、契约和 CLI |
| `extensions/` | 可选能力的边界与来源 |
| `templates/` | Flutter / TypeScript / Python / generic 新项目模板 |
| `docs/` | 方法论：零件说明书 kit-parts、Review 三层、risk_tier、进化、架构 |
| `schemas/` | ScoutBrief / PlanSpec YAML 契约 |
| `skills/` | 通用 skill 骨架（`feature-pipeline` / `bug-triage` / `qa-handoff` / `evolve-gates` / `git-commit-pro` / `arch-de-entropy` / `ui-parity` / `web-handoff` / `kit-*`） |
| `agents/` | 通用 subagent（scout / planner） |
| `hooks/` | 可参数化 hook 模板 |
| `constitution.rules.json.example` | 门禁规则 JSON 模板（项目包拷贝为 `constitution.rules.json`） |
| `benchmarks/` | mini-benchmark 说明 |
| `SUBMODULE.md` | submodule / tarball 接入 |
| `scripts/ai-gates/` | constitution_scan 安装说明 |
| `project-pack.template/` | **指向 `templates/generic/` 的兼容软链接** |

## 导出 / Submodule

独立仓：https://github.com/gslovemy/agent-workflow-kit

```bash
./scripts/ai-config/export_kit.sh          # tarball → 其它仓库
git submodule add git@github.com:gslovemy/agent-workflow-kit.git .agents/kit
# 详见 SUBMODULE.md
```

## 新项目（v0.5 一键生成 & 跨项目同步）

```bash
# 0. 从本 Kit 仓一键安装或增量同步到任意其他仓库（推荐入口）
./scripts/install_to_project.sh /path/to/my-app
./scripts/install_to_project.sh /path/to/my-app --skills all --ext patrol,ui-parity,web-handoff
./scripts/install_to_project.sh /path/to/old-app --update --skills git-commit-pro,arch-de-entropy

# 1. 目标仓内：一键探测仓库画像、生成项目包 + AGENTS.md + 四端薄壳（Antigravity/Cursor/Claude/Codex）并过门禁自检
python3 .agents/kit/core/cli/bootstrap.py --root . --auto

# 2. 一键扫描规范缺口、按 A(静态正则)/B(按需Rule)/C(薄壳Skill) 三轨补充并同步四端薄壳
python3 .agents/kit/core/cli/supplement.py scan --root .
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track C --id my-skill --desc "..."
python3 .agents/kit/core/cli/supplement.py apply --root .

# 3. 可插拔周期性巡检与防劣化自升级（默认关闭，不依赖 Antigravity 定时任务，按需启停）
python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only
python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions   # 或 local-launchd / git-hook
python3 .agents/kit/extensions/patrol/patrol.py disable --root . --driver github-actions
```

传统分步方式同样保持兼容（详见 [docs/portability.md](docs/portability.md)）。

## 与 noah-app 的关系

- **noah-app** 是 kit 的 Flutter 交易 App **实例化**；skill 名带 `noah-` 前缀、rules 含资金/行情等领域规则。
- kit 内 skill 用中性名（`feature-pipeline`）；项目包可 fork 重命名或 extends 引用 kit 文档。
- 改 kit 不自动改 noah-app；项目包 `PROJECT-CHECKLIST.md` 记录与 kit 的差异与同步点。
- 平台化接口、自动迁移、兼容矩阵和按需上下文入口见仓库 [doc/kit-platform.md](../../doc/kit-platform.md)。

## 版本

Kit 语义版本见 `kit/VERSION`（仅 kit 自身变更时 bump）。
