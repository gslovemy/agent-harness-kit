# Kit Portability Guidelines (For Other Repositories)

Other teams should **not copy the entire business repository**. Only bring over the Kit + universal scripts, then create a project pack inside your own repository.

## Reusable Layers Aligned with Industry Standards

| Layer | Purpose | Never Hardcode |
| ----- | ------- | -------------- |
| Pack Discovery | `resolve_pack.py` reads `.agents/<id>/project.meta.yaml` | Project name / language |
| Thin Adapters | `link_adapters.sh` symlinks by pack path | `noah-app` |
| Quality Gates | `constitution_scan` + `quality_gate` `analyze_cmd` | `flutter analyze` |
| Benchmarks | `run_benchmarks.sh` + optional `benchmarks/extra.sh` | Business cases |
| CI Templates | `pr-gate` / `skill-tests` workflow templates | Toolchain setup |
| Evolution | `evolve_propose.py` handles journal/scaffolding only | Auto-editing `AGENTS.md` |
| Consistency | `kit.version`; compare `AGENTS` body only if Plugin exists | Requiring Cursor Plugin |
| Plugin | `sync_plugin.sh` reads `mcp.plugin.json` from pack | Lark / Lokalise / business MCPs |

Business rules, finance/auth policies, i18n, and device UDIDs **stay in the project pack**, never in the Kit.

## 5 Steps for a New Repository

```bash
# 1. Attach the kit (submodule or tarball, see SUBMODULE.en.md)
git submodule add git@github.com:gslovemy/agent-harness-kit.git .agents/kit

# 2. Install universal scripts into your repo's scripts/
.agents/kit/scripts/install_into_repo.sh

# 3. Initialize project pack (copies sample constitution + example bench case)
./scripts/ai-config/init_project_pack.sh my-app

# 4. Edit AGENTS.md / rules / analyze_cmd, then build thin adapters
./scripts/ai-config/link_adapters.sh

# 5. Verify all gates pass
./scripts/ai-config/check_ai_consistency.sh
./scripts/ai-gates/run_benchmarks.sh
./scripts/ai-gates/quality_gate.sh --skip-analyze
```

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

- Hardcode `noah-app`, Flutter, Lokalise, or device UDIDs into kit scripts
- Hand-write rule prose in `.cursor/rules` (only symlinks are allowed)
- Assume Cursor Plugin is mandatory (consistency skips plugin checks when absent)
- Overwrite `resolve_pack.py` inside the kit with the shim from `scripts/`
