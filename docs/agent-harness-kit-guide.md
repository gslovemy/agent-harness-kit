# Agent Harness Kit 深度解析：一键安装、按需加载、法庭裁决与防劣化飞轮

![Agent Harness Kit 通用 AI 工程工具箱（手绘卡通铅笔画）](images/01-hero-toolkit.jpg)

> **核心定位**：`agent-harness-kit` 是一套**与具体业务、前后端技术栈完全解耦**的通用 AI 编程驾驭工程底座（Harness Engineering Kit）。无论你的仓库是 Python（FastAPI/Django/Flask）、Go、Node.js/TypeScript（React/Vue/Next/Vite），还是 Flutter 移动应用，它都能把 AI 辅助研发从“玄学提示词”拉回**确定性软件工程**的轨道。
>
> ⭐ **GitHub 开源仓库**：[https://github.com/gslovemy/agent-harness-kit](https://github.com/gslovemy/agent-harness-kit) —— 如果这套工程实践对你有启发，欢迎点个 **Star** 收藏支持，也欢迎提 Issue / PR 一起共建！

如果用五个关键词概括它的核心工程哲学，那就是：

- **一键安装**：自动探测项目技术栈与历史修复热点，5 分钟完成项目包初始化与四端适配。
- **按需加载**：用 `<= 4KB` 薄壳 Skill 与路径触发 Rule 严格控制上下文膨胀，守住 Token 预算红线。
- **法庭裁决**：用确定性脚本、契约校验与只读规划替代“模型口头承诺”，不合格直接红牌阻断。
- **飞轮进化**：把 LLM 审查反复揪出的问题通过 `C → A` 飞轮沉淀为静态正则规则，越用越稳。
- **防止劣化**：通过周期性巡检与四道防劣化硬棘轮，确保规则、Skill 与多端配置不会随迭代腐化。

---

## 一、这个仓库是干什么的？为什么用它？能带来什么收益？

### 1.1 这个仓库是干什么的？

`agent-harness-kit` 是一套可以直接装进任意业务仓库的 **AI 编程驾驭与工程治理套件（Agent Harness）**。

需要特别区分的是：**它不是另一个多 Agent 运行时编排框架**（如 LangGraph、Dify、n8n），也不是绑定某个具体业务的提示词合集。它的本质是给 **Cursor、Claude Code、Codex、Antigravity** 等 AI 编程助手套上一套**可验证、可演进的工程骨架**：把规范真源、四端适配器、Token 预算红线、确定性静态门禁、只读侦察规划以及防劣化巡检打包成零依赖工具链，让 AI 在确定性的轨道上写代码。

### 1.2 为什么需要用它？

当团队把 Cursor、Claude Code、Codex、Antigravity 等 AI 助手接入真实研发后，往往会遇到四个顽疾：

1. **多端配置各自漂移**：把规范写死在 `.cursor/rules` 或 `.claude/`，改一处漏三处，团队协同成本激增。
2. **业务事实与通用方法论混杂**：将接口地址、密钥路径、框架约定硬编码进通用模板，既无法跨仓复用，又存在配置泄露风险。
3. **没有“法庭裁决”机制**：把门禁寄托在“让 AI 再检查一遍”，每次结果都不一样，既无法进 CI，也无法做回归评测。
4. **上下文腐化与规则退化**：Rules 和 Skills 只增不减，Token 越吃越多，旧规则变成“死规则”，甚至新改的 Skill 反而让输出质量倒退。

### 1.3 引入后能带来什么收益？

| 收益维度 | 没有 Harness 之前的常见困境 | 引入 `agent-harness-kit` 后的实际收益 |
| :--- | :--- | :--- |
| **极速冷启动** | 每个新仓库从零手工拼规则，费时费力 | **5 分钟一键落地**：0.5 秒纯标准库 CLI 零 Token 铺底 + `kit-supplement` 沿 Git 修复热点精准补齐业务规范 |
| **多工具零漂移** | Cursor / Claude Code / Codex 配置各写各的 | **一份真源驱动四端**：团队只维护 `.agents/<project-id>/`，脚本编译同步并由 CI 拦截手改分裂 |
| **省 Token、稳注意力** | 常驻提示词越堆越胖，AI 健忘且费用高 | **严格按需加载**：路径触发 Rule + `≤ 4 KB` 薄壳 Skill + `token_budget_gate` 守住预算红线 |
| **确定性拦错零误伤** | 靠模型自觉审查，老代码报警满屏、新 Bug 照漏 | **增量“法庭裁决”**：A 层静态正则**只扫 Diff `+` 行**零误伤存量；编码前只读 `Scout → Plan` 按 L0～L3 风险提前刹车 |
| **越用越稳的复利** | 同类 Bug 在 Review 中反复出现，规则越堆越烂 | **防劣化自进化闭环**：Review 高频问题经 `C → A` 固化为带 Benchmark 的硬门禁，配合 `patrol` 盲测回滚与死规则 `demote` 退役 |

---

## 二、总体架构：三层分离与“单真源驱动四端薄壳”

![三层架构与四端薄壳适配器示意图（手绘卡通铅笔画）](images/02-three-layer-architecture.jpg)

在接入 `agent-harness-kit` 后，任意前后端仓库都会拆成清晰的**三层结构**：

| 层级 | 路径 | 职责边界 | 维护方式 |
| :--- | :--- | :--- | :--- |
| **1. 通用骨架层（Kit）** | `.agents/kit/` | 稳定协议、JSON Schema、标准库 Python CLI 与方法论，**不绑定任何业务与特定技术栈** | Git Submodule 或版本包独立升级，业务仓勿直接改动 |
| **2. 项目包层（唯一真源）** | `.agents/<project-id>/` | 本仓库唯一真源：`project.meta.yaml`、按需 `rules/`、薄壳 `skills/`、只读 `agents/`、`constitution.rules.json` | **团队日常唯一维护层**，随业务仓入库 |
| **3. 工具薄壳层（Adapters）** | `.cursor/`、`.claude/`、`CLAUDE.md` 等 | 供各 AI IDE / CLI 读取的软链或编译产物 | **严禁手改**，全部由脚本编译生成 |

同时，仓库根目录的 `AGENTS.md` 作为“总宪章索引”，只放技术栈表、通用纪律、术语路由、Rule/Skill 索引与本地密钥路径约定（只写路径，绝不存放明文密钥）。

在 Kit 仓库自身内部，同样将 **稳定协议（`core/`）**、**可插拔扩展（`extensions/`）** 与 **多语言模板（`templates/`）** 严格隔离，避免可选能力倒灌污染核心层。

---

## 三、核心模块拆解

为了便于工程团队按需落地，我们将 Kit 的核心能力拆分为以下独立模块逐一解析。

### 模块 1：一键安装与技术栈自适应画像（`install_to_project.sh` + `bootstrap.py`）

传统规范框架最大的阻力在于“冷启动配置太重”。`agent-harness-kit` 通过**两步式一键安装**消除了手工配置成本：

1. **骨架接入（`install_to_project.sh`）**：一键把 Kit 引入目标业务仓库，并建立标准 `.agents/` 目录骨架。
2. **自动画像初始化（`core/cli/bootstrap.py`）**：仅依赖 Python 标准库自动扫描仓库特征：
   - **Python 后端/服务**：自动探测 `pyproject.toml`、`requirements.txt`、`uv`、`python3`、FastAPI / Django / Flask、pytest、ruff。
   - **Go 服务**：探测 `go.mod` 与 Go 工具链。
   - **Node.js / TypeScript（前后端通用）**：探测 `package.json`、包管理器（`pnpm` / `yarn` / `npm`），以及 React、Vue、Next.js、Vite、Three.js、Vitest、Jest、Tailwind CSS、Zustand、Playwright 等。
   - **移动端与通用兜底**：探测 `pubspec.yaml`（Flutter）；若未命中特定框架，自动回退至 `templates/generic` 与 `templates/packs/universal`。
   - **Git 历史热点扫描**：分析仓库历史修复（fix）高频目录，辅助识别最需要补充规范的脆弱模块。
3. **两步分工：0.5 秒确定性铺底 + `kit-supplement` 精读补业务**：
   - **第 1 步（纯确定性 CLI，约 0.5 秒）**：`bootstrap.py` 与 `supplement.py scan` 不消耗任何 LLM Token，仅扫描元数据与 Git 修复频次，秒级完成通用规范底座、四端薄壳与“热点缺口雷达”的铺设；
   - **第 2 步（AI 按需精读源码）**：借助自动安装的 `kit-supplement` Skill，AI 顺着 `scan` 标出的高频 fix 热点与新依赖去精读业务代码和历史 Diff，再通过 `supplement.py scaffold --track <A|B|C>` 补齐真正贴合业务的规则、Skill 与静态门禁，最后用 `apply` 一键校验同步。

此外，配套的 `core/cli/doctor.py`、`core/cli/upgrade.py` 与 `core/cli/migrate.py` 支持一键环境体检、`--dry-run` 演练升级，以及迁移失败时基于 `.kit-migrations/<timestamp>/` 的 `--rollback` 一键回滚。

---

### 模块 2：单真源与四端薄壳编译（`adapter_compile.py` + `check_adapters.py`）

团队成员可以使用不同的 AI 编程工具，但规范必须只有一份真源：

- **统一编译映射（`core/cli/adapter_compile.py` / `scripts/ai-config/link_adapters.sh`）**：将 `.agents/<project-id>/` 的规则、技能与人设，统一编译/软链给 **Antigravity、Cursor、Claude Code、Codex** 四大运行时。
- **零漂移校验（`core/cli/check_adapters.py` + `core/cli/contract_gate.py`）**：在本地或 CI 最早阶段校验 `project.meta.yaml` 契约、Kit 版本号一致性以及四端薄壳是否与真源同步，防止有人手改 `.cursor/` 或 `.claude/` 导致配置分裂。

---

### 模块 3：按需加载与 Token 预算控制（Track B/C + `token_budget_gate.py`）

把所有规范一股脑塞进常驻提示词，是 AI 助手变笨、响应变慢的头号元凶。Kit 通过**三轨分级加载**与**体积硬红线**实现严格的“按需加载”：

- **Track B：按需触发 Rule（`.agents/<id>/rules/<slug>.md`）**：数据库迁移约定、鉴权中间件规范、特定目录重构纪律等领域细则，仅在命中对应文件路径或上下文时按需加载，绝不常驻污染全局上下文。
- **Track C：薄壳 Skill（`.agents/<id>/skills/<name>/SKILL.md`）**：标准化作业流程（SOP）强制主入口文件 **≤ 4 KB**；冗长的参考资料、示例脚本拆入同目录 `references/`，需要时再读取，并配套 `test-prompts/` 做触发验证。
- **Token 预算门禁（`core/cli/token_budget_gate.py`）**：自动检查 `AGENTS.md`、常驻 `always_on` Rules、路由表单一真源（SSOT）以及 Skill 入口体积与死链情况，从机制上锁死上下文膨胀。

---

### 模块 4：“法庭裁决”式的确定性审查三层（A / B / C 三层门禁 + 只读隔离）

![三轨治理与确定性门禁流水线（手绘卡通铅笔画）](images/03-three-track-gates.jpg)

`agent-harness-kit` 坚信一个原则：**LLM 不替代可静态判定的规则，一切可裁决的规范必须交给确定性程序“当庭宣判”**。

#### 4.1 审查三层（`docs/review-layers.md`）

| 审查层 | 名称 | 执行者 | 裁决范围与特点 |
| :--- | :--- | :--- | :--- |
| **A 层** | 静态确定性裁决 | `constitution_scan`（正则引擎） | **只扫描 Git Diff 的新增（`+`）行**，对 `constitution.rules.json` 中的红线零误伤存量代码、确定性红牌阻断 |
| **B 层** | Diff-aware CI 门禁 | `scripts/ai-gates/quality_gate.sh` + PR Workflow | 串联 A 层扫描与项目自定义语言级静态检查/测试（`analyze_cmd`），支持 `--staged`、`--base` 与 `--json` 结构化裁决结果 |
| **C 层** | LLM 语义审查 | 人工 / Review Agent | 仅负责无法静态化的部分：架构一致性、组件/服务复用、业务逻辑漏洞与 P0/P1 风险（A 层已覆盖项 C 层直接跳过） |

#### 4.2 编码前的“只读刹车”：`Scout → Plan → Code → Gate → Review`

为了让裁决前置，Kit 在 `agents/` 与 `schemas/` 中将侦察与规划拆为两个**只读且输出结构化 YAML** 的子角色，把“找上下文、做规划”与“改代码”彻底隔离：

- **`scout`（只读侦察）**：负责定位代码范本（`exemplar`）和影响面（`impact_surface`），产出 `scout-brief.schema.yaml`，**禁止写代码、禁止拍板方案**。
- **`planner`（只读规划）**：将任务拆解为不超过 5 张的任务卡片（`task_cards`），并按 **L0～L3 风险分级**评估影响——涉及鉴权、资金、核心数据变更等高风险档位（L2/L3）时，必须触发 `needs_user_confirm` 等待人类确认，绝不越权开写。

---

### 模块 5：AI 召回、科学决策与过时淘汰机制

AI 写代码跑偏，往往不是因为模型不够聪明，而是**“该想起的历史没召回、做决策没有边界、过时的旧结论没人清理”**。Kit 为此建立了一套完整的信息新陈代谢机制：

#### 5.1 如何提高精准召回（按需切片，拒绝全量灌水）
- **结构化索引切片召回（`context_index --slice`）**：依托**变更级（`spec/plan`）+ 版本级（`releases/*.json`）+ 决策级（`ADR`）**三层版本记忆，`scout` 在动手前通过 `--slice` 按模块或需求号（`req_id`）精准拉取相关历史切片，既不靠全量扫描浪费 Token，也不遗漏关键上下文。
- **路由表 + 按需触发（`routing.md` + Track B/C）**：通过 `routing.md` 先做专科分流命中专有流程，再结合路径触发的 Rule 与 `<= 4KB` 薄壳 Skill，显著提高垂直领域规范的召回命中率。
- **派生产物自动重算**：`context_index` 与 `release_manifest` 均被视为“编译产物”，在 `pre-commit` / `pre-push` 钩子自动重算（`--freshness` 检测过期），无需人工手工同步，确保 AI 每次召回的都是最新事实。

#### 5.2 AI 如何做决策（先收敛空间，再分级拍板）
- **决策空间收敛**：`scout` 只缩小决策空间并给出规范范本，`planner` 基于契约拆解任务并评估 L0～L3 风险等级，确保高危变更必须经过人类开发者确认。
- **决策级记忆（`doc/decisions/ADR-NNN.md`）**：AI 重建上下文时最缺的不是“改了什么”（diff 里都有），而是**“当初为什么这么定、否决过什么方案”**。把不可逆的技术选型沉淀为可被 `req_id` 引用的 ADR，能有效防止 AI 在新会话里反复推翻旧结论、重造被否决的轮子。

#### 5.3 如何删除与淘汰过时决策 / 死规则
- **过时代码范本标记（`deprecated: true` + `replace_with`）**：在 `scout` 阶段对历史遗留实现显式标记废弃并指明替代范本，彻底杜绝 AI 把过时模块当成模仿对象。
- **过时决策替代链（`superseded by`）**：ADR 不随意篡改历史；只有当原有决策被新方案正式推翻时，才新增 ADR 并标记旧记录为 `superseded by`，让新旧决策交接清晰可查。
- **死规则优雅退役（`evolve_propose.py demote`）**：结合 `patrol` 巡检与门禁统计，对长期未命中、高误报或随架构演进已失效的规则执行 `demote` 降级与清理，避免过时规则变成上下文垃圾或误拦正常研发。

---

### 模块 6：飞轮进化——从 LLM 发现到静态红线（`C → A` 强飞轮 + `evolve_propose.py`）

![法庭裁决、飞轮进化与防劣化棘轮示意图（手绘卡通铅笔画）](images/04-flywheel-patrol.jpg)

如果 C 层（LLM 或人工 Review）每次都在重复提醒同一个低级错误，说明工程体系缺少一条把“经验”固化为“铁律”的飞轮。Kit 通过 **`C → A` 强飞轮**与**有界自我进化（`docs/evolution.md`）**闭环这一过程：

1. **观察与汇总（`evolve_propose.py summarize`）**：`quality_gate` 每次运行记录 `evolution/last-scan.json`，失败日志归档至 `evolution/journal/`，定期汇总高频命中的规则与候选问题。
2. **脚手架与回归验证（`evolve_propose.py scaffold` + `run_benchmarks.sh`）**：为候选规则自动生成假 Diff 测试用例（`seed.diff` + `expect.json`），在 Benchmark 集上验证“新规则真的会报错、旧规则没有被破坏”。
3. **三轨补全落盘（`core/cli/supplement.py`）**：通过 `scan` / `scaffold` / `validate` / `apply` 流程，将成熟经验按属性分别落入 **Track A（静态门禁）**、**Track B（按需 Rule）** 或 **Track C（薄壳 Skill）**。
4. **有界红线（必须人确认）**：**禁止 Agent 私自修改 `AGENTS.md` 或 `constitution.rules.json`**。是否误伤邻页/测试夹具、是否用 `path_globs` 收窄作用域，必须由人类工程师最终拍板；一次性笔误或纯架构品味**不进 A 层**。

---

### 模块 7：防止劣化——Patrol 周期巡检与四道防劣化硬棘轮（`extensions/patrol/`）

很多工程规范仓库“上线即巅峰，三个月后腐烂”。Kit 提供了完全可插拔、默认零副作用的 **`patrol` 巡检与防劣化自升级扩展**，用机械棘轮锁死质量下限：

#### 6.1 五项周期性体检
1. Kit 上游版本是否漂移；
2. Token 体积、SSOT 路由表与文档链接是否退化/出现死链；
3. 四端薄壳适配器是否漂移；
4. 仓库新增依赖与高频 `fix` 目录是否存在规则缺口；
5. 长期未命中的“死规则”降级（`demote`）与问题复发趋势（`measure`）。

#### 6.2 四道防劣化硬棘轮（只许变好，不许倒退）
- **棘轮 1**：`token_budget_gate`（守住 Skill ≤ 4 KB、`always_on` 红线、路由表 SSOT、无死链）。
- **棘轮 2**：`contract_gate` + `check_adapters` + `benchmarks` 全量回归通过。
- **棘轮 3（盲测裁判）**：`evaluators/darwin_adapter.py` 对变更后的 Skill 进行确定性 `structural` 或外部 `darwin` 盲测评分，**一旦发现质量退步，自动回滚**。
- **棘轮 4**：后验复发率追踪（`evolve_propose measure`），验证新规则是否真的降低了同类故障复发率。

#### 6.3 三级执行策略与四种可插拔驱动
- **三级策略**：**L1** 机械修复自动执行；**L2** 拉起隔离分支/PR 有界升级；**L3** 涉及宪法底线仅告警不自动修改。
- **四种驱动**：支持手动触发（`patrol.py run --root .`）、`github-actions`、`git-hook`（`post-merge` 计数钩子），以及本机 `local-launchd`（在独立 `git worktree` 中隔离执行，绝不干扰开发者当前工作区）。

---

### 模块 8：Git 洋葱分层与规范提交（`git-commit-pro`）

代码写得再好，如果把十几个层级混成一个大 Commit，或提交了临时文件与未经验证的改动，后续 Review、回滚和版本记忆追溯都会瘫痪。Kit 内置了语言无关的 `git-commit-pro` 规范：

#### 8.1 提交前四项必检门禁
1. **变更盘点**：执行 `git status --short` 与 `git diff --stat`，严防临时文件、日志、构建产物或 `.env` / 密钥误入库；
2. **残留物扫描**：清除调试日志、占位测试数据与无关大文件；
3. **验证门禁**：确认项目对应的单测、静态分析/类型检查与构建命令真实跑通，并把结果写入提交正文；
4. **安全红线**：未经用户明确确认，严禁执行 `git push --force`、`git reset --hard` 或越权自动提交。

#### 8.2 洋葱分层提交原则（由内向外独立提交）
严禁将不同架构层级混入单个大 Commit，必须按依赖顺序**由内向外**逐层拆分，保证任意 Commit 节点检出后都能独立通过验证：
1. **最内层**：数据模型 / 类型定义 / Schema / 核心纯逻辑；
2. **中层**：可复用组件 / 服务适配 / 基础工具与脚本；
3. **外层**：页面组装 / 接口路由 / 样式与入口接线；
4. **验证层**：单元测试、契约测试、基准回归报告与验收证据；
5. **最外层**：`.agents/` 规范、Skill 与工程文档。

#### 8.3 Commit Message 规范（版本记忆的源头真相）
- **标题行**：`<type>(<scope>): <50字以内简体中文动词短语>`（常用 `feat` / `fix` / `refactor` / `docs` / `test` / `chore`；启用追溯链的项目可附 `[T-卡号]` 或 `R-需求号`），严禁 `"update"` / `"wip"` / `"fix bug"` 等模糊描述。
- **正文结构**：按模块简述核心改动、规范沉淀与真实验证命令结果。规范的 Commit 是 `release_manifest.py` 等派生版本记忆的源头真相。

---

### 模块 9：高保真工程实践扩展生态（通用接力 vs 前端专属）

除了通用核心之外，Kit 的 `extensions/` 目录还沉淀了两套源自高保真工程实践的扩展套件，团队可根据项目类型按需启用：

#### 9.1 本地 ↔ 网页大模型混合接力（`extensions/web-handoff/`，前后端通用）
当需要批量生成首版模块或集中修复大量缺陷，又想大幅节省本地 IDE API Token 时，可以使用这条混合接力流水线：
- **上下文打包（`pack-for-web.mjs`）**：通过 `--scope` / `--src` / `--doc` / `--allow` / `--check-cmd` 参数，一键把需求规格、相关源码与差异摘要打包给网页端大模型。
- **护栏校验与一键落盘（`apply-handoff.mjs`）**：从剪贴板或文件解析 `=== FILE: ... ===` 多文件输出块，**严格经过 `--allow` 路径白名单与敏感路径护栏校验**后自动写入本地仓库，并立刻执行 `--check-cmd` 完成编译/测试验收。

#### 9.2 高压缩省 Token 视觉审计与双轨对拍（`extensions/ui-parity/`，⚠️ 仅限前端按需启用）
> **适用边界说明**：`ui-parity` 扩展**仅适用于前端及高保真视觉还原场景**（如 Web UI、Canvas、Three.js 3D LookDev 与双语界面验收），后端或纯 CLI/库项目无需也不应启用此扩展。

在前端视觉还原场景中，传统做法直接把全量 DOM 样式和高清截图喂给模型，Token 消耗极高。该扩展提供了一整套工程化降本与自动化验收脚本：
- **结构化样式压缩（`compact-styles.mjs`）**：将动辄数万行的样式审计 JSON 压缩 **95%+** 后再交由模型分析，并支持生成 CSS 骨架。
- **三联拼图降本看图（`make-contact-sheet.mjs`）**：自动合成 `orig | exact | diff` 三联对比拼图，减少 **85%+** 的多模态看图 Token。
- **双轨差分与根因聚类**：`diff-styles.mjs` 对机器样式做全量对拍并输出高频根因聚类（`topRootCauses`）；`diff-pixels.mjs` 执行 DOM + 3D Canvas 双轨像素差分（支持 `--strict-3d` 与 `--scenes`）；`i18n-audit.mjs` 静态扫描源码中的硬编码文本；`browser-snippets.mjs` 与 `capture-template.mjs` 提供冻结动画、光学/动效探针与复拍模板。

---

## 四、5 分钟一键接入与常用命令速览

无论你是 Go / Python 后端工程师，还是 TypeScript / Flutter 开发者，都可以用同一套命令快速启动：

```bash
# 1. 一键安装骨架并初始化当前项目（自动探测技术栈与修复热点）
./scripts/install_to_project.sh /path/to/your-project
cd /path/to/your-project
python3 .agents/kit/core/cli/bootstrap.py --root .

# 2. 检查按需加载、Token 预算、四端适配器与契约完整性
python3 .agents/kit/core/cli/contract_gate.py --root .
python3 .agents/kit/core/cli/token_budget_gate.py --root .
python3 .agents/kit/core/cli/check_adapters.py --root .

# 3. 扫描并补全三轨规范缺口（Track A 门禁 / Track B 按需 Rule / Track C 薄壳 Skill）
python3 .agents/kit/core/cli/supplement.py scan --root .

# 4. 执行“法庭裁决”：增量质量门禁与健康体检
./scripts/ai-gates/quality_gate.sh --staged
./scripts/ai-config/kit_doctor.sh --json

# 5. （可选）运行 Patrol 周期巡检与 C→A 进化汇总
python3 .agents/kit/extensions/patrol/patrol.py run --root .
python3 scripts/ai-gates/evolve_propose.py summarize
```

---

## 五、结语

`agent-harness-kit` 的本质，是用**工程制度**代替**个人记忆与模型运气**：

- 用**一键安装**降低团队落地门槛，且彻底不限前后端技术栈；
- 用**按需加载**与 **≤ 4KB 薄壳 Skill** 保持模型头脑清醒；
- 用**法庭裁决**（A/B/C 三层门禁 + 只读 Scout/Plan）在错误合入前亮出红牌；
- 用**飞轮进化**与 **Patrol 防劣化硬棘轮**，让整个研发体系在每一次迭代中只进不退。

---

### ⭐ 获取项目 & 欢迎 Star

- **GitHub 仓库**：[https://github.com/gslovemy/agent-harness-kit](https://github.com/gslovemy/agent-harness-kit)
- 如果这篇文章或这套 AI 编程驾驭工程底座对你的团队有帮助，**欢迎顺手点一个 Star ⭐** 支持开源持续迭代；也欢迎在 GitHub Issue / Discussions 中分享你在 Cursor、Claude Code、Codex 或 Antigravity 落地中的真实场景与建议！
