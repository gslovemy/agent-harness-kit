#!/usr/bin/env bash
# 从项目包同步生成 Cursor Plugin（可迁移：不写死项目名 / MCP 清单）。
# MCP 真源：.agents/<id>/mcp.plugin.json（可选）
# Plugin 变量：.agents/<id>/plugin.variables.json（可选）
# 用法：
#   ./scripts/ai-config/sync_plugin.sh              # mcp 保持 ${VAR} 占位（推荐入库）
#   ./scripts/ai-config/sync_plugin.sh --with-secrets # 用 secrets.local.env 替换占位
#   ./scripts/ai-config/sync_plugin.sh --install-local
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
RESOLVE="$ROOT/.agents/kit/scripts/ai-config/resolve_pack.py"
if [[ ! -f "$RESOLVE" ]]; then
  RESOLVE="$ROOT/scripts/ai-config/resolve_pack.py"
fi
eval "$(python3 "$RESOLVE" --export-shell --root "$ROOT")"
PACK="$PACK_PATH"
PLUGIN_ROOT="$ROOT/plugins/$PROJECT_ID"
WITH_SECRETS=0
INSTALL_LOCAL=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-secrets) WITH_SECRETS=1; shift ;;
    --install-local) INSTALL_LOCAL=1; shift ;;
    -h|--help)
      sed -n '2,10p' "$0"
      exit 0
      ;;
    *) echo "未知参数: $1" >&2; exit 1 ;;
  esac
done

echo "==> 同步 Cursor Plugin → $PLUGIN_ROOT"
echo "==> 密钥模式: $([[ $WITH_SECRETS -eq 1 ]] && echo 写入真实值 || echo 变量占位)"

rm -rf "$PLUGIN_ROOT"
mkdir -p \
  "$PLUGIN_ROOT/.cursor-plugin" \
  "$PLUGIN_ROOT/rules" \
  "$PLUGIN_ROOT/skills" \
  "$PLUGIN_ROOT/agents" \
  "$PLUGIN_ROOT/hooks" \
  "$PLUGIN_ROOT/scripts" \
  "$PLUGIN_ROOT/assets"

# --- rules（主源项目包 rules/*.md → plugin .mdc）---
if [[ -d "$PACK/rules" ]]; then
  for src in "$PACK/rules/"*.md; do
    [[ -f "$src" ]] || continue
    name="$(basename "$src")"
    [[ "$name" == "README.md" ]] && continue
    cp -p "$src" "$PLUGIN_ROOT/rules/${name%.md}.mdc"
  done
fi

# AGENTS.md → always-on 规则（密钥永不写入 rule）
{
  cat <<EOF
---
description: ${PROJECT_ID} 编码规范主源（自 AGENTS.md 同步）；Cursor / 团队 Plugin 强制加载
alwaysApply: true
---

EOF
  cat "$ROOT/AGENTS.md"
} >"$PLUGIN_ROOT/rules/00-${PROJECT_ID}-agents.mdc"

# --- skills ---
if [[ -d "$PACK/skills" ]]; then
  rsync -a \
    --exclude '.DS_Store' \
    --exclude '__pycache__/' \
    --exclude '.transactions/' \
    --exclude '*.pyc' \
    --exclude 'README.md' \
    --exclude 'lokalise.local.conf' \
    --exclude 'secrets.local.env' \
    "$PACK/skills/" "$PLUGIN_ROOT/skills/"
  rm -f "$PLUGIN_ROOT/skills/README.md" 2>/dev/null || true
fi

# 仅当项目包已有对应密钥文件时才拷（不发明 Lokalise 等业务约定）
if [[ $WITH_SECRETS -eq 1 && -d "$PACK/skills" ]]; then
  shopt -s nullglob
  for conf in "$PACK/skills/"*/config/lokalise.local.conf; do
    rel="${conf#"$PACK/"}"
    dest="$PLUGIN_ROOT/$rel"
    mkdir -p "$(dirname "$dest")"
    cp -p "$conf" "$dest"
  done
  shopt -u nullglob
fi

# --- agents ---
if [[ -d "$PACK/agents" ]]; then
  rsync -a --exclude '.DS_Store' "$PACK/agents/" "$PLUGIN_ROOT/agents/"
fi

# --- hooks：从项目包真源复制（勿拷 .cursor 薄壳软链）---
HOOK_CMDS=()
if [[ -d "$PACK/hooks" ]]; then
  for src in "$PACK/hooks/"*.sh; do
    [[ -f "$src" ]] || continue
    name="$(basename "$src")"
    cp -p "$src" "$PLUGIN_ROOT/scripts/$name"
    HOOK_CMDS+=("$name")
  done
  chmod +x "$PLUGIN_ROOT/scripts/"*.sh 2>/dev/null || true
fi
python3 - "$PLUGIN_ROOT/hooks/hooks.json" "${HOOK_CMDS[@]+"${HOOK_CMDS[@]}"}" <<'PY'
import json
import sys
from pathlib import Path

out = Path(sys.argv[1])
cmds = sys.argv[2:]
payload = {
    "version": 1,
    "hooks": {
        "postToolUse": [{"command": f"./scripts/{name}"} for name in cmds]
    },
}
out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY

# --- mcp：项目包 mcp.plugin.json 为真源；没有则空清单 ---
if [[ -f "$PACK/secrets.local.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$PACK/secrets.local.env"
  set +a
fi
MCP_SRC=""
for cand in "$PACK/mcp.plugin.json" "$PACK/plugin/mcp.json"; do
  [[ -f "$cand" ]] && MCP_SRC="$cand" && break
done
export PLUGIN_MCP_OUT="$PLUGIN_ROOT/mcp.json"
export PLUGIN_WITH_SECRETS="$WITH_SECRETS"
export PLUGIN_MCP_SRC="$MCP_SRC"
python3 - <<'PY'
import os
import re
from pathlib import Path

out = Path(os.environ["PLUGIN_MCP_OUT"])
src = os.environ.get("PLUGIN_MCP_SRC", "").strip()
with_secrets = os.environ["PLUGIN_WITH_SECRETS"] == "1"
if not src:
    empty = '{\n  "mcpServers": {}\n}\n'
    out.write_text(empty, encoding="utf-8")
    Path(str(out) + ".example").write_text(empty, encoding="utf-8")
    raise SystemExit(0)
text = Path(src).read_text(encoding="utf-8")
example = text if text.endswith("\n") else text + "\n"
Path(str(out) + ".example").write_text(example, encoding="utf-8")
if with_secrets:
    def repl(match: re.Match[str]) -> str:
        return os.environ.get(match.group(1), match.group(0))

    text = re.sub(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}", repl, text)
if not text.endswith("\n"):
    text += "\n"
out.write_text(text, encoding="utf-8")
PY
if [[ $WITH_SECRETS -eq 1 && -z "$MCP_SRC" ]]; then
  echo "⚠️  --with-secrets 但项目包没有 mcp.plugin.json（$PACK_REL）" >&2
fi

# --- plugin.json ---
export PLUGIN_JSON_OUT="$PLUGIN_ROOT/.cursor-plugin/plugin.json"
export PLUGIN_VARS_SRC=""
if [[ -f "$PACK/plugin.variables.json" ]]; then
  export PLUGIN_VARS_SRC="$PACK/plugin.variables.json"
fi
export PLUGIN_NAME="$PROJECT_ID"
python3 - <<'PY'
import json
import os
from pathlib import Path

project_id = os.environ["PLUGIN_NAME"]
variables = {"type": "object", "properties": {}}
src = os.environ.get("PLUGIN_VARS_SRC", "").strip()
if src:
    variables = json.loads(Path(src).read_text(encoding="utf-8"))
payload = {
    "name": project_id,
    "displayName": project_id,
    "version": "1.0.0",
    "description": f"{project_id} 编码规范、工作流 Skills、领域 Rules、MCP；团队用 Dashboard Configure 注入变量，本机可用 sync --with-secrets",
    "author": {"name": project_id},
    "keywords": [project_id, "agents"],
    "rules": "./rules/",
    "skills": "./skills/",
    "agents": "./agents/",
    "hooks": "./hooks/hooks.json",
    "mcpServers": "./mcp.json",
    "variables": variables,
}
Path(os.environ["PLUGIN_JSON_OUT"]).write_text(
    json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
)
PY

# 本机写入真实密钥后，避免 git 看到 mcp.json 为“已修改”
if [[ -d "$ROOT/.git" ]]; then
  if [[ $WITH_SECRETS -eq 1 ]]; then
    git -C "$ROOT" update-index --skip-worktree "plugins/${PROJECT_ID}/mcp.json" 2>/dev/null || true
  else
    git -C "$ROOT" update-index --no-skip-worktree "plugins/${PROJECT_ID}/mcp.json" 2>/dev/null || true
  fi
fi

# --- README ---
cat >"$PLUGIN_ROOT/README.md" <<EOF
# ${PROJECT_ID} Cursor Plugin

打包 ${PROJECT_ID} 的 AI 约定：Rules / Skills / Agents / Hooks / MCP。

## 团队安装（推荐）

1. 将本仓库（或 \`plugins/\` 子树）导入 **Cursor Dashboard → Plugins → Team Marketplace**
2. 安装模式建议 **Required** 或 **Default On**
3. 若 mcp 为变量占位：团队管理员在 **Plugins → Configure** 按 \`plugin.variables.json\` 填值

## 本机开发安装

\`\`\`bash
./scripts/ai-config/sync_plugin.sh --install-local
# 或含密钥：
./scripts/ai-config/sync_plugin.sh --with-secrets --install-local
\`\`\`

然后 **Developer: Reload Window**。

## 与项目 \`.cursor/\` 的关系

| 位置 | 用途 |
|------|------|
| 仓库 \`.agents/${PROJECT_ID}/\` + \`AGENTS.md\` | 开发源；\`.cursor/\` / \`.claude/\` 为软链 |
| \`plugins/${PROJECT_ID}/\` | 同步产物；Cursor Plugin / Team Marketplace |
| \`~/.cursor/plugins/local/${PROJECT_ID}\` | 本机软链，便于未进 marketplace 前试用 |

改规范后跑一次 \`sync_plugin.sh\` 再提交 / 刷新 marketplace。
EOF

# --- 仓库级 marketplace（可选导入整个 repo）---
mkdir -p "$ROOT/.cursor-plugin"
cat >"$ROOT/.cursor-plugin/marketplace.json" <<EOF
{
  "name": "${PROJECT_ID}-marketplace",
  "owner": {
    "name": "${PROJECT_ID}"
  },
  "metadata": {
    "description": "${PROJECT_ID} AI 工作流与编码规范",
    "pluginRoot": "plugins"
  },
  "plugins": [
    {
      "name": "${PROJECT_ID}",
      "source": "${PROJECT_ID}",
      "description": "${PROJECT_ID} rules / skills / agents / hooks / MCP"
    }
  ]
}
EOF

# --- 本地安装 ---
if [[ $INSTALL_LOCAL -eq 1 ]]; then
  LOCAL_DIR="${HOME}/.cursor/plugins/local"
  mkdir -p "$LOCAL_DIR"
  ln -sfn "$PLUGIN_ROOT" "$LOCAL_DIR/${PROJECT_ID}"
  echo "==> 已软链: $LOCAL_DIR/${PROJECT_ID} → $PLUGIN_ROOT"
  echo "    请执行 Cursor: Developer: Reload Window"
fi

echo
echo "✅ Plugin 已生成"
echo "   rules:  $(find "$PLUGIN_ROOT/rules" -name '*.mdc' | wc -l | tr -d ' ')"
if [[ -d "$PLUGIN_ROOT/skills" ]]; then
  echo "   skills: $(find "$PLUGIN_ROOT/skills" -mindepth 1 -maxdepth 1 -type d | wc -l | tr -d ' ')"
else
  echo "   skills: 0"
fi
echo "   agents: $(find "$PLUGIN_ROOT/agents" -name '*.md' 2>/dev/null | wc -l | tr -d ' ')"
echo "   mcp:    $PLUGIN_ROOT/mcp.json"
if [[ $WITH_SECRETS -eq 1 ]]; then
  echo
  echo "⚠️  当前为 --with-secrets：含真实密钥，勿推公开仓库或公开 Marketplace"
fi
