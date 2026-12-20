#!/usr/bin/env bash
# 一键安装、只读预览、增量更新或安全卸载 Agent Harness Kit。
#
# 用法示例：
#   ./scripts/install_to_project.sh /path/to/your-repo --dry-run
#   ./scripts/install_to_project.sh /path/to/your-repo
#   ./scripts/install_to_project.sh /path/to/your-repo --update
#   ./scripts/install_to_project.sh /path/to/your-repo --uninstall --dry-run
#   ./scripts/install_to_project.sh /path/to/your-repo --uninstall
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BOOTSTRAP="$KIT_ROOT/core/cli/bootstrap.py"

usage() {
  cat <<EOF
Usage: $(basename "$0") <target-repo-path> [options]

Install, preview (--dry-run), incrementally update (--update), or safely uninstall (--uninstall)
Agent Harness Kit and its four-IDE thin adapters (Cursor, Claude Code, Codex, Antigravity).

Options:
  --dry-run                Read-only preview (writes or deletes zero files)
  --id <project-id>        Project pack ID (defaults to repo directory name)
  --skills <list|all|core> Comma-separated skills (e.g. all, core, git-commit-pro,arch-de-entropy)
  --ext <list>             Comma-separated extensions (e.g. patrol,ui-parity,web-handoff)
  --packs <list>           Comma-separated rule packs (auto-detected by default, e.g. universal,frontend-ts)
  --mode <copy|symlink>    Install mode for .agents/kit (default: copy)
  --update                 Safe incremental update (preserves custom rules, skills & constitution)
  --force                  Force-refresh project pack metadata
  --uninstall              Safely remove Kit-managed adapters, scripts & .agents/kit (keeps .agents/<id>/)
  --purge-pack             With --uninstall, also remove .agents/<id>/ and strip Kit tables from AGENTS.md
  --json                   Emit machine-readable JSON output
  -h, --help               Show this help
EOF
}

if [[ $# -eq 0 ]] || [[ "${1:-}" == "-h" ]] || [[ "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

TARGET_ROOT="$1"
shift

HAS_UNINSTALL=0
for arg in "$@"; do
  if [[ "$arg" == "--uninstall" ]]; then
    HAS_UNINSTALL=1
    break
  fi
done

if [[ "$HAS_UNINSTALL" -eq 1 ]]; then
  exec python3 "$BOOTSTRAP" --root "$TARGET_ROOT" "$@"
fi

exec python3 "$BOOTSTRAP" --root "$TARGET_ROOT" --auto "$@"
