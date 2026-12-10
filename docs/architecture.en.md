# Architecture: Kit + Project Pack + Tool Adapters

## Data Flow

```mermaid
flowchart TB
  subgraph Sources["Single Source of Truth (Committed to Git)"]
    AGENTS["AGENTS.md"]
    Pack[".agents/&lt;project-id&gt;/"]
    Kit[".agents/kit/ (Reference)"]
    Gates["scripts/ai-gates/"]
  end
  subgraph Adapters["Thin Adapters (Symlinks — Do Not Hand-Edit)"]
    Cursor[".cursor/skills agents rules"]
    Claude[".claude/skills agents"]
    CLAUDEmd["CLAUDE.md → @AGENTS.md"]
  end
  subgraph Tools["Tools"]
    C["Cursor"]
    CC["Claude Code"]
    X["Codex / Others"]
  end
  AGENTS --> C & CC & X
  Pack --> Cursor & Claude
  link["link_adapters.sh"] --> Adapters
  Gates --> C & CC
```

## Responsibility Boundaries

| Location | What Goes Here | What Does NOT Go Here |
|--------|----------------|-----------------------|
| `AGENTS.md` | Tech stack, universal discipline, glossary, Skill index | Long workflow prose, secrets |
| `.agents/<id>/rules/` | Domain rules, on-demand triggers | Duplicating the full `AGENTS.md` |
| `.agents/<id>/skills/` | Workflow `SKILL.md` + `references/` | Generic methodology (belongs in `kit/docs`) |
| `.agents/<id>/agents/` | Subagent personas | Business code |
| `.agents/kit/` | Reusable skeleton & checklist templates | Project UDIDs, Swagger URLs |
| `scripts/ai-gates/` | Executable gates | LLM prompts |

## Recommended `AGENTS.md` Sections

1. Source-of-truth path table (Constitution / Project Pack / Thin Adapters)
2. Tech stack table
3. Universal discipline (minimal diff, track new files in Git, evidence gates)
4. Domain sections (or pointers to `rules/`)
5. Glossary (user phrasing → Skill / action)
6. Always-on rules index
7. On-demand rules index
8. Skill index
9. Secrets & MCP (paths only, never raw secrets)

## Specialist Routing (Any Project)

Maintain in `skills/feature-pipeline/references/routing.md`:

- Specialist matched → **full-package handoff**, skip the generic pipeline
- No match → Scout → Plan → Code → Gate → Review

## Three-Layer Review

See [review-layers.en.md](review-layers.en.md). Principle: **LLMs do not replace statically verifiable rules**.

Component breakdown (what each directory does and why): [kit-parts.en.md](kit-parts.en.md).

## Migration Checklist

Full-package migration: `AGENTS.md` + `.agents/<id>/` + `scripts/ai-gates/` + `scripts/ai-config/` + `.github/workflows/pr-gate.yml` (if present).

Switching machines: `export_ai_config.sh` → on new machine `import_ai_config.sh` → `link_adapters.sh`.
