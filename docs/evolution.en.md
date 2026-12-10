# Bounded Self-Evolution (Kit)

"Self-evolution" = turning **recurring, machine-verifiable** issues from "ask the LLM to check again" into "scripts fail red directly".

This is **NOT** letting an agent auto-edit `AGENTS.md`. In finance/auth projects, unconfirmed rule changes are more dangerous than missed checks.

## What Can Be Automated

| Step | Owner | Output |
| ---- | ----- | ------ |
| Observe | `quality_gate` writes `evolution/last-scan.json`; failures archived to `evolution/journal/` | Which **existing** Layer A rules were hit |
| Summarize | `evolve_propose.py summarize` | Frequency; candidate list pending review |
| Scaffold | `evolve_propose.py scaffold` | Benchmark `seed.diff` + `expect.json` |
| Regression | `run_benchmarks.sh` | New rule actually fails red; old rules remain intact |

## What Requires Human Confirmation

- Whether the new `pattern` will false-positive on sibling pages or test fixtures
- Whether `path_globs` should be narrowed
- Final write into `constitution.rules.json` and the promotion registry

## What Should NOT Be Evolved

- Architectural taste or whether to reuse a specific component (keep in Layer C)
- One-off requirements or single-occurrence typos
- Secrets, MCPs, device UDIDs, and other project-specific facts

## Commands

```bash
python3 scripts/ai-gates/evolve_propose.py summarize
python3 scripts/ai-gates/evolve_propose.py check --from .agents/<id>/evolution/candidates/foo.json
python3 scripts/ai-gates/evolve_propose.py scaffold --from .agents/<id>/evolution/candidates/foo.json
```

Trigger phrases are defined in the `evolve-gates` skill (project packs may name it `*-evolve-gates`).
