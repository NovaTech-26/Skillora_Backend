"""Read-only Neon/PostgreSQL schema audit for Skillora.

Usage (never pass the URL on the command line, keep it in the environment):

    set DATABASE_URL=postgresql://...    (cmd)
    python backend/scripts/audit_neon_schema.py

Guarantees:
- Does not import the FastAPI app, so no ``create_all`` and no seeding runs.
- Opens a single connection with ``default_transaction_read_only = on``.
- Only runs SELECT queries against catalog views.
- Never prints the connection URL or credentials.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app.database_base import Base  # noqa: E402
from backend.app import models  # noqa: E402,F401  (registers all tables on Base)
from backend.app.db_config import (  # noqa: E402
    apply_serverless_defaults,
    describe_url,
    normalize_database_url,
    resolve_database_url,
)

# Legacy SQLite tables that are not expected to be recreated on Neon.
EXPECTED_MODEL_TABLES = [table.name for table in Base.metadata.sorted_tables]
EXPECTED_TABLE_COUNT = len(EXPECTED_MODEL_TABLES)

# SQLAlchemy type name -> accepted PostgreSQL type names (lowercase).
TYPE_COMPATIBILITY = {
    "INTEGER": {"integer", "int4", "bigint", "int8", "smallint", "int2", "serial", "bigserial"},
    "TEXT": {"text", "character varying", "varchar", "citext", "character"},
    "REAL": {"real", "float4", "double precision", "float8", "numeric"},
    "DATETIME": {"timestamp without time zone", "timestamp with time zone", "timestamp", "timestamptz"},
    "VARCHAR": {"character varying", "varchar", "text"},
    "BOOLEAN": {"boolean", "bool"},
}


def _type_family(sa_type) -> str:
    return type(sa_type).__name__.upper()


def _compatible(sa_type, pg_type: str) -> bool:
    family = _type_family(sa_type)
    accepted = TYPE_COMPATIBILITY.get(family)
    if accepted is None:
        return True  # unknown mapping: report as informational, not a failure
    return pg_type.lower() in accepted


def load_connection_url() -> str:
    raw = resolve_database_url()
    if raw.startswith("sqlite"):
        print("[FAIL] No PostgreSQL URL configured.")
        print("       Set DATABASE_URL (or SKILLORA_DATABASE_URL) in the environment first.")
        sys.exit(2)
    return apply_serverless_defaults(normalize_database_url(raw))


def connect_read_only(url: str):
    # NullPool: one short-lived connection, closed at the end of the audit.
    engine = create_engine(url, poolclass=NullPool)
    conn = engine.connect()
    # Belt and braces: make the session read-only before any query runs.
    conn.execute(text("SET default_transaction_read_only = on"))
    conn.commit()
    return engine, conn


def fetch_pg_tables(conn) -> list[str]:
    rows = conn.execute(
        text(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = current_schema()
              AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
    )
    return [row[0] for row in rows]


def fetch_pg_columns(conn, table: str) -> dict[str, dict]:
    rows = conn.execute(
        text(
            """
            SELECT column_name, data_type, is_nullable, column_default,
                   character_maximum_length
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = :t
            ORDER BY ordinal_position
            """
        ),
        {"t": table},
    )
    return {
        row[0]: {
            "type": row[1],
            "nullable": row[2] == "YES",
            "default": row[3],
            "max_length": row[4],
        }
        for row in rows
    }


def fetch_pg_foreign_keys(conn, table: str) -> list[tuple]:
    rows = conn.execute(
        text(
            """
            SELECT kcu.column_name, ccu.table_name AS foreign_table,
                   ccu.column_name AS foreign_column,
                   rc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name
             AND tc.table_schema = kcu.table_schema
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = tc.constraint_name
             AND ccu.table_schema = tc.table_schema
            JOIN information_schema.referential_constraints rc
              ON rc.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
              AND tc.table_schema = current_schema()
              AND tc.table_name = :t
            ORDER BY kcu.column_name
            """
        ),
        {"t": table},
    )
    return [tuple(row) for row in rows]


def fetch_pg_primary_key(conn, table: str) -> list[str]:
    rows = conn.execute(
        text(
            """
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON tc.constraint_name = kcu.constraint_name
             AND tc.table_schema = kcu.table_schema
            WHERE tc.constraint_type = 'PRIMARY KEY'
              AND tc.table_schema = current_schema()
              AND tc.table_name = :t
            ORDER BY kcu.ordinal_position
            """
        ),
        {"t": table},
    )
    return [row[0] for row in rows]


def fetch_pg_indexes(conn, table: str) -> list[tuple[str, bool, list[str]]]:
    rows = conn.execute(
        text(
            """
            SELECT i.relname AS index_name, ix.indisunique AS is_unique,
                   array_to_string(array_agg(a.attname ORDER BY k.ord), ',') AS columns
            FROM pg_class t
            JOIN pg_index ix ON t.oid = ix.indrelid
            JOIN pg_class i ON i.oid = ix.indexrelid
            JOIN LATERAL unnest(ix.indkey) WITH ORDINALITY AS k(attnum, ord) ON true
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.attnum
            WHERE t.relname = :t AND t.relkind = 'r'
              AND t.relnamespace = (SELECT oid FROM pg_namespace WHERE nspname = current_schema())
            GROUP BY i.relname, ix.indisunique
            ORDER BY i.relname
            """
        ),
        {"t": table},
    )
    return [(row[0], bool(row[1]), (row[2] or "").split(",")) for row in rows]


def resolve_existing_table(existing: list[str], wanted: str) -> str | None:
    """PostgreSQL folds unquoted identifiers to lowercase, so match case-insensitively."""
    for name in existing:
        if name == wanted:
            return name
    for name in existing:
        if name.lower() == wanted.lower():
            return name
    return None


def audit() -> int:
    url = load_connection_url()
    info = describe_url(url)

    print("=" * 72)
    print("Skillora - Neon PostgreSQL schema audit (read-only)")
    print("=" * 72)
    print("Target:")
    for key, value in info.items():
        if key == "redacted":
            continue
        print(f"  {key:<16}: {value}")
    print()

    engine = None
    conn = None
    try:
        engine, conn = connect_read_only(url)

        server_version = conn.execute(text("SHOW server_version")).scalar()
        database_name = conn.execute(text("SELECT current_database()")).scalar()
        schema_name = conn.execute(text("SELECT current_schema()")).scalar()
        read_only = conn.execute(text("SHOW default_transaction_read_only")).scalar()

        print(f"Connectivity    : OK")
        print(f"Server version  : PostgreSQL {server_version} (Neon)")
        print(f"Database        : {database_name}")
        print(f"Schema          : {schema_name}")
        print(f"Read-only mode  : {read_only}")
        print()

        existing_tables = fetch_pg_tables(conn)
        print(f"Existing tables : {len(existing_tables)}")
        for name in existing_tables:
            print(f"  - {name}")
        print()

        print("=" * 72)
        print(f"Model comparison ({EXPECTED_TABLE_COUNT} SQLAlchemy tables expected)")
        print("=" * 72)

        missing_tables: list[str] = []
        extra_tables: list[str] = []
        incompatible: list[str] = []

        matched_pg_names = set()
        for model_table in EXPECTED_MODEL_TABLES:
            pg_table = resolve_existing_table(existing_tables, model_table)
            table = Base.metadata.tables[model_table]

            if pg_table is None:
                missing_tables.append(model_table)
                print(f"[MISSING] {model_table}")
                continue

            matched_pg_names.add(pg_table)
            name_note = "" if pg_table == model_table else f"  (matched as '{pg_table}' - case differs)"
            pg_columns = fetch_pg_columns(conn, pg_table)
            pg_pk = fetch_pg_primary_key(conn, pg_table)
            pg_fks = fetch_pg_foreign_keys(conn, pg_table)
            pg_indexes = fetch_pg_indexes(conn, pg_table)

            table_issues: list[str] = []
            model_columns = {c.name: c for c in table.columns}

            missing_columns = [c for c in model_columns if c.lower() not in {k.lower() for k in pg_columns}]
            extra_columns = [c for c in pg_columns if c.lower() not in {k.lower() for k in model_columns}]

            type_mismatches = []
            for col_name, col in model_columns.items():
                pg_col = next((v for k, v in pg_columns.items() if k.lower() == col_name.lower()), None)
                if pg_col and not _compatible(col.type, pg_col["type"]):
                    type_mismatches.append(f"{col_name}: model={_type_family(col.type)} pg={pg_col['type']}")

            nullable_mismatches = []
            for col_name, col in model_columns.items():
                pg_col = next((v for k, v in pg_columns.items() if k.lower() == col_name.lower()), None)
                if pg_col is None:
                    continue
                model_nullable = bool(col.nullable)
                if model_nullable != pg_col["nullable"]:
                    nullable_mismatches.append(
                        f"{col_name}: model nullable={model_nullable} pg nullable={pg_col['nullable']}"
                    )

            model_pk = [c.name for c in table.primary_key.columns]
            pk_mismatch = [c.lower() for c in model_pk] != [c.lower() for c in pg_pk]

            model_fks = set()
            for fk in table.foreign_keys:
                model_fks.add((fk.parent.name.lower(), fk.column.table.name.lower(), fk.column.name.lower()))
            pg_fk_set = {(c.lower(), ft.lower(), fc.lower()) for c, ft, fc, _ in pg_fks}
            fk_missing = sorted(model_fks - pg_fk_set)

            unique_model_cols = set()
            for col in table.columns:
                if col.unique:
                    unique_model_cols.add(col.name.lower())
            unique_pg_cols = set()
            for _idx_name, is_unique, cols in pg_indexes:
                if is_unique and len(cols) == 1:
                    unique_pg_cols.add(cols[0].lower())
            unique_missing = sorted(unique_model_cols - unique_pg_cols)

            if missing_columns:
                table_issues.append(f"missing columns: {', '.join(missing_columns)}")
            if extra_columns:
                table_issues.append(f"extra columns: {', '.join(extra_columns)}")
            if type_mismatches:
                table_issues.append("type mismatches -> " + "; ".join(type_mismatches))
            if nullable_mismatches:
                table_issues.append("nullability -> " + "; ".join(nullable_mismatches))
            if pk_mismatch:
                table_issues.append(f"primary key model={model_pk} pg={pg_pk}")
            if fk_missing:
                table_issues.append(f"missing FKs: {fk_missing}")
            if unique_missing:
                table_issues.append(f"missing UNIQUE: {unique_missing}")

            if table_issues:
                incompatible.append(model_table)
                print(f"[DIFF]  {model_table}{name_note}")
                for issue in table_issues:
                    print(f"          - {issue}")
            else:
                print(f"[OK]    {model_table}{name_note}  ({len(pg_columns)} columns, PK {pg_pk})")

        extra_tables = [t for t in existing_tables if t not in matched_pg_names]
        if extra_tables:
            print()
            print("Tables present in Neon but not in the SQLAlchemy models:")
            for name in extra_tables:
                print(f"  + {name}")

        print()
        print("=" * 72)
        print("Summary")
        print("=" * 72)
        print(f"Expected model tables : {EXPECTED_TABLE_COUNT}")
        print(f"Existing Neon tables  : {len(existing_tables)}")
        print(f"Missing               : {len(missing_tables)}" + (f" -> {', '.join(missing_tables)}" if missing_tables else ""))
        print(f"Schema differences    : {len(incompatible)}" + (f" -> {', '.join(incompatible)}" if incompatible else ""))
        print(f"Extra Neon-only tables: {len(extra_tables)}" + (f" -> {', '.join(extra_tables)}" if extra_tables else ""))

        if missing_tables:
            print()
            print("NOTE: Missing tables were NOT created. Creating them requires approval,")
            print("      and PostgreSQL would need explicit INTEGER identity columns")
            print("      (the models rely on autoincrement primary keys).")

        return 0
    except Exception as exc:  # noqa: BLE001 - report, never leak the URL
        message = str(exc)
        # Defensive redaction in case a driver echoes host/user details.
        try:
            parsed = make_url(url)
            if parsed.password:
                message = message.replace(parsed.password, "***")
            if parsed.host:
                message = message.replace(parsed.host, "***")
        except Exception:
            pass
        print(f"[FAIL] Connection error: {type(exc).__name__}: {message}")
        return 1
    finally:
        if conn is not None:
            try:
                conn.rollback()
            finally:
                conn.close()
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(audit())
