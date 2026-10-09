#!/usr/bin/env python3
"""Core pack CLI compatibility entry point."""
from __future__ import annotations

import runpy
from pathlib import Path


IMPLEMENTATION = Path(__file__).resolve().parents[2] / "scripts" / "ai-config" / "resolve_pack.py"
runpy.run_path(str(IMPLEMENTATION), run_name="__main__")
