"""Baseline smoke test: python package is importable."""
from __future__ import annotations

import safedesk


def test_package_importable() -> None:
    assert safedesk.__name__ == "safedesk"
