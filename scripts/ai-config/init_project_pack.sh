#!/usr/bin/env bash
# 从 kit 模板初始化新项目包 .agents/<project-id>/
# 用法：
#   ./scripts/ai-config/init_project_pack.sh my-app [--template generic|Flutter|TypeScript|Python]
#   ./scripts/ai-config/init_project_pack.sh my-app --link
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
KIT_ROOT="$ROOT/.agents/kit"
GENERIC_TEMPLATE="$KIT_ROOT/templates/generic"
TEMPLATE_NAME="generic"
PROJECT_ID="${1:-}"
DO_LINK=0
shift || true
while [[ $# -gt 0 ]]; do
  case "$1" in
    --link) DO_LINK=1; shift ;;
    --template) TEMPLATE_NAME="${2:-}"; shift 2 ;;
    *) echo "未知参数: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$PROJECT_ID" ]]; then
  echo "用法: $0 <project-id> [--link]" >&2
  exit 1
fi

if [[ ! -d "$GENERIC_TEMPLATE" ]]; then
  echo "缺少 $GENERIC_TEMPLATE" >&2
  exit 1
fi

case "$TEMPLATE_NAME" in
  generic) TEMPLATE_DIR="$KIT_ROOT/templates/generic" ;;
  Flutter|TypeScript|Python) TEMPLATE_DIR="$KIT_ROOT/templates/$TEMPLATE_NAME" ;;
  *) echo "不支持的模板: $TEMPLATE_NAME（可选 generic / Flutter / TypeScript / Python）" >&2; exit 2 ;;
esac

if [[ ! -f "$TEMPLATE_DIR/project.meta.yaml.example" ]]; then
  echo "模板缺少 project.meta.yaml.example: $TEMPLATE_DIR" >&2
  exit 1
fi

DEST="$ROOT/.agents/$PROJECT_ID"
if [[ -e "$DEST" ]]; then
  echo "已存在: $DEST" >&2
  exit 1
fi

echo "==> 初始化项目包: $DEST"
cp -R "$GENERIC_TEMPLATE" "$DEST"
if [[ "$TEMPLATE_NAME" != "generic" ]]; then
  cp "$TEMPLATE_DIR/README.md" "$DEST/README.md"
fi
cp "$KIT_ROOT/constitution.rules.json.example" "$DEST/constitution.rules.json"

KIT_VER="$(tr -d ' \t\n\r' < "$KIT_ROOT/VERSION" 2>/dev/null || echo 0.0.0)"

replace_id() {
  local f="$1"
  [[ -f "$f" ]] || return 0
  if [[ "$(uname)" == Darwin ]]; then
    sed -i '' "s/<project-id>/$PROJECT_ID/g" "$f"
  else
    sed -i "s/<project-id>/$PROJECT_ID/g" "$f"
  fi
}

replace_id "$DEST/PROJECT-CHECKLIST.md"
replace_id "$DEST/README.md"
if [[ -f "$DEST/project.meta.yaml.example" ]]; then
  replace_id "$DEST/project.meta.yaml.example"
  mv "$DEST/project.meta.yaml.example" "$DEST/project.meta.yaml"
  if [[ "$TEMPLATE_NAME" != "generic" ]]; then
    case "$TEMPLATE_NAME" in
      Flutter) STACK="Flutter"; GLOB="*.dart"; ANALYZE="flutter analyze" ;;
      TypeScript) STACK="TypeScript"; GLOB="*.ts"; ANALYZE="npm run typecheck" ;;
      Python) STACK="Python"; GLOB="*.py"; ANALYZE="python -m pytest" ;;
    esac
    if [[ "$(uname)" == Darwin ]]; then
      sed -i '' "s/stack: \"\"/stack: \"$STACK\"/; s/file_glob: \"\*\"/file_glob: \"$GLOB\"/; s/analyze_cmd: \"skip\"/analyze_cmd: \"$ANALYZE\"/; s/analyze_scoped: false/analyze_scoped: true/" "$DEST/project.meta.yaml"
    else
      sed -i "s/stack: \"\"/stack: \"$STACK\"/; s/file_glob: \"\*\"/file_glob: \"$GLOB\"/; s/analyze_cmd: \"skip\"/analyze_cmd: \"$ANALYZE\"/; s/analyze_scoped: false/analyze_scoped: true/" "$DEST/project.meta.yaml"
    fi
  fi
  if [[ "$(uname)" == Darwin ]]; then
    sed -i '' "s/^  version:.*$/  version: \"$KIT_VER\"/" "$DEST/project.meta.yaml" 2>/dev/null || true
  else
    sed -i "s/^  version:.*$/  version: \"$KIT_VER\"/" "$DEST/project.meta.yaml" 2>/dev/null || true
  fi
fi

mkdir -p "$DEST/skills" "$DEST/agents" "$DEST/hooks" "$DEST/benchmarks/cases"

if [[ ! -f "$ROOT/.github/CODEOWNERS" && -f "$GENERIC_TEMPLATE/CODEOWNERS.example" ]]; then
  mkdir -p "$ROOT/.github"
  cp "$GENERIC_TEMPLATE/CODEOWNERS.example" "$ROOT/.github/CODEOWNERS"
  echo "    created .github/CODEOWNERS（请替换占位 owner）"
fi

if [[ -d "$KIT_ROOT/agents" ]]; then
  rsync -a "$KIT_ROOT/agents/" "$DEST/agents/"
fi
for sk in feature-pipeline bug-triage qa-handoff evolve-gates git-commit-pro arch-de-entropy; do
  if [[ -d "$KIT_ROOT/skills/$sk" ]]; then
    rsync -a "$KIT_ROOT/skills/$sk/" "$DEST/skills/$sk/"
  fi
done
if [[ -d "$KIT_ROOT/hooks" ]]; then
  rsync -a --exclude '.DS_Store' "$KIT_ROOT/hooks/" "$DEST/hooks/"
fi
if [[ -d "$KIT_ROOT/benchmarks/cases" ]]; then
  rsync -a --exclude '.DS_Store' "$KIT_ROOT/benchmarks/cases/" "$DEST/benchmarks/cases/"
fi
if [[ ! -f "$ROOT/AGENTS.md" && -f "$KIT_ROOT/AGENTS.md.template" ]]; then
  cp "$KIT_ROOT/AGENTS.md.template" "$ROOT/AGENTS.md"
  echo "    created AGENTS.md from kit template"
fi

echo "✅ 已创建 $DEST"
echo "   link_adapters / quality_gate / check_ai_consistency 会自动发现该包"
echo "   多包并存时设置 AGENTS_PROJECT_ID=$PROJECT_ID"
echo "   下一步："
echo "   1. 编辑 $DEST/PROJECT-CHECKLIST.md 与根 AGENTS.md"
echo "   2. ./scripts/ai-config/link_adapters.sh"
echo "   3. ./scripts/ai-gates/run_benchmarks.sh"

if [[ "$DO_LINK" -eq 1 ]]; then
  AGENTS_PROJECT_ID="$PROJECT_ID" "$ROOT/scripts/ai-config/link_adapters.sh"
fi
