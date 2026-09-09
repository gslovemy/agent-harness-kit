#!/usr/bin/env bash
# 本机 pre-push 快反馈（staged constitution + 规范一致性）。
# 给本机 pre-push 用，不替代 CI pr-gate（CI 仍跑完整 analyze / ratchet）。
#
# 用法：
#   ./scripts/ai-gates/pre_push.sh
#   ./scripts/ai-config/install_local_hooks.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

echo "==> [pre_push] quality_gate --staged --skip-analyze"
"$ROOT/scripts/ai-gates/quality_gate.sh" --staged --skip-analyze

echo "==> [pre_push] check_ai_consistency"
"$ROOT/scripts/ai-config/check_ai_consistency.sh"

echo "[pre_push] PASS"
