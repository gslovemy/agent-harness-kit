# Kit 各部分：作用、机制、设计原因

Kit（`.agents/kit/`，独立仓 [agent-harness-kit](https://github.com/gslovemy/agent-harness-kit)）是 **与业务无关的 AI 工程骨架**。
业务规则、资金、真机 UDID、Swagger URL **不放这里**，放 `.agents/<project-id>/`。

人读总览也可看 [architecture.md](architecture.md) 与根目录 [README.zh-CN.md](../README.zh-CN.md)。

---

## 总设计：三层，而不是「一个大文件夹」

```text
Kit          可复制的方法 + 脚本 + 空模板     → 多仓库共享、可独立升版本
项目包        本仓库宪法细则、Skill 实例      → 团队只改这里
薄壳          .cursor / .claude 软链         → 工具要路径，人禁止当正文源
```

**为什么拆开**

| 若混在一起 | 后果 |
| ---- | ---- |
| 规范写在 `.cursor/rules` | Cursor / Claude / Codex 各一份，改一处漏两处 |
| 把 Flutter/资金写进 kit | 别的团队不敢用，或误拷 UDID、密钥路径 |
| 门禁用 LLM「再读一遍 AGENTS」 | 每次会话结果不同，无法做 CI required check |
| Scout 边看边写代码 | 方案未确认就改仓库，难回滚、难标风险档 |

下面按 **目录** 说明：做什么 → 运行时怎么接上 → 为什么。

---

## 顶层文件

### `VERSION`

- **作用**：Kit 语义版本（如 `0.5.0`）。
- **机制**：`project.meta.yaml` 的 `kit.version` 必须与它相同，`check_ai_consistency.sh` 会比对。
- **为什么**：vendor 副本和 submodule 容易漂；没有钉版本就不知道业务仓用的是哪一代骨架。

### `README.md` / `README.zh-CN.md` / `SUBMODULE.md`

- **作用**：怎么接入（submodule / tarball）、不要 submodule 整个业务仓。
- **为什么**：接入方式写进仓内，避免只存在某次聊天里。

### `AGENTS.md.template`

- **作用**：新仓库还没有宪法时，`init_project_pack.sh` 可生成根 `AGENTS.md` 骨架（技术栈表、术语表空位）。
- **为什么**：宪法必须在**仓库根**（三工具都读得到），但 kit 不能替每个产品写死 Flutter/金额条款。

### `constitution.rules.json.example`

- **作用**：门禁规则 JSON 的最小例子（如 `example-no-console`）。初始化时拷到项目包改成自己的规则。
- **机制**：`constitution_scan.py` 读项目包里的那份，只扫 diff 的 **+** 行。
- **为什么**：规则是数据不是 prompt，才能进 CI、才能写假 diff 评测；示例必须语言无关，避免默认绑 `*.dart`。

---

## `docs/` — 方法论（给人或写 Skill 时引用）

不进 Cursor 自动加载（除非项目包再抄一份）。**作用是定原则**，避免每个 Skill 把同一套话复制十遍。

| 文件 | 作用 | 为什么单独成文 |
| ---- | ---- | ---- |
| `architecture.md` | Kit / 项目包 / 薄壳数据流 | 新人先建立「真源 vs 软链」 |
| `review-layers.md` | 审查 A/B/C 与 C→A 飞轮 | 防止把 LLM 审查当唯一门禁 |
| `risk-tier.md` | Plan 的 L0～L3、何时等人确认 | 资金/鉴权不能 Agent 自行开写 |
| `portability.md` | 迁到其它语言仓库的约定 | 脚本禁止写死项目名 |
| `evolution.md` | 有界自我进化：观察→提案→人确认 | 禁止模型私自改宪法 |
| `kit-parts.md` | 本文：零件说明书 | 和 QuickStart 互补 |

---

## `schemas/` — Scout / Plan 的字段契约

| 文件 | 谁产出 | 约束什么 |
| ---- | ---- | ---- |
| `scout-brief.schema.yaml` | Scout 子 Agent（只读） | `exemplar` / `grounding` / `impact_surface` 等 |
| `plan-spec.schema.yaml` | Planner 子 Agent（只读） | `risk_tier`、`task_cards`（≤5）、`needs_user_confirm` |

- **机制**：父 Agent（feature-pipeline）把子 Agent 的 YAML 当结构化结果，而不是一段散文。
- **为什么**：没有契约时，Scout 会输出「我觉得可以改 A 或 B」，Planner 无法稳定拆卡，也无法判断 L2 有没有等人。`deprecated` + `replace_with` 是为了 **不要把过时页面当范本**。

---

## `agents/` — 子 Agent 人设（不是业务代码）

| 文件 | 作用 | 硬约束 |
| ---- | ---- | ---- |
| `scout.md` | 只缩小决策空间：找范本和待改上下文 | **禁止写代码、禁止定方案** |
| `planner.md` | ScoutBrief → PlanSpec | **禁止写代码**；L2/L3 必须 `needs_user_confirm` |

- **机制**：feature-pipeline 用 Task/subagent 调用它们；输出应符合 `schemas/`。
- **为什么拆成两个只读角色**：一个人边侦察边写，会跳过确认、把「看到的第一个文件」当成方案。只读 + YAML 才能在编码前刹车。

项目包里的 `<project>-scout.md` 等是 **实例**（可加本仓路径）；kit 里是中性模板。

---

## `skills/` — 通用作业流程骨架

Skill = 带触发词的 SOP。Kit 只放 **各语言都能 fork 的骨架**；项目包改名前缀（如 `app-qa-handoff`）并补设备、工单工具。

| Skill | 作用 | 为什么独立存在 |
| ---- | ---- | ---- |
| `feature-pipeline` | 新功能兜底：Routing → Scout → Plan → Code → Gate | 未命中专科时不要裸聊编码 |
| `bug-triage` | 用 `mode` 分流（triage/archive/verify…） | 修 bug 和「往工单贴评论」不能同一条路乱改代码 |
| `qa-handoff` | 提测：Review → 真机走查 → 总 Gate | 「做完了」必须有证据阶段，不能用门禁绿代替验收 |
| `evolve-gates` | 把可静态化问题晋升成规则 | 进化必须人确认，否则规则会被 prompt 冲坏 |
| `git-commit-pro` | 提交前四检、洋葱分层提交与中文 Commit 模板 | 防止多层改动混提交与无验证证据的模糊 commit |
| `arch-de-entropy` | 全仓/模块系统性架构降熵、归一与复杂度治理（显式触发，配 `/goal`） | 高权限多轮重构闭环须与日常流水线隔离防误触发 |
| `ui-parity` | 高保真 UI/Canvas/3D 量化采集与双轨对拍（配 `ui-parity` 扩展） | 强制先采数再编码，避免凭肉眼估算样式与破坏视觉一致 |
| `web-handoff` | 本地 ↔ 网页大模型打包接力与白名单落盘（配 `web-handoff` 扩展） | 把重文本首版编码与大头修复外包，本地严控路径白名单 |
| `kit-bootstrap` | 引导 AI 配合 `bootstrap.py` 完成跨语言冷启动与项目包初始化 | 降低新仓首次接入的试错成本 |
| `kit-supplement` | 配合 `supplement.py` 精读 Git 高频 fix 热点，补齐业务专属规则与门禁 | 让零 Token 骨架快速贴合具体业务域 |
| `kit-patrol` | 配合 `patrol.py` 周期巡检与防劣化棘轮维护（启用 `patrol` 扩展时装配） | 避免规则随版本演进静默退化 |

`feature-pipeline/references/` 里是 **模板**：`routing.template.md`、`project-map.template.md`。
**为什么是 template**：分流表、模块地图每个产品不同，kit 不能写死 `lib/features/finance`。

专科（设计稿、i18n、抓包）**故意不进 kit**：依赖 Figma/Lokalise/真机，属于项目包。

---

## `hooks/` — 编辑后提醒模板

- **作用**：Cursor `postToolUse` 时提醒「新建文件 git add、跑门禁」。`STAGE_GLOB` 按语言改。
- **机制**：拷到项目包 `hooks/` → `link_adapters.sh` 链到 `.cursor/hooks/`。
- **为什么 fail-open、为什么不是规范正文**：hook 失败不能阻断编辑；纪律仍以 `AGENTS.md` 为准。kit 模板不写死 `*.dart`。

---

## `core/`、`extensions/` 与 `templates/` — v0.5 核心平台三层

详见根目录 [`kit.layout.json`](../kit.layout.json)：

- **`core/`**：稳定契约层（`core/schemas/` JSON Schema、`core/contracts/` 协议文档、`core/cli/` 零依赖 Python CLI，如 `bootstrap.py`、`adapter_compile.py`、`token_budget_gate.py`、`contract_gate.py`、`doctor.py`、`supplement.py`）。
- **`extensions/`**：按需启用的可选扩展（`patrol`、`web-handoff`、`ui-parity`、`sdlc-trace`、`metrics`、`evolution`、`benchmarks`、`review-orchestration`）。
- **`templates/`**：多语言项目包模板（`generic`、`TypeScript`、`Python`、`Flutter`）及规则预设包（`packs/universal`、`packs/frontend-ts`）。顶层 `project-pack.template` 是指向 `templates/generic` 的向后兼容软链。

主安装入口为 `scripts/install_to_project.sh <repo>`（内部调用 `core/cli/bootstrap.py`，支持 `--dry-run`、`--update` 与 `--uninstall`）；`scripts/install_into_repo.sh` 作为底层脚本同步器保留兼容。

---

## `templates/generic/`（兼容软链 `project-pack.template/`）— 新仓库的空项目包

`init_project_pack.sh <id>` 整目录复制为 `.agents/<id>/`，再填：

| 文件 | 作用 |
| ---- | ---- |
| `PROJECT-CHECKLIST.md` | 补全进度勾选（宪法、rules、CI、MCP…） |
| `project.meta.yaml.example` | 项目 id、`analyze_cmd`、`file_glob`、kit.version |
| `mcp.plugin.json` / `plugin.variables.json` | MCP 空清单；业务自己填 Figma/飞书 |
| `evolution/` | 门禁观察与晋升提案的目录约定 |
| `secrets.local.env.example` | 只示范路径，不放 secret |
| `rules/README.md` | 提醒领域细则放这里 |

**为什么用「拷模板」而不是空 mkdir**：漏掉 `project.meta.yaml` 时 `resolve_pack.py` 会找不到包，后面所有脚本都会瞎。

---

## `benchmarks/` — 门禁规则的「单元测试」

- **作用**：每条 constitution 规则配 `seed.diff` + `expect.json`（期望 fail/pass 及 violation id）。
- **机制**：`run_benchmarks.sh` 对假 diff 跑 `constitution_scan.py`；`check_ai_consistency` 要求每条规则 id 都被某个 fail-case 覆盖。
- **为什么**：改正则很容易误伤或失效；没有种子 diff，CI 无法知道规则还灵不灵。kit 只带 `example-no-console`，业务规则的 case 在项目包。

---

## `scripts/` — 可执行层（装到业务仓 `scripts/`）

安装入口：`install_into_repo.sh`（不覆盖已有 GitHub workflow）。

### 发现项目包

| 文件 | 作用 | 为什么 |
| ---- | ---- | ---- |
| `ai-config/resolve_pack.py` | 读 `AGENTS_PACK` / `AGENTS_PROJECT_ID` / 唯一 `project.meta.yaml` | 脚本禁止写死具体项目名 |
| `ai-config/resolve_pack.shim.py` | 业务仓 `scripts/ai-config/resolve_pack.py` 只转发到 kit 实现 | 避免两份实现漂移；`export_kit` 禁止用 shim 盖掉 kit 真源 |

### 薄壳与分发

| 文件 | 作用 |
| ---- | ---- |
| `link_adapters.sh` | 把项目包 skills/agents/rules/hooks **软链**到 `.cursor` / `.claude`，写 `CLAUDE.md` |
| `sync_plugin.sh` | 从项目包生成 `plugins/<id>/`（规则、MCP 来自包内 json） |
| `init_project_pack.sh` | 从 template 建包 |
| `check_ai_consistency.sh` | kit 版本、AGENTS↔Plugin 正文、规则有 bench |
| `install_local_hooks.sh` | 可选 git pre-push → `pre_push.sh` |
| `enable_github_protection.sh` | 尝试开 GitHub required check（非 GitHub remote 会拒绝） |

**为什么软链**：工具要固定路径；人只改项目包。手改 `.cursor/rules` 下次 link 会丢或分叉。

### 门禁

| 文件 | 作用 |
| ---- | ---- |
| `constitution_scan.py/.sh` | A 层：diff 新增行 vs JSON 规则；可 `--json` / `--json-out` |
| `quality_gate.sh` | B 层：A + 项目 `analyze_cmd`；失败写入 `evolution/last-scan.json` |
| `run_benchmarks.sh` | 跑项目包 cases + 可选 `extra.sh` |
| `pre_push.sh` | 本机快检：staged 宪法 + consistency（常 skip analyze） |
| `evolve_propose.py` | 汇总 journal、check/scaffold 评测 case，**不写** rules JSON |
| `pr-gate` / `skill-tests` workflow 模板 | CI 拷贝后按语言改 setup |

**为什么 scan 只看新增行**：存量历史不可能一次清算；ratchet 只保证 **新代码不比现在更差**。

---

## 运行时谁调用谁（做需求时）

```text
你说话
  → 工具加载 根 AGENTS.md + 软链到的 项目包 skills
  → 命中 feature-pipeline
        → agents/scout.md + schemas/scout-brief
        → agents/planner.md + schemas/plan-spec + docs/risk-tier
        → 编码（读项目包 rules）
        → scripts/ai-gates/quality_gate.sh
              → constitution_scan（项目包 constitution.rules.json）
              → analyze_cmd（project.meta.yaml）
  → 你说提测 → 项目包 qa-handoff（kit 只是骨架）
```

Kit **不**直接被 Cursor 链到 `.cursor/skills`（避免和项目包两套 SOP）。它是母版；`init` 时拷 skill 骨架，之后项目包演进。

---

## 刻意不放进 Kit 的

| 不放 | 原因 |
| ---- | ---- |
| 真机 UDID、设计稿对稿机型 | 每个团队设备不同 |
| 资金/2FA/行情细则 | 合规与产品相关 |
| Lokalise / Meegle / 具体 Swagger | 密钥与内网 |
| Flutter `quality_gate` 写死 | 其它仓可能是 `npm test` |

这些在项目包 `rules/`、`mcp.plugin.json`、`project.meta.yaml`。

---

## 改 Kit 之后

1. bump `VERSION`
2. 业务仓 `project.meta.yaml` 的 `kit.version` 对齐
3. 推独立仓 `agent-harness-kit`（框架变更不要只留在业务仓 vendor）
4. `run_benchmarks` + `check_ai_consistency`
