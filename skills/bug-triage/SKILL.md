---
name: bug-triage
description: >-
  Bug 定位与最小补丁。入口 $fix_bugs；mode 分流
  triage|archive|verify|regress|split。触发：bug 修复、问题排查、复测。
---

# Bug Triage（通用骨架）

按 **mode** 执行；编码约束见 `AGENTS.md`。

## mode

| mode | 含义 | 改代码 |
|------|------|--------|
| `triage` | 首次排查 | 确认后可改 |
| `archive` | 往工单追加评论（原样） | **否** |
| `verify` | 修复后验收 | **否** |
| `regress` | 仍复现 / 二次修 | 确认后可改 |
| `split` | 原问题好、关联新问题 | 默认否 |

触发：`$fix_bugs`（默认 triage）、`$fix_archive`、`mode: verify` 等。

## 原则

- 参数决定路径，禁止猜意图
- 最小 diff；交付前 `quality_gate.sh`
- 证据：日志 / 抓包 / 复现步骤（项目包定义工具链）

项目实例：`.agents/<project-id>/skills/*-bug-triage/`。
