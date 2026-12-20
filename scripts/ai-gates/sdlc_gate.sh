#!/usr/bin/env bash
# AI-SDLC 追溯门禁编排：对每个 SDLC 需求产物跑 spec_lint + plan_validate + trace_gate。
# 非破坏式：无 SDLC 产物则跳过（退 0），采用工作流前不影响现有提交/CI。
#
# 产物约定（见 .agents/<pack>/sdlc/ 或 kit docs/specs/substrate/sdlc-artifacts.md）：
#   <sdlc_dir>/<req_id>/{spec.json, plan.json, test-cases.json}
#   - 仅 spec.json：只跑 spec_lint
#   - 齐 spec+plan+test-cases：追加 plan_validate（含追溯）+ trace_gate
#
# 用法：
#   ./scripts/ai-gates/sdlc_gate.sh                 # 自动解析 .agents/<pack>/sdlc
#   ./scripts/ai-gates/sdlc_gate.sh <sdlc_dir>      # 指定目录（测试/CI）
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
G="$ROOT/scripts/ai-gates"
if [ -n "${1:-}" ]; then
  SDLC_DIR="$1"
else
  RESOLVER="$ROOT/scripts/ai-config/resolve_pack.py"
  [[ -f "$RESOLVER" ]] || RESOLVER="$ROOT/.agents/kit/scripts/ai-config/resolve_pack.py"
  PACK_REL=""
  if [ -f "$RESOLVER" ]; then
    PACK_REL="$(python3 -c 'import json, subprocess, sys
p = subprocess.run([sys.executable, sys.argv[1]], capture_output=True, text=True)
if p.returncode == 0:
    print(json.loads(p.stdout).get("pack_rel", ""))' "$RESOLVER" 2>/dev/null || true)"
  fi
  if [ -z "$PACK_REL" ]; then
    echo "[sdlc_gate] 未检测到项目包，跳过（工作流未采用）"
    exit 0
  fi
  SDLC_DIR="$PACK_REL/sdlc"
fi

if [ ! -d "$SDLC_DIR" ]; then
  echo "[sdlc_gate] 无 SDLC 产物目录 $SDLC_DIR，跳过（工作流未采用）"
  exit 0
fi

# 可移植遍历（兼容 macOS bash 3.2，无 mapfile）：while-read + 进程替换
found=0
fail=0
while IFS= read -r d; do
  [ -z "$d" ] && continue
  found=1
  req="$(basename "$d")"
  spec="$d/spec.json"; plan="$d/plan.json"; tests="$d/test-cases.json"
  echo "==> [sdlc_gate] $req"
  if [ ! -f "$spec" ]; then
    echo "  ⚠ 缺 spec.json，跳过 $req"
    continue
  fi
  python3 "$G/spec_lint.py" "$spec" || fail=1
  if [ -f "$plan" ] && [ -f "$tests" ]; then
    python3 "$G/plan_validate.py" --plan "$plan" --test-cases "$tests" --spec "$spec" || fail=1
    python3 "$G/trace_gate.py" --spec "$spec" --plan "$plan" --tests "$tests" || fail=1
  else
    echo "  · 仅 spec（无 plan/test-cases），只做 spec_lint"
  fi
done < <(find "$SDLC_DIR" -mindepth 1 -maxdepth 1 -type d | sort)

if [ "$found" -eq 0 ]; then
  echo "[sdlc_gate] $SDLC_DIR 下无需求目录，跳过"
  exit 0
fi

if [ "$fail" -eq 0 ]; then
  echo "[sdlc_gate] PASS"
else
  echo "[sdlc_gate] FAIL" >&2
  exit 1
fi
