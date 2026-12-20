# Using the Kit as a Standalone Repo / Submodule

Standalone repository: **https://github.com/gslovemy/agent-harness-kit** (SSH: `git@github.com:gslovemy/agent-harness-kit.git`).

Always vendor or submodule **only the kit** into `.agents/kit/`. Keep project-specific rules, skills, secrets, and constitutions in your repository's own `.agents/<project-id>/` pack.

## Option A: Git Submodule (Recommended)

In your target repository:

```bash
mkdir -p .agents
git submodule add https://github.com/gslovemy/agent-harness-kit.git .agents/kit
git submodule update --init --recursive
python3 .agents/kit/core/cli/bootstrap.py --root . --auto
```

Preview without writing any files first:

```bash
python3 .agents/kit/core/cli/bootstrap.py --root . --auto --dry-run
```

The kit repo root **is** the kit content (`README.md`, `core/`, `docs/`, `skills/`, …) — do not nest another `kit/` directory inside it.

## Option B: One-Click Copy Install (No Submodule)

Clone the kit anywhere (or `/tmp/ahk`) and run the installer against your project:

```bash
git clone --depth 1 https://github.com/gslovemy/agent-harness-kit.git /tmp/ahk
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo --dry-run
/tmp/ahk/scripts/install_to_project.sh /path/to/your-repo
rm -rf /tmp/ahk
```

## Option C: Multiple Projects in One Monorepo

```text
monorepo/
├── .agents/kit/                # Shared kit (or git submodule)
├── apps/web/.agents/web/
└── apps/api/.agents/api/
```

Each app maintains its own `project.meta.yaml` + `constitution.rules.json` while sharing `.agents/kit/`.

## Upgrading the Kit

1. Update the submodule: `cd .agents/kit && git pull`
2. Sync project metadata and thin adapters (preserves custom rules, skills & constitution):
   ```bash
   .agents/kit/scripts/install_to_project.sh . --update
   ```
3. Run verification gates:
   ```bash
   python3 .agents/kit/core/cli/contract_gate.py --root . --json
   python3 .agents/kit/core/cli/token_budget_gate.py --root . --json
   python3 .agents/kit/core/cli/check_adapters.py --root . --json
   ```

## Removing a Submodule Cleanly

1. Preview and remove Kit-managed adapters & scripts:
   ```bash
   .agents/kit/scripts/install_to_project.sh . --uninstall --dry-run
   .agents/kit/scripts/install_to_project.sh . --uninstall
   ```
2. Remove the git submodule:
   ```bash
   git submodule deinit -f .agents/kit
   git rm -f .agents/kit
   rm -rf .git/modules/.agents/kit
   ```
