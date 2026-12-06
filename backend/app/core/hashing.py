"""Deterministic hashing helpers for stale valuation/decision detection."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def compute_config_hash(payload: Any) -> str:
    """Return a deterministic SHA-256 hex digest for JSON-serializable payloads."""
    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        default=str,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
