# Agent Harness Kit

**简体中文** | [English](README.en.md)

![Agent Harness Kit](docs/images/00-x-cover.jpg)

> **跨技术栈、可验证的 AI 编程驾驭工程套件（Harness Engineering Kit）**——把 AI 辅助研发从“玄学提示词（Prompt Vibes）”拉回**确定性软件工程**。
> 与具体业务及前后端语言完全解耦，无论你的仓库是 **Python（FastAPI / Django / Flask）**、**Go**、**Node.js / TypeScript（React / Vue / Next / Vite）**，还是 **Flutter**，都可以通过同一套机制完成规范沉淀、四端统一适配、确定性质量门禁与防劣化巡检。

📖 **深度技术解析**：[《Agent Harness Kit 深度解析：一键安装、按需加载、法庭裁决与防劣化飞轮》](docs/agent-harness-kit-guide.md)

---

## 这个仓库是干什么的？

`agent-harness-kit` 是一套直接装进你现有代码仓库的 **AI 编程工程治理与确定性约束底座（Agent Harness）**。

- **它不是什么**：它**不是**多 Agent 运行时编排框架（如 LangGraph / Dify / n8n），也不绑定任何特定大模型或业务代码。
- **它是什么**：它是面向 **Cursor、Claude Code、Codex、Antigravity** 等 AI 编程助手的「**研发护栏 + 单真源规则编译器 + 确定性质量门禁 + 防劣化自进化闭环**」，把团队的工程纪律、架构红线、历史踩坑经验与版本决策沉淀为**可执行、可校验、可跨仓复用**的代码资产。

## 为什么用它？

当团队把 AI 编程助手真正接入生产级仓库时，往往很快会撞上四个顽疾：

1. **多端配置各自漂移**：成员混用 Cursor / Claude Code / Codex / Antigravity，规则散落在 `.cursor/rules`、`.claude/`、`CLAUDE.md` 各个角落，改一处漏三处。
2. **提示词越堆越长，AI 越变越笨**：把所有规范一股脑塞进常驻上下文，Token 预算被迅速吃光，模型注意力被稀释，开始频繁忘规则、乱改代码。
3. **靠“让 AI 再检查一遍”守不住底线**：口头约束每次结果都不一样，既无法进 CI 确定性阻断违规合入，也无法做回归测试。
4. **规范只增不减，越用越腐烂**：同样的低级错误在 Code Review 里反复重演；过时的死规则没人清理，新改的 Skill 甚至让输出质量暗中倒退。

## 能带来什么收益？

| 维度 | 传统 AI 研发协作 | 接入 `agent-harness-kit` 后 |
| :--- | :--- | :--- |
| **冷启动接入** | 手工拼凑各端规则，耗时数天且难跨仓复用 | **5 分钟一键接入**：0.5 秒纯标准库 CLI 零 Token 铺底 + `kit-supplement` 按 Git 热点补齐业务规范 |
| **多端协同** | `.cursor/`、`.claude/` 各自手改，持续漂移 | **单真源驱动四端薄壳**：只维护 `.agents/<project-id>/`，脚本统一编译并由 CI 校验零漂移 |
| **上下文与 Token** | 全量常驻提示词，上下文膨胀、响应变慢 | **按需加载 + 体积硬红线**：路径触发 Rule + `≤ 4 KB` 薄壳 Skill + `token_budget_gate` 死守预算 |
| **质量与风控** | 依赖模型自觉，无法量化拦截、易误伤老代码 | **确定性“法庭裁决”**：静态正则仅扫 Diff `+` 行零误伤存量，只读 `Scout → Plan` 按 L0～L3 风险提前刹车 |
| **长期演进** | 踩过的坑反复犯，规则越堆越烂 | **只进不退的防劣化飞轮**：Review 高频问题经 `C → A` 沉淀为带 Benchmark 的门禁，配合 `patrol` 盲测回滚与死规则退役 |

---

## 核心工程理念

- **一键安装（两步分工）**：第 1 步纯标准库 CLI 约 **0.5 秒**零 Token 完成技术栈画像、通用骨架铺设与 Git 修复热点雷达；第 2 步由内置 `kit-supplement` Skill 引导 AI 精读热点源码，补齐真正贴合业务的 Rule / Skill / 静态门禁。
- **单真源驱动四端薄壳**：所有规范只维护在 `.agents/<project-id>/`，由脚本统一编译同步给 **Antigravity、Cursor、Claude Code、Codex**，彻底杜绝多端配置漂移。
- **按需加载与 Token 预算红线**：Track B Rule 默认 `on_demand` 按路径触发，Track C 薄壳 Skill 强制 `SKILL.md ≤ 4 KB`（细节拆入 `references/`），并由 `token_budget_gate.py` 硬卡上下文体积。
- **“法庭裁决”式确定性门禁**：A 层静态正则（仅扫 Diff `+` 行零误伤存量）+ B 层 Diff-aware CI + C 层 LLM 语义审查，配合只读 `Scout → Plan`（L0～L3 风险分级）在编码前刹车。
- **飞轮进化与防劣化棘轮**：通过 `C → A` 飞轮（`evolve_propose.py`）将反复出现的问题沉淀为带 Benchmark 的静态门禁；配合 `patrol` 周期巡检与四道防劣化硬棘轮（含盲测退步自动回滚、死规则 `demote` 退役），让研发规范只进不退。
- **Git 洋葱分层提交**：内置 `git-commit-pro` 规范，按依赖顺序由内向外分层提交并附真实验证证据。

---

## 仓库三层架构

接入业务仓库后的标准结构：

```text
<your-repo>/
├── AGENTS.md                   # 项目总控宪章与 SSOT 路由表（唯一索引入口）
├── CLAUDE.md                   # 薄壳入口（@AGENTS.md，脚本生成）
├── .agents/
│   ├── kit/                    # 1. 通用骨架层：跨仓库复用，独立升级
│   ├── <project-id>/           # 2. 项目包真源：rules / skills / agents / constitution / benchmarks / evolution
│   └── rules/, skills/         # 3. Antigravity 薄壳适配层（脚本编译，勿手改）
├── .cursor/                    # 3. Cursor 薄壳适配层（.mdc 规则与软链，勿手改）
├── .claude/                    # 3. Claude Code 薄壳适配层（勿手改）
└── scripts/ai-gates/, ai-config/
```

Kit 仓库自身的模块化结构（详见 [`kit.layout.json`](kit.layout.json)）：

```text
agent-harness-kit/
├── core/                       # 稳定基础协议：JSON Schema、跨工具契约与零依赖 Python CLI
├── extensions/                 # 可插拔扩展：patrol / sdlc-trace / evolution / benchmarks / metrics / review-orchestration / web-handoff / ui-parity(仅前端按需)
├── templates/                  # 多语言与预设包模板：generic / Python / TypeScript / Flutter / packs/{universal,frontend-ts}
├── skills/                     # 通用薄壳 Skill（feature-pipeline / bug-triage / qa-handoff / evolve-gates / git-commit-pro / arch-de-entropy / kit-* 等）
├── agents/ & schemas/          # 只读侦察（scout）与规划（planner）人设及 YAML 契约
└── docs/                       # 架构、审查三层、风险分级、版本记忆、有界进化与深度指南
```

---

## 5 分钟快速上手

### 1. 一键安装或增量更新到任意目标项目

```bash
# 从本 Kit 仓一键安装到目标项目（自动探测技术栈与推荐包）
./scripts/install_to_project.sh /path/to/your-project

# 安装全部通用 Skill 与按需扩展（如 patrol、web-handoff；ui-parity 仅前端场景启用）
./scripts/install_to_project.sh /path/to/your-project --skills all --ext patrol,web-handoff

# 已有项目安全增量更新（保留业务自定义规则、Skill 与宪法）
./scripts/install_to_project.sh /path/to/your-project --update
```

也可以通过 Git Submodule 引入 `.agents/kit`（详见 [`SUBMODULE.md`](SUBMODULE.md)）：

```bash
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

### 2. 三轨自动扫描与业务规范补全

```bash
# 扫描依赖漂移与 Git 高频 fix 热点（自动过滤 doc/.agents 噪声）
python3 .agents/kit/core/cli/supplement.py scan --root . --json

# A 轨：静态正则门禁候选 + Benchmark 用例（审阅后写入 constitution.rules.json 生效）
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track A --id no-ts-ignore \
  --desc "禁止新增 @ts-ignore" --pattern '@ts-ignore' --seed-line '// @ts-ignore' \
  --seed-file 'src/app.ts' --path-glob 'src/**/*.ts' --json

# B 轨：按需触发 Rule（自动写入 globs）
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track B --id guard-core-module \
  --desc "核心业务模块防复发约束" --globs 'src/core/**/*.ts' --json

# C 轨：薄壳 Skill（<= 4 KB + references + test-prompts）
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track C --id release-checklist \
  --desc "版本发布前验收闭环" --json

# 一键校验并同步 AGENTS.md、rule-tiers 与四端薄壳
python3 .agents/kit/core/cli/supplement.py apply --root . --json
```

> 💡 **最佳实践**：第 1 步 `bootstrap` 完成后，在你的 AI IDE 中直接触发内置 **`kit-supplement`** Skill，让 AI 顺着 `scan` 标出的高频 fix 热点精读业务源码，自动起草并填充业务专属 Rule / Skill 与门禁。

### 3. 运行确定性门禁与可插拔巡检

```bash
# 契约、Token 预算、四端适配器与增量质量门禁
python3 .agents/kit/core/cli/contract_gate.py --root . --json
python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
python3 .agents/kit/core/cli/check_adapters.py --root . --json
./.agents/kit/scripts/ai-gates/quality_gate.sh --skip-analyze --json
./.agents/kit/scripts/ai-gates/run_benchmarks.sh

# （可选）周期性巡检与防劣化棘轮（默认关闭，支持 github-actions / local-launchd / git-hook）
python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only
python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions
```

---

## 核心文档导航

| 文档 | 说明 |
| :--- | :--- |
| [docs/agent-harness-kit-guide.md](docs/agent-harness-kit-guide.md) | 跨技术栈深度解析文章（含手绘架构与流程配图） |
| [docs/architecture.md](docs/architecture.md) | 三层分离架构、职责边界与数据流 |
| [docs/kit-parts.md](docs/kit-parts.md) | Kit 各目录零件说明书 |
| [docs/review-layers.md](docs/review-layers.md) | 审查三层（A / B / C）与 `C → A` 强飞轮 |
| [docs/evolution.md](docs/evolution.md) | 有界自我进化与死规则退役机制 |
| [docs/version-memory.md](docs/version-memory.md) | 三层版本记忆、ADR 决策与按需切片召回 |
| [docs/portability.md](docs/portability.md) | 跨语言仓库迁移与可移植性约定 |
| [core/README.md](core/README.md) & [extensions/README.md](extensions/README.md) | 稳定协议边界与可插拔扩展说明 |

---

## 运行测试与版本

```bash
# 运行仓库全套单元测试（纯 Python 标准库，零外部依赖）
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

Kit 语义版本定义在 [`VERSION`](VERSION) 文件中，与目标项目包的 `project.meta.yaml` 联动校验。
