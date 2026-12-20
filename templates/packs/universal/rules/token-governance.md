---
scope: on_demand
description: "Activate whenever adding or editing any Skill, Rule, or AGENTS.md routing table: enforces token budgets, thin-shell skills, and SSOT sync."
tier: stable
---

# Token Budget Governance & Thin-Shell Routing

1. **Keep always-on rules minimal**: New or split rules must default to `scope: on_demand` with a clear, non-overlapping `description`. Reserve `scope: always` for non-negotiable global guardrails (default cap: ≤ 3 rules, ≤ 8 KB total).
2. **Thin-shell Skills + lazy references**: Keep every `SKILL.md` ≤ 4 KB as a compact routing entrypoint (trigger boundaries, hard guardrails, stage table). Move long checklists and examples into `references/*.md`.
3. **Single Source of Truth (SSOT)**: After adding or editing a Rule or Skill, update the root `AGENTS.md` index and run `adapter_compile.py` to refresh all IDE adapters. Maintain each threshold or command in one place only.
4. **Inspect summaries before raw dumps**: Avoid loading multi-megabyte logs or bulk raw assets directly; summarize or slice first.
5. **Verify before committing**: Run `token_budget_gate.py` and `check_adapters.py` after any rule or skill change.
