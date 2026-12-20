# Universal Rule Preset Pack

Stack-agnostic engineering guardrails distilled from real multi-turn AI coding sessions. Installed automatically by `bootstrap.py --packs universal`:

- `rules/token-governance.md`: Enforces `SKILL.md <= 4 KB`, on-demand rule loading, and `AGENTS.md` SSOT routing.
- `rules/branch-and-process-lifecycle.md`: Enforces isolated `git worktree` + feature branches, dedicated dev ports, and post-merge cleanup.
- `rules/factuality-and-baseline.md`: Always-on factuality baseline and mandatory human pause on invariant conflicts.
- `rules/bounded-auto-release.md`: Bounded auto-closure policy when all gates pass with zero unapproved deviations.
- `pitfalls.template.md`: Structured regression ledger scanned by `supplement.py` and `patrol.py`.
