#!/usr/bin/env bash
# 通用 mini-benchmark：跑项目包 benchmarks/cases/* 的 constitution 期望。
# 若存在 pack/benchmarks/extra.sh 再跑项目附加校验。
set -euo pipefail

SCRIPT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
if [[ "$SCRIPT_ROOT" == */.agents/kit ]]; then
  ROOT="${SCRIPT_ROOT%/.agents/kit}"
  KIT_ROOT="$SCRIPT_ROOT"
else
  ROOT="$SCRIPT_ROOT"
  KIT_ROOT="$ROOT"
  [[ -d "$ROOT/.agents/kit" ]] && KIT_ROOT="$ROOT/.agents/kit"
fi
cd "$ROOT"

RESOLVE="$KIT_ROOT/scripts/ai-config/resolve_pack.py"
if [[ ! -f "$RESOLVE" ]]; then
  RESOLVE="$ROOT/scripts/ai-config/resolve_pack.py"
fi
eval "$(python3 "$RESOLVE" --export-shell --root "$ROOT")"

CASES="$CASES_DIR"
RULES="$CONSTITUTION_RULES"
SCAN="$ROOT/scripts/ai-gates/constitution_scan.py"
if [[ ! -f "$SCAN" ]]; then
  SCAN="$KIT_ROOT/scripts/ai-gates/constitution_scan.py"
fi
FAIL=0

if [[ ! -d "$CASES" ]]; then
  echo "无 benchmarks: $CASES" >&2
  exit 1
fi

for dir in "$CASES"/*/; do
  [[ -d "$dir" ]] || continue
  name="$(basename "$dir")"
  [[ "$name" == "_template" ]] && continue
  diff="$dir/seed.diff"
  expect="$dir/expect.json"
  [[ -f "$diff" && -f "$expect" ]] || continue

  want="$(python3 -c "import json;print(json.load(open('$expect'))['constitution_scan'])")"
  ids="$(python3 -c "import json;print(','.join(json.load(open('$expect')).get('violation_ids',[])))")"

  set +e
  out="$(python3 "$SCAN" --rules "$RULES" --diff-file "$diff" 2>&1)"
  code=$?
  set -e

  if [[ $code -eq 0 ]]; then
    got="pass"
  else
    got="fail"
  fi

  if [[ "$got" != "$want" ]]; then
    echo "FAIL $name: want constitution_scan=$want got $got"
    echo "$out"
    FAIL=1
    continue
  fi

  if [[ -n "$ids" && "$want" == "fail" ]]; then
    for id in ${ids//,/ }; do
      if ! grep -q "$id" <<<"$out"; then
        echo "FAIL $name: missing violation id $id"
        FAIL=1
      fi
    done
  fi

  echo "OK   $name ($want)"
done

EXTRA="$PACK_PATH/benchmarks/extra.sh"
if [[ -x "$EXTRA" || -f "$EXTRA" ]]; then
  set +e
  bash "$EXTRA"
  extra_code=$?
  set -e
  if [[ $extra_code -eq 0 ]]; then
    echo "OK   extra.sh"
  else
    echo "FAIL extra.sh"
    FAIL=1
  fi
fi

if [[ $FAIL -ne 0 ]]; then
  exit 1
fi
echo "[benchmarks] all cases passed"
