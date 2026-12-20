# 两种日志各司其职（规范演进史 ≠ 需求/决策落地）

> 版本记忆的**边界纪律**。反面教材见某些团队的 `changelog.md`:一份散文日志里混着
> 「新增 MVVM 规范」「某需求改了配色」「迁移 MediaQuery 章节」——规范演进与需求落地
> 搅在一起,几百行后人只看最近几条、AI 无法精确检索。本篇把两类日志彻底分家。

## 两类日志，别混

| | **规范演进史** | **需求/决策落地** |
| ---- | ---- | ---- |
| 记什么 | 规矩(宪法/规范)本身怎么变了 | 某需求怎么实现、某决策为什么这么定 |
| 面向谁 | 人回顾「规矩何时改、为何改」 | AI 组上下文 / 门禁校验 / 版本召回 |
| 真源 | `constitution.rules.json`(可 diff 晋升) | `spec/plan/test/diff` + `releases/*.json` + `ADR` |
| 投影 | `constitution_changelog.py` 从 git diff 现算 | `release_manifest.py` 汇总 + ADR 正文 |
| 生命周期 | 只增,按版本递进 | 分层:热区摘要 + 冷档明细(见「归档水位线」) |

**一句话:规范怎么变 → 规范演进史;需求/决策怎么落地 → pipeline/release/ADR。
禁止让 pipeline JSON 承担「规范演进史」的职责,反之亦然。**

## 铁律

1. **规范演进只从真源投影**:规范的真源是 `constitution.rules.json`。它的变更日志用
   `constitution_changelog.py --file <规则文件>` 从 git **现算**,不散文手写、不塞进任一
   需求的 pipeline 记录。与「版本记忆」同构(结构化真源 + 确定性投影,不靠记忆)。
2. **需求日志不写规范**:某需求 pipeline 里只记它自己的 spec/plan/决策;若这次顺带改了
   规范(如晋升一条 constitution 规则),那属**规范演进史**,走 `constitution_changelog`,
   不写进该需求的 spec/plan。
3. **决策归 ADR，不归任一 changelog**:「为什么这么定」是 ADR 的职责(见 adr-convention);
   两种 changelog 都只记「变了什么」,不记「为什么」。

## 用法

```bash
# 规范演进史：diff 工作区与上一提交的规则，投影成 markdown 段
python3 scripts/ai-gates/constitution_changelog.py \
  --file .agents/<project-id>/constitution.rules.json \
  --from HEAD~1 --to WORKTREE --md CONSTITUTION-CHANGELOG.md

# 机器可读 diff（供门禁/晋升评审）
python3 scripts/ai-gates/constitution_changelog.py \
  --file .agents/<project-id>/constitution.rules.json --json
```

产出 `{added, removed, changed[id,fields], old_version, new_version}`——**只报 id 与变更字段**,
规则正文的真源仍在 `constitution.rules.json`,changelog 只是可读投影。
