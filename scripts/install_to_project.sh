#!/usr/bin/env bash
# 一键将 Agent Workflow Kit（及选定的通用 Skill / 扩展脚本 / 规则预设）安装或增量更新到任意目标项目。
#
# 用法示例：
#   # 1. 对新项目自动探测技术栈并一键初始化（默认安装核心 Skill + git-commit-pro + arch-de-entropy）
#   ./scripts/install_to_project.sh /path/to/my-app
#
#   # 2. 一键启用全套通用 Skill 与扩展脚本（含 ui-parity、web-handoff、patrol、worktree 独立端口脚本）
#   ./scripts/install_to_project.sh /path/to/my-app --skills all --ext patrol,ui-parity,web-handoff
#
#   # 3. 对已接入 Kit 的老项目执行安全增量同步（保留已有业务规则与自定义 Skill）
#   ./scripts/install_to_project.sh /path/to/old-app --update --skills git-commit-pro,arch-de-entropy,web-handoff
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KIT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
BOOTSTRAP="$KIT_ROOT/core/cli/bootstrap.py"

usage() {
  cat <<EOF
用法: $(basename "$0") <目标项目路径> [选项]

一键将 Agent Workflow Kit 安装或增量更新到其他仓库，并自动生成四端（Antigravity / Cursor / Claude Code / Codex）适配薄壳与 AGENTS.md 路由表。

选项:
  --id <project-id>        指定项目包 ID（默认取目标目录名；--update 时自动识别已有项目包）
  --skills <list|all|core> 逗号分隔 Skill（如 all 或 git-commit-pro,arch-de-entropy,ui-parity,web-handoff）
  --ext <list>             逗号分隔启用扩展（如 patrol,ui-parity,web-handoff）
  --packs <list>           逗号分隔预设规则包（默认按技术栈自动推荐，如 universal,frontend-ts）
  --mode <copy|symlink>    安装 .agents/kit 方式（默认 copy；本机调试/实时同步可用 symlink）
  --update                 安全增量更新已有项目（保留项目宪法自定义段、业务规则与自定义 Skill）
  --force                  强制刷新项目包元配置
  --json                   输出机器可读 JSON
  -h, --help               显示帮助
EOF
}

if [[ $# -eq 0 ]] || [[ "${1:-}" == "-h" ]] || [[ "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

TARGET_ROOT="$1"
shift

exec python3 "$BOOTSTRAP" --root "$TARGET_ROOT" --auto "$@"
