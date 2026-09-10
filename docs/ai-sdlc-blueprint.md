# AI-SDLC Blueprint v0.3 — 面向 Agent 舰队的研发全流程

> **📌 Kit 归档快照**:本文是 noah-app `doc/ai-sdlc-blueprint.md` 的版本快照,随 kit 归档,供跨项目**对照方案演进**。规范真源在 noah-app 仓;文内相对链接(`../AGENTS.md` 等)指向 **noah-app 仓库结构**,在本 kit 仓不可点,仅作方法论参考。版本演进见本文件 git 历史。

> 本文是**方案蓝图 / 团队评审底稿**,不是编码宪法。编码细则以根 [`AGENTS.md`](../AGENTS.md) 为准,日常地图见 [`doc/ai-engineering-quickstart.md`](ai-engineering-quickstart.md)。
>
> **范围**:移动端 · Flutter(Dart)研发内环。**暂搁为扩展**(§17):Kotlin/原生、商店合规、包体积、ANR/crash-free、灰度发布、事故回滚。
>
> **v0.2 → v0.3 变化**:取景框从"AI 辅助人的流水线"翻转为**"人监督 Agent 舰队"**。引入**三层结构**(支柱/编排/基质);阶段重述为**验证契约**;新增**并发协调**;上下文、评估、注意力经济学提为**三根支柱**;门禁演进为**分层可验证**;新增两条**抗腐化原则**。v0.2 的耐用机制(场景矩阵、spec 前置、飞轮五能力、测试分层)作为**基质**保留。

---

## 0. 一页读懂

**核心判断**:代码生成正在商品化,价值转向 **"说清楚(spec)+ 验得住(verification)+ 喂得准(context)+ 管得住注意力"**。因此研发体系的取景框要从"AI 在各阶段帮一把、人来编排"翻转为 **"Agent 舰队自主执行、人和门禁在边界验证"**。

**三层结构**(本版组织主轴):

```text
┌──────────────────────────────────────────────┐
│ 支柱层(横切,始终在)                          │
│   ① 上下文与记忆   ② 评估与可观测   ③ 注意力经济学 │
├──────────────────────────────────────────────┤
│ 编排层(Agent 舰队驱动)                        │
│   多 Agent 并行 · 阶段=验证契约 · 并发协调(合并/冲突/去重)│
├──────────────────────────────────────────────┤
│ 基质层(耐用机器,来自 v0.2)                    │
│   场景矩阵 · spec 前置+追溯 · 阶段契约 · 门禁 A/B/C · 飞轮 │
└──────────────────────────────────────────────┘
```

读法:**基质**提供确定性机器,**编排**让 Agent 舰队在其上跑,**支柱**横切支撑三者。人的位置从"每步执行"上移到"边界验证 + 歧义仲裁"。

---

## 1. 设计原则(九条)

1. **政策即数据**:约定进 git,人/Agent/脚本读同一份。
2. **左移 + 右移并存**:前期预防 + 末端强制,不互相替代。
3. **场景驱动、阶段兜底**:命中场景走裁剪路径,兜底走完整流水线。
4. **单一真源 + 追溯主线**:`req_id` 串 `spec→plan→test→diff→gate`,spec 为语义真源。
5. **人监督 Agent 舰队(本版核心)**:Agent 自主跑阶段,人只在 handoff 验证;人的角色 = 意图澄清者 + 边界验证者 + 歧义仲裁者。
6. **注意力是最稀缺资源**:按 `风险档 × 信任档` 分配人审;高信任低风险自动放行/抽样,低信任或高风险深审。
7. **分层可验证**:能确定性判就不用可执行,能可执行就不用语义;语义判定必须可复现(eval)。
8. **骑标准,别造轮子**:优先收敛标准(AGENTS.md / MCP / skills),最小自造面。
9. **优雅拆脚手架**:模型变强则主动退役规则、精简流程;门禁/流程定期体检,防过度流程化。

---

## 2. 支柱一 · 上下文与记忆

**为什么是支柱**:"AI 与项目协调得好不好",约九成取决于它对代码库/决策史/实时数据的掌握。v0.2 把索引放在"阶段 0 附属",本版**提为独立支柱**。

| 能力 | 内容 | 归属 |
| ---- | ---- | ---- |
| 代码语义索引 | Dart 仓库检索,供 Scout/编码复用现有件、少造轮子 | kit 定接口,项目选实现 |
| 决策记忆 | ADR / 过往 PR 理由 / 已否决方案,防重复踩坑 | project-pack |
| 实时数据/工具 | **押注 MCP** 作为工具与数据接入标准(Figma/抓包/文档),不自造 | kit(MCP 清单) |
| 新鲜度 SLA | 索引/记忆随代码演进重建,过期则门禁警示 | kit |

**原理**:把上下文当基础设施建,而不是每次对话临时喂。骑 MCP 标准,避免生态收敛后自造接口沦为维护负担。

**MCP 的适用边界(重要,防用错)**:判据只有一条——**这条边的调用方是不是 LLM/Agent**。
- **agent ↔ 能力/数据**(Scout/编码 agent 去够 Figma、抓包、代码索引、第三方工具):用 **MCP**——要的是运行期发现、可插拔、跨工具标准化(N×M → N+M)。
- **确定性 code ↔ code**(门禁 `constitution_scan`、飞轮、追溯等基质 plumbing):**保持类型化接口 / CLI**——要的是速度、编译期安全、可测;走 MCP 等于把"一次函数调用"退化成"让模型猜要不要调",纯亏。
- 一句话:**MCP 只用于 agent-facing 的那条缝,确定性基质件不 MCP 化**,否则把本该确定/毫秒级/可测的机器做重做脆。MCP 底层也是接口(JSON-RPC),它是"为 agent↔工具特化的接口协议",不是接口的替代品。

---

## 3. 支柱二 · 评估与可观测

**为什么是支柱**:"你改不动你测不了的东西"同样适用于 AI 系统自身。没有 eval,agent/prompt 一改就退化没人知道。

| 能力 | 内容 |
| ---- | ---- |
| 离线 eval | 给 scout/planner/spec/reviewer 各阶段跑固定输入→期望,纳入 `run_benchmarks` |
| 在线度量 | 过程度量:门禁捕获率 / 误报率 / 人工推翻率 / 返工率 / 逃逸缺陷率(复用 `evolution/journal`) |
| eval-of-evals | 检验"质量机制本身有没有鉴别力"(变异测试 / 校准) |
| **Agent 信任评分** | 由上述度量算出每条路径/每个 Agent 的可信度 → 喂支柱三的注意力分配 |

**原理**:度量既驱动飞轮自度量(§10 能力⑤),又是注意力经济学(§4)的数据底座。中枢化,不做侧项。

---

## 4. 支柱三 · 注意力经济学

**为什么是支柱**:Agent 产出量将大到**逐条人审不可行**。必须把人的注意力当预算分配。

**分配公式**:审查深度 = f(**风险档 L0–L3**, **信任档 T0–T3**)。

| | 低风险(L0/L1) | 高风险(L2/L3) |
| ---- | ---- | ---- |
| **高信任(T2/T3)** | 自动放行 / 抽样验证 | 人审边界 + 门禁 |
| **低信任(T0/T1)** | 门禁 + 轻审 | **深审 + 强制人确认** |

- **信任档**来自支柱二的 Agent 信任评分(该路径历史门禁通过率、返工率、逃逸缺陷率)。
- **human-on-the-boundary**:人看**意图澄清**与**高风险/高歧义边界**,不看每个 PR。
- 抽样验证:对自动放行的部分做随机抽检,反哺信任评分(防信任漂移)。

**原理**:把 v0.2 的"风险档决定人确认"升级为"风险 × 信任决定注意力投放",让稀缺的人审花在刀刃上。

---

## 5. 编排层 · Agent 舰队 + 并发协调

### 5.1 阶段 = 验证契约

阶段不再是"人一步步做",而是 **Agent 交接(handoff)时必须为真的断言 + 谁来验证**:

| 阶段 | handoff 契约(完成即为真) | 验证者 |
| ---- | ---- | ---- |
| 1 需求 | `spec.md` 有验收标准 + 风险面(资金域含 NFR) | spec lint |
| 2 规划 | plan 卡带 `acceptance_criteria`/`blast_radius`/`risk_tier`;用例草案逐条 trace | plan eval + L2/L3 人确认 |
| 3 编码 | 草案用例由红转绿;diff 最小;新建 dart 已 `git add` | 编译 + 门禁预检 |
| 4 自测 | A/B/C 门禁绿;分层用例过;用例质量达阈值 | 门禁(不可绕) |
| 5 评审 | 两轮 review 结清;CODEOWNERS 到位 | 人 + LLM(按信任档定深度) |
| 6 CI | required check 全绿 | 服务端墙 |
| 7 提测 | 分层用例真机走过;缺口回填;P0 清零;有证据 | 人 + 设备/抓包 |

### 5.2 并发协调(v0.2 完全缺,本版新增)

未来最痛的不是"AI 写不出",而是**多个 Agent 并行产出如何协调进主干**:

| 问题 | 机制 |
| ---- | ---- |
| **隔离** | 每任务独立 worktree/分支,契约链各自跑 |
| **语义去重** | 两 Agent 各造相似 widget → 在 spec/plan 层用追溯主线 + 上下文索引发现重复意图,合并任务 |
| **依赖** | 任务 A 改接口、B 依赖之 → plan 阶段标 `blast_radius` 交集,串行化或加契约测试 |
| **合并顺序** | 按 `blast_radius` 串行化合并;高影响面优先过墙,低影响面批量 |
| **集成一致性** | 合并后跑一次集成门禁,防"各自绿、合起来红" |

大厂对标:Google 大规模 presubmit/TAP、Meta 的 stacked diffs 与合并队列——本质都是**规模化的合并经济学**。

---

## 6. 基质层 · 场景矩阵(golden paths)

真实研发是场景驱动。kit 提供"场景→裁剪路径"矩阵,项目包填 skill:

| 场景 | 裁剪路径 | skill / 状态 |
| ---- | ---- | ---- |
| 改文案(L0) | 3 编码 → 4 门禁 | 直通 |
| 设计稿转 UI | 结构+截图 → 编码 → 真机对稿门禁 | [`noah-design-to-ui`](../.agents/noah-app/skills/noah-design-to-ui) ★ |
| bug 修复 | 定位 → 最小补丁 → 门禁 | [`noah-bug-triage`](../.agents/noah-app/skills/noah-bug-triage) ★ |
| 接口联调 | 契约 → 改 Repo/Model → 门禁 | [`noah-api-contract`](../.agents/noah-app/skills/noah-api-contract) ★ |
| i18n | 登记/翻译事务 → 最小 arb | [`noah-i18n-register`](../.agents/noah-app/skills/noah-i18n-register) / [`noah-i18n-translate`](../.agents/noah-app/skills/noah-i18n-translate) ★ |
| 热路径性能 | diff 勾 P0 → Profile 对比 | [`noah-perf-check`](../.agents/noah-app/skills/noah-perf-check) ★ |
| 提测 | Review → 真机 → 总报告 | [`noah-qa-handoff`](../.agents/noah-app/skills/noah-qa-handoff) ★ |
| 纯重构 / Flutter 升级 / Spike | 见 §16 待补 | ○ |
| 新页/新流程(无专科) | 完整 1→7 | [`noah-feature-pipeline`](../.agents/noah-app/skills/noah-feature-pipeline) ★ |

专科优先:命中关键词整包移交那条路径。矩阵进 kit,领域 skill 进 project-pack。大厂叫 golden paths(Spotify)。

---

## 7. 基质层 · Spec 前置 + 追溯单一真源

门禁能判形式("有没有魔法色"),判不了语义("手续费算对没")。语义正确性现在唯一检查点是末端人工验收(1000 档),前置为 plan 阶段可测契约:

```text
req_id ─► spec.md(acceptance_criteria) ─► plan.yaml(卡引用 criteria)
       ─► test-cases.yaml(每条 trace)─► git diff(卡号)─► gate(结果)
```

- **spec 为唯一 canonical**;用例由验收标准生成,代码向其对齐。
- **追溯强制门禁**:缺 `spec↔test↔diff` 链则拦,防多真源漂移。
- 对标:AWS Kiro、GitHub Spec Kit。

---

## 8. 基质层 · 测试分层 + 用例生命周期

| 层 | 工具 | 能证明 / 局限 |
| ---- | ---- | ---- |
| Dart 单元 | `flutter test` | 金额/舍入/状态机边界 |
| Widget | `flutter test` | 组件行为 |
| Golden | golden test | 结构预检;**证不了**真机字体/SafeArea/滚动——对稿必须真机(宪法已定) |
| 集成/E2E | `integration_test` + 真机 | 端到端 |

生命周期:阶段2 由验收标准生成草案(先失败)→ 阶段3 code-to-green → 阶段7 真机暴露缺口→补充 → 阶段9 回填永久回归集。**用例质量门禁**(○):变异测试/覆盖增量,防 AI 用例同义反复。

---

## 9. 基质层 · 门禁:分层可验证(A/B/C → 三层下沉)

```text
Tier 1 确定性   regex/AST ratchet：只扫 diff 新增行，命中即红（不可绕的地板）
Tier 2 可执行   测试 / 属性测试 / 沙箱执行验证：Agent 改动在隔离环境真跑起来
Tier 3 语义     LLM-judge（带工具/沙箱）+ 两轮 review：写不成规则的项，判定须可复现(eval)
```

- **下沉原则**:能 Tier1 判就不留给 Tier3;语义判定接支柱二 eval,防"AI 审 AI"不可复现。
- 现有:Tier1=`constitution_scan`(ratchet)★、Tier2=`flutter analyze`+单测 ◐、Tier3=两轮 review ◐。
- 本机 hook:**pre-commit**(最早拦)+ **pre-push**(扫推送范围);CI 为服务端墙。
- 注:实时提示(custom_lint)已评估暂缓(建议性、无 ratchet、会淹存量);门禁仍是强制层。

---

## 10. 基质层 · 飞轮五能力自升级

| 能力 | 做什么 | 现状 |
| ---- | ---- | ---- |
| ① 晋升 promote | 高频可正则的错 → 写进规则(人确认) | ★ |
| ② 退役 demote | 死规则/高误报规则自动标记清理(**优雅拆脚手架的执行器**) | ○ |
| ③ 阈值自调 | "犯几次才晋升"按数据自动调 | ○ |
| ④ 场景发现 | 反复新型任务 → 提议新 skill / golden path | ○ |
| ⑤ 自度量 | 晋升的规则真降低复发了吗(eval-of-evals) | ○ |

双向:既喂右(门禁)也喂左(plan/spec/coding)。内环信号:门禁失败、review 反复项、测试失败。红线:写规则**必须人确认**,模型无权自改宪法。

---

## 11. 抗腐化两原则(本版新增)

- **骑标准**:生态收敛快(AGENTS.md 已成跨工具事实标准、MCP 成工具 USB-C、skills)。bespoke 面越大越易被淘汰。设计目标 = 最小自造 + 最大复用标准。你在 AGENTS.md/软链上已做对,上升为原则。
- **优雅拆脚手架**:模型每半年强一截,今天的脚手架明天可能是噪音。门禁/流程要能收缩——飞轮 demote(§10-②)是执行器,过程度量(§3)是体检依据。设计写死:**随模型能力提升,主动拆脚手架**,否则方案自己活成技术债。

---

## 12. 可迁移架构

```text
kit/          通用骨架(跨团队复用)
  ├─ pillars/         上下文接口 / eval harness / 注意力(信任档)schema
  ├─ orchestration/   舰队编排 + 并发协调 + 阶段契约定义
  ├─ substrate/       场景矩阵 / gate 引擎 / spec·plan·test schema / 飞轮
  ├─ agents/          scout / planner / reviewer 契约(只读)
  ├─ benchmarks/      规则 + agent 阶段假样本回归
  └─ scripts/         发现包 / 软链 / CI 模板 / 一致性检查

project-pack/  业务(rules / spec 领域字段 / 设备 / 领域 skill / constitution.rules.json / 决策记忆)
tool-shims/    .cursor .claude .codex 软链(骑 AGENTS.md 标准)
```

**能力注册表**:每个支柱/编排/基质件做成可插拔模块,manifest(`project.meta.yaml` 扩展)勾选启用。新团队给 **MVA 坡道**:先接门禁 + 1~2 场景,再长。

---

## 13. 对标大厂 / 前沿

| 本蓝图 | 对应 |
| ---- | ---- |
| 人监督 Agent 舰队 | Devin / Copilot agent / OpenAI Codex / Google Jules |
| 上下文支柱 + MCP | Sourcegraph Cody、Copilot Workspace、MCP 标准 |
| 阶段=验证契约 | spec-driven(Kiro / Spec Kit) |
| 并发协调 / 合并经济学 | Google TAP·presubmit、Meta stacked diffs·合并队列 |
| 注意力经济学 | 大规模 code review 抽样 + 信任分层 |
| 分层可验证 | 变异测试 + LLM-judge + 沙箱执行 |
| 骑标准 | AGENTS.md 事实标准、MCP、skills |

---

## 14. 迁移路线(增量,不推翻)

现有右端门禁全保留。按投入产出:

1. **第 1 刀**:PlanSpec 加 `acceptance_criteria` + `blast_radius`(纯 schema)。
2. **第 2 刀**:场景矩阵——收编已有 skill + 补纯重构/升级/Spike。
3. **第 3 刀**:spec 前置 + 追溯强制门禁 + 用例草案生成。
4. **第 4 刀**:飞轮五能力(demote/阈值/发现/自度量)+ **过程度量层(信任评分底座)**。
5. **第 5 刀**:上下文索引(MCP)+ 注意力经济学(信任档/抽样)+ 分层可验证 Tier2(沙箱执行)。
6. **第 6 刀(前瞻)**:并发协调(worktree 隔离 + 合并串行化 + 语义去重),当并行 Agent 成常态时启用。

前四刀不碰业务代码、不加运行时依赖;五、六刀随 Agent 舰队成熟再上。

---

## 15. Definition of Done(内环)

见 §5.1 阶段契约表——每阶段"契约为真 + 验证者放行"即 Done;场景任务额外要求"走了裁剪路径,未硬套完整流水线"。合并额外要求"集成门禁绿(§5.2)"。

---

## 16. 待补清单(内环内,优先级)

| 优先 | 待补 |
| ---- | ---- |
| 🔴 P0 | 场景矩阵成形(补纯重构/升级/Spike);spec 前置 + 追溯强制门禁 |
| 🔴 P0 | 飞轮五能力(尤其 demote/自度量);过程度量 + Agent 信任评分 |
| 🟠 P1 | 上下文索引(MCP)、注意力经济学落地、分层可验证 Tier2 |
| 🟠 P1 | 测试分层 + 用例质量门禁;design-to-UI 显式阶段 |
| 🟡 P2 | 并发协调(并行 Agent 成常态时) |

---

## 17. 扩展:待接入(暂搁,占位)

不在 v0.3 内环范围,后续按能力模块增量接入,不影响内环骨架:

| 扩展 | 要点 |
| ---- | ---- |
| Kotlin / 原生 | 宪法加 Kotlin 章;门禁多语言(ktlint/detekt);platform-channel 契约 |
| 灰度 / 事故回滚 | 移动**不可回滚** → Remote Config kill-switch + 分阶段放量 + 加急审核 |
| 包体积 / ANR / crash-free | 体积回归门禁;Crashlytics 崩溃率/ANR 发布门禁(喂飞轮) |
| 商店合规 / 混淆映射 | 权限·隐私表;R8/dSYM 每版留存 |
| DORA / SLO | 部署频率/MTTR/crash-free SLO/错误预算 |

---

## 18. 术语

| 词 | 含义 |
| ---- | ---- |
| 三层结构 | 支柱(上下文/eval/注意力)/ 编排(舰队+协调)/ 基质(场景/spec/门禁/飞轮) |
| 阶段=验证契约 | handoff 时必须为真的断言 + 验证者 |
| 注意力经济学 | 审查深度 = f(风险档 × 信任档) |
| 信任档 T0–T3 | Agent/路径历史可信度,由过程度量算出 |
| 分层可验证 | 确定性 → 可执行 → 语义,尽量下沉 |
| 并发协调 | 多 Agent 并行的合并/冲突/去重/一致性 |
| 优雅拆脚手架 | 随模型变强主动退役规则/精简流程 |
| ratchet | 只扫新增行,存量不清算 |

---

## 19. 与现有文件映射 + 归档惯例

| 元素 | 现有 / 待建 |
| ---- | ---- |
| 宪法 / 日常地图 | [`AGENTS.md`](../AGENTS.md) ★ / [`quickstart`](ai-engineering-quickstart.md) ★ |
| 门禁 A/B/C(Tier1/2/3) | `constitution_scan.py`、`quality_gate.sh` ★◐ |
| 规则数据 | [`constitution.rules.json`](../.agents/noah-app/constitution.rules.json) ★ |
| 飞轮脚手架 | `evolve_propose.py` ◐(仅晋升) |
| 场景 skill | design-to-ui / bug-triage / api-contract / i18n / perf-check / qa-handoff / feature-pipeline ★ |
| CI 墙 | [`.gitlab-ci.yml`](../.gitlab-ci.yml)、[`pr-gate.yml`](../.github/workflows/pr-gate.yml) ★ |
| 三支柱 / 编排 / 并发协调 / 追溯 / 分层可验证 Tier2 | 待建 ○ |

**归档惯例(每版照做)**:蓝图每出一版 → ① 改 noah `doc/` 真源 → ② 同步 `.agents/kit/docs/` → ③ 推标准 kit 仓 `docs/`。三处版本一致,kit 仓 git 历史即版本对照线。

维护原则:人看本蓝图评审方向;定案后按 §14 增量落地;每落一刀更新现状标记与本表。
