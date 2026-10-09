#!/usr/bin/env python3
"""Kit compatibility entry point for the adapter validator."""
from __future__ import annotations

import runpy
from pathlib import Path


KIT = Path(__file__).resolve().parents[2] / "core/cli/check_adapters.py"
runpy.run_path(str(KIT), run_name="__main__")
