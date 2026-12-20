# Kit Components: Purpose, Mechanism & Design Rationale

The Kit (`.agents/kit/`, standalone repo [agent-harness-kit](https://github.com/gslovemy/agent-harness-kit)) is a **business-agnostic AI engineering skeleton**.
Business rules, financial logic, device UDIDs, and Swagger URLs **do not belong here** — they belong in `.agents/<project-id>/`.

For a quick overview, see also [architecture.en.md](architecture.en.md) and the root [README.md](../README.md).

---

## Overall Design: Three Layers, Not "One Big Folder"

```text
Kit           Reusable methodology + scripts + empty templates  → Shared across repos, versioned independently
Project Pack  Repo-specific constitution rules & Skill instances → The only layer teams edit
Thin Adapters .cursor / .claude symlinks                         → Paths required by IDEs; never hand-edit
```

**Why Split Them?**

| If Mixed Together | Consequence |
| ----------------- | ----------- |
| Rules written in `.cursor/rules` | Separate copies for Cursor / Claude / Codex; editing one misses the other two |
| Flutter / finance rules hardcoded in Kit | Other teams dare not adopt it, or accidentally copy UDIDs and secret paths |
| Gates rely on LLM "re-reading AGENTS" | Non-deterministic results per session; cannot serve as a CI required check |
| Scout writes code while exploring | Repo modified before plan confirmation; hard to roll back or assign risk tiers |

Below is a directory-by-directory breakdown: **What it does → How it connects at runtime → Why it is designed this way**.

---

## Top-Level Files

### `VERSION`

- **Purpose**: Semantic version of the Kit (e.g., `0.5.0`).
- **Mechanism**: `kit.version` in `project.meta.yaml` must match this file, verified by `check_ai_consistency.sh`.
- **Why**: Vendored copies and submodules drift easily; without pinning versions, you lose track of which skeleton generation a repo uses.

### `README.md` / `README.zh-CN.md` / `SUBMODULE.en.md`

- **Purpose**: How to adopt (submodule / tarball) and why never to submodule an entire business repo.
- **Why**: Keeps onboarding instructions inside the repo rather than buried in chat history.

### `AGENTS.md.template`

- **Purpose**: For new repos without a constitution yet, `init_project_pack.sh` generates a root `AGENTS.md` skeleton (tech stack table, glossary placeholders).
- **Why**: The constitution must live at the **repo root** (readable by all tools), yet the Kit cannot hardcode Flutter or financial clauses for every product.

### `constitution.rules.json.example`

- **Purpose**: Minimal example of gate rules JSON (e.g., `example-no-console`). Copied to the project pack during init and customized.
- **Mechanism**: `constitution_scan.py` reads the project pack's copy and scans diff **`+` lines only**.
- **Why**: Rules are data, not prompts — so they can run in CI and be unit-tested with synthetic diffs; the example must stay language-agnostic rather than binding to `*.dart`.

---

## `docs/` — Methodology (Referenced by Humans or When Authoring Skills)

Not auto-loaded into Cursor (unless copied into the project pack). **Purpose is to establish principles**, avoiding copying the same explanation across ten Skills.

| File | Purpose | Why Standalone |
| ---- | ------- | -------------- |
| `architecture.en.md` | Kit / Project Pack / Thin Adapter data flow | Helps newcomers grasp "SSOT vs. symlinks" first |
| `review-layers.en.md` | Layer A/B/C review & `C → A` flywheel | Prevents treating LLM review as the sole gate |
| `risk-tier.md` *(ZH)* | Plan L0–L3 tiers & when human confirmation is required | Agents must not code finance/auth changes unconfirmed |
| `portability.en.md` | Conventions for migrating to other language repos | Scripts must not hardcode project names |
| `evolution.en.md` | Bounded self-evolution: observe → propose → human confirm | Prevents models from silently altering the constitution |
| `kit-parts.en.md` | This document: component manual | Complements the Quickstart |

---

## `schemas/` — Field Contracts for Scout / Plan

| File | Produced By | What It Constrains |
| ---- | ----------- | ------------------ |
| `scout-brief.schema.yaml` | Scout subagent (read-only) | `exemplar` / `grounding` / `impact_surface`, etc. |
| `plan-spec.schema.yaml` | Planner subagent (read-only) | `risk_tier`, `task_cards` (≤ 5), `needs_user_confirm` |

- **Mechanism**: The parent agent (`feature-pipeline`) consumes subagent YAML as structured output rather than free-form prose.
- **Why**: Without contracts, Scout outputs "maybe edit A or B", making it impossible for Planner to split cards deterministically or verify whether L2 awaited human confirmation. `deprecated` + `replace_with` prevents **using legacy pages as exemplars**.

---

## `agents/` — Subagent Personas (Not Business Code)

| File | Purpose | Hard Constraints |
| ---- | ------- | ---------------- |
| `scout.md` | Narrow the decision space only: find exemplars and target context | **No code edits, no solution design** |
| `planner.md` | `ScoutBrief → PlanSpec` | **No code edits**; L2/L3 must set `needs_user_confirm` |

- **Mechanism**: `feature-pipeline` invokes them via Task/subagent; outputs must conform to `schemas/`.
- **Why split into two read-only roles**: One agent exploring and coding simultaneously skips confirmation and treats "the first file seen" as the design. Read-only + YAML puts the brakes on before coding starts.

Files like `<project>-scout.md` in a project pack are **instances** (with repo-specific paths); the Kit provides neutral templates.

---

## `skills/` — Universal Workflow Skeletons

Skill = SOP with trigger phrases. The Kit only stores **skeletons forkable by any language**; project packs add prefixes (e.g., `app-qa-handoff`) and wire in device/ticket tools.

| Skill | Purpose | Why Standalone |
| ----- | ------- | -------------- |
| `feature-pipeline` | New feature fallback: Routing → Scout → Plan → Code → Gate | Prevents ad-hoc coding when no specialist matches |
| `bug-triage` | Routes by `mode` (`triage`/`archive`/`verify`…) | Fixing a bug and "commenting on a ticket" must not share a path that edits code |
| `qa-handoff` | QA submission: Review → Device walkthrough → Full Gate | "Done" requires an evidence stage; green gates alone do not equal acceptance |
| `evolve-gates` | Promote statically checkable issues into rules | Evolution requires human confirmation, otherwise prompts corrupt rules |
| `git-commit-pro` | Pre-commit 4 checks, onion-layered commits & structured commit template | Prevents mixed-layer commits and unverified vague commit messages |
| `arch-de-entropy` | Repo/module-wide architectural de-entropy, normalization & complexity governance (explicit trigger, paired with `/goal`) | High-privilege multi-round refactoring loops must be isolated from daily pipelines |
| `ui-parity` | High-fidelity UI/Canvas/3D quantitative capture & dual-track parity (paired with `ui-parity` extension) | Enforces measure-first before coding; avoids eyeballing styles and breaking visual consistency |
| `web-handoff` | Local ↔ Web LLM packaging handoff & whitelist write-back (paired with `web-handoff` extension) | Offloads heavy initial drafting and bulk fixes to web LLMs while strictly whitelisting local writes |
| `kit-bootstrap` | Guides the agent through `bootstrap.py` repository onboarding | Lowers cold-start friction for new repos |
| `kit-supplement` | Pairs with `supplement.py` to read Git fix hotspots and author domain rules/gates | Bridges zero-token scaffolding to domain-specific guardrails |
| `kit-patrol` | Pairs with `patrol.py` periodic anti-drift checks (installed with `patrol` extension) | Prevents silent rule degradation over time |

`feature-pipeline/references/` contains **templates**: `routing.template.md` and `project-map.template.md`.
**Why templates**: Routing tables and module maps differ per product; the Kit cannot hardcode `lib/features/finance`.

Specialists (design specs, i18n, packet capture) are **intentionally excluded from the Kit**: they depend on Figma/Lokalise/physical devices and belong in the project pack.

---

## `hooks/` — Post-Edit Reminder Templates

- **Purpose**: Reminds on Cursor `postToolUse` to "git add new files, run gates". `STAGE_GLOB` is customized per language.
- **Mechanism**: Copied to project pack `hooks/` → symlinked to `.cursor/hooks/` by `link_adapters.sh`.
- **Why fail-open & not rule prose**: Hook failures must not block editing; discipline remains governed by `AGENTS.md`. Kit templates do not hardcode `*.dart`.

---

## `core/`, `extensions/` & `templates/` — Core Platform Layers (v0.5)

Machine-readable manifest in [`kit.layout.json`](../kit.layout.json):

- **`core/`**: Stable platform layer (`core/schemas/` JSON Schemas, `core/contracts/`, and zero-dep Python CLIs including `bootstrap.py`, `adapter_compile.py`, `token_budget_gate.py`, `contract_gate.py`, `doctor.py`, and `supplement.py`).
- **`extensions/`**: Opt-in pluggable modules (`patrol`, `web-handoff`, `ui-parity`, `sdlc-trace`, `metrics`, `evolution`, `benchmarks`, `review-orchestration`).
- **`templates/`**: Stack templates (`generic`, `TypeScript`, `Python`, `Flutter`) and rule preset packs (`packs/universal`, `packs/frontend-ts`). Top-level `project-pack.template` is a backward-compatible symlink to `templates/generic`.

Primary entrypoint: `scripts/install_to_project.sh <repo>` (wraps `core/cli/bootstrap.py`, supporting `--dry-run`, `--update`, and `--uninstall`); `scripts/install_into_repo.sh` remains available as the underlying script installer.

---

## `templates/generic/` (symlink `project-pack.template/`) — Empty Project Pack for New Repos

`init_project_pack.sh <id>` copies this directory to `.agents/<id>/`, then you fill in:

| File | Purpose |
| ---- | ------- |
| `PROJECT-CHECKLIST.md` | Completion checklist (constitution, rules, CI, MCP…) |
| `project.meta.yaml.example` | Project ID, `analyze_cmd`, `file_glob`, `kit.version` |
| `mcp.plugin.json` / `plugin.variables.json` | Empty MCP manifest; teams add Figma/Lark themselves |
| `evolution/` | Directory convention for gate observations & promotion proposals |
| `secrets.local.env.example` | Path example only; never stores raw secrets |
| `rules/README.md` | Reminder that domain rules belong here |

**Why copy a template instead of empty `mkdir`**: If `project.meta.yaml` is missing, `resolve_pack.py` cannot locate the pack and all downstream scripts fail blindly.

---

## `benchmarks/` — "Unit Tests" for Gate Rules

- **Purpose**: Each constitution rule is paired with `seed.diff` + `expect.json` (expected fail/pass and violation ID).
- **Mechanism**: `run_benchmarks.sh` runs `constitution_scan.py` on synthetic diffs; `check_ai_consistency` requires every rule ID to be covered by at least one fail case.
- **Why**: Regex edits easily cause false positives or silent misses; without seed diffs, CI cannot verify whether rules still work. The Kit ships only `example-no-console`; business rule cases live in the project pack.

---

## `scripts/` — Executable Layer (Installed into Business Repo `scripts/`)

Install entrypoint: `install_into_repo.sh` (does not overwrite existing GitHub workflows).

### Project Pack Discovery

| File | Purpose | Why |
| ---- | ------- | --- |
| `ai-config/resolve_pack.py` | Reads `AGENTS_PACK` / `AGENTS_PROJECT_ID` / unique `project.meta.yaml` | Scripts must never hardcode a specific project name |
| `ai-config/resolve_pack.shim.py` | Business repo `scripts/ai-config/resolve_pack.py` forwards only to the kit implementation | Avoids two drifting implementations; `export_kit` forbids overwriting kit SSOT with the shim |

### Thin Adapters & Distribution

| File | Purpose |
| ---- | ------- |
| `link_adapters.sh` | **Symlinks** project pack skills/agents/rules/hooks to `.cursor` / `.claude` and generates `CLAUDE.md` |
| `sync_plugin.sh` | Generates `plugins/<id>/` from the project pack (rules & MCP from pack JSONs) |
| `init_project_pack.sh` | Creates a pack from template |
| `check_ai_consistency.sh` | Checks kit version, `AGENTS ↔ Plugin` body sync, and rule benchmark coverage |
| `install_local_hooks.sh` | Optional git `pre-push` → `pre_push.sh` |
| `enable_github_protection.sh` | Attempts to enable GitHub required checks (rejects non-GitHub remotes) |

**Why symlinks**: Tools expect fixed paths; humans edit only the project pack. Hand-editing `.cursor/rules` will be lost or diverge on the next link.

### Quality Gates

| File | Purpose |
| ---- | ------- |
| `constitution_scan.py/.sh` | Layer A: diff `+` lines vs. JSON rules; supports `--json` / `--json-out` |
| `quality_gate.sh` | Layer B: Layer A + project `analyze_cmd`; failures written to `evolution/last-scan.json` |
| `run_benchmarks.sh` | Runs project pack cases + optional `extra.sh` |
| `pre_push.sh` | Fast local check: staged constitution + consistency (typically skips analyze) |
| `evolve_propose.py` | Summarizes journal, checks/scaffolds benchmark cases; **never writes** rules JSON |
| `pr-gate` / `skill-tests` workflow templates | Copy into CI and adjust toolchain setup per language |

**Why scan `+` lines only**: Legacy debt cannot be cleared in one shot; the ratchet only guarantees **new code is no worse than today**.

---

## Runtime Call Chain (During Feature Work)

```text
User prompt
  → Tool loads root AGENTS.md + symlinked project pack skills
  → Matches feature-pipeline
        → agents/scout.md + schemas/scout-brief
        → agents/planner.md + schemas/plan-spec + docs/risk-tier
        → Coding (reads project pack rules)
        → scripts/ai-gates/quality_gate.sh
              → constitution_scan (project pack constitution.rules.json)
              → analyze_cmd (project.meta.yaml)
  → User requests QA → project pack qa-handoff (Kit provides skeleton only)
```

The Kit is **not** symlinked directly into `.cursor/skills` (to avoid two competing SOPs alongside the project pack). It serves as the master template; `init` copies the skill skeletons, and the project pack evolves from there.

---

## Intentionally Excluded from the Kit

| Excluded | Reason |
| -------- | ------ |
| Device UDIDs, design-parity device models | Differ per team |
| Finance / 2FA / market-data rules | Compliance and product-specific |
| Lokalise / Meegle / specific Swagger URLs | Secrets and internal networks |
| Hardcoded Flutter `quality_gate` | Other repos may use `npm test` |

These belong in the project pack's `rules/`, `mcp.plugin.json`, and `project.meta.yaml`.

---

## After Modifying the Kit

1. Bump `VERSION`
2. Align `kit.version` in the business repo's `project.meta.yaml`
3. Push to the standalone `agent-harness-kit` repo (never leave framework changes only in a business repo's vendor copy)
4. Run `run_benchmarks` + `check_ai_consistency`
