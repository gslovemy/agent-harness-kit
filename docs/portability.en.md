# Kit Portability Guidelines (For Other Repositories)

Other teams should **not copy the entire business repository**. Only bring over the Kit + universal scripts, then create a project pack inside your own repository.

## Reusable Layers Aligned with Industry Standards

| Layer | Purpose | Never Hardcode |
| ----- | ------- | -------------- |
| Pack Discovery | `resolve_pack.py` reads `.agents/<id>/project.meta.yaml` | Project name / language |
| Thin Adapters | `link_adapters.sh` symlinks by pack path | Specific project name |
| Quality Gates | `constitution_scan` + `quality_gate` `analyze_cmd` | `flutter analyze` |
| Benchmarks | `run_benchmarks.sh` + optional `benchmarks/extra.sh` | Business cases |
| CI Templates | `pr-gate` / `skill-tests` workflow templates | Toolchain setup |
| Evolution | `evolve_propose.py` handles journal/scaffolding only | Auto-editing `AGENTS.md` |
| Consistency | `kit.version`; compare `AGENTS` body only if Plugin exists | Requiring Cursor Plugin |
| Plugin | `sync_plugin.sh` reads `mcp.plugin.json` from pack | Lark / Lokalise / business MCPs |

Business rules, finance/auth policies, i18n, and device UDIDs **stay in the project pack**, never in the Kit.

## Quick Onboarding for a New Repository

Recommended one-command bootstrap (preview first with `--dry-run`):

```bash
# 1. Attach the kit as a submodule (see SUBMODULE.en.md)
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit

# 2. Preview read-only, then bootstrap project pack, four-IDE adapters & gates
python3 .agents/kit/core/cli/bootstrap.py --root . --auto --dry-run
python3 .agents/kit/core/cli/bootstrap.py --root . --auto

# 3. Verify all gates pass
python3 .agents/kit/core/cli/contract_gate.py --root . --json
./scripts/ai-gates/run_benchmarks.sh
./scripts/ai-gates/quality_gate.sh --skip-analyze
```

For manual step-by-step setup (legacy flow): `.agents/kit/scripts/install_into_repo.sh` → `./scripts/ai-config/init_project_pack.sh my-app` → `./scripts/ai-config/link_adapters.sh`.

Multi-pack coexistence (monorepo):

```bash
AGENTS_PROJECT_ID=my-app ./scripts/ai-config/link_adapters.sh
# or
AGENTS_PACK=.agents/my-app ./scripts/ai-gates/quality_gate.sh
```

## `analyze_cmd`

`analyze_scoped` must be explicitly declared in meta; if omitted, it defaults to `false` (it will not auto-enable just because `flutter analyze` appears in the command).

`project.meta.yaml`:

```yaml
quality_gate:
  file_glob: "*.ts"                 # or *.dart / *.{ts,tsx}
  analyze_cmd: "npm test -- --run"  # skip / none / empty = run constitution only
  analyze_scoped: false             # when true, appends changed files to analyze_cmd
```

## MCP / Plugin (Owned by the Project Pack)

| File | Maintained By |
| ---- | ------------- |
| `.agents/<id>/mcp.plugin.json` | Repo's MCP manifest (`${VAR}` placeholders supported) |
| `.agents/<id>/plugin.variables.json` | Cursor Plugin Configure variables (nullable) |
| `scripts/ai-config/sync_plugin.sh` | Copies / optionally substitutes placeholders with `--with-secrets` |

When `mcp.plugin.json` is absent, an empty `mcpServers` is generated without inventing Lark/Swagger entries.

The repository's `scripts/ai-config/resolve_pack.py` **must be a shim**; the actual implementation lives only in `.agents/kit/scripts/ai-config/resolve_pack.py`. `install_into_repo.sh` writes the shim and does not overwrite it with the kit implementation.

## Do Not

- Hardcode a specific project name, Flutter, Lokalise, or device UDIDs into kit scripts
- Hand-write rule prose in `.cursor/rules` (only symlinks are allowed)
- Assume Cursor Plugin is mandatory (consistency skips plugin checks when absent)
- Overwrite `resolve_pack.py` inside the kit with the shim from `scripts/`
