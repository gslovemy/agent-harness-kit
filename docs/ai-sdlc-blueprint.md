# AI-SDLC Blueprint v0.2 — Flutter 移动端研发内环

> **📌 Kit 归档快照**:本文是 noah-app `doc/ai-sdlc-blueprint.md` 的版本快照,随 kit 归档,供跨项目**对照方案演进**。规范真源在 noah-app 仓;文内相对链接(`../AGENTS.md` 等)指向 **noah-app 仓库结构**,在本 kit 仓不可点,仅作方法论参考。版本演进见本文件 git 历史。

> 本文是**方案蓝图 / 团队评审底稿**,不是编码宪法。编码细则以根 [`AGENTS.md`](../AGENTS.md) 为准,日常地图见 [`doc/ai-engineering-quickstart.md`](ai-engineering-quickstart.md)。
>
> **v0.2 范围**:面向**移动端 · Flutter(Dart)**,聚焦**研发内环**(需求→规划→编码→测试→评审→门禁)+ 自升级飞轮。
> **暂搁为扩展**(见 §14):Kotlin/原生、商店合规、包体积、ANR/crash-free、灰度发布、事故回滚。
>
> 命名:**AI-SDLC Kit**(现有 `.agents/kit` 的超集)。noah-app 为参考实现。

---

## 0. 一页读懂

现有体系强在**右移**(coding 之后的 commit/CI 门禁),薄在**左移**(需求/规划前期)与**场景化**(真实研发是场景驱动,不是每次走完整流水线)。缺陷修复成本随阶段指数上升(需求≈1、coding≈10、CI≈100),因此本蓝图把质量活动尽量前移,并用**场景矩阵**把流程裁剪到"够用即可"。

**v0.2 三条主线**:

1. **阶段主线**(§4):研发内环 8 个阶段(0–7),每阶段套模板"AI 角色 / 产物 / 门禁·eval / 可迁移拆分"。
2. **场景主线**(§3):把真实研发场景映射到裁剪过的路径(golden paths),复用 noah 已有专科 skill。
3. **自升级主线**:spec 前置+追溯(§5)为语义质量的左移锚点;飞轮(§7)让规则与流程**自己进化**。

**相对 v0.1 的变化**:去掉服务端/Kotlin/发布运营正文;新增场景矩阵;spec 前置+追溯提为主线;飞轮扩成五能力自升级;测试分层;design-to-UI 显式化;发布运营侧收入 §14 扩展占位。

---

## 1. 设计原则(七条,全程适用)

1. **政策即数据**:约定写进 git,不写在某次对话;人/Agent/脚本读同一份。
2. **左移 + 右移并存**:前期预防(spec/plan/test-first)+ 末端强制(门禁/CI 墙);二者不互相替代。
3. **场景驱动、阶段兜底**:命中场景走裁剪路径;命中不了才走完整流水线(专科优先,见 §3)。
4. **单一真源 + 追溯主线**:`req_id` 串起 `spec→plan→test-cases→diff→gate`;**spec 为语义真源**,用例由其生成,代码向其对齐。
5. **风险档驱动流程深度**:L0 直通、L3 全套;不仅决定"要不要人确认",还决定"跑多重流水线"。
6. **飞轮自升级**:反复出现的错既喂右(门禁)也喂左(plan/spec/coding);且飞轮**自己会晋升、退役、调阈值、发现新场景、度量自身有效性**(§7)。
7. **过程可度量**:门禁捕获率、误报率、人工推翻率入库,用数据调审查深度;**质量机制自身也被检验**(mutation / eval-of-evals)。

---

## 2. 阶段与场景:两张图

**阶段主线(内环 substrate)**:

```text
需求 ─►〔0 知识底座:宪法 + 索引,横切全程〕
  │
  ▼ 1 需求接入   需求 → spec.md(含 acceptance_criteria)         [门禁:spec 完整性 lint]
  ▼ 2 规划拆分   Scout → Plan(≤5 卡,L0-L3)+ 由验收标准生成用例草案 [eval:plan 质量]
  │  ← L2/L3 人确认
  ▼ 3 编码       按卡编码 + test-first(码到草案用例绿)+ 检索规则   [实时提示可选 + 编译]
  ▼ 4 本机自测   跑分层用例 + A/B/C 门禁                           [门禁:红/绿,不可绕]
  ▼ 5 评审       LLM 复查 2 轮 + 人工 + 生成 PR                    [CODEOWNERS + 语义]
  ▼ 6 集成 CI    pr-gate + gitleaks(required check)               [门禁:合并必过]
  ▼ 7 提测验收   真机走查 + 跑用例 + 缺口→补充回填                [证据:设备/抓包]
        └──── 9(飞轮/度量)反哺 0/1/2/3(左)与 4/6(右)────┘
```

**场景主线(真实入口)**:你开口 → 命中场景 → 走裁剪路径(§3);命中不了 → 走完整 1→7。

---

## 3. 场景矩阵(golden paths)★ 本版核心新增

真实研发不是每次走完整 8 阶段,而是一堆**场景**,各走裁剪路径。kit 提供**"场景→路径"矩阵**,项目包填具体 skill。noah 已有专科 skill,收编如下;缺的补齐:

| 研发场景 | 裁剪路径(跑哪些阶段) | 对应 skill / 状态 |
| ---- | ---- | ---- |
| 改一句文案(L0) | 3 编码 → 4 门禁 | 直通,跳过 spec/plan/review |
| **设计稿转 UI** | 结构+截图 → 3 编码 → 真机对稿门禁 | [`noah-design-to-ui`](../.agents/noah-app/skills/noah-design-to-ui) ★ |
| **bug 定位修复** | 定位 → 最小补丁 → 4 门禁;默认不 commit | [`noah-bug-triage`](../.agents/noah-app/skills/noah-bug-triage) ★ |
| **接口联调** | 契约(Swagger/抓包)→ 改 Repository/Model → 4 门禁 | [`noah-api-contract`](../.agents/noah-app/skills/noah-api-contract) ★ |
| **i18n 文案** | 登记/翻译事务 → 最小 arb 上传 | [`noah-i18n-register`](../.agents/noah-app/skills/noah-i18n-register) / [`noah-i18n-translate`](../.agents/noah-app/skills/noah-i18n-translate) ★ |
| **热路径性能** | diff 勾 P0 → Profile 前后对比 | [`noah-perf-check`](../.agents/noah-app/skills/noah-perf-check) ★ |
| 提测 | Review → 真机走查 → 总报告 | [`noah-qa-handoff`](../.agents/noah-app/skills/noah-qa-handoff) ★ |
| **纯重构(行为不变)** | 特征测试锁行为 → 重构 → diff 行为等价 | ○ 待补 |
| **Flutter/插件/Gradle 升级** | Spike 验证 → 回归全测 → 门禁 | ○ 待补(移动内环高频痛点) |
| **Spike/POC** | 明确"用完即弃",跳过多数门禁但**禁止直接进主干** | ○ 待补 |
| 新页/新流程(无专科入口) | 完整 1→7 流水线 | [`noah-feature-pipeline`](../.agents/noah-app/skills/noah-feature-pipeline) ★ |

**原理**(专科优先):命中关键词就**整包移交**那条路径,避免"又侦察又对稿、流程套流程"。矩阵进 `kit`(通用形状),路径内的领域 skill 进 `project-pack`。大厂叫 **golden paths / paved roads**(Spotify):常见场景给一条铺好的路。

---

## 4. 逐阶段详解(内环 0–7)

> 四要素:**AI 角色 / 产物 / 门禁·eval / 可迁移拆分**。产物默认本机临时(不入库)除非注明。★=已有 ◐=部分 ○=待建。

### 阶段 0 — 知识底座(横切全程)
- **AI 角色**:随时被检索的规范与代码知识源。
- **产物**:`AGENTS.md`(宪法,入库)、`rules/*`、**code-index**(Dart 语义索引,○)。
- **门禁·eval**:`check_ai_consistency`(宪法↔Plugin 正文一致);索引新鲜度 SLA(○)。
- **可迁移拆分**:宪法模板、检索接口约定 → `kit`;领域 rules、索引实现 → `project-pack`。
- **现状**:★宪法与一致性校验;○ 代码索引。

### 阶段 1 — 需求接入(Spec)
- **AI 角色**:把口述需求转成**可测验收标准**。
- **产物**:`spec.md`(每需求一份;字段:目标、范围、`acceptance_criteria[]`、`nfr[]`(性能/i18n)、风险面、`req_id`)。**建议入库**。
- **门禁·eval**:**spec 完整性 lint**——无验收标准 / 无风险面 / 资金域缺 NFR → 拦。
- **可迁移拆分**:`spec.md` 模板 + 校验 → `kit`;领域验收字段(资金舍入方向)→ `project-pack`。
- **现状**:○ 待建。**最高杠杆**:语义正确性现在唯一检查点是末端人工验收(见 §5)。

### 阶段 2 — 规划拆分(Plan)+ 用例草案
- **AI 角色**:Scout 只读摸底 → Planner 拆卡、定风险档、**由验收标准生成测试用例草案**。
- **产物**:`scout.yaml`、`plan.yaml`(每卡带 `acceptance_criteria`、`blast_radius`、`risk_tier`)、**`test-cases.yaml`**(先失败草案,每条 `trace: <req_id>#<criteria_id>`)。
- **门禁·eval**:**plan eval**(风险档判对没、影响文件识别准没、是否遗漏 `lib/common`);用例草案须逐条反指验收标准。
- **可迁移拆分**:scout/plan/test-case schema + plan eval 框架 → `kit`;`l3_triggers`、模块地图 → `project-pack`。
- **现状**:◐ 有 Plan/风险档;○ 无 `acceptance_criteria`/`blast_radius` 字段、无 plan eval、无用例草案。

### 阶段 3 — 编码(Code)
- **AI 角色**:按卡编码;**test-first**(先让草案用例失败,码到绿);生成时按当前文件**检索**相关规则。
- **产物**:`git diff` + **先写的失败单测**。
- **门禁·eval**:实时提示(可选,见 §8 注)+ 编译。
- **可迁移拆分**:test-first 流程、检索注入约定 → `kit`;金额/2FA 编码细则 → `project-pack`。
- **现状**:◐ 编码有;○ test-first 前置、生成时检索。

### 阶段 4 — 本机自测(Verify · local)
- **AI 角色**:跑分层用例 + 跑门禁,失败三态(缺输入→问 / 阻塞 / revise)。
- **产物**:分层测试报告、`last-scan.json`(不入库)。
- **门禁·eval**:**A/B/C 门禁**(§8)+ **用例质量门禁**(覆盖增量 / 变异测试,○)。
- **可迁移拆分**:门禁引擎、eval harness → `kit`;`constitution.rules.json`、`analyze_cmd` → `project-pack`。
- **现状**:★A/B/C 门禁;○ 用例质量门禁。

### 阶段 5 — 评审(Review · 2 轮)+ PR
- **AI 角色**:LLM **两轮复查**——第一轮结构(复用、架构、语义;门禁已覆盖的跳过),第二轮深层(第一轮修完暴露的二阶问题);生成 PR 摘要。
- **产物**:review 意见、PR 描述。
- **门禁·eval**:CODEOWNERS(资金/`lib/common` 强制指定审查人)+ 语义复查。移动侧审查项:主线程重活/jank、Stream/Controller 未 dispose、状态写入越界。
- **可迁移拆分**:两轮 review 提示与 checklist、PR 模板 → `kit`;领域高危清单 → `project-pack`。
- **现状**:◐ 有 review;○ 两轮固化、CODEOWNERS 强制。

### 阶段 6 — 集成 CI(Integrate)
- **AI 角色**:—(纯自动)。
- **产物**:CI 报告。
- **门禁·eval**:**required check**(`pr-gate`=constitution+analyze、`gitleaks`);合并必过(GitLab CE 免费"Pipelines must succeed";GitHub 私有仓需 Pro 才能立墙)。
- **可迁移拆分**:CI 模板、gate 脚本 → `kit`;分支策略、runner → `project-pack`。
- **现状**:★(见 [`.gitlab-ci.yml`](../.gitlab-ci.yml)、[`pr-gate.yml`](../.github/workflows/pr-gate.yml))。

### 阶段 7 — 提测验收(QA / Acceptance)
- **AI 角色**:按分层用例真机走查、抓包;暴露草案未覆盖的缺口 → **补充新用例并回填**永久回归集。
- **产物**:Gate 报告、补充用例(回填 `test-cases.yaml`)。
- **门禁·eval**:证据强制(真机截图 / 抓包;缺则写阻塞,禁止用 widget 测试图冒充);P0 未清则拦。
- **可迁移拆分**:提测流程 → `kit`;设备(Pixel 6a / iPhone)、用例库 → `project-pack`([`device-qa`](../.agents/noah-app/rules/device-qa.md))。
- **现状**:★[`noah-qa-handoff`](../.agents/noah-app/skills/noah-qa-handoff);○ 用例回填闭环。

---

## 5. 核心主线:Spec 前置 + 追溯单一真源 ★

**问题**:门禁能判"有没有写魔法色"(形式),判不了"手续费算对没"(语义)。语义正确性现在唯一检查点是**末端人工验收(1000 档)**。

**对策**:把它左移成 plan 阶段的**可测契约**,并用一条追溯主线把产物串起、缺链则拦:

```text
req_id ─► spec.md(acceptance_criteria) ─► plan.yaml(卡引用 criteria)
       ─► test-cases.yaml(每条 trace criteria)─► git diff(卡号)─► gate(结果)
```

- **spec 为唯一 canonical**:用例由验收标准生成,代码向验收标准对齐;三者不各说各话。
- **追溯强制门禁**:任务缺 `spec↔test↔diff` 链 → 拦。防"多真源漂移"(宪法/spec/用例/代码两两打架)。
- 大厂对标:AWS **Kiro**、GitHub **Spec Kit**。

---

## 6. 测试分层 + 用例生命周期(Flutter 金字塔)

用例是**串起需求→测试→回归的追溯载体**,且**按 Flutter 金字塔分层**(各层能证明的不同):

| 层 | 工具 | 能证明 / 局限 |
| ---- | ---- | ---- |
| Dart 单元 | `flutter test` | 金额/舍入/状态机边界 |
| Widget | `flutter test` | 组件行为/交互 |
| **Golden(UI 快照)** | `flutter test` + golden | 结构预检;**证不了**真机字体兜底/SafeArea/滚动物理——**对稿必须真机**(宪法已定) |
| 集成/E2E | `integration_test` + 真机 | 端到端流程 |

**生命周期**(贯穿三阶段):

```text
阶段2 规划  验收标准 ──生成──► test-cases.yaml(草案,先失败;trace criteria)
阶段3 编码  code-to-green
阶段7 测试  ① 跑草案用例  ② 真机/联调暴露缺口 → 补充新用例
阶段9 回归  补充用例 ──回填──► 永久回归集 + 高频缺口喂飞轮左侧
```

**用例质量门禁**(○ 待建):AI 用例最大风险是"镜像代码而非验证规格"→ 用**变异测试 / 覆盖增量**把关,不只判"过了"。

---

## 7. 飞轮 · 五能力自升级模型 ★ 本版重构

现状 evolve-gates 只做一件事:把 C 反复抓的错**晋升**成 A 正则(人确认)。"自升级"要求飞轮不止晋升,还会退役、调阈值、发现新场景、度量自身:

| 能力 | 做什么 | 现状 |
| ---- | ---- | ---- |
| ① **晋升 promote** | 高频且可正则的错 → 写进 `constitution.rules.json`(人确认) | ★ 有 |
| ② **退役 demote** | 死规则(从不触发)/ 高误报规则 → 自动标记清理,防规则腐坏 | ○ |
| ③ **阈值自调** | "犯几次才晋升"按数据自动调,而非写死 | ○ |
| ④ **场景发现** | 反复出现的**新型任务** → 提议新 skill / golden path(不只正则) | ○ |
| ⑤ **自度量** | 晋升的规则**真的降低复发了吗** → 飞轮度量自身有效性(eval-of-evals) | ○ |

**双向**:高频错既喂右(门禁),也喂左(plan 清单 / spec 模板 / coding 提示)——拦得住 + 不发生。
**内环信号源**(v0.2):门禁失败、review 反复抓的问题、测试失败。**不含**crash/ANR(§14 扩展)。
**红线**:写入规则**必须人确认**,模型无权自改宪法;不自动放宽资金/2FA 规则。

---

## 8. 门禁 A / B / C(确定性优先)

```text
A  脚本    constitution_scan:只扫本次 diff 的「+」行,正则命中即失败(ratchet:存量不清算)
B  编排    quality_gate = A + 项目 analyze(flutter analyze)
C  LLM     复用、语义、无法写成正则的项(两轮 review)
```

- 只扫**新增行**(ratchet);规则在 `constitution.rules.json`,可加 `path_globs` 减误伤;每条规则须有 `benchmarks/cases` 种子 diff。
- 本机 hook:**pre-commit**(commit 前扫暂存区,最早拦)+ **pre-push**(扫推送提交范围);CI 为同逻辑服务端版。
- 注:实时提示(custom_lint 把规则搬进编辑器波浪线)**已评估暂缓**——建议性层,可被忽略/关插件,且无 ratchet 会淹没存量;门禁仍是不可绕的强制层。

---

## 9. 过程度量层(○ 待建)

| 指标 | 用途 |
| ---- | ---- |
| 门禁捕获率 / 误报率 | 判断规则是否值钱;误报高的进飞轮退役 |
| 人工推翻率 | 审查是否橡皮图章 or 瓶颈,调深度 |
| 阶段前置时长 | 内环效率(DORA 可测部分) |
| 规则触发分布 | 死规则识别(喂飞轮 demote) |

复用 `evolution/journal`(不入库)采集;是飞轮"自度量"的数据底座。

---

## 10. 可迁移架构

```text
kit/          通用骨架(跨团队/项目复用,无业务)
  ├─ stages/          内环阶段定义 + 模板
  ├─ scenarios/       场景 golden-paths 矩阵(形状)
  ├─ schemas/         spec / scout / plan / test-cases / metrics
  ├─ gates/           constitution_scan / quality_gate / eval harness
  ├─ agents/          scout / planner / reviewer 契约(只读,禁写码)
  ├─ skills/          各场景 SOP 骨架
  ├─ benchmarks/      规则 + agent 阶段假样本回归
  └─ scripts/         发现包 / 软链 / CI 模板 / 一致性检查

project-pack/  本项目业务(rules / spec 领域字段 / 设备 / 领域 skill / constitution.rules.json)
tool-shims/    .cursor .claude .codex 软链(clone 即用)
```

**能力注册表方向**:每个横切件(spec/eval/gate/trace/场景矩阵/飞轮)做成可插拔模块,靠 manifest(`project.meta.yaml` 扩展)声明启用哪几块。迁移时"勾选启用阶段/场景",而非整包拷贝。新团队给**最小可采用(MVA)坡道**:先接门禁 + 1~2 场景,再长。

---

## 11. 对标大厂(Flutter 内环适用)

| 本蓝图能力 | 大厂对应 |
| ---- | ---- |
| 场景 golden paths | Spotify paved roads |
| spec 前置 + 追溯单一真源 | AWS Kiro、GitHub Spec Kit |
| test-first + 用例质量 | TDD-for-agents、变异测试 |
| 每阶段 eval | Anthropic/OpenAI agent 阶段级 eval |
| 飞轮 promote+demote+自度量 | lint 规则治理、eval-of-evals |
| 过程度量 | DORA 内环可测部分 |
| grounding 检索 | Sourcegraph Cody、Copilot Workspace |

---

## 12. 迁移路线(增量,不推翻现有)

现有右端门禁**全保留**。按投入产出排序:

1. **第 1 刀(最省力·最高杠杆)**:`plan.yaml`/PlanSpec 加 `acceptance_criteria` + `blast_radius`,Plan 必填。纯 schema + 提示词。
2. **第 2 刀**:**场景矩阵**——把已有专科 skill 收编成 `kit/scenarios` 矩阵 + 补齐纯重构/升级/Spike 三条。
3. **第 3 刀**:**spec 前置 + 追溯强制门禁**;`test-cases.yaml` 草案生成;缺 spec↔test↔diff 链则拦。
4. **第 4 刀**:**飞轮五能力**——加 demote / 阈值自调 / 场景发现 / 自度量;**过程度量层**(复用 journal)。
5. **第 5 刀**:测试分层 + 用例质量门禁(变异/覆盖);design-to-UI 显式化;grounding 索引;perf 门禁收编(启动/jank/内存)。

前四刀不碰业务代码、不加运行时依赖,天然可迁移。

---

## 13. Definition of Done(内环)

| 阶段/场景 | 完成判据 |
| ---- | ---- |
| 0 底座 | 宪法一致性绿 |
| 1 需求 | `spec.md` 有验收标准 + 风险面;资金域含 NFR;spec lint 绿 |
| 2 规划 | plan ≤5 卡,每卡有 `acceptance_criteria`/`blast_radius`/`risk_tier`;用例草案逐条 trace;plan eval 绿;L2/L3 已确认 |
| 3 编码 | 草案用例由红转绿;diff 最小;新建 dart 已 `git add` |
| 4 自测 | A/B/C 门禁绿;分层用例过;用例质量达阈值 |
| 5 评审 | 两轮 review 完;CODEOWNERS 到位;PR 摘要生成 |
| 6 CI | required check 全绿 |
| 7 提测 | 分层用例真机走过;缺口已补并回填;P0 清零;有设备/抓包证据 |
| 场景路径 | 命中场景走了裁剪路径,未硬套完整流水线 |

---

## 14. 扩展:待接入(本版暂搁,占位)

以下不在 v0.2 研发内环范围,后续按需增量接入,**不影响内环骨架**:

| 扩展 | 要点 |
| ---- | ---- |
| **Kotlin / 原生** | 宪法加 Kotlin 章;门禁多语言(ktlint/detekt);plan/review 纳入 native;platform-channel 契约 |
| **灰度发布 / 事故回滚** | 移动**不可回滚**→ Remote Config kill-switch + Play 分阶段放量 + 加急审核 |
| **包体积** | APK/AAB 体积回归门禁 |
| **ANR / crash-free** | Crashlytics 崩溃率、ANR 率发布门禁;喂飞轮 |
| **商店合规** | 权限 diff、隐私/数据安全表、minSDK/targetSDK |
| **混淆映射留存** | R8/ProGuard mapping、dSYM 每版留存(崩溃符号化) |
| **DORA/SLO** | 部署频率/MTTR/crash-free SLO/错误预算 |

接入原则:每项作为独立能力模块(§10 注册表),勾选启用,复用同一套阶段/门禁/飞轮机制。

---

## 15. 术语

| 词 | 含义 |
| ---- | ---- |
| 左移 / 右移 | 质量活动前移(预防)/ 后置(拦截) |
| 场景矩阵 / golden path | 真实场景 → 裁剪过的研发路径 |
| spec / 验收标准 | 需求的可测契约,语义真源 |
| 追溯主线 | `req_id` 串 spec→plan→test→diff→gate |
| 飞轮五能力 | 晋升 / 退役 / 阈值自调 / 场景发现 / 自度量 |
| 变异测试 | 注入故障看用例能否发现,检验用例质量 |
| ratchet | 只扫新增行,存量不清算 |
| MVA | 最小可采用:新团队先接门禁+少数场景再长 |
| 风险档 L0–L3 | 决定人确认 + 跑多重流水线深度 |

---

## 16. 与现有文件的映射

| 本蓝图元素 | 现有 / 待建 |
| ---- | ---- |
| 宪法 | [`AGENTS.md`](../AGENTS.md) ★ |
| 日常地图 | [`doc/ai-engineering-quickstart.md`](ai-engineering-quickstart.md) ★ |
| A/B/C 门禁 | `scripts/ai-gates/constitution_scan.py`、`quality_gate.sh` ★ |
| 规则数据 | [`.agents/noah-app/constitution.rules.json`](../.agents/noah-app/constitution.rules.json) ★ |
| 飞轮脚手架 | `scripts/ai-gates/evolve_propose.py` ◐(仅晋升) |
| 场景 skill | design-to-ui / bug-triage / api-contract / i18n / perf-check / qa-handoff / feature-pipeline ★ |
| CI 墙 | [`.gitlab-ci.yml`](../.gitlab-ci.yml)、[`pr-gate.yml`](../.github/workflows/pr-gate.yml) ★ |
| spec 引擎 / 追溯 / 场景矩阵 / 度量 / 索引 / 飞轮五能力 | 待建 ○(见 §3、§5、§7、§9、§12) |

维护原则:人看本蓝图评审方向;定案后按 §12 五刀增量落地;每落一刀更新 §4 现状标记与 §16 映射。
