# Using the Kit as a Standalone Repo / Submodule

Standalone repository: **https://github.com/gslovemy/agent-harness-kit** (SSH: `git@github.com:gslovemy/agent-harness-kit.git`)

This monorepo still keeps a `.agents/kit/` copy for reference; **other projects should use a submodule rather than copying the entire `noah-app` repository**.

## Option A: Export Tarball (Fastest)

In the `noah-app` repo:

```bash
./scripts/ai-config/export_kit.sh
# → ../agent-harness-kit-<version>-<date>.tar.gz
```

In the target repository:

```bash
mkdir -p .agents
tar -xzf agent-harness-kit-*.tar.gz -C /tmp
cp -R /tmp/agent-harness-kit/kit .agents/kit
.agents/kit/scripts/install_into_repo.sh
./scripts/ai-config/init_project_pack.sh my-app
```

## Option B: Git Submodule (Recommended)

New project:

```bash
mkdir -p .agents
git submodule add git@github.com:gslovemy/agent-harness-kit.git .agents/kit
git submodule update --init --recursive
.agents/kit/scripts/install_into_repo.sh
./scripts/ai-config/init_project_pack.sh <project-id>
```

The kit repo root IS the kit content (`README.md`, `docs/`, `skills/`, …) — do not nest another `kit/` directory inside it.

3. Record in your project pack: `project.meta.yaml` → align `kit.version` with the submodule commit.

## Option C: Multiple Projects in One Monorepo

```text
monorepo/
├── .agents/kit/           # Shared (or submodule)
├── apps/noah-app/.agents/noah-app/
└── apps/other/.agents/other/
```

Each app maintains its own `project.meta.yaml` + `constitution.rules.json` while sharing the kit skeleton.

## Upgrading the Kit

1. Push changes in the standalone repo; in the business repo run `cd .agents/kit && git pull`
2. Or update the vendored copy in `noah-app` and run `export_kit.sh`
3. Update `kit.version` in `project.meta.yaml`
4. Check `PROJECT-CHECKLIST.md` ("Diffs vs. Kit")
5. Run `scripts/ai-gates/tests/` + the project's `quality_gate.sh`

## Do Not Submodule the Entire `noah-app`

Submodule **only the kit**; keep project packs (rules/skills/secrets) in each business repository.
