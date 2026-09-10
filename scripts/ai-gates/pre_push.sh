#!/usr/bin/env bash
# 本机 pre-push 快反馈：扫【实际被推送的提交】宪法违规 + 规范一致性。
# 不替代 CI pr-gate（CI 仍跑完整 analyze / ratchet）。
#
# 触发范围：
#   - 作为 git pre-push hook 运行（stdin 非 tty）：读推送 ref，
#     扫 <remote_sha>..HEAD（新分支则退化对默认分支 origin/main|master）。
#   - 手动在终端运行（stdin 是 tty）：退化为扫暂存区 --staged，不阻塞等输入。
#
# 用法：
#   ./scripts/ai-gates/pre_push.sh
#   ./scripts/ai-config/install_local_hooks.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

ZERO="0000000000000000000000000000000000000000"

resolve_default_base() {
  local c
  for c in origin/main origin/master origin/develop main master; do
    if git rev-parse --verify "$c" >/dev/null 2>&1; then
      printf '%s' "$c"; return 0
    fi
  done
  return 1
}

BASE=""
# 仅当作为 hook 运行（stdin 非 tty）才读推送 ref；手动运行时不读，避免阻塞。
if [ ! -t 0 ]; then
  while read -r _localref localsha _remoteref remotesha; do
    [ -z "${localsha:-}" ] && continue
    [ "$localsha" = "$ZERO" ] && continue            # 删除分支：无需扫
    if [ -n "${remotesha:-}" ] && [ "$remotesha" != "$ZERO" ] \
       && git rev-parse --verify "$remotesha" >/dev/null 2>&1; then
      BASE="$remotesha"                              # 推已存在分支：扫相对远端的新增提交
    else
      BASE="$(resolve_default_base || true)"         # 新分支：对默认分支
    fi
  done
fi

if [ -n "$BASE" ]; then
  echo "==> [pre_push] quality_gate --base $BASE --skip-analyze（扫被推送提交）"
  "$ROOT/scripts/ai-gates/quality_gate.sh" --base "$BASE" --skip-analyze
else
  echo "==> [pre_push] quality_gate --staged --skip-analyze（无推送范围，退化扫暂存区）"
  "$ROOT/scripts/ai-gates/quality_gate.sh" --staged --skip-analyze
fi

echo "==> [pre_push] check_ai_consistency"
"$ROOT/scripts/ai-config/check_ai_consistency.sh"

echo "[pre_push] PASS"
