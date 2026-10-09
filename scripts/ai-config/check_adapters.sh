#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -f "$SCRIPT_DIR/../../.agents/kit/core/cli/check_adapters.py" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
  CLI="$ROOT/.agents/kit/core/cli/check_adapters.py"
else
  ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
  CLI="$ROOT/.agents/kit/core/cli/check_adapters.py"
fi
exec python3 "$CLI" --root "$ROOT"
