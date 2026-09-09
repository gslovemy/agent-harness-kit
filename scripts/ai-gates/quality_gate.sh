#!/usr/bin/env bash
# Deterministic quality gate: constitution_scan + optional project analyze_cmd.
# analyze_cmd / file_glob 来自 project.meta.yaml，不写死语言。
#
# Usage:
#   ./scripts/ai-gates/quality_gate.sh
#   ./scripts/ai-gates/quality_gate.sh --skip-analyze
#   ./scripts/ai-gates/quality_gate.sh --base origin/main
#   ./scripts/ai-gates/quality_gate.sh --staged
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

SKIP_ANALYZE=0
BASE_REF=""
STAGED=0
SCAN_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --skip-analyze) SKIP_ANALYZE=1; shift ;;
    --base)
      BASE_REF="${2:-}"
      SCAN_ARGS+=(--base "$BASE_REF")
      shift 2
      ;;
    --staged)
      STAGED=1
      SCAN_ARGS+=(--staged)
      shift
      ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; exit 2 ;;
  esac
done

RESOLVE="$ROOT/.agents/kit/scripts/ai-config/resolve_pack.py"
if [[ ! -f "$RESOLVE" ]]; then
  RESOLVE="$ROOT/scripts/ai-config/resolve_pack.py"
fi
eval "$(python3 "$RESOLVE" --export-shell --root "$ROOT")"
FILE_GLOB="${FILE_GLOB:-*}"
ANALYZE_CMD="${ANALYZE_CMD:-}"
ANALYZE_SCOPED="${ANALYZE_SCOPED:-false}"

echo "==> [quality_gate] constitution_scan"
EVO_DIR="${PACK_PATH}/evolution"
mkdir -p "$EVO_DIR"
SCAN_ARGS+=(--json-out "$EVO_DIR/last-scan.json")
set +e
bash "$ROOT/scripts/ai-gates/constitution_scan.sh" "${SCAN_ARGS[@]+"${SCAN_ARGS[@]}"}"
scan_code=$?
set -e
if [[ -f "$ROOT/scripts/ai-gates/evolve_propose.py" ]]; then
  python3 "$ROOT/scripts/ai-gates/evolve_propose.py" archive-last --root "$ROOT" || true
fi
if [[ "$scan_code" -ne 0 ]]; then
  echo "[quality_gate] constitution_scan 未通过（last-scan.json 已写入 $EVO_DIR）" >&2
  exit "$scan_code"
fi

list_changed() {
  if [[ "$STAGED" -eq 1 ]]; then
    git diff --cached --name-only --diff-filter=ACMR -- "$FILE_GLOB"
  elif [[ -n "$BASE_REF" ]]; then
    git diff "${BASE_REF}...HEAD" --name-only --diff-filter=ACMR -- "$FILE_GLOB"
  else
    git diff HEAD --name-only --diff-filter=ACMR -- "$FILE_GLOB"
  fi
}

analyze_is_skip() {
  local cmd
  cmd="$(printf '%s' "$ANALYZE_CMD" | tr '[:upper:]' '[:lower:]')"
  [[ -z "$ANALYZE_CMD" || "$cmd" == "skip" || "$cmd" == "none" ]]
}

if [[ "$SKIP_ANALYZE" -eq 1 ]]; then
  echo "==> [quality_gate] analyze SKIPPED (--skip-analyze)"
elif analyze_is_skip; then
  echo "==> [quality_gate] analyze SKIPPED (project.meta.yaml analyze_cmd empty/skip)"
else
  echo "==> [quality_gate] analyze: $ANALYZE_CMD"
  if [[ -n "${ANALYZE_PATHS:-}" ]]; then
    # shellcheck disable=SC2086
    eval "$ANALYZE_CMD" $ANALYZE_PATHS
  elif [[ "$ANALYZE_SCOPED" == "true" ]]; then
    mapfile -t CHANGED < <(list_changed || true)
    EXISTING=()
    for f in "${CHANGED[@]+"${CHANGED[@]}"}"; do
      [[ -f "$f" ]] && EXISTING+=("$f")
    done
    if [[ ${#EXISTING[@]} -gt 0 && ${#EXISTING[@]} -le 40 ]]; then
      echo "    scoped to ${#EXISTING[@]} changed file(s) ($FILE_GLOB)"
      eval "$ANALYZE_CMD" "${EXISTING[@]}"
    else
      echo "    full analyze (changed count=${#EXISTING[@]})"
      eval "$ANALYZE_CMD"
    fi
  else
    eval "$ANALYZE_CMD"
  fi
fi

echo "[quality_gate] PASS"
