#!/usr/bin/env bash
# 模板：编辑后复制到项目包 hooks/，再由 link_adapters.sh 链到 .cursor/hooks/ 并在 hooks.json 注册
# 环境变量（可选）：
#   STAGE_GLOB='lib/**/*.dart test/**/*.dart'
#   STAGE_EXCLUDE='lib/l10n/'
set -euo pipefail
# postToolUse：匹配 STAGE_GLOB 后 git add 未跟踪新建文件（fail-open）
# 项目包 hooks/ 才是真源；.cursor/hooks 仅为软链。STAGE_GLOB 按语言改。
echo '{"additional_context":"[hook] 请确认新建源文件已 git add，并跑 quality_gate"}'
