#!/usr/bin/env bash
# 从项目包重建各工具薄壳（软链 + CLAUDE.md 一行 import）。
# 项目包由 resolve_pack.py 发现，禁止写死项目名。
# 用法：./scripts/ai-config/link_adapters.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
if [[ -d "$SCRIPT_DIR/../../.agents" ]]; then
  ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
else
  ROOT="$(cd "$SCRIPT_DIR/../../../.." && pwd)"
fi
cd "$ROOT"

case "${1:-}" in
  --check)
    exec "$ROOT/.agents/kit/scripts/ai-config/check_adapters.sh"
    ;;
  "")
    ;;
  *)
    echo "用法: $0 [--check]" >&2
    exit 2
    ;;
esac

RESOLVE="$ROOT/.agents/kit/scripts/ai-config/resolve_pack.py"
if [[ ! -f "$RESOLVE" ]]; then
  RESOLVE="$ROOT/scripts/ai-config/resolve_pack.py"
fi
eval "$(python3 "$RESOLVE" --export-shell --root "$ROOT")"
PACK="$PACK_PATH"

if [[ ! -d "$PACK/skills" && ! -d "$PACK/agents" && ! -d "$PACK/rules" ]]; then
  echo "缺少 $PACK_REL/{skills,agents,rules} 至少其一，拒绝建壳" >&2
  exit 1
fi

echo "==> 适配层 ← $PACK_REL"

mkdir -p "$ROOT/.cursor/rules" "$ROOT/.cursor/hooks" "$ROOT/.claude"

rel_from() {
  python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' "$1" "$2"
}

if [[ -d "$PACK/skills" ]]; then
  ln -sfn "$(rel_from "$PACK/skills" "$ROOT/.cursor")" "$ROOT/.cursor/skills"
  if [[ -d "$ROOT/.claude/skills" && ! -L "$ROOT/.claude/skills" ]]; then
    rm -rf "$ROOT/.claude/skills"
  fi
  ln -sfn "$(rel_from "$PACK/skills" "$ROOT/.claude")" "$ROOT/.claude/skills"
fi
if [[ -d "$PACK/agents" ]]; then
  ln -sfn "$(rel_from "$PACK/agents" "$ROOT/.cursor")" "$ROOT/.cursor/agents"
  ln -sfn "$(rel_from "$PACK/agents" "$ROOT/.claude")" "$ROOT/.claude/agents"
fi

find "$ROOT/.cursor/rules" -maxdepth 1 \( -type f -o -type l \) \
  ! -name '.DS_Store' -delete
if [[ -d "$PACK/rules" ]]; then
  for src in "$PACK/rules/"*.md; do
    [[ -f "$src" ]] || continue
    name="$(basename "$src")"
    [[ "$name" == "README.md" ]] && continue
    base="${name%.md}"
    ln -sfn "$(rel_from "$src" "$ROOT/.cursor/rules")" "$ROOT/.cursor/rules/${base}.mdc"
  done
  if [[ -f "$PACK/rules/README.md" ]]; then
    ln -sfn "$(rel_from "$PACK/rules/README.md" "$ROOT/.cursor/rules")" \
      "$ROOT/.cursor/rules/README.md"
  fi
fi

if [[ -L "$ROOT/.cursor/hooks" ]]; then
  rm -f "$ROOT/.cursor/hooks"
fi
mkdir -p "$ROOT/.cursor/hooks"
if [[ -d "$PACK/hooks" ]]; then
  chmod +x "$PACK/hooks/"*.sh 2>/dev/null || true
  for src in "$PACK/hooks/"*; do
    [[ -f "$src" ]] || continue
    name="$(basename "$src")"
    ln -sfn "$(rel_from "$src" "$ROOT/.cursor/hooks")" "$ROOT/.cursor/hooks/${name}"
  done
fi

printf '%s\n' '@AGENTS.md' >"$ROOT/CLAUDE.md"

echo "✅ 已重建"
echo "   pack: $PACK_REL"
[[ -L "$ROOT/.cursor/skills" ]] && echo "   .cursor/skills  → $(readlink "$ROOT/.cursor/skills")"
[[ -L "$ROOT/.cursor/agents" ]] && echo "   .cursor/agents  → $(readlink "$ROOT/.cursor/agents")"
echo "   CLAUDE.md       → @AGENTS.md"
