#!/usr/bin/env python3
"""Lightweight code-index scaffold for the Context & Memory pillar (stdlib only).

支柱一 · 上下文与记忆 的"代码语义索引"接口的一个**确定性 CLI 实现**。
这是 code↔code 的确定性件,**不是 MCP**:调用方(Scout / 编码复用检测 / 新鲜度门禁)
要的是速度、可测、编译期外的稳定退出码。定位与契约见
`.agents/kit/docs/specs/pillars/context/index-interface.md` 与 `mcp-boundary.md`。

做什么:
  - 扫 lib/**/*.dart(或 --glob 指定),用**正则**(不装 AST 依赖)抽取"可复用件"信号:
    class / mixin / enum / extension 名、widget 名、public 方法名。
  - 产出 index.json: {generated_at, generated_at_epoch, scan_root, glob, count, entries:[{symbol,kind,path}]}。
  - 支持 --out / --json / --limit(大仓分片)。
  - --freshness <index.json>: 比对索引 generated_at 与源码最新 mtime;源比索引新则退 1
    (新鲜度 SLA 门禁),否则退 0。

只读代码,绝不改任何源文件。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# --- 抽取正则(行内近似,不做 AST) -----------------------------------------

# class / abstract class / mixin / enum / extension 声明。捕获类别与名字。
_DECL_RE = re.compile(
    r"^\s*(?:abstract\s+|sealed\s+|final\s+|base\s+|interface\s+)*"
    r"(class|mixin|enum|extension)\s+"
    r"([A-Z_$][A-Za-z0-9_$]*)"
)

# widget 判据:声明行(含 extends/with/implements 尾巴)命中这些超类,或名字以典型 UI 词收尾。
_WIDGET_SUPER_RE = re.compile(
    r"\b(StatelessWidget|StatefulWidget|State<|ConsumerWidget|"
    r"ConsumerStatefulWidget|HookWidget|HookConsumerWidget|"
    r"InheritedWidget|RenderObjectWidget|PreferredSizeWidget)\b"
)
_WIDGET_NAME_RE = re.compile(r"(Widget|Page|Screen|View|Dialog|Sheet)$")

# public 方法近似(两式,取其一命中即可;皆要求 public、小写起头、不含 _ 前缀)。
# 式一 单行完整签名:参数与体在同一行,后跟 { / => / async {。
_METHOD_ONELINE_RE = re.compile(
    r"^\s+"  # 有缩进 → 类体内(排除顶层函数噪声,顶层复用价值另论)
    r"(?:@[\w.]+(?:\([^)]*\))?\s+)*"  # 可选注解
    r"(?:static\s+|final\s+|const\s+|late\s+)*"  # 可选修饰
    r"(?:[\w$][\w$<>,. ?]*\s+)?"  # 可选返回类型
    r"([a-z$][A-Za-z0-9_$]*)\s*"  # 方法名(小写起头,public;不含 _ 前缀)
    r"\([^;=]*\)\s*"  # 参数表(排除赋值/语句)
    r"(?:async\s*\*?\s*|sync\s*\*?\s*)?"
    r"(?:=>|\{)"  # 箭头体或块体
)
# 式二 多行签名头:Dart 具名参数常换行,签名跨行。要求**必有返回类型/修饰前缀 + 空白**,
# 名字紧跟 `(`,以此把「声明」和「调用」(如 `.post(`、`await foo(`)区分开。
# 捕获紧邻名字前的 token,用于剔除 `return foo(` / `await bar(` 这类关键字打头的调用。
_METHOD_HEADER_RE = re.compile(
    r"^\s+"
    r"(?:@[\w.]+(?:\([^)]*\))?\s+)*"
    r"(?:static\s+|final\s+|const\s+|late\s+|external\s+)*"
    r"([\w$][\w$<>,.?]*)\s+"  # 必有返回类型 token(group1,供关键字判别)
    r"([a-z$][A-Za-z0-9_$]*)\s*"  # 方法名(group2)
    r"\(\s*(?:\{\s*)?$"  # 行尾开括号(可跟具名参数 `{`),签名续行 → 无 `=`/`;`
)

# 不当方法名的 Dart 关键字/控制流(避免 if(...) 之类误抽)。
_KW = frozenset(
    "if for while switch return catch do else try assert await yield "
    "throw case default in is as new this super void break continue "
    "with when get set factory operator typedef part import export".split()
)


def _iter_dart_files(root: Path, glob: str, limit: int | None):
    """按稳定顺序产出目标文件,支持 --limit。"""
    count = 0
    for p in sorted(root.glob(glob)):
        if not p.is_file():
            continue
        yield p
        count += 1
        if limit is not None and count >= limit:
            return


def _classify(name: str, kind: str, decl_line: str) -> str:
    if kind == "class":
        if _WIDGET_SUPER_RE.search(decl_line) or _WIDGET_NAME_RE.search(name):
            return "widget"
    return kind


def _extract(text: str):
    """从单个文件文本抽取 (symbol, kind) 列表。坏/怪内容不抛异常,尽力而为。"""
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for line in text.splitlines():
        m = _DECL_RE.match(line)
        if m:
            kind, name = m.group(1), m.group(2)
            k = _classify(name, kind, line)
            key = (name, k)
            if key not in seen:
                seen.add(key)
                out.append(key)
            continue
        name = None
        m1 = _METHOD_ONELINE_RE.match(line)
        if m1:
            cand = m1.group(1)
            if cand not in _KW:
                name = cand
        else:
            m2 = _METHOD_HEADER_RE.match(line)
            # 剔除以关键字打头的调用(return foo( / await bar( / yield baz()。
            if m2 and m2.group(1) not in _KW and m2.group(2) not in _KW:
                name = m2.group(2)
        if name:
            key = (name, "method")
            if key not in seen:
                seen.add(key)
                out.append(key)
    return out


def build_index(root: Path, glob: str, limit: int | None):
    entries: list[dict] = []
    files = 0
    for p in _iter_dart_files(root, glob, limit):
        files += 1
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        rel = p.relative_to(root).as_posix()
        for symbol, kind in _extract(text):
            entries.append({"symbol": symbol, "kind": kind, "path": rel})
    # 稳定排序:便于 diff / 幂等。
    entries.sort(key=lambda e: (e["path"], e["kind"], e["symbol"]))
    now = time.time()
    index = {
        "generated_at": datetime.fromtimestamp(now, timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "generated_at_epoch": round(now, 3),
        "scan_root": str(root),
        "glob": glob,
        "files_scanned": files,
        "count": len(entries),
        "entries": entries,
    }
    return index


# --- 新鲜度门禁 -------------------------------------------------------------

_FRESHNESS_EPSILON = 1.0  # 秒:吸收生成同一秒内写入的 mtime 精度抖动


def _index_epoch(index: dict) -> float:
    """优先读 generated_at_epoch;缺失则解析 generated_at ISO。"""
    ep = index.get("generated_at_epoch")
    if isinstance(ep, (int, float)):
        return float(ep)
    ts = index.get("generated_at")
    if isinstance(ts, str):
        try:
            s = ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(s)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.timestamp()
        except ValueError:
            pass
    raise ValueError("index 缺少可解析的 generated_at / generated_at_epoch")


def check_freshness(index_path: Path, root: Path | None, glob: str | None):
    """返回 (stale: bool, detail: dict)。source 比 index 新 → stale。"""
    index = json.loads(index_path.read_text(encoding="utf-8"))
    idx_epoch = _index_epoch(index)
    scan_root = root or Path(index.get("scan_root", "."))
    scan_glob = glob or index.get("glob", "lib/**/*.dart")

    newest_mtime = 0.0
    newest_path = None
    n = 0
    for p in _iter_dart_files(scan_root, scan_glob, None):
        n += 1
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        if mt > newest_mtime:
            newest_mtime = mt
            newest_path = p
    stale = newest_mtime > (idx_epoch + _FRESHNESS_EPSILON)
    detail = {
        "index": str(index_path),
        "scan_root": str(scan_root),
        "glob": scan_glob,
        "index_epoch": round(idx_epoch, 3),
        "newest_source_epoch": round(newest_mtime, 3),
        "newest_source_path": str(newest_path) if newest_path else None,
        "files_seen": n,
        "stale": stale,
    }
    return stale, detail


# --- CLI --------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Context pillar 代码索引(确定性 CLI,非 MCP)"
    )
    ap.add_argument(
        "--root", default=".", help="扫描根(默认当前目录)"
    )
    ap.add_argument(
        "--glob",
        default="lib/**/*.dart",
        help="glob 模式(相对 --root,默认 lib/**/*.dart)",
    )
    ap.add_argument("--out", help="写 index.json 到此路径(默认 stdout)")
    ap.add_argument(
        "--json", action="store_true", help="stdout 输出 JSON(与 --out 互补)"
    )
    ap.add_argument("--limit", type=int, help="最多索引前 N 个文件(大仓分片)")
    ap.add_argument(
        "--freshness",
        metavar="INDEX_JSON",
        help="新鲜度门禁模式:比对该 index.json 与源码 mtime;过期退 1",
    )
    args = ap.parse_args(argv)

    if args.freshness:
        idx_path = Path(args.freshness)
        if not idx_path.is_file():
            print(f"FAIL: index 不存在: {idx_path}", file=sys.stderr)
            return 2
        try:
            root = Path(args.root) if args.root != "." else None
            stale, detail = check_freshness(idx_path, root, args.glob if args.glob != "lib/**/*.dart" else None)
        except (ValueError, json.JSONDecodeError) as e:
            print(f"FAIL: {e}", file=sys.stderr)
            return 2
        line = json.dumps(detail, ensure_ascii=False)
        if stale:
            print(f"STALE {line}", file=sys.stderr)
            return 1
        print(f"FRESH {line}")
        return 0

    root = Path(args.root)
    if not root.is_dir():
        print(f"FAIL: root 不是目录: {root}", file=sys.stderr)
        return 2
    index = build_index(root, args.glob, args.limit)
    payload = json.dumps(index, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
        if args.json:
            print(payload)
        else:
            print(
                f"indexed {index['count']} symbols from "
                f"{index['files_scanned']} files -> {args.out}"
            )
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
