# 派生数据 vs 人工事实：改代码后为什么不用"手工同步"

> 版本记忆的**准确性纪律**。常见担忧:「提测/编码后我还会改代码,改完是不是要同步
> manifest/index 这些数据才不失真?」——答案是**大部分不用**。失真只发生在「手工维护本该
> 自动生成的东西」上。把数据分成两类,各自的维护方式就一目了然。

## 术语:req_id 与任务卡 T*

- **`req_id`**(如 `R-PROFILE-VIP-THEME` 或 Meegle 单号 `R-12345`):一个**需求**的全局唯一
  主键,整条追溯链的根。命名规则见 [`specs/substrate/decisions/adr-convention.md`](specs/substrate/decisions/adr-convention.md) 与 spec。
- **任务卡 `T1/T2/T3…`**:Plan 阶段把一个 `req_id` 拆成的**可独立交付、可独立定风险**的
  子任务(`T`=Task,顺序递增),落在 `plan.json` 的 `cards[]`。每张卡带 `risk_tier` 与
  (高危时)`decision_ref`。`change-manifest` 把每个改动文件挂到某张卡,`trace_gate` 据此
  校验「文件都挂了卡、L3 卡挂了 ADR」。

  层级:`req_id`(需求级) → `T*`(任务级) → 改动文件。

## 两类数据（分清就不失真）

| 数据 | 类别 | 从哪来 | 改代码后怎么办 |
| ---- | ---- | ---- | ---- |
| `release_manifest`（`releases/*.json`） | **派生** | 从 git log + diff 算出来 | **不用手改,重新生成即可** |
| `context_index`（`index.json`） | **派生** | 扫 `lib/**` 源码算出来 | **不用手改,重新扫即可**（`--freshness` 检测过期） |
| `change-manifest`（文件↔卡号） | **半派生** | 当前 diff + 卡号 | 改了文件:要么重算,要么补卡号 |
| **ADR**（决策记录） | **人工事实** | 人写的「为什么这么定」 | **一般不动**;仅当决策本身被推翻,新 ADR + `superseded by` |
| commit message 的 `[R-xxx]` / `T*` | **人工事实** | 提交时写的 | **源头真相**,派生数据全靠它;写错则派生全错 |

**核心洞察:派生数据永远不该手工维护,它是「编译产物」。** 改代码后你不需要「同步」它——
只需**重新生成**,就像改了 `.dart` 重新 `flutter build`。手工同步才会失真,重新生成不会。

**你唯一要手动维护的是三样「人工事实」:**
1. commit message 带对 `[R-xxx]` 与卡号 `T*`（源头,顺手写）;
2. **ADR**——仅当「改代码是因为决策变了」(如原定橙色改蓝色)才新增,标 `superseded by`;
   只是修 bug/调样式、决策没变 → ADR 不动;
3. `change-manifest` 里新文件的卡号归属(新增文件时补一行)。

派生的那些,交给钩子自动重算(见下)。

## 什么时候生成/更新（钉在生命周期卡点，不靠人记得）

```text
① Scout 前     context_index 重扫（--freshness 若过期就重建）
               └─ --slice 按模块/req 召回相关历史，喂给 AI

② Coding 完    change-manifest 生成（diff → 卡号映射）
               └─ trace_gate 校验每个改动文件都挂了卡、L3 卡挂了 ADR

③ 提测前       派生数据全部重算一遍，门禁绿才放行（`qa-handoff`）

④ 改代码后 ★   不手动同步！在 pre-commit / pre-push 钩子里自动重跑
               release_manifest + context_index
               └─ 数据在提交那一刻就跟最新 commit 对齐，天然不失真

⑤ Release 时   release_manifest 冷归档进 releases/vX.json
               └─ 触发 pipeline_archive 对本版 reqs 逐个归档（归档水位线）
```

## 铁律

1. **派生即编译产物**:manifest/index 由脚本从 git/源码现算,禁止手工编辑其内容。
2. **重算而非同步**:改代码后靠 `pre-commit`/`pre-push` 钩子重跑,不靠人「记得同步」。
3. **人工事实只三样**:commit 卡号、ADR（仅决策变时）、新文件卡号归属。其余别碰。
4. **源头写对**:`[R-xxx]`/`T*` 是全链真相源,写错则 `reqs/cards` 空或错、追溯断链。
