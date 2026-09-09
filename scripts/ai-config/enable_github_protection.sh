#!/usr/bin/env bash
# 将 pr-gate + skill-tests 设为 required status checks。
# 私有仓需要 GitHub Pro；公开仓免费账号可用。
#
# 用法：
#   GH_TOKEN=ghp_xxx ./scripts/ai-config/enable_github_protection.sh
#   GH_TOKEN=ghp_xxx REPO=owner/repo BRANCH=main \
#     ./scripts/ai-config/enable_github_protection.sh
#
# 默认 REPO 从 git remote origin 解析（git@ / https）；
# 默认 BRANCH 为当前 HEAD。feature 分支会警告，建议 BRANCH=main 或 develop。
set -euo pipefail

if [[ -z "${GH_TOKEN:-}" ]]; then
  echo "请设置 GH_TOKEN（repo 权限）" >&2
  exit 1
fi

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

parse_origin_repo() {
  local url
  url="$(git remote get-url origin 2>/dev/null || true)"
  if [[ -z "$url" ]]; then
    echo "无法读取 git remote origin，请设置 REPO=owner/repo" >&2
    exit 1
  fi
  python3 -c '
import re
import sys

url = sys.argv[1].strip().rstrip("/")
if url.endswith(".git"):
    url = url[:-4]
host = ""
path = ""
m = re.match(r"^git@([^:]+):(.+)$", url)
if m:
    host, path = m.group(1), m.group(2)
else:
    m = re.match(r"^ssh://([^/]+)/(.+)$", url)
    if m:
        host, path = m.group(1), m.group(2)
    else:
        m = re.match(r"^https?://([^/]+)/(.+)$", url)
        if m:
            host, path = m.group(1), m.group(2)
if not host or not path:
    print("无法解析 origin URL: " + sys.argv[1], file=sys.stderr)
    raise SystemExit(1)
host = host.split("@")[-1]
if host not in {"github.com", "www.github.com"}:
    print(
        f"origin 是 {host}，不是 GitHub。请显式设置 REPO=owner/repo 再开 GitHub branch protection。",
        file=sys.stderr,
    )
    raise SystemExit(1)
print(path)
' "$url"
}

if [[ -z "${REPO:-}" ]]; then
  REPO="$(parse_origin_repo)"
fi

HEAD_BRANCH="$(git rev-parse --abbrev-ref HEAD)"
BRANCH="${BRANCH:-$HEAD_BRANCH}"

case "$HEAD_BRANCH" in
  main|master|develop) ;;
  *)
    echo "警告: 当前分支是 ${HEAD_BRANCH}（feature/工作分支）。保护规则通常应打在 main 或 develop：" >&2
    echo "  BRANCH=main GH_TOKEN=... $0" >&2
    echo "  BRANCH=develop GH_TOKEN=... $0" >&2
    echo "本次将使用 BRANCH=${BRANCH}（可用环境变量覆盖）" >&2
    ;;
esac

code=$(curl --http1.1 -sS -o /tmp/gh-protect.json -w "%{http_code}" -X PUT \
  -H "Authorization: Bearer ${GH_TOKEN}" \
  -H "Accept: application/vnd.github+json" \
  "https://api.github.com/repos/${REPO}/branches/${BRANCH}/protection" \
  -d '{
    "required_status_checks": {
      "strict": true,
      "contexts": ["pr-gate", "skill-tests"]
    },
    "enforce_admins": false,
    "required_pull_request_reviews": null,
    "restrictions": null
  }')

echo "HTTP $code"
python3 - <<'PY'
import json
from pathlib import Path
d = json.loads(Path("/tmp/gh-protect.json").read_text())
if "message" in d and "required_status_checks" not in d:
    print("FAIL:", d["message"])
    raise SystemExit(1)
print("OK contexts:", (d.get("required_status_checks") or {}).get("contexts"))
PY
