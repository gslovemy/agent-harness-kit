#!/usr/bin/env python3
"""Stable, machine-readable output helpers for Kit CLI commands."""
from __future__ import annotations

import json
from typing import Any


PROTOCOL_VERSION = "1"
VALID_STATUSES = {"passed", "failed", "blocked"}


def result(
    status: str,
    code: str,
    message: str,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if status not in VALID_STATUSES:
        raise ValueError(f"invalid Kit CLI status: {status}")
    return {
        "protocol_version": PROTOCOL_VERSION,
        "status": status,
        "code": code,
        "message": message,
        "data": data or {},
    }


def render(payload: dict[str, Any], *, json_mode: bool = False) -> str:
    if json_mode:
        return json.dumps(payload, ensure_ascii=False, sort_keys=True)
    return f"{payload['status'].upper()} {payload['code']}: {payload['message']}"


def emit(payload: dict[str, Any], *, json_mode: bool = False) -> None:
    print(render(payload, json_mode=json_mode))
