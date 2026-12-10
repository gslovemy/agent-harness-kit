# Universal 通用实战规则预设包

从真实多轮 AI 工程协作踩坑中提炼的通用工程纪律，适用于任意语言与技术栈，可通过 `bootstrap.py --packs universal` 一键装配：

- `rules/token-governance.md`：Skill ≤ 4 KB 薄壳路由、按需加载与 SSOT 门禁规范
- `rules/branch-and-process-lifecycle.md`：独立 `git worktree` 与特性分支、非主干独立端口防冲突、合入后停进程/删 worktree/删分支三清理
- `rules/factuality-and-baseline.md`：事实性底线与冲突强制暂停裁决
- `rules/bounded-auto-release.md`：门禁全绿且仅含白名单偏差时有界自动闭合
- `pitfalls.template.md`：机器可读结构化踩坑台账模板
