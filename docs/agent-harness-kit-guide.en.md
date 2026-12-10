# Agent Harness Kit Deep Dive: One-Click Bootstrap, On-Demand Loading, Courtroom Gates & Anti-Drift Flywheel

![Agent Harness Kit Universal AI Engineering Toolkit (Hand-Drawn Cartoon Sketch)](images/01-hero-toolkit.jpg)

> **Core Positioning**: `agent-harness-kit` is a universal AI coding harness engineering kit **completely decoupled from specific business logic or frontend/backend stacks**. Whether your repository uses Python (FastAPI/Django/Flask), Go, Node.js/TypeScript (React/Vue/Next/Vite), or Flutter, it brings AI-assisted development back from "prompt vibes" onto the track of **deterministic software engineering**.
>
> ⭐ **GitHub Open-Source Repository**: [https://github.com/gslovemy/agent-harness-kit](https://github.com/gslovemy/agent-harness-kit) — If these engineering practices help your team, feel free to leave a **Star**, open an Issue, or submit a PR!

If its core engineering philosophy were summarized in five keywords, they would be:

- **One-Click Bootstrap**: Auto-detect project tech stacks and historical fix hotspots, completing pack initialization and four-runtime adapter sync in 5 minutes.
- **On-Demand Loading**: Strictly control context bloat with `<= 4KB` thin-shell Skills and path-scoped Rules, guarding the token budget red line.
- **Courtroom Gates**: Replace "the model's verbal promise" with deterministic scripts, contract validation, and read-only planning — blocking failures with a red card immediately.
- **Flywheel Evolution**: Distill recurring LLM review findings into static regex rules through the `C → A` flywheel, growing more reliable over time.
- **Anti-Drift Protection**: Enforce periodic patrol and four hard anti-degradation ratchets so rules, Skills, and multi-IDE configs never rot across iterations.

---

## 1. What Is This Repo? Why Use It? What Benefits Does It Deliver?

### 1.1 What Is This Repository?

`agent-harness-kit` is an **AI coding harness and engineering governance suite (Agent Harness)** that installs directly into any business repository.

An important distinction: **it is NOT another multi-agent runtime orchestration framework** (like LangGraph, Dify, or n8n), nor a prompt collection tied to a specific product. Its essence is equipping AI coding assistants like **Cursor, Claude Code, Codex, and Antigravity** with a **verifiable, evolvable engineering skeleton**: packaging single-source rules, four-runtime adapters, token budget caps, deterministic static gates, read-only scout/plan isolation, and anti-drift patrol into a zero-dependency toolchain so AI writes code on deterministic rails.

### 1.2 Why Do Teams Need It?

Once teams integrate Cursor, Claude Code, Codex, or Antigravity into real production development, four chronic issues quickly emerge:

1. **Multi-tool config drift**: Hardcoding rules in `.cursor/rules` or `.claude/` means editing one place misses three others, causing collaboration overhead to spike.
2. **Mixing business facts with universal methodology**: Hardcoding API URLs, secret paths, or framework conventions into generic templates prevents cross-repo reuse and risks leaking secrets.
3. **No "courtroom" gate**: Relying on "ask the AI to double-check" yields different results every session, cannot run in CI, and cannot be regression-tested.
4. **Context rot & rule degradation**: Rules and Skills only grow, consuming more tokens until old rules become "dead rules" and newly edited Skills silently degrade output quality.

### 1.3 What Benefits Does It Deliver?

| Dimension | Pain Points Without a Harness | Actual Gains With `agent-harness-kit` |
| :--- | :--- | :--- |
| **Fast Cold Start** | Days of manual prompt/rule copy-pasting per new repo | **5-minute one-click onboarding**: ~0.5s stdlib CLI zero-token setup + `kit-supplement` AI deep read along Git fix hotspots |
| **Zero Multi-IDE Drift** | Maintaining separate configs for Cursor / Claude Code / Codex | **Single source drives four runtimes**: teams edit `.agents/<project-id>/` only; scripts compile adapters and CI blocks manual edits |
| **Token Savings & Sharp Focus** | Always-on bloated prompts make AI forgetful and expensive | **Strict on-demand loading**: path-scoped Rules + `≤ 4 KB` thin-shell Skills + `token_budget_gate` |
| **Deterministic Zero-Noise Gates** | Relying on LLM self-review floods legacy code with warnings while missing new bugs | **Incremental "courtroom" verdict**: Layer A static regex **scans diff `+` lines only** (zero legacy noise); read-only `Scout → Plan` brakes via L0–L3 risk tiers |
| **Long-Term Compounding** | Same bugs keep recurring in review while rules rot over time | **Anti-drift self-evolution loop**: recurring review findings promote via `C → A` into benchmarked gates, guarded by `patrol` blind-eval rollback & dead-rule `demote` |

---

## 2. Overall Architecture: Three-Layer Separation & "Single Source Driving Four Thin Adapters"

![Three-Layer Architecture and Four-Runtime Thin Adapters (Hand-Drawn Cartoon Sketch)](images/02-three-layer-architecture.jpg)

After adopting `agent-harness-kit`, any frontend or backend repository is cleanly separated into **three layers**:

| Layer | Path | Responsibility Boundary | Maintenance |
| :--- | :--- | :--- | :--- |
| **1. Universal Skeleton (Kit)** | `.agents/kit/` | Stable protocols, JSON Schemas, stdlib Python CLIs & methodology — **bound to zero business logic or tech stack** | Upgraded independently via Git Submodule or tarball; never edit directly in business repos |
| **2. Project Pack (SSOT)** | `.agents/<project-id>/` | Repo's single source of truth: `project.meta.yaml`, on-demand `rules/`, thin-shell `skills/`, read-only `agents/`, `constitution.rules.json` | **The only layer teams maintain daily**, committed with the business repo |
| **3. Thin Adapters** | `.cursor/`, `.claude/`, `CLAUDE.md`, etc. | Symlinks or compiled outputs consumed by each AI IDE / CLI | **Never hand-edit**; always generated by scripts |

Meanwhile, `AGENTS.md` at the repository root acts as the "Global Constitution Index", holding only the tech stack table, universal discipline, glossary routing, Rule/Skill indexes, and local secret path conventions (paths only — never plaintext secrets).

Inside the Kit repository itself, **stable protocols (`core/`)**, **pluggable extensions (`extensions/`)**, and **multi-language templates (`templates/`)** are strictly isolated so optional capabilities never leak back into the core layer.

---

## 3. Core Module Breakdown

To make adoption straightforward for engineering teams, the Kit's core capabilities are broken down into the independent modules below.

### Module 1: One-Click Install & Adaptive Stack Profiling (`install_to_project.sh` + `bootstrap.py`)

The biggest barrier to traditional rule frameworks is "heavy cold-start configuration." `agent-harness-kit` eliminates manual setup with a **two-stage one-click install**:

1. **Skeleton Integration (`install_to_project.sh`)**: Installs the Kit into your target repository and scaffolds the standard `.agents/` directory layout.
2. **Automatic Stack Profiling (`core/cli/bootstrap.py`)**: Scans repository characteristics using Python's standard library only:
   - **Python Backends/Services**: Detects `pyproject.toml`, `requirements.txt`, `uv`, `python3`, FastAPI / Django / Flask, pytest, ruff.
   - **Go Services**: Detects `go.mod` and the Go toolchain.
   - **Node.js / TypeScript (Frontend & Backend)**: Detects `package.json`, package managers (`pnpm` / `yarn` / `npm`), and React, Vue, Next.js, Vite, Three.js, Vitest, Jest, Tailwind CSS, Zustand, Playwright, etc.
   - **Mobile & Universal Fallback**: Detects `pubspec.yaml` (Flutter); if no specific framework matches, falls back to `templates/generic` and `templates/packs/universal`.
   - **Git History Hotspot Scan**: Analyzes high-frequency `fix` directories in Git history to pinpoint fragile modules most needing guardrails.
3. **Two-Stage Division: ~0.5s Deterministic Scaffolding + `kit-supplement` Deep Read**:
   - **Stage 1 (Pure Deterministic CLI, ~0.5s)**: `bootstrap.py` and `supplement.py scan` consume zero LLM tokens, scanning metadata and Git fix frequencies to lay down universal guardrails, four-runtime adapters, and a "hotspot gap radar" in seconds.
   - **Stage 2 (AI On-Demand Source Deep Read)**: Guided by the auto-installed `kit-supplement` Skill, the AI reads business code and historical diffs around the high-frequency fix hotspots and new dependencies flagged by `scan`, then uses `supplement.py scaffold --track <A|B|C>` to author tailored Rules, Skills, and static gates, finishing with `apply` to validate and sync everything.

Additionally, `core/cli/doctor.py`, `core/cli/upgrade.py`, and `core/cli/migrate.py` provide one-click environment health checks, `--dry-run` upgrade rehearsals, and one-click `--rollback` backed by `.kit-migrations/<timestamp>/` if a migration fails.

---

### Module 2: Single Source of Truth & Four-Runtime Thin Adapter Compilation (`adapter_compile.py` + `check_adapters.py`)

Team members may use different AI coding tools, but engineering standards must have only one source of truth:

- **Unified Compilation Mapping (`core/cli/adapter_compile.py` / `scripts/ai-config/link_adapters.sh`)**: Deterministically compiles/symlinks rules, skills, and personas from `.agents/<project-id>/` for **Antigravity, Cursor, Claude Code, and Codex**.
- **Zero-Drift Validation (`core/cli/check_adapters.py` + `core/cli/contract_gate.py`)**: Validates the `project.meta.yaml` contract, Kit version alignment, and adapter sync locally or at the earliest CI stage — preventing manual edits to `.cursor/` or `.claude/` from splitting configurations.

---

### Module 3: On-Demand Loading & Token Budget Control (Track B/C + `token_budget_gate.py`)

Stuffing every guideline into always-on prompts is the #1 cause of dumber, slower AI assistants. The Kit enforces strict "on-demand loading" via **three-track tiered loading** and **hard size caps**:

- **Track B: On-Demand Triggered Rules (`.agents/<id>/rules/<slug>.md`)**: Domain rules such as DB migration conventions, auth middleware standards, or directory-specific refactoring discipline load only when matching file paths or contexts are touched — never polluting global context.
- **Track C: Thin-Shell Skills (`.agents/<id>/skills/<name>/SKILL.md`)**: Standardized SOPs enforce a **≤ 4 KB** cap on the main entrypoint; lengthy references and example scripts live in `references/` alongside `test-prompts/` for trigger verification.
- **Token Budget Gate (`core/cli/token_budget_gate.py`)**: Automatically checks `AGENTS.md`, `always_on` Rules, routing table SSOT, Skill entrypoint sizes, and broken links, locking down context bloat mechanically.

---

### Module 4: Deterministic "Courtroom" Review Layers (A / B / C Gates + Read-Only Isolation)

![Three-Track Governance and Deterministic Gate Pipeline (Hand-Drawn Cartoon Sketch)](images/03-three-track-gates.jpg)

`agent-harness-kit` holds one core principle: **LLMs do not replace statically determinable rules; anything decidable by code must be ruled in court by deterministic programs**.

#### 4.1 Three-Layer Review (`docs/review-layers.en.md`)

| Layer | Name | Executor | Verdict Scope & Characteristics |
| :--- | :--- | :--- | :--- |
| **Layer A** | Static Deterministic | `constitution_scan` (regex engine) | **Scans only added (`+`) lines in Git Diff**; zero false positives on legacy code against `constitution.rules.json`; deterministic red-card blocking |
| **Layer B** | Diff-Aware CI Gate | `scripts/ai-gates/quality_gate.sh` + PR Workflow | Chains Layer A with project-specific language static analysis/tests (`analyze_cmd`); supports `--staged`, `--base`, and `--json` structured verdicts |
| **Layer C** | LLM Semantic Review | Human / Review Agent | Handles only what cannot be made static: architectural consistency, component/service reuse, business logic bugs, and P0/P1 risks (skips items already covered by Layer A) |

#### 4.2 Pre-Coding "Read-Only Brakes": `Scout → Plan → Code → Gate → Review`

To shift verdicts left, the Kit splits exploration and planning in `agents/` and `schemas/` into two **read-only subagents outputting structured YAML**, isolating "gathering context & planning" from "editing code":

- **`scout` (Read-Only)**: Locates code exemplars (`exemplar`) and impact surfaces (`impact_surface`), producing `scout-brief.schema.yaml` — **prohibited from writing code or finalizing designs**.
- **`planner` (Read-Only)**: Breaks work into at most 5 task cards (`task_cards`) and evaluates **L0–L3 risk tiers** — high-risk tiers (L2/L3) involving auth, finance, or core data changes must trigger `needs_user_confirm` and await human approval before any coding begins.

---

### Module 5: AI Recall, Scientific Decision-Making & Obsolete Retirement

AI goes off the rails not because the model isn't smart enough, but because **"relevant history wasn't recalled, decisions lacked boundaries, and obsolete conclusions were never cleaned up."** The Kit establishes a complete information metabolism lifecycle:

#### 5.1 Improving Precision Recall (Sliced On-Demand, Never Full-Dump)
- **Structured Sliced Index Recall (`context_index --slice`)**: Backed by three-layer version memory — **Change-level (`spec/plan`) + Release-level (`releases/*.json`) + Decision-level (`ADR`)** — `scout` uses `--slice` to pull only relevant historical slices by module or `req_id`, saving tokens without missing critical context.
- **Routing Table + On-Demand Triggers (`routing.md` + Track B/C)**: `routing.md` first routes specialist domains to dedicated workflows, combined with path-scoped Rules and `<= 4KB` thin-shell Skills to boost vertical recall accuracy.
- **Auto-Recomputed Derived Artifacts**: `context_index` and `release_manifest` are treated as "build artifacts", recomputed automatically by `pre-commit` / `pre-push` hooks (`--freshness` detects staleness) with zero manual syncing.

#### 5.2 How AI Makes Decisions (Narrow the Space First, Then Tiered Sign-Off)
- **Converge the Decision Space**: `scout` narrows the space and surfaces exemplars; `planner` decomposes tasks under contract and assigns L0–L3 risk tiers so high-risk changes require human confirmation.
- **Decision-Level Memory (`doc/decisions/ADR-NNN.md`)**: When reconstructing context, AI lacks not "what changed" (it's in the diff) but **"why it was decided this way and what alternatives were rejected."** Capturing irreversible technical choices as ADRs referenceable by `req_id` prevents AI from overturning past decisions or rebuilding rejected solutions in new sessions.

#### 5.3 Retiring Obsolete Decisions & Dead Rules
- **Deprecated Code Exemplar Markers (`deprecated: true` + `replace_with`)**: Explicitly flags legacy implementations during `scout` and points to replacement exemplars, stopping AI from imitating outdated patterns.
- **Superseded Decision Chains (`superseded by`)**: ADRs never rewrite history; when an old decision is formally replaced, a new ADR is added and the old one is marked `superseded by`, keeping transitions auditable.
- **Graceful Dead-Rule Retirement (`evolve_propose.py demote`)**: Combined with `patrol` metrics and gate stats, rules that never fire, trigger high false positives, or become obsolete due to architecture changes are `demote`d and cleaned up so they never become context clutter or block valid work.

---

### Module 6: Flywheel Evolution — From LLM Findings to Static Red Lines (`C → A` Flywheel + `evolve_propose.py`)

![Courtroom Gates, Flywheel Evolution & Anti-Drift Ratchets (Hand-Drawn Cartoon Sketch)](images/04-flywheel-patrol.jpg)

If Layer C (LLM or human Review) keeps flagging the same preventable mistake, your engineering system lacks a flywheel that turns "lessons" into "hard rules." The Kit closes this loop via the **`C → A` Flywheel** and **Bounded Self-Evolution (`docs/evolution.en.md`)**:

1. **Observe & Summarize (`evolve_propose.py summarize`)**: Each `quality_gate` run writes `evolution/last-scan.json` and archives failures to `evolution/journal/`, summarizing high-frequency hits and candidate issues.
2. **Scaffold & Regression Test (`evolve_propose.py scaffold` + `run_benchmarks.sh`)**: Auto-generates synthetic diff test cases (`seed.diff` + `expect.json`) for candidate rules and verifies on the benchmark suite that "the new rule catches the violation and existing rules remain intact."
3. **Three-Track Supplement (`core/cli/supplement.py`)**: Through `scan` / `scaffold` / `validate` / `apply`, mature lessons land in **Track A (static gates)**, **Track B (on-demand Rules)**, or **Track C (thin-shell Skills)**.
4. **Bounded Red Line (Human Confirmation Mandatory)**: **Agents are strictly prohibited from modifying `AGENTS.md` or `constitution.rules.json` autonomously.** Whether a regex risks false positives on sibling pages/fixtures or needs `path_globs` narrowing must be approved by a human engineer; one-off typos or architectural taste **stay out of Layer A**.

---

### Module 7: Anti-Drift Protection — Periodic Patrol & Four Hard Ratchets (`extensions/patrol/`)

Many rule repositories "peak at launch and rot within three months." The Kit provides a fully pluggable, zero-side-effect-by-default **`patrol` inspection and anti-degradation self-upgrade extension** that locks quality floors with mechanical ratchets:

#### 6.1 Five Periodic Health Checks
1. Upstream Kit version drift;
2. Token budget, SSOT routing table, and broken doc links;
3. Four-runtime thin adapter drift;
4. Rule gaps around new repo dependencies and high-frequency `fix` directories;
5. Demotion of long-unused "dead rules" (`demote`) and recurrence trend tracking (`measure`).

#### 6.2 Four Hard Anti-Degradation Ratchets (Only Improve, Never Regress)
- **Ratchet 1**: `token_budget_gate` (guards Skill ≤ 4 KB, `always_on` caps, routing SSOT, and zero dead links).
- **Ratchet 2**: Full regression pass on `contract_gate` + `check_adapters` + `benchmarks`.
- **Ratchet 3 (Blind-Eval Judge)**: `evaluators/darwin_adapter.py` scores modified Skills via deterministic `structural` or external `darwin` blind evaluation, **automatically rolling back on any quality regression**.
- **Ratchet 4**: Post-promotion recurrence tracking (`evolve_propose measure`), verifying whether new rules actually reduced repeat failures.

#### 6.3 Three-Tier Execution Policy & Four Pluggable Drivers
- **Three-Tier Policy**: **L1** executes mechanical fixes automatically; **L2** opens an isolated branch/PR for bounded upgrades; **L3** only alerts when constitution red lines are touched — never auto-edits.
- **Four Drivers**: Supports manual runs (`patrol.py run --root .`), `github-actions`, `git-hook` (`post-merge` counter hook), and local `local-launchd` (executes in an isolated `git worktree`, never disturbing the developer's active workspace).

---

### Module 8: Onion-Layered Git Commits & Clean History (`git-commit-pro`)

Even the cleanest code cripples review, rollback, and version-memory traceability if a dozen layers are crammed into one giant commit or mixed with temporary files and unverified edits. The Kit includes language-agnostic `git-commit-pro` standards:

#### 8.1 Four Mandatory Pre-Commit Checks
1. **Change Inventory**: Run `git status --short` and `git diff --stat` to prevent temporary files, logs, build artifacts, or `.env` / secrets from entering Git.
2. **Residue Scan**: Remove debug logs, placeholder test data, and unrelated large files.
3. **Verification Gate**: Confirm unit tests, static analysis/type checks, and build commands actually passed, recording results in the commit body.
4. **Safety Red Line**: Without explicit user confirmation, never run `git push --force`, `git reset --hard`, or unauthorized auto-commits.

#### 8.2 Onion-Layered Commits (Inside-Out, Independently Verifiable)
Never mix different architectural layers into a single commit; split **inside-out** in dependency order so any checked-out commit passes verification independently:
1. **Innermost**: Data models / type definitions / Schemas / core pure logic;
2. **Middle**: Reusable components / service adapters / shared utilities & scripts;
3. **Outer**: Page assembly / API routes / styling & entrypoint wiring;
4. **Verification**: Unit tests, contract tests, benchmark reports & acceptance evidence;
5. **Outermost**: `.agents/` rules, Skills & engineering docs.

#### 8.3 Commit Message Convention (Source of Truth for Version Memory)
- **Subject Line**: `<type>(<scope>): <concise verb phrase>` (typically `feat` / `fix` / `refactor` / `docs` / `test` / `chore`; projects with trace chains may attach `[T-card]` or `R-req_id`). Vague messages like `"update"`, `"wip"`, or `"fix bug"` are forbidden.
- **Body Structure**: Summarize core changes per module, rule updates, and verified command outputs. Clean commits serve as the source of truth for derived version memory like `release_manifest.py`.

---

### Module 9: High-Fidelity Practice Extensions (Universal Handoff vs. Frontend-Only)

Beyond the universal core, `extensions/` distills two suites from high-fidelity production workflows that teams can enable on demand:

#### 9.1 Local ↔ Web LLM Hybrid Handoff (`extensions/web-handoff/`, Universal)
When you need to draft initial modules in bulk or batch-fix defects while dramatically saving local IDE API tokens, use this hybrid pipeline:
- **Context Packaging (`pack-for-web.mjs`)**: Packages specs, relevant source code, and diff summaries for web LLMs in one command via `--scope` / `--src` / `--doc` / `--allow` / `--check-cmd`.
- **Guardrail Validation & One-Click Write-Back (`apply-handoff.mjs`)**: Parses `=== FILE: ... ===` multi-file blocks from clipboard or file, **strictly validates against the `--allow` path whitelist and sensitive-path guardrails**, writes to disk, and immediately runs `--check-cmd` to verify compilation/tests.

#### 9.2 High-Compression Visual Audit & Dual-Track Parity (`extensions/ui-parity/`, ⚠️ Frontend-Only)
> **Scope Notice**: The `ui-parity` extension is **intended solely for frontend and high-fidelity visual reproduction** (Web UI, Canvas, Three.js 3D LookDev, and bilingual UI parity). Backend or pure CLI/library projects do not need and should not enable it.

Traditional visual QA feeds raw DOM styles and full screenshots to LLMs at huge token cost. This extension provides engineered cost-reduction and automated verification scripts:
- **Structured Style Compression (`compact-styles.mjs`)**: Compresses tens of thousands of lines of style audit JSON by **95%+** before model analysis and supports CSS skeleton generation.
- **Triplet Contact Sheet (`make-contact-sheet.mjs`)**: Composites `orig | exact | diff` comparison strips automatically, cutting multimodal image tokens by **85%+**.
- **Dual-Track Diff & Root-Cause Clustering**: `diff-styles.mjs` compares computed styles and outputs `topRootCauses`; `diff-pixels.mjs` runs DOM + 3D Canvas dual-track pixel diffing (`--strict-3d` & `--scenes`); `i18n-audit.mjs` statically scans hardcoded text; `browser-snippets.mjs` and `capture-template.mjs` provide animation freezing, lighting/motion probes, and recapture templates.

---

## 4. 5-Minute Quickstart & Command Cheatsheet

Whether you are a Go/Python backend engineer or a TypeScript/Flutter developer, you can bootstrap with the exact same commands:

```bash
# 1. One-click install skeleton & initialize your project (auto-detects stack & fix hotspots)
./scripts/install_to_project.sh /path/to/your-project
cd /path/to/your-project
python3 .agents/kit/core/cli/bootstrap.py --root .

# 2. Check on-demand loading, token budget, four-runtime adapters & contract integrity
python3 .agents/kit/core/cli/contract_gate.py --root .
python3 .agents/kit/core/cli/token_budget_gate.py --root .
python3 .agents/kit/core/cli/check_adapters.py --root .

# 3. Scan & fill three-track rule gaps (Track A gates / Track B on-demand Rules / Track C thin Skills)
python3 .agents/kit/core/cli/supplement.py scan --root .

# 4. Run "courtroom" verdicts: incremental quality gate & health check
./scripts/ai-gates/quality_gate.sh --staged
./scripts/ai-config/kit_doctor.sh --json

# 5. (Optional) Run Patrol periodic inspection & C→A evolution summary
python3 .agents/kit/extensions/patrol/patrol.py run --root .
python3 scripts/ai-gates/evolve_propose.py summarize
```

---

## 5. Closing Thoughts

The essence of `agent-harness-kit` is replacing **personal memory and model luck** with **engineering discipline**:

- Lowering team adoption friction with **one-click install**, completely stack-agnostic;
- Keeping models sharp with **on-demand loading** and **≤ 4KB thin-shell Skills**;
- Raising a red card before bad code merges with **courtroom gates** (Layer A/B/C + read-only Scout/Plan);
- Ensuring the entire engineering system only moves forward across iterations with **flywheel evolution** and **Patrol anti-degradation ratchets**.

---

### ⭐ Get the Project & Leave a Star

- **GitHub Repository**: [https://github.com/gslovemy/agent-harness-kit](https://github.com/gslovemy/agent-harness-kit)
- If this guide or AI coding harness helps your team, **please give it a Star ⭐** to support ongoing open-source development — and feel free to share your real-world workflows and feedback in GitHub Issues / Discussions for Cursor, Claude Code, Codex, and Antigravity!
