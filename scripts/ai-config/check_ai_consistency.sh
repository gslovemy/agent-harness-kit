#!/usr/bin/env bash
# 规范入库一致性（可迁移）：kit.version、可选 plugin 正文、可选 bench 覆盖。
# 用法：./scripts/ai-config/check_ai_consistency.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -d "$SCRIPT_DIR/../../.agents" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
else
  ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
fi
cd "$ROOT"

if [[ ! -x "$ROOT/.agents/kit/scripts/ai-config/check_adapters.sh" ]]; then
  echo "FAIL: 缺少适配层检查器" >&2
  exit 1
fi
"$ROOT/.agents/kit/scripts/ai-config/check_adapters.sh"

RESOLVE="$ROOT/.agents/kit/scripts/ai-config/resolve_pack.py"
if [[ ! -f "$RESOLVE" ]]; then
  RESOLVE="$ROOT/scripts/ai-config/resolve_pack.py"
fi
eval "$(python3 "$RESOLVE" --export-shell --root "$ROOT")"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

KIT_VERSION_FILE="$ROOT/.agents/kit/VERSION"
[[ -f "$KIT_VERSION_FILE" ]] || fail "缺少 .agents/kit/VERSION"
[[ -f "$META_FILE" ]] || fail "缺少 project.meta.yaml"
[[ -f "$ROOT/AGENTS.md" ]] || fail "缺少 AGENTS.md"

KIT_VER="$(tr -d ' \t\n\r' < "$KIT_VERSION_FILE")"
[[ -n "$KIT_VER" ]] || fail ".agents/kit/VERSION 为空"

if [[ -n "$KIT_VERSION_META" && "$KIT_VER" != "$KIT_VERSION_META" ]]; then
  fail "kit VERSION (${KIT_VER}) != project.meta.yaml kit.version (${KIT_VERSION_META})"
fi
if [[ -n "$KIT_VERSION_META" ]]; then
  echo "OK kit.version == ${KIT_VER}"
else
  echo "OK skip kit.version (project.meta.yaml 未声明)"
fi

if [[ -n "$PLUGIN_MDC" && -f "$PLUGIN_MDC" ]]; then
  python3 - "$ROOT/AGENTS.md" "$PLUGIN_MDC" <<'PY'
import re
import sys
from pathlib import Path

agents = Path(sys.argv[1]).read_text()
mdc_path = Path(sys.argv[2])
mdc = mdc_path.read_text()
m = re.match(r"^---\r?\n.*?\r?\n---\r?\n(?:\r?\n)?", mdc, flags=re.S)
if not m:
    print(f"FAIL: {mdc_path} 缺少 YAML frontmatter", file=sys.stderr)
    raise SystemExit(1)
if mdc[m.end() :] != agents:
    print(f"FAIL: AGENTS.md 与 {mdc_path} 正文不一致", file=sys.stderr)
    print("请运行 ./scripts/ai-config/sync_plugin.sh（若使用 Cursor Plugin）", file=sys.stderr)
    raise SystemExit(1)
print(f"OK AGENTS.md == {mdc_path} (body)")
PY
else
  echo "OK skip plugin agents mdc (未安装 Cursor Plugin)"
fi

if [[ -f "$CONSTITUTION_RULES" && -d "$CASES_DIR" ]]; then
  python3 - "$CONSTITUTION_RULES" "$CASES_DIR" <<'PY'
import json
import sys
from pathlib import Path

rules_path = Path(sys.argv[1])
cases_dir = Path(sys.argv[2])
rules = json.loads(rules_path.read_text())
ids = [r.get("id") for r in (rules.get("rules") or []) if r.get("id")]
expects = [
    p for p in cases_dir.glob("*/expect.json") if p.parent.name != "_template"
]
if not expects:
    print("OK skip bench coverage (尚无 cases)")
    raise SystemExit(0)
covered: set[str] = set()
for expect in expects:
    covered.update(json.loads(expect.read_text()).get("violation_ids") or [])
missing = [i for i in ids if i not in covered]
if missing:
    print(
        "FAIL: constitution 规则缺少 fail-case violation_ids: " + ", ".join(missing),
        file=sys.stderr,
    )
    print(f"请在 {cases_dir} 补 seed.diff + expect.json", file=sys.stderr)
    raise SystemExit(1)
print("OK constitution rules covered by benchmarks:", ",".join(ids))
PY
else
  echo "OK skip bench coverage (无 rules 或 cases 目录)"
fi

echo "[check_ai_consistency] PASS"
