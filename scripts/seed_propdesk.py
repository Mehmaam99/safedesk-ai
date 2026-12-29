"""CLI entry point: seed PropDesk SQLite demo database.

Usage:
    uv run python scripts/seed_propdesk.py
"""
from safedesk.propdesk_db import resolve_db_path
from safedesk.seed_propdesk import seed_db

if __name__ == "__main__":
    target = resolve_db_path()
    result = seed_db(target)
    print(f"Seeded PropDesk DB at {target}")
    for table, count in result.items():
        print(f"  {table}: {count} rows")
