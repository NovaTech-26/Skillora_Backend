"""Read-only deep verification of the Neon schema against the SQLAlchemy models.

Checks per table: columns (name, type family, nullability), primary key,
foreign keys (including ON DELETE), unique constraints and indexes.

Usage:
    python backend/scripts/verify_neon_models.py

Guarantees:
- Single NullPool connection with ``default_transaction_read_only = on``.
- Only SELECT queries against catalog views / information_schema.
- Never prints the connection URL or credentials.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import models  # noqa: E402,F401  (registers all tables on Base)
from backend.app.database_base import Base  # noqa: E402
from backend.app.db_config import (  # noqa: E402
    apply_serverless_defaults,
    normalize_database_url,
    resolve_database_url,
)

# SQLAlchemy type name -> accepted PostgreSQL type names (lowercase).
# Kept in sync with backend/scripts/audit_neon_schema.py.
TYPE_COMPATIBILITY = {
    "INTEGER": {"integer", "int4", "bigint", "int8", "smallint", "int2"},
    "TEXT": {"text", "character varying", "varchar", "citext", "character"},
    "REAL": {"real", "float4", "double precision", "float8", "numeric"},
    "DATETIME": {"timestamp without time zone", "timestamp with time zone", "timestamp"},
    "VARCHAR": {"character varying", "varchar", "text"},
    "BOOLEAN": {"boolean", "bool"},
}


def _type_family(sa_type) -> str:
    return type(sa_type).__name__.upper()


def _pg_type_matches(sa_type, pg_type: str) -> bool:
    accepted = TYPE_COMPATIBILITY.get(_type_family(sa_type))
    if accepted is None:
        return True  # unknown family: informational only
    return pg_type.lower() in accepted


def load_connection_url() -> str:
    raw = resolve_database_url()
    if raw.startswith("sqlite"):
        print("[FAIL] No PostgreSQL URL configured (DATABASE_URL missing).")
        raise SystemExit(2)
    return apply_serverless_defaults(normalize_database_url(raw))


def main() -> int:
    url = load_connection_url()
    engine = create_engine(url, poolclass=NullPool)
    failures = 0

    try:
        conn = engine.connect()
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] Could not connect: {type(exc).__name__}")
        return 1

    try:
        conn.execute(text("SET default_transaction_read_only = on"))
        conn.commit()
        insp = inspect(conn)
        existing = insp.get_table_names(schema="public")
        existing_lower = {name.lower(): name for name in existing}

        print("=" * 78)
        print("Skillora - deep Neon schema verification (read-only)")
        print("=" * 78)
        print(f"Server          : PostgreSQL {conn.execute(text('SHOW server_version')).scalar()}")
        print(f"Database/schema : {conn.execute(text('SELECT current_database()')).scalar()} / "
              f"{conn.execute(text('SELECT current_schema()')).scalar()}")
        print(f"Read-only       : {conn.execute(text('SHOW default_transaction_read_only')).scalar()}")
        print()

        for model_table in Base.metadata.sorted_tables:
            wanted = model_table.name
            pg_name = existing_lower.get(wanted.lower())
            issues: list[str] = []

            if pg_name is None:
                print(f"[MISSING] {wanted}")
                failures += 1
                continue

            note = "" if pg_name == wanted else f"  (as '{pg_name}')"

            # --- columns -------------------------------------------------
            pg_columns = {
                c["name"].lower(): {"name": c["name"], "type": str(c["type"]), "nullable": bool(c["nullable"])}
                for c in insp.get_columns(pg_name, schema="public")
            }
            model_columns = {c.name.lower(): c for c in model_table.columns}

            for col_lower in sorted(set(model_columns) - set(pg_columns)):
                issues.append(f"missing column '{model_columns[col_lower].name}'")
            for col_lower in sorted(set(pg_columns) - set(model_columns)):
                issues.append(f"extra column '{pg_columns[col_lower]['name']}'")

            for col_lower in sorted(set(model_columns) & set(pg_columns)):
                model_col = model_columns[col_lower]
                pg_col = pg_columns[col_lower]
                if not _pg_type_matches(model_col.type, pg_col["type"]):
                    issues.append(
                        f"type mismatch '{model_col.name}': model={_type_family(model_col.type)} pg={pg_col['type']}"
                    )
                if bool(model_col.nullable) != pg_col["nullable"]:
                    issues.append(
                        f"nullability '{model_col.name}': model={bool(model_col.nullable)} pg={pg_col['nullable']}"
                    )

            # --- primary key --------------------------------------------
            model_pk = [c.name.lower() for c in model_table.primary_key.columns]
            pg_pk = [c.lower() for c in insp.get_pk_constraint(pg_name, schema="public").get("constrained_columns") or []]
            if model_pk != pg_pk:
                issues.append(f"primary key: model={model_pk} pg={pg_pk}")

            # --- foreign keys -------------------------------------------
            model_fks = {}
            for fk in model_table.foreign_keys:
                key = (fk.parent.name.lower(), fk.column.table.name.lower(), fk.column.name.lower())
                model_fks[key] = (fk.ondelete or "").lower()

            pg_fks = {}
            for fk in insp.get_foreign_keys(pg_name, schema="public"):
                referred = (fk.get("referred_table") or "").lower()
                options = fk.get("options") or {}
                ondelete = (options.get("ondelete") or "").lower()
                for local, remote in zip(fk.get("constrained_columns") or [], fk.get("referred_columns") or []):
                    pg_fks[(local.lower(), referred, remote.lower())] = ondelete

            for key in sorted(set(model_fks) - set(pg_fks)):
                issues.append(f"missing FK {key[0]} -> {key[1]}.{key[2]}")
            for key in sorted(set(pg_fks) - set(model_fks)):
                issues.append(f"extra FK {key[0]} -> {key[1]}.{key[2]}")
            for key in sorted(set(model_fks) & set(pg_fks)):
                if model_fks[key] and pg_fks[key] and model_fks[key] != pg_fks[key]:
                    issues.append(
                        f"FK ondelete {key[0]}: model={model_fks[key]} pg={pg_fks[key]}"
                    )

            # --- unique constraints + indexes ----------------------------
            pg_unique = {
                tuple(c.lower() for c in u.get("column_names") or [])
                for u in insp.get_unique_constraints(pg_name, schema="public")
            }
            pg_indexes = {}
            for idx in insp.get_indexes(pg_name, schema="public"):
                cols = tuple(c.lower() for c in idx.get("column_names") or [])
                pg_indexes[idx["name"]] = (cols, bool(idx.get("unique")))
                if idx.get("unique"):
                    pg_unique.add(cols)

            model_unique = set()
            for constraint in model_table.constraints:
                if type(constraint).__name__ == "UniqueConstraint":
                    model_unique.add(tuple(c.name.lower() for c in constraint.columns))
            for col in model_table.columns:
                if col.unique:
                    model_unique.add((col.name.lower(),))

            for cols in sorted(model_unique - pg_unique):
                issues.append(f"missing UNIQUE {cols}")
            for cols in sorted(pg_unique - model_unique):
                # PG also lists the PK index as unique; ignore it.
                if cols and cols != tuple(model_pk):
                    print(f"  [INFO] {wanted}: extra unique index in Neon on {cols}")

            for idx in model_table.indexes:
                cols = tuple(c.name.lower() for c in idx.columns)
                if not any(existing_cols == cols for existing_cols, _u in pg_indexes.values()):
                    issues.append(f"missing index '{idx.name}' on {cols}")
                elif idx.unique and not any(existing_cols == cols and u for existing_cols, u in pg_indexes.values()):
                    issues.append(f"index '{idx.name}' exists but is not UNIQUE")

            # --- report --------------------------------------------------
            col_count = len(pg_columns)
            idx_count = len(pg_indexes)
            if issues:
                failures += 1
                print(f"[DIFF]  {wanted}{note}  ({col_count} cols, {idx_count} indexes)")
                for issue in issues:
                    print(f"          - {issue}")
            else:
                print(
                    f"[OK]    {wanted}{note}  "
                    f"({col_count} cols, PK {pg_pk}, {len(model_fks)} FKs, "
                    f"{len(model_unique)} unique, {idx_count} indexes)"
                )

        print()
        print("=" * 78)
        if failures:
            print(f"RESULT: {failures} table(s) with discrepancies")
        else:
            print("RESULT: all model tables verified - schema matches the SQLAlchemy models")
        print("=" * 78)
        return 0 if failures == 0 else 1
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
