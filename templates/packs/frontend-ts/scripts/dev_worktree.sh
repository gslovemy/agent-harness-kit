#!/usr/bin/env bash
# 跨项目 Git Worktree 独立开发/预览服务管理脚本（仅清理当前工作树进程，不干扰其他 worktree）。
# 主干分支（main / master）保留默认端口（默认 dev=5173 / preview=4173）；
# 非主干特性分支默认从 5174 / 4174 起自动分配空闲端口，禁止抢占主干默认端口。

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if git -C "$SCRIPT_DIR/.." rev-parse --show-toplevel >/dev/null 2>&1; then
  REPO_ROOT="$(git -C "$SCRIPT_DIR/.." rev-parse --show-toplevel)"
  BRANCH="$(git -C "$REPO_ROOT" rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")"
else
  REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
  BRANCH="unknown"
fi

SAFE_BRANCH="${BRANCH//\//-}"
MODE="dev"
PORT=""
MAIN_DEV_PORT="${KIT_MAIN_DEV_PORT:-5173}"
MAIN_PREVIEW_PORT="${KIT_MAIN_PREVIEW_PORT:-4173}"
FOREGROUND=0
STOP_ONLY=0
CUSTOM_CMD=""

usage() {
  cat <<EOF
用法: $(basename "$0") [选项]

管理当前 Git worktree（分支: $BRANCH）的本地前端服务，自动隔离端口与进程。

选项:
  -p, --port <端口号>       指定服务端口（特性分支禁止占用主干保留端口 $MAIN_DEV_PORT / $MAIN_PREVIEW_PORT）
  -m, --mode <dev|preview>  指定模式（默认: dev）
      --main-port <端口号>  覆盖当前模式的主干保留端口（默认 dev=5173, preview=4173）
      --cmd "<命令>"        自定义启动命令模板（支持 {port} 占位符，默认自动探测 vite/package.json）
  -f, --foreground          前台运行
  -s, --stop                仅停止当前 worktree 对应服务，不重新启动
  -h, --help                显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -p|--port)
      PORT="${2:-}"
      [[ -n "$PORT" && "$PORT" =~ ^[0-9]+$ ]] || { echo "错误: --port 需要数字端口" >&2; exit 1; }
      shift 2
      ;;
    -m|--mode)
      MODE="${2:-}"
      [[ "$MODE" == "dev" || "$MODE" == "preview" ]] || { echo "错误: --mode 仅支持 dev 或 preview" >&2; exit 1; }
      shift 2
      ;;
    --main-port)
      if [[ "$MODE" == "preview" ]]; then MAIN_PREVIEW_PORT="${2:-}"; else MAIN_DEV_PORT="${2:-}"; fi
      shift 2
      ;;
    --cmd)
      CUSTOM_CMD="${2:-}"
      shift 2
      ;;
    -f|--foreground) FOREGROUND=1; shift ;;
    -s|--stop) STOP_ONLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "错误: 未知参数 $1" >&2; usage; exit 1 ;;
  esac
done

is_main_branch() {
  [[ "$BRANCH" == "main" || "$BRANCH" == "master" ]]
}

if ! is_main_branch && [[ "$STOP_ONLY" -eq 0 ]]; then
  if [[ "$PORT" == "$MAIN_DEV_PORT" || "$PORT" == "$MAIN_PREVIEW_PORT" ]]; then
    echo "错误: 端口 $PORT 专供主干工作区保留，当前特性分支 ($BRANCH) 禁止占用。" >&2
    exit 1
  fi
fi

LOG_DIR="$REPO_ROOT/logs"
mkdir -p "$LOG_DIR"
LOG_FILE="$LOG_DIR/${MODE}-${SAFE_BRANCH}.log"
PID_FILE="$LOG_DIR/${MODE}-${SAFE_BRANCH}.pid"

get_pid_cwd() {
  local pid="$1"
  lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | sed -n 's/^n//p' | head -n 1 || true
}

find_repo_server_pids() {
  local pid cmd cwd
  while read -r pid cmd; do
    [[ -z "$pid" ]] && continue
    [[ "$pid" == "$$" || "$pid" == "$PPID" ]] && continue
    if [[ "$cmd" == *"$REPO_ROOT/node_modules/"* ]]; then
      echo "$pid"
      continue
    fi
    cwd="$(get_pid_cwd "$pid")"
    if [[ "$cwd" == "$REPO_ROOT" ]]; then
      echo "$pid"
    fi
  done < <(ps -axo pid=,command= | grep -E "vite(\.js|/bin/vite)|next (dev|start)|pnpm (dev|preview)|npm run (dev|preview)|yarn (dev|preview)" | grep -v grep || true)
}

if [[ -z "$PORT" ]]; then
  while IFS= read -r pid; do
    [[ -z "$pid" ]] && continue
    cmd="$(ps -p "$pid" -o command= 2>/dev/null || true)"
    if [[ "$cmd" =~ (--port|-p)[=\ ]([0-9]+) ]]; then
      PORT="${BASH_REMATCH[2]}"
      break
    fi
  done < <(find_repo_server_pids)
fi

if ! is_main_branch && [[ "$STOP_ONLY" -eq 0 ]]; then
  if [[ "$PORT" == "$MAIN_DEV_PORT" || "$PORT" == "$MAIN_PREVIEW_PORT" ]]; then
    echo "错误: 端口 $PORT 为主干保留端口，当前分支 ($BRANCH) 禁止占用。" >&2
    exit 1
  fi
fi

find_free_port() {
  local p="$1"
  while lsof -nP -iTCP:"$p" -sTCP:LISTEN -t >/dev/null 2>&1; do
    p=$((p + 1))
  done
  echo "$p"
}

if [[ -z "$PORT" ]]; then
  if is_main_branch; then
    PORT=$([[ "$MODE" == "preview" ]] && echo "$MAIN_PREVIEW_PORT" || echo "$MAIN_DEV_PORT")
  else
    BASE_START=$([[ "$MODE" == "preview" ]] && echo $((MAIN_PREVIEW_PORT + 1)) || echo $((MAIN_DEV_PORT + 1)))
    PORT="$(find_free_port "$BASE_START")"
  fi
fi

OLD_PIDS=()
while IFS= read -r pid; do [[ -n "$pid" ]] && OLD_PIDS+=("$pid"); done < <(find_repo_server_pids)
if [[ -f "$PID_FILE" ]]; then
  RECORDED_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [[ -n "$RECORDED_PID" && "$RECORDED_PID" =~ ^[0-9]+$ ]] && kill -0 "$RECORDED_PID" 2>/dev/null; then
    if [[ "$(get_pid_cwd "$RECORDED_PID")" == "$REPO_ROOT" ]]; then
      OLD_PIDS+=("$RECORDED_PID")
    fi
  fi
fi

UNIQUE_PIDS=()
if [[ ${#OLD_PIDS[@]} -gt 0 ]]; then
  while IFS= read -r pid; do [[ -n "$pid" ]] && UNIQUE_PIDS+=("$pid"); done < <(printf '%s\n' "${OLD_PIDS[@]}" | sort -u)
fi

if [[ ${#UNIQUE_PIDS[@]} -gt 0 ]]; then
  echo "正在停止当前 worktree ($BRANCH) 的旧服务进程: ${UNIQUE_PIDS[*]}"
  kill -TERM "${UNIQUE_PIDS[@]}" 2>/dev/null || true
  for _ in $(seq 1 25); do
    STILL_ALIVE=0
    for pid in "${UNIQUE_PIDS[@]}"; do
      kill -0 "$pid" 2>/dev/null && STILL_ALIVE=1
    done
    [[ "$STILL_ALIVE" -eq 0 ]] && break
    sleep 0.2
  done
  for pid in "${UNIQUE_PIDS[@]}"; do
    kill -0 "$pid" 2>/dev/null && kill -KILL "$pid" 2>/dev/null || true
  done
  sleep 0.3
fi
rm -f "$PID_FILE"

if [[ "$STOP_ONLY" -eq 1 ]]; then
  echo "已停止当前 worktree ($BRANCH) 服务。"
  exit 0
fi

OCCUPIED_PIDS="$(lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null || true)"
if [[ -n "$OCCUPIED_PIDS" ]]; then
  echo "错误: 端口 $PORT 已被其他进程占用（未强杀，避免误伤其他工作树）：$OCCUPIED_PIDS" >&2
  exit 1
fi

resolve_start_cmd() {
  if [[ -n "$CUSTOM_CMD" ]]; then
    echo "${CUSTOM_CMD//\{port\}/$PORT}"
    return 0
  fi
  local vite_bin="$REPO_ROOT/node_modules/.bin/vite"
  if [[ -x "$vite_bin" ]]; then
    if [[ "$MODE" == "preview" ]]; then
      echo "\"$vite_bin\" preview --port $PORT --strictPort"
    else
      echo "\"$vite_bin\" --port $PORT --strictPort"
    fi
    return 0
  fi
  if [[ -f "$REPO_ROOT/pnpm-lock.yaml" ]]; then
    echo "pnpm $MODE --port $PORT"
  elif [[ -f "$REPO_ROOT/yarn.lock" ]]; then
    echo "yarn $MODE --port $PORT"
  else
    echo "npm run $MODE -- --port $PORT"
  fi
}

START_CMD="$(resolve_start_cmd)"
echo "正在启动 worktree ($BRANCH) $MODE 服务 (端口: $PORT)..."
cd "$REPO_ROOT"

if [[ "$FOREGROUND" -eq 1 ]]; then
  echo "$$" > "$PID_FILE"
  exec bash -lc "$START_CMD"
fi

nohup bash -lc "$START_CMD" > "$LOG_FILE" 2>&1 < /dev/null &
NEW_PID=$!
echo "$NEW_PID" > "$PID_FILE"

READY=0
for _ in $(seq 1 50); do
  if ! kill -0 "$NEW_PID" 2>/dev/null; then
    echo "错误: 服务 ($NEW_PID) 启动后退出，最近日志：" >&2
    tail -n 30 "$LOG_FILE" >&2 || true
    exit 1
  fi
  if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN -t >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 0.3
done

if [[ "$READY" -ne 1 ]]; then
  echo "错误: 服务在 15 秒内未就绪，最近日志：" >&2
  tail -n 30 "$LOG_FILE" >&2 || true
  exit 1
fi

echo "服务启动成功！"
echo "  分支: $BRANCH"
echo "  目录: $REPO_ROOT"
echo "  模式: $MODE"
echo "  PID : $NEW_PID"
echo "  地址: http://localhost:$PORT/"
echo "  日志: $LOG_FILE"
