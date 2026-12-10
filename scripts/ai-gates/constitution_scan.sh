#!/usr/bin/env bash
# Diff ratchet constitution scan (rules: JSON in project pack).
#
# Usage:
#   ./scripts/ai-gates/constitution_scan.sh
#   ./scripts/ai-gates/constitution_scan.sh --base origin/main
#   ./scripts/ai-gates/constitution_scan.sh --staged
#   ./scripts/ai-gates/constitution_scan.sh --rules path/to/constitution.rules.json
#
# Config: .agents/<project>/constitution.rules.json (see project.meta.yaml)
set -euo pipefail

SCRIPT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
exec python3 "$SCRIPT_ROOT/scripts/ai-gates/constitution_scan.py" "$@"
