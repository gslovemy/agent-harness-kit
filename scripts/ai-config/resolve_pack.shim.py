#!/usr/bin/env python3
"""Shim: implementation lives in the portable kit."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_KIT = (
    Path(__file__).resolve().parents[2]
    / ".agents/kit/scripts/ai-config/resolve_pack.py"
)
if not _KIT.is_file():
    print(f"FAIL: missing {_KIT}", file=sys.stderr)
    raise SystemExit(2)

_spec = importlib.util.spec_from_file_location("kit_resolve_pack", _KIT)
if _spec is None or _spec.loader is None:
    raise SystemExit("FAIL: cannot load kit resolve_pack.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

resolve = _mod.resolve
parse_simple_yaml = _mod.parse_simple_yaml
find_meta_files = _mod.find_meta_files
main = _mod.main

if __name__ == "__main__":
    raise SystemExit(main())
