# Core: Stable Foundation Protocols

`core/` is the stable surface of the Kit. Project packs, extensions, and tool adapters may depend on it, while `core/` itself does not depend on any specific tech stack or extension.

| Directory | Purpose |
| --- | --- |
| `schemas/` | Project-level contracts such as `project.meta` |
| `contracts/` | Cross-tool interface contracts between the Kit, project packs, and adapters |
| `cli/` | Stable CLI entrypoints for gates, pack resolver, context, upgrade, adapter check, and contract gate |

For project pack boundaries, see [`contracts/kit-project-api.md`](contracts/kit-project-api.md). Every project pack should pass `python3 .agents/kit/core/cli/contract_gate.py --root .`; this command uses Python's standard library only and is suitable right after cloning and at the earliest stage of CI.

The public module boundary of the core CLI consists of the documented command flags, exit codes, and `--json` output in `core/cli/`; the unified output helper is `core/cli/output.py`, and the protocol schema is `core/schemas/cli-output.schema.json`. Internal Python functions and directory structures under `cli/` may be refactored and must not be imported directly by project packs.

Upgrade entrypoints:

```bash
./scripts/ai-config/kit_doctor.sh --json
./scripts/ai-config/kit_migrate.sh --dry-run --from 0.3.1 --to 0.4.0 --json
./scripts/ai-gates/run_compatibility_tests.sh --json
```

`kit_migrate.sh --apply` saves backups in `.kit-migrations/<timestamp>/` and supports `--rollback <backup-dir>`; it never directly overwrites project pack rules or tool adapters.

`scripts/` is retained as a compatibility entrypoint; new integrations should prefer the CLIs and contracts in this directory.
