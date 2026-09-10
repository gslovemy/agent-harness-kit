#!/usr/bin/env bash
# 本机 pre-commit 快反馈：在生成提交前扫【暂存区】宪法违规（最早介入点）。
# 只跑 constitution_scan（--staged, --skip-analyze），保证每次 commit 够快；
# 完整 flutter analyze / 规范一致性放 pre-push 与 CI，不拖慢提交。
# 违规即非零退出 → git 中止本次提交。绕过：git commit --no-verify（不建议）。
#
# 用法：
#   ./scripts/ai-gates/pre_commit.sh
#   ./scripts/ai-config/install_local_hooks.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

echo "==> [pre_commit] quality_gate --staged --skip-analyze"
"$ROOT/scripts/ai-gates/quality_gate.sh" --staged --skip-analyze

echo "[pre_commit] PASS"
