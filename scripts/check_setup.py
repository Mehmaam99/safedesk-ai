"""Baseline setup check for SafeDesk AI.

Run: uv run python scripts/check_setup.py
Checks Python version, .env file, and core packages without printing secrets.
"""
from __future__ import annotations

import os
import sys

OK, WARN, FAIL = "OK.", "WARN", "FAIL"


def line(mark: str, what: str, detail: str = "") -> None:
    print(f"{mark} {what}" + (f"  -  {detail}" if detail else ""))


def check_python() -> None:
    v = sys.version_info
    line(OK if v >= (3, 11) else FAIL, "Python", f"{v.major}.{v.minor}")


def check_env_file() -> None:
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    found = os.path.exists(os.path.join(root, ".env"))
    line(OK if found else WARN, ".env file",
         "found" if found else "missing: Copy-Item .env.example .env")


def check_packages() -> None:
    for name in ("streamlit", "langchain", "langgraph", "dotenv"):
        try:
            __import__(name)
            line(OK, f"package {name}")
        except ImportError:
            line(FAIL, f"package {name}", "run: uv sync")


if __name__ == "__main__":
    check_python()
    check_env_file()
    check_packages()
