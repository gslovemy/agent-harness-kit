---
scope: on_demand
description: "Activate before starting feature/refactor work (git worktree, feature branch, dedicated port) and after merging into main (stop servers, remove worktree, delete branch)."
tier: stable
---

# Git Worktree Isolation, Dedicated Ports & Post-Merge Cleanup

1. **Never develop unverified changes directly on `main`**: Start from up-to-date `main` in a dedicated `git worktree` and feature branch (`feat/<topic>`, `fix/<topic>`, `refactor/<topic>`, `chore/<topic>`).
2. **Isolate non-main dev ports**: Reserve default dev ports (from `project.meta.yaml` `patrol.dev_ports`) for `main`; assign distinct ports for feature worktrees (e.g., via `scripts/dev_worktree.sh`) to avoid port collisions.
3. **Merge to `main` = verified**: Merge only after all required tests, builds, static gates, and independent reviews pass.
4. **Three mandatory cleanup steps after merge**: (1) stop local dev processes spawned for this worktree and confirm the port is free; (2) run `git worktree remove <worktree-path>`; (3) run `git branch -d <feature-branch>`.
5. **Report closure**: Confirm a clean `main` working tree, empty stale worktrees, and freed ports alongside the merge commit SHA.
