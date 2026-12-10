# Agent Workflow Kit

[简体中文](README.md) | **English**

![Agent Workflow Kit](docs/images/01-hero-toolkit.jpg)

> **A Stack-Agnostic, Verifiable AI Engineering Workflow Skeleton** — completely decoupled from specific products or frontend/backend frameworks.
> Whether your repository uses **Python (FastAPI / Django / Flask)**, **Go**, **Node.js / TypeScript (React / Vue / Next / Vite)**, or **Flutter**, you can adopt the same engineering system for rule governance, multi-runtime adapter compilation, deterministic quality gates, and anti-degradation patrol.

📖 **In-Depth Technical Guide (Chinese)**: [docs/agent-workflow-kit-guide.md](docs/agent-workflow-kit-guide.md)

---

## Core Engineering Principles

- **One-Click Bootstrap (Two-Stage Division)**:
  - **Stage 1 (~0.5s, Zero LLM Tokens)**: Pure Python stdlib CLIs profile your tech stack, scaffold universal guardrails, compile four-runtime adapters, and surface Git fix hotspots.
  - **Stage 2 (AI Deep Read via `kit-supplement`)**: Guided by the built-in `kit-supplement` Skill, your AI agent reads hotspot source code and fix diffs to author domain-specific Rules, Skills, and static gates.
- **Single Source of Truth → Four Thin Adapters**: Maintain all engineering rules exclusively in `.agents/<project-id>/`. Scripts deterministically compile/link thin adapters for **Antigravity, Cursor, Claude Code, and Codex** — zero config drift.
- **On-Demand Loading & Token Budget Guardrails**: Track B Rules default to `on_demand` path-scoped loading; Track C thin-shell Skills enforce `SKILL.md ≤ 4 KB` (with details split into `references/`), guarded by `token_budget_gate.py`.
- **Deterministic "Courtroom" Gates**: Layer A static regex gates (diff `+` lines only, zero legacy noise) + Layer B diff-aware CI + Layer C LLM semantic review, paired with read-only `Scout → Plan` (L0–L3 risk tiers) before writing code.
- **Flywheel Evolution & Anti-Degradation Ratchet**: Promote recurring Layer C findings into benchmarked Layer A regex rules (`evolve_propose.py`), and lock quality floors with the pluggable `patrol` engine (four ratchets, blind-eval auto-rollback, and `demote` retirement of dead rules).
- **Onion-Layered Git Commits**: Built-in `git-commit-pro` workflow enforcing inside-out architectural commits with verified command evidence.

---

## Three-Layer Architecture

Target repository layout after adoption:

```text
<your-repo>/
├── AGENTS.md                   # Global constitution & SSOT routing index
├── CLAUDE.md                   # Thin entrypoint (@AGENTS.md, generated)
├── .agents/
│   ├── kit/                    # 1. Universal Kit: shared across repos, versioned independently
│   ├── <project-id>/           # 2. Project Pack (SSOT): rules / skills / agents / constitution / benchmarks / evolution
│   └── rules/, skills/         # 3. Antigravity thin adapters (generated — do not hand-edit)
├── .cursor/                    # 3. Cursor thin adapters (.mdc rules & symlinks — do not hand-edit)
├── .claude/                    # 3. Claude Code thin adapters (generated — do not hand-edit)
└── scripts/ai-gates/, ai-config/
```

Internal modular layout of this repository (machine-readable spec in [`kit.layout.json`](kit.layout.json)):

```text
agent-workflow-kit/
├── core/                       # Stable protocols: JSON Schemas, contracts, and stdlib Python CLIs
├── extensions/                 # Pluggable extensions: patrol / sdlc-trace / evolution / benchmarks / metrics / review-orchestration / web-handoff / ui-parity (frontend-only, opt-in)
├── templates/                  # Language & pack templates: generic / Python / TypeScript / Flutter / packs/{universal,frontend-ts}
├── skills/                     # Reusable thin-shell Skills (feature-pipeline / bug-triage / qa-handoff / evolve-gates / git-commit-pro / arch-de-entropy / kit-*)
├── agents/ & schemas/          # Read-only Scout & Planner definitions and YAML contracts
└── docs/                       # Architecture, review layers, risk tiers, version memory, and bounded evolution docs
```

---

## 5-Minute Quickstart

### 1. Install or Incrementally Update in Any Repository

```bash
# One-click install into your target project (auto-detects stack & recommended packs)
./scripts/install_to_project.sh /path/to/your-project

# Install all universal skills and optional extensions (ui-parity is frontend-only)
./scripts/install_to_project.sh /path/to/your-project --skills all --ext patrol,web-handoff

# Safe incremental update for an existing project (preserves custom rules, skills & constitution)
./scripts/install_to_project.sh /path/to/your-project --update
```

Or mount `.agents/kit` as a Git submodule (see [`SUBMODULE.md`](SUBMODULE.md)):

```bash
git submodule add https://github.com/gslovemy/agent-workflow-kit.git .agents/kit
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

### 2. Three-Track Gap Scan & Supplement

```bash
# Scan dependency drift and Git fix hotspots (auto-filters doc/.agents noise)
python3 .agents/kit/core/cli/supplement.py scan --root . --json

# Track A: Static regex gate candidate + benchmark seed (review and merge into constitution.rules.json)
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track A --id no-ts-ignore \
  --desc "Disallow new @ts-ignore" --pattern '@ts-ignore' --seed-line '// @ts-ignore' \
  --seed-file 'src/app.ts' --path-glob 'src/**/*.ts' --json

# Track B: On-demand path-scoped Rule (auto-populates globs)
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track B --id guard-core-module \
  --desc "Core module regression guardrails" --globs 'src/core/**/*.ts' --json

# Track C: Thin-shell Skill (<= 4 KB + references + test-prompts)
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track C --id release-checklist \
  --desc "Release verification workflow" --json

# Validate budgets/contracts and sync AGENTS.md + four-runtime adapters
python3 .agents/kit/core/cli/supplement.py apply --root . --json
```

> 💡 **Best Practice**: Right after `bootstrap`, trigger the built-in **`kit-supplement`** Skill in your AI IDE so the agent reads your hotspot source code and Git fix history to populate real domain Rules, Skills, and static gates.

### 3. Run Deterministic Gates & Optional Patrol

```bash
# Contract, token budget, adapter sync, incremental diff gate, and rule benchmarks
python3 .agents/kit/core/cli/contract_gate.py --root . --json
python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
python3 .agents/kit/core/cli/check_adapters.py --root . --json
./.agents/kit/scripts/ai-gates/quality_gate.sh --skip-analyze --json
./.agents/kit/scripts/ai-gates/run_benchmarks.sh

# Optional: pluggable periodic patrol & anti-degradation ratchet (off by default)
python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only
python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions
```

---

## Documentation Index

| Document | Topic |
| :--- | :--- |
| [docs/agent-workflow-kit-guide.md](docs/agent-workflow-kit-guide.md) | Comprehensive Guide with Hand-Drawn Illustrations (ZH) |
| [docs/architecture.md](docs/architecture.md) | Three-Layer Architecture & Data Flow |
| [docs/kit-parts.md](docs/kit-parts.md) | Component Breakdown & Design Rationale |
| [docs/review-layers.md](docs/review-layers.md) | Three-Layer Review (A/B/C) & `C → A` Flywheel |
| [docs/evolution.md](docs/evolution.md) | Bounded Self-Evolution & Dead-Rule Retirement |
| [docs/version-memory.md](docs/version-memory.md) | Version Memory, ADRs & Sliced Context Recall |
| [docs/portability.md](docs/portability.md) | Cross-Language Portability Guidelines |
| [core/README.md](core/README.md) & [extensions/README.md](extensions/README.md) | Stable Core Contracts & Pluggable Extensions |

---

## Testing & Versioning

```bash
# Run the full test suite (Python standard library only, zero external dependencies)
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

Semantic version is tracked in [`VERSION`](VERSION) and validated against each adopting repository's `project.meta.yaml`.
