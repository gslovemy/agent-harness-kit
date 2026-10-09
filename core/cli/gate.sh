#!/usr/bin/env bash
# Core gate CLI；实现暂由旧 scripts 入口承载，保持现有安装器兼容。
set -euo pipefail

KIT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
ROOT="$(cd "$KIT_ROOT/../.." && pwd)"
exec "$ROOT/scripts/ai-gates/quality_gate.sh" "$@"
