# Agent Harness Kit

**English** | [简体中文](README.zh-CN.md)

[![CI](https://github.com/gslovemy/agent-harness-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/gslovemy/agent-harness-kit/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Zero Dependencies](https://img.shields.io/badge/Python%203-stdlib%20only%20(0%20deps)-green.svg)](core/README.en.md)
[![Version](https://img.shields.io/badge/version-v0.5.0-informational.svg)](VERSION)

**Keep Cursor, Claude Code, Codex, and Antigravity rules in sync from a single source of truth — backed by diff-only CI gates and hard token budgets. Zero external dependencies.**

```text
  .agents/<project>/  (single source of truth: rules, skills, regex gates)
          │
          ├── compile & link ──► AGENTS.md + CLAUDE.md + .cursor/rules/*.mdc + .agents/rules/*.md + .claude/skills
          └── verify in CI   ──► diff-only regex ratchet + token budget gate + adapter drift check
```

---

## See It in 5 Seconds (Zero Install)

Unlike traditional linters that flood you with legacy warnings, `constitution_scan.py` only inspects **newly added (`+`) lines** in a diff. Given [`benchmarks/cases/02-demo-ratchet-context/seed.diff`](benchmarks/cases/02-demo-ratchet-context/seed.diff):

```diff
--- a/src/checkout.ts
+++ b/src/checkout.ts
@@ -10,3 +10,4 @@ export function submitOrder(orderId: string) {
   console.log("legacy debug log — untouched by this PR");
   const receipt = charge(orderId);
+  console.log("new debug leak added by AI:", receipt);
   return receipt;
 }
```

Run directly in this repo (Python 3 stdlib, no install):

```bash
python3 scripts/ai-gates/constitution_scan.py \
  --rules constitution.rules.json.example \
  --diff-file benchmarks/cases/02-demo-ratchet-context/seed.diff
```

Actual output (`~30 ms`, exit code `1`):

```text
[constitution_scan] FAIL — new violations (1), rules=constitution.rules.json.example:
  - example-no-console  src/checkout.ts:12  console.log("new debug leak added by AI:", receipt);

Fix the lines, or add // constitution-allow: <reason> on the same line if intentional.
Ratchet: legacy violations outside this diff are ignored.
```

Line 10 (pre-existing legacy code) is ignored; line 12 (newly introduced) is blocked deterministically in CI.

---

## Try Read-Only on Your Repo in 10 Seconds (Zero Writes)

Preview what `agent-harness-kit` detects in your repository (tech stack, package manager, Git fix hotspots, and exact files it would touch) **without creating or modifying a single file**:

```bash
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo --dry-run
rm -rf /tmp/ahk
```

---

## Measured Before vs. After

All figures below were measured directly on a sample TypeScript + React + Vite repo using Python 3 stdlib CLIs in this repository:

| Metric | Monolithic / Ad-Hoc Setup | With `agent-harness-kit` | Measured Result |
| :--- | :--- | :--- | :--- |
| **Always-on context footprint** | Packing all rules, skills & references into one prompt (`44.1 KB`) | Thin `AGENTS.md` index (`4.6 KB`) + 1 always-on rule (`0.8 KB`) enforced by `token_budget_gate.py` | **`5.4 KB` always-on (~88% smaller)** |
| **Multi-IDE config drift check** | Hand-editing `.cursor/rules`, `CLAUDE.md`, and `AGENTS.md` separately | Single source in `.agents/<id>/`, verified by `check_adapters.py` | **`~40 ms` deterministic drift detection** (exit `1` on tampered `.mdc`, auto-fixed by `adapter_compile.py`) |
| **Legacy codebase noise** | Full-repo static scans block PRs on untouched legacy files | Diff `+`-line ratchet in `constitution_scan.py` | **`0` legacy violations blocked** (only added `+` lines fail) |
| **Repo profiling & dry-run** | Manual rule setup per repository | `install_to_project.sh <repo> --dry-run` | **`~50 ms`, `0` LLM tokens, `0` files written** |

<details>
<summary>Verify gates &amp; measurement methodology</summary>

*Context footprint methodology*: Measured on a sample TypeScript + React + Vite repo after `install_to_project.sh <repo>`: monolithic baseline sums all generated rules, skills & references (`44,064 B` / `44.1 KB`); always-on footprint sums `AGENTS.md` (`4,587 B`) + `factuality-and-baseline.md` (`815 B`) = `5,402 B` (`5.4 KB`, ~88% smaller).

```bash
# 1. Diff-only ratchet demo (exit 1 on line 12 only; line 10 ignored)
python3 scripts/ai-gates/constitution_scan.py \
  --rules constitution.rules.json.example \
  --diff-file benchmarks/cases/02-demo-ratchet-context/seed.diff

# 2. Validate built-in skill budgets (all 11 skills <= 4 KB) & doc links
python3 core/cli/token_budget_gate.py --root . --kit-self --json

# 3. Run the full stdlib test suite (200+ tests)
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

</details>

---

## Quick Comparison (10-Second Positioning)

| Tool | Primary Focus | Multi-IDE Sync (Cursor / Claude / Codex / Antigravity) | Context Budget Gate (CI) | Diff-Only Custom Regex Gate | Read-Only Preview & Safe Uninstall | Runtime Deps |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`agent-harness-kit`** | Repo-level rule compiler + deterministic CI gates | ✅ Compiled & drift-checked | ✅ Hard byte caps | ✅ `+`-line ratchet + benchmarks | ✅ `--dry-run` & `--uninstall` | **None (Python 3 stdlib)** |
| **Plain `AGENTS.md`** | Cross-tool markdown convention | Manual (`CLAUDE.md` / `.cursor` separate) | ❌ | ❌ | N/A | None |
| **`awesome-cursorrules`** | Curated community prompt templates | Cursor-centric | ❌ | ❌ | N/A | None |
| **`superpowers`** | Structured agent workflow skills & TDD habits | Prompt/skill focused | ❌ | ❌ | Plugin/manual | Agent runtime |
| **`spec-kit`** | Spec-driven feature planning workflow | Prompt/CLI templates | ❌ | ❌ | CLI scaffold | Python/CLI |

> **Complementary, not exclusive**: `agent-harness-kit` compiles and enforces your repo's `AGENTS.md` and can run alongside workflow skill packs like `superpowers` or spec frameworks like `spec-kit`.

### When NOT to Use `agent-harness-kit`

- You are writing a small solo script or throwaway prototype where a single `AGENTS.md` is plenty.
- Your whole team uses only one IDE and never hits config drift or context bloat.
- You only need language-level syntax linting (use Ruff, ESLint, Biome, or `golangci-lint` for AST checks; use `constitution_scan.py` for lightweight team/architecture regex rules).

---

## Quickstart: Install, Verify & Safely Uninstall

### 1. Install (One-Click Copy or Git Submodule)

```bash
# Option A: One-click install (auto-detects TypeScript / Python / Go / Flutter)
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo
rm -rf /tmp/ahk

# Option B: Mount as a Git submodule (see SUBMODULE.en.md for full guide)
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

### 2. Run Deterministic Gates (Local or CI)

```bash
# Verify contracts, token budgets, IDE adapter sync, and diff ratchet
python3 .agents/kit/core/cli/contract_gate.py --root . --json
python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
python3 .agents/kit/core/cli/check_adapters.py --root . --json
./.agents/kit/scripts/ai-gates/quality_gate.sh --skip-analyze --json
./.agents/kit/scripts/ai-gates/run_benchmarks.sh
```

### 3. Safe Incremental Update & Reversible Uninstall

Run directly from your installed repo's `.agents/kit/` (or a local clone of `agent-harness-kit`):

```bash
# Safely update kit scripts/adapters while keeping custom rules, skills & constitution
.agents/kit/scripts/install_to_project.sh . --update

# Preview exact paths uninstall would touch (writes/deletes nothing)
.agents/kit/scripts/install_to_project.sh . --uninstall --dry-run

# Remove Kit-managed adapters, scripts & .agents/kit (preserves .agents/<id>/, AGENTS.md & user files)
.agents/kit/scripts/install_to_project.sh . --uninstall

# Full cleanup: also remove .agents/<id>/ and strip Kit tables from AGENTS.md (never deletes custom user rules/scripts)
.agents/kit/scripts/install_to_project.sh . --uninstall --purge-pack
```

> **Uninstall safety guarantees**: Never `rm -rf`s shared directories (`scripts/ai-gates/`, `.cursor/rules/`, `.github/workflows/`), never deletes hand-authored rules or custom `CLAUDE.md` / `CODEOWNERS`, never removes a git submodule `.agents/kit` without printing explicit `git submodule deinit` instructions, and refuses to run inside the standalone kit repo itself.

---

## Repository Layout

All 10 top-level directories grouped by role (machine-readable layer manifest in [`kit.layout.json`](kit.layout.json)):

```text
agent-harness-kit/
├── core/            # Stable platform layer: JSON Schemas (core/schemas/), contracts & zero-dep Python CLIs
├── extensions/      # Optional pluggable modules: patrol, web-handoff, ui-parity, sdlc-trace, metrics, evolution
├── templates/       # Stack templates (TypeScript, Python, Flutter, generic) & rule preset packs (universal, frontend-ts)
│
├── skills/          # 11 reusable thin-shell workflow Skills (each SKILL.md <= 4 KB) copied into project packs
├── agents/          # Read-only Scout & Planner agent role templates
├── schemas/         # YAML output contracts for Scout & Planner subagents (kept top-level for pack compatibility)
├── hooks/           # Optional post-edit helper hooks
├── benchmarks/      # Synthetic diff cases & ratchet demos for rule regression testing
├── scripts/         # Installer entrypoints (install_to_project.sh) + backward-compatible gate/config scripts
│
└── docs/            # Architecture, review layers, portability, guides & archived v0.3 AI-SDLC specs (docs/specs/)
```

> **Language note**: Core CLIs, gates, generated `AGENTS.md`, and default `universal` / `frontend-ts` rule packs are English-first. The 11 optional built-in `skills/*/SKILL.md` workflow bodies are currently Chinese/bilingual and are being translated to English — PRs welcome.

---

## Going Deeper (Optional Advanced Workflows)

Once the basic single-source sync and diff-only gates are running, you can opt into deeper engineering workflows as your repo scales:

<details>
<summary>1. Gap Scanner & Three-Track Rule Scaffolding (<code>supplement.py</code>)</summary>

Scan Git fix hotspots and dependency drift, then scaffold new static gates (Track A), path-scoped on-demand rules (Track B), or `<= 4 KB` thin-shell skills (Track C):

```bash
python3 .agents/kit/core/cli/supplement.py scan --root . --json
python3 .agents/kit/core/cli/supplement.py scaffold --root . --track A --id no-ts-ignore \
  --desc "Disallow new @ts-ignore" --pattern '@ts-ignore' --seed-line '// @ts-ignore' \
  --seed-file 'src/app.ts' --path-glob 'src/**/*.ts' --json
python3 .agents/kit/core/cli/supplement.py apply --root . --json
```

</details>

<details>
<summary>2. Read-Only Scout → Plan (L0–L3 Risk Tiers) & Three-Layer Review</summary>

Separate read-only exploration (`agents/scout.md`) and risk-tiered planning (`agents/planner.md`) from code edits so high-risk changes (auth, billing, schema migrations) pause for human sign-off. Combine Layer A static regex gates, Layer B diff-aware CI, and Layer C semantic review — see [docs/review-layers.en.md](docs/review-layers.en.md) and [docs/risk-tier.md](docs/risk-tier.md) *(ZH)*.

</details>

<details>
<summary>3. Bounded Self-Evolution & Periodic Patrol (Opt-In, Off by Default)</summary>

Promote recurring review findings into benchmarked static rules (`evolve_propose.py`, always human-approved), retire unused rules (`demote`), and optionally run periodic anti-drift checks via GitHub Actions, launchd, or git hooks:

```bash
python3 .agents/kit/extensions/patrol/patrol.py run --root . --mode report_only
python3 .agents/kit/extensions/patrol/patrol.py enable --root . --driver github-actions
```

See [docs/evolution.en.md](docs/evolution.en.md) and [extensions/patrol/README.md](extensions/patrol/README.md) *(ZH)*.

</details>

---

## Documentation Index

| Document | Topic |
| :--- | :--- |
| [docs/agent-harness-kit-guide.en.md](docs/agent-harness-kit-guide.en.md) | Illustrated In-Depth Technical Guide |
| [docs/architecture.en.md](docs/architecture.en.md) | Three-Layer Architecture & Data Flow |
| [docs/kit-parts.en.md](docs/kit-parts.en.md) | Component Manual & Design Rationale |
| [docs/review-layers.en.md](docs/review-layers.en.md) | Three-Layer Review (A/B/C) & Rule Promotion |
| [docs/evolution.en.md](docs/evolution.en.md) | Bounded Self-Evolution & Dead-Rule Retirement |
| [docs/version-memory.en.md](docs/version-memory.en.md) | Version Memory, ADRs & Sliced Context Recall |
| [docs/portability.en.md](docs/portability.en.md) | Cross-Language Portability Guidelines |
| [SUBMODULE.en.md](SUBMODULE.en.md) | Git Submodule & Monorepo Setup |
| [core/README.en.md](core/README.en.md) & [extensions/README.en.md](extensions/README.en.md) | Stable Core Contracts & Pluggable Extensions |

## Testing & License

```bash
# Run the full test suite (Python 3 stdlib only, zero external dependencies)
python3 -m unittest discover -s scripts/ai-gates/tests -p 'test_*.py'
```

Released under the [MIT License](LICENSE). Semantic version is tracked in [`VERSION`](VERSION).
