# 显式入口模板：Skill 真源 + 运行命令薄壳

本 Skill 采用「**Skill 为唯一方法论真源，命令/模式只作显式启动壳**」的设计，避免把长提示词同时复制到多份配置文件中造成漂移。

---

## 方式一：Antigravity（推荐，直接配合 `/goal`）

无需额外命令文件，直接在对话中用 `/goal` 启动长周期自治执行：

```text
/goal 使用 arch-de-entropy Skill 对整个代码库进行系统性架构降熵与复杂度治理。
请在隔离 git worktree 中执行，每批有效改进独立 commit，
产物维护在 .agents/de-entropy/，本次运行预算为最多 10 轮。
```

若只需局部审计（不启动全仓循环）：

```text
按 arch-de-entropy Skill 对 <指定目录/治理域> 做架构熵扫描与方案评估，只输出任务池与首轮方案，先不自动提交。
```

---

## 方式二：Cursor / Claude Code 自定义薄命令（可选）

如果团队希望在 Cursor 或 Claude Code 中保留一键斜杠命令（如 `/de-entropy`），只创建一个 **3～5 行的薄壳命令**，正文指向 `arch-de-entropy` Skill，**禁止复制 Skill 正文**：

```markdown
---
description: 启动全仓架构降熵长周期治理（显式触发）
---

严格按照 `arch-de-entropy` Skill 的规则与十二步闭环执行全仓架构降熵。
在隔离 `git worktree` 中运行，将进度与清单维护在 `.agents/de-entropy/`，
每批完成完整迁移、旧实现清理与全量验证后独立 commit；遇产品或破坏性决策记入待确认清单后继续其余独立任务。
```
