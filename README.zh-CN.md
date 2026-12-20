# Agent Harness Kit

[English](README.md) | **简体中文**

[![CI](https://github.com/gslovemy/agent-harness-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/gslovemy/agent-harness-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![零外部依赖](https://img.shields.io/badge/Python%203-纯标准库%20(0%20依赖)-green.svg)](core/README.md)
[![Version](https://img.shields.io/badge/version-v0.5.0-informational.svg)](VERSION)

**让 Cursor、Claude Code、Codex 与 Antigravity 共享单一规则真源——配套仅扫新增 Diff 的确定性 CI 门禁与硬性上下文体积预算。纯 Python 3 标准库，零外部依赖。**

```text
  .agents/<project>/  （单一真源：规则、Skill、静态正则门禁）
          │
          ├── 编译与软链 ──► AGENTS.md + CLAUDE.md + .cursor/rules/*.mdc + .agents/rules/*.md + .claude/skills
          └── CI 确定性门禁 ──► 仅扫新增 + 行正则棘轮 + Token 体积预算门禁 + 四端配置漂移校验
```

---

## 5 秒看懂真实拦截效果（无需安装）

传统全量静态扫描一接进老仓库就会报出成百上千条历史噪音；`constitution_scan.py` **只扫描 Diff 中新增的 `+` 行**。以本仓自带示例 [`benchmarks/cases/02-demo-ratchet-context/seed.diff`](benchmarks/cases/02-demo-ratchet-context/seed.diff) 为例：

```diff
--- a/src/checkout.ts
+++ b/src/checkout.ts
@@ -10,3 +10,4 @@ export function submitOrder(orderId: string) {
   console.log("legacy debug log — untouched by this PR");
   const receipt = charge(orderId);
+  console.log("new debug leak added by AI:", receipt);
   return receipt;
 }
```

在仓库根目录直接运行（零安装、零外部依赖）：

```bash
python3 scripts/ai-gates/constitution_scan.py \
  --rules constitution.rules.json.example \
  --diff-file benchmarks/cases/02-demo-ratchet-context/seed.diff
```

实测输出（约 `30 ms`，退出码 `1`）：

```text
[constitution_scan] FAIL — new violations (1), rules=constitution.rules.json.example:
  - example-no-console  src/checkout.ts:12  console.log("new debug leak added by AI:", receipt);

Fix the lines, or add // constitution-allow: <reason> on the same line if intentional.
Ratchet: legacy violations outside this diff are ignored.
```

第 10 行的存量历史代码零误伤放行，第 12 行 AI 新引入的违规被确定性拦截，并直接给出行内豁免语法。

---

## 10 秒零风险只读试用（零文件写入）

在不向你的仓库创建或修改**任何文件**的前提下，直接探测技术栈、包管理器、Git 修复热点以及预计写入路径：

```bash
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo --dry-run
rm -rf /tmp/ahk
```

---

## 实测 Before vs. After 对比数据

以下指标均在示例 TypeScript + React + Vite 仓库上通过本仓纯标准库 CLI 实测得出：

| 指标 | 传统大杂烩 / 手工维护 | 接入 `agent-harness-kit` 后 | 实测结果 |
| :--- | :--- | :--- | :--- |
| **常驻上下文体积** | 把所有规则、Skill 与参考文档堆进常驻提示词（`44.1 KB`） | 轻量 `AGENTS.md` 索引（`4.6 KB`）+ 1 条常驻底线规则（`0.8 KB`），由 `token_budget_gate.py` 硬卡上限 | **常驻仅 `5.4 KB`（减少 ~88%）** |
| **多 IDE 配置漂移检出** | `.cursor/rules`、`CLAUDE.md`、`AGENTS.md` 各自手改 | 仅维护 `.agents/<id>/`，由 `check_adapters.py` 确定性校验 | **`~40 ms` 捕获手工篡改**（退出码 `1`，`adapter_compile.py` 一键修复） |
| **老仓库存量代码误报** | 全量扫描被历史债刷屏，团队被迫关闭门禁 | `constitution_scan.py` Diff `+` 行棘轮 | **存量代码 `0` 误报**（仅新增 `+` 行触发阻断） |
| **冷启动画像与预览** | 人工整理各端规则耗时数小时 | `install_to_project.sh <repo> --dry-run` | **`~50 ms`，`0` LLM Token，`0` 文件写入** |

<details>
<summary>本地验证门禁与统计口径说明</summary>

*体积统计口径*：在示例 TypeScript + React + Vite 仓库执行 `install_to_project.sh` 后，全量 rules + skills + references 合计 `44,064 B`（`44.1 KB`）；常驻加载仅包含 `AGENTS.md`（`4,587 B`）+ 1 条 `always` 底线规则 `factuality-and-baseline.md`（`815 B`），合计 `5,402 B`（`5.4 KB`，减少约 `88%`）。

```bash
# 1. Diff 棘轮实测（仅拦截第 12 行新增违规，第 10 行历史代码放行）
python3 scripts/ai-gates/constitution_scan.py \
  --rules constitution.rules.json.example \
  --diff-file benchmarks/cases/02-demo-ratchet-context/seed.diff

# 2. 校验内置 11 个 Skill 体积预算（全部 <= 4 KB）与文档链接完整性
python3 core/cli/token_budget_gate.py --root . --kit-self --json

# 3. 运行全套纯标准库单元测试（200+ 用例）
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

</details>

---

## 10 秒竞品定位对比

| 项目 | 核心定位 | 多端同步（Cursor / Claude / Codex / Antigravity） | 上下文体积硬门禁（CI） | Diff 级自定义正则阻断 | 只读预览与安全卸载 | 运行时依赖 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`agent-harness-kit`** | 仓库级规则编译器 + 确定性 CI 门禁 | ✅ 自动编译 + 漂移检测 | ✅ 字节级硬上限 | ✅ `+` 行棘轮 + Benchmark | ✅ `--dry-run` 与 `--uninstall` | **无（Python 3 标准库）** |
| **手写 `AGENTS.md`** | 跨工具 Markdown 规范约定 | 需手工同步 `.cursor` / `CLAUDE.md` | ❌ | ❌ | 无 | 无 |
| **`awesome-cursorrules`** | 社区精选提示词规则合集 | 偏 Cursor 单端 | ❌ | ❌ | 无 | 无 |
| **`superpowers`** | 结构化 Agent 工作流与 TDD 技能包 | 偏 Skill / Prompt 习惯 | ❌ | ❌ | 插件/手动 | Agent 运行时 |
| **`spec-kit`** | 规格驱动（Spec-Driven）研发脚手架 | 模板生成 | ❌ | ❌ | CLI 脚手架 | Python/CLI |

> **互补而非替代**：`agent-harness-kit` 专注于把团队的 `AGENTS.md` 编译同步到四端并用 CI 守住底线，可以与 `superpowers`、`spec-kit` 无缝搭配使用。

### 什么情况不需要使用 `agent-harness-kit`？

- 你在写一次性小脚本或单人原型，一个手写 `AGENTS.md` 就足够。
- 整个团队只用单一 IDE，不存在多端规则漂移或上下文膨胀痛点。
- 你只需要语法/AST 级静态检查（请直接用 Ruff、ESLint、Biome 或 `golangci-lint`；`constitution_scan.py` 用于轻量级团队架构红线正则规则）。

---

## 快速上手：安装、验收与安全卸载

### 1. 一键安装（直接拷贝或 Git Submodule）

```bash
# 方式 A：一键安装（自动识别 TypeScript / Python / Go / Flutter）
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo
rm -rf /tmp/ahk

# 方式 B：作为 Git Submodule 接入（完整指南见 SUBMODULE.md）
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

### 2. 运行确定性门禁（本地或 CI）

```bash
python3 .agents/kit/core/cli/contract_gate.py --root . --json
python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
python3 .agents/kit/core/cli/check_adapters.py --root . --json
./.agents/kit/scripts/ai-gates/quality_gate.sh --skip-analyze --json
./.agents/kit/scripts/ai-gates/run_benchmarks.sh
```

### 3. 安全增量更新与可逆卸载

在已接入仓库根目录直接通过 `.agents/kit/` 执行（或从本地克隆的 `agent-harness-kit` 目录执行）：

```bash
# 安全增量更新（保留业务自定义规则、Skill 与宪法）
.agents/kit/scripts/install_to_project.sh . --update

# 预览卸载将触碰的精确路径（零删除、零修改）
.agents/kit/scripts/install_to_project.sh . --uninstall --dry-run

# 安全卸载 Kit 托管薄壳、脚本与 .agents/kit（默认完整保留 .agents/<id>/、AGENTS.md 与用户自定义文件）
.agents/kit/scripts/install_to_project.sh . --uninstall

# 彻底清理：额外移除 .agents/<id>/ 并仅剥离 AGENTS.md 中的 Kit 路由表区块（绝不误删用户手写规则与自研脚本）
.agents/kit/scripts/install_to_project.sh . --uninstall --purge-pack
```

> **卸载安全红线**：严禁对共享目录（`scripts/ai-gates/`、`.cursor/rules/`、`.github/workflows/`）执行整目录 `rm -rf`；绝不误删用户手写规则、自定义 `CLAUDE.md` 与 `CODEOWNERS`；遇到 `git submodule` 形态的 `.agents/kit` 不强行删除而输出标准 `git submodule deinit` 命令；且拒绝在独立 Kit 源仓自身运行卸载。

---

## 仓库目录结构

全仓 10 个顶层目录按职责分为三组（机器可读分层清单见 [`kit.layout.json`](kit.layout.json)）：

```text
agent-harness-kit/
├── core/            # 稳定平台层：JSON Schema（core/schemas/）、契约文档与零依赖 Python CLI
├── extensions/      # 可插拔扩展：patrol、web-handoff、ui-parity、sdlc-trace、metrics、evolution
├── templates/       # 多语言模板（TypeScript / Python / Flutter / generic）与规则预设包（universal / frontend-ts）
│
├── skills/          # 11 个可复用薄壳工作流 Skill（每个 SKILL.md <= 4 KB），安装时复制到项目包
├── agents/          # 只读侦察（scout）与规划（planner）子 Agent 模板
├── schemas/         # Scout / Planner 子 Agent 产出 YAML 契约（为下游项目包兼容保留在顶层）
├── hooks/           # 可选编辑后辅助钩子
├── benchmarks/      # 规则回归合成 Diff 用例与棘轮演示案例
├── scripts/         # 安装入口（install_to_project.sh）及向下兼容的门禁/配置脚本
│
└── docs/            # 架构文档、深度指南、可移植规范及归档的 v0.3 AI-SDLC 规范（docs/specs/）
```

---

## 进阶工作流（按需启用）

在单真源同步与 Diff 门禁跑顺之后，可按团队规模逐步启用以下进阶能力：

<details>
<summary>1. 缺口扫描与三轨规范脚手架（<code>supplement.py</code>）</summary>

自动扫描 Git 高频 fix 热点与依赖漂移，一键生成静态正则门禁候选（A 轨）、按路径触发的按需 Rule（B 轨）或 `<= 4 KB` 薄壳 Skill（C 轨）：

```bash
python3 .agents/kit/core/cli/supplement.py scan --root . --json
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track A --id no-ts-ignore \
  --desc "禁止新增 @ts-ignore" --pattern '@ts-ignore' --seed-line '// @ts-ignore' \
  --seed-file 'src/app.ts' --path-glob 'src/**/*.ts' --json
python3 .agents/kit/core/cli/supplement.py apply --root . --json
```

</details>

<details>
<summary>2. 只读 Scout → Plan（L0–L3 风险分级）与三层审查</summary>

将只读侦察（`agents/scout.md`）与风险分级规划（`agents/planner.md`）和编码隔离，涉及鉴权、资金、数据库迁移等高危变更先暂停人工确认；将 A 层静态正则、B 层增量 CI 与 C 层语义审查串联起来。详见 [docs/review-layers.md](docs/review-layers.md) 与 [docs/risk-tier.md](docs/risk-tier.md)。

</details>

<details>
<summary>3. 有界自进化与周期性防劣化巡检（Patrol，默认关闭）</summary>

通过 `evolve_propose.py` 将反复出现的 Review 问题沉淀为带 Benchmark 的静态门禁（须人工确认），定期淘汰死规则（`demote`），并可按需启用周期巡检：

```bash
python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only
python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions
```

详见 [docs/evolution.md](docs/evolution.md) 与 [extensions/patrol/README.md](extensions/patrol/README.md)。

</details>

---

## 文档导航

| 文档 | 说明 |
| :--- | :--- |
| [docs/agent-harness-kit-guide.md](docs/agent-harness-kit-guide.md) | 跨技术栈深度解析文章（含手绘配图） |
| [docs/architecture.md](docs/architecture.md) | 三层分离架构、职责边界与数据流 |
| [docs/kit-parts.md](docs/kit-parts.md) | Kit 各目录零件说明书 |
| [docs/review-layers.md](docs/review-layers.md) | 审查三层（A / B / C）与规则晋升闭环 |
| [docs/evolution.md](docs/evolution.md) | 有界自我进化与死规则退役机制 |
| [docs/version-memory.md](docs/version-memory.md) | 三层版本记忆、ADR 决策与按需切片召回 |
| [docs/portability.md](docs/portability.md) | 跨语言仓库迁移与可移植性约定 |
| [SUBMODULE.md](SUBMODULE.md) | Git Submodule 与 Monorepo 接入指南 |
| [core/README.md](core/README.md) & [extensions/README.md](extensions/README.md) | 稳定协议边界与可插拔扩展说明 |

## 测试与协议

```bash
# 运行仓库全套单元测试（纯 Python 3 标准库，零外部依赖）
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

本项目基于 [MIT License](LICENSE) 开源。语义版本定义在 [`VERSION`](VERSION) 文件中。
