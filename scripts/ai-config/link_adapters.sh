#!/usr/bin/env bash
# 从项目包真源重建四端工具适配层（Antigravity + Cursor + Claude Code + Codex）。
# 项目包由 resolve_pack.py 自动发现，禁止写死项目名。
# 用法：./scripts/ai-config/link_adapters.sh [--check]
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -d "$SCRIPT_DIR/../../.agents" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
else
  ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
fi
cd "$ROOT"

COMPILER="$ROOT/.agents/kit/core/cli/adapter_compile.py"
if [[ ! -f "$COMPILER" ]]; then
  COMPILER="$SCRIPT_DIR/../../core/cli/adapter_compile.py"
fi

case "${1:-}" in
  --check)
    exec python3 "$COMPILER" --root "$ROOT" --check
    ;;
  "")
    exec python3 "$COMPILER" --root "$ROOT"
    ;;
  *)
    echo "用法: $0 [--check]" >&2
    exit 2
    ;;
esac
