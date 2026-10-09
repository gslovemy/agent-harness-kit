#!/usr/bin/env python3
"""Compatibility entry point for the Kit upgrade CLI."""
from __future__ import annotations

import runpy
from pathlib import Path


KIT = Path(__file__).resolve().parents[2] / "core/cli/upgrade.py"
runpy.run_path(str(KIT), run_name="__main__")
