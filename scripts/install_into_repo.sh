#!/usr/bin/env bash
# 将 kit 内通用脚本安装到业务仓库的 scripts/（不覆盖已有 workflow）。
#
# 在业务仓根（已有 .agents/kit）:
#   .agents/kit/scripts/install_into_repo.sh
# 独立 kit 仓装到别的项目:
#   INSTALL_ROOT=/path/to/app .agents/kit/scripts/install_into_repo.sh
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
KIT="$(cd "$HERE/.." && pwd)"

if [[ -n "${INSTALL_ROOT:-}" ]]; then
  ROOT="$(cd "$INSTALL_ROOT" && pwd)"
elif [[ -d "$KIT/../.." && ( -d "$KIT/../../.git" || -d "$KIT/../../scripts" || -f "$KIT/../../AGENTS.md" ) ]]; then
  ROOT="$(cd "$KIT/../.." && pwd)"
else
  echo "Unable to infer target repository root. Run inside a repo with .agents/kit or set INSTALL_ROOT=" >&2
  exit 1
fi

echo "==> install kit scripts -> $ROOT/scripts  (kit=$KIT)"
mkdir -p "$ROOT/scripts/ai-config" "$ROOT/scripts/ai-gates" "$ROOT/.github/workflows"

# 真源在 kit；仓库 scripts/ai-config/resolve_pack.py 必须是 shim
rsync -a --exclude '.DS_Store' --exclude '__pycache__' --exclude '*.pyc' --exclude 'resolve_pack.py' --exclude 'resolve_pack.shim.py' \
  "$HERE/ai-config/" "$ROOT/scripts/ai-config/"
if [[ -f "$HERE/ai-config/resolve_pack.shim.py" ]]; then
  cp -p "$HERE/ai-config/resolve_pack.shim.py" "$ROOT/scripts/ai-config/resolve_pack.py"
elif [[ ! -f "$ROOT/scripts/ai-config/resolve_pack.py" ]]; then
  echo "Missing resolve_pack.shim.py; cannot write repository shim" >&2
  exit 1
fi
chmod +x "$ROOT/scripts/ai-config/resolve_pack.py" 2>/dev/null || true

rsync -a --exclude '.DS_Store' --exclude '__pycache__' --exclude '*.pyc' --exclude '*.template.yml' "$HERE/ai-gates/" "$ROOT/scripts/ai-gates/"
chmod +x "$ROOT/scripts/ai-config/"*.sh "$ROOT/scripts/ai-gates/"*.sh 2>/dev/null || true

if [[ ! -f "$ROOT/.github/workflows/pr-gate.yml" && -f "$HERE/ai-gates/pr-gate.workflow.template.yml" ]]; then
  cp "$HERE/ai-gates/pr-gate.workflow.template.yml" "$ROOT/.github/workflows/pr-gate.yml"
  echo "    created .github/workflows/pr-gate.yml"
fi
if [[ ! -f "$ROOT/.github/workflows/skill-tests.yml" && -f "$HERE/ai-gates/skill-tests.workflow.template.yml" ]]; then
  cp "$HERE/ai-gates/skill-tests.workflow.template.yml" "$ROOT/.github/workflows/skill-tests.yml"
  echo "    created .github/workflows/skill-tests.yml"
fi

echo "OK: Next step: ./scripts/ai-config/init_project_pack.sh <project-id>"
echo "    Or refresh adapters for an existing pack: ./scripts/ai-config/link_adapters.sh"
