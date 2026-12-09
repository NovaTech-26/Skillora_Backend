"""Read-only inspection of primary-key defaults and sequences in Neon.

Answers one question: will INSERTs into the existing tables get their
autoincrement primary keys from the server?

Usage:
    python backend/scripts/inspect_neon_pk_defaults.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import models  # noqa: E402,F401
from backend.app.database import engine  # noqa: E402
from backend.app.database_base import Base  # noqa: E402


def main() -> int:
    conn = engine.connect()
    try:
        print("--- sequences (pg_sequences) ---")
        for row in conn.execute(
            text(
                "SELECT sequencename, start_value, increment_by, last_value "
                "FROM pg_sequences WHERE schemaname = current_schema() ORDER BY sequencename"
            )
        ):
            print(f"  {row[0]:<40} start={row[1]} inc={row[2]} last={row[3]}")

        print("\n--- identity/serial columns of the model tables ---")
        pks = [(t.name, c.name) for t in Base.metadata.sorted_tables for c in t.primary_key.columns]
        for table, pk in pks:
            row = conn.execute(
                text(
                    "SELECT column_default, is_identity, identity_generation, udt_name "
                    "FROM information_schema.columns "
                    "WHERE table_schema = current_schema() AND lower(table_name) = lower(:t) "
                    "AND lower(column_name) = lower(:c)"
                ),
                {"t": table, "c": pk},
            ).first()
            default, is_identity, generation, udt = row if row else (None, None, None, None)
            print(f"  {table}.{pk:<14} udt={udt} identity={is_identity} gen={generation} default={default}")

        print("\n--- existing rows (read-only) ---")
        print("  Users:", [tuple(r) for r in conn.execute(text('SELECT user_id, email FROM "Users"'))])
        print("  Students_profiles:", [tuple(r) for r in conn.execute(text('SELECT "Profile_id", user_id FROM "Students_profiles"'))])
        return 0
    finally:
        conn.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
