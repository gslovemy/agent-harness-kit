# Three-Layer Review + Flywheel (Universal)

| Layer | Name | Executor | What It Checks |
|-------|------|----------|----------------|
| **A** | Static Deterministic | `constitution_scan.sh` / linter | Regex-verifiable rules on diff `+` lines |
| **B** | Diff-Aware CI | `quality_gate.sh` + PR workflow | Layer A + language analyze/lint/test (scoped) |
| **C** | LLM | `qa-handoff` / `ReuseCheck` | Architectural consistency, reuse, semantics, QA P0/P1 |

## Flywheel (Mandatory)

1. Violations found in Layer C that are **statically determinable and reusable** → promote into Layer A and register. See [evolution.en.md](evolution.en.md) (`evolve_propose.py` + human confirmation).
2. Non-static checks → keep in `review-checklist` / unit tests; **never** bloat Layer C indefinitely as a gate.
3. Items already covered by Layer A: manual review in Layer C may skip them.
4. **Prohibited**: Agents modifying `constitution.rules.json` / `AGENTS.md` without human confirmation.

## `quality_gate` Conventions

```bash
./scripts/ai-gates/quality_gate.sh
./scripts/ai-gates/quality_gate.sh --base origin/<base>
./scripts/ai-gates/quality_gate.sh --staged
```

**Must** pass before finishing coding or claiming readiness for delivery; on failure, **revise ≤ 2**, if still failing → `blocked`.

Fast local feedback (does not replace CI): `./scripts/ai-gates/pre_push.sh` (`--staged --skip-analyze` + consistency check).

## CI

Provides `.github/workflows/pr-gate.yml` (or equivalent); Layer B enforces hard merge blocking only after being set as a **required check** on the platform. When not set as required, use local `pre-push` as a fallback and disallow auto-merge.
