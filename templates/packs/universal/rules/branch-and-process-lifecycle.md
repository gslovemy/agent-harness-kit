---
scope: on_demand
description: "开启功能开发、重构或流程优化前创建独立 Git worktree 与特性分支、分配非主干独立端口，以及验收通过合入 main 后强制执行停进程/删 worktree/删分支三清理时激活。"
tier: stable
---

# Git Worktree 隔离、独立端口与合并三清理规范

1. **严禁直接在 `main` 修改或提交未验收改动**：开工前应从最新 `main` 创建独立 `git worktree` 与特性分支（如 `feat/<topic>`、`fix/<topic>`、`refactor/<topic>`、`chore/<topic>`）；单任务串行也须先切特性分支，不得污染主干。
2. **非主干分支必须使用独立端口**：主干默认开发/预览端口（如 `project.meta.yaml` 中 `patrol.dev_ports` 首位端口）专供 `main` 工作区保留；特性分支与 worktree 必须使用独立端口（如通过 `scripts/dev_worktree.sh` 自动避让分配），禁止多任务抢占同一端口或误连主干页面。
3. **合入 `main` = 验收通过**：仅当全部必要单测、构建、静态门禁与独立验收通过（或严格满足自动放行条件）后，方可合入 `main`。
4. **合入后强制三清理**：合入收尾后必须立即执行以下三项并核验：① 终止本工作树启动的本地服务进程与后台任务（仅按工作目录清理，严禁误杀无关服务，并用 `lsof` 核验端口已释放），同时回收临时浏览器空间与清理临时产物；② `git worktree remove <worktree-path>` 移除独立工作树；③ `git branch -d <feature-branch>` 删除已合并特性分支。
5. **收尾汇报**：确认 `main` 工作区与 `git worktree list` 干净、端口已释放后，汇报合入提交哈希与三清理核验结果。
