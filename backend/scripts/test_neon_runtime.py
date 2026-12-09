"""Runtime integration checks against Neon using the app's real engine.

Covers:
  1. SQLAlchemy session lifecycle (create / commit / rollback / cleanup)
  2. Isolated CRUD on a TEMPORARY table only (never touches application tables)
  3. Row counts of all application tables before/after prove nothing was modified
  4. Compatibility of the app's ORM query patterns with PostgreSQL (compiled + executed read-only)
  5. Connection pooling / serverless settings and stale-connection recovery

Usage:
    python backend/scripts/test_neon_runtime.py

Guarantees:
- Application tables are only ever read (SELECT count / SELECT queries).
- The only writes happen on a TEMP table that is dropped before the script ends.
- Never prints the connection URL or credentials.
"""

from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import func, or_, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.app import models  # noqa: E402,F401
from backend.app.database import SessionLocal, engine  # noqa: E402
from backend.app.database_base import Base  # noqa: E402
from backend.app.db_config import describe_url  # noqa: E402

PASS, FAIL, WARN, INFO = "PASS", "FAIL", "WARN", "INFO"
results: list[tuple[str, str, str]] = []


def record(status: str, check: str, detail: str = "") -> None:
    results.append((status, check, detail))
    print(f"[{status}] {check}" + (f"  -> {detail}" if detail else ""))


def table_counts(conn) -> dict[str, int]:
    counts = {}
    for table in Base.metadata.sorted_tables:
        counts[table.name] = conn.execute(select(func.count()).select_from(table)).scalar()
    return counts


def check_session_lifecycle() -> None:
    print("\n--- 1. Session lifecycle ---")
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        db.commit()
        record(PASS, "session created, SELECT executed, commit()")

        db.execute(text("SELECT 1"))
        db.rollback()
        record(PASS, "rollback() after a pending transaction")

        rows = (
            db.query(models.JobRole)
            .filter(or_(models.JobRole.job_title.ilike("%backend%"), models.JobRole.company.ilike("%backend%")))
            .order_by(models.JobRole.job_id)
            .limit(3)
            .all()
        )
        record(PASS, "ORM query with ilike() executed", f"{len(rows)} row(s) matched (read-only)")
        db.rollback()
    finally:
        db.close()
    record(PASS, "session closed()")

    checked_out = engine.pool.checkedout() if hasattr(engine.pool, "checkedout") else 0
    record(PASS if checked_out == 0 else FAIL, "no leaked connections after close()", f"checked out={checked_out}")


def check_identity_defaults(conn) -> None:
    print("\n--- 2. Autoincrement primary-key defaults ---")
    rows = conn.execute(
        text(
            """
            SELECT c.table_name, c.column_name,
                   coalesce(c.column_default, '') AS col_default,
                   coalesce(c.is_identity, 'NO') AS is_identity
            FROM information_schema.columns c
            WHERE c.table_schema = current_schema()
              AND c.table_name = ANY(:tables)
              AND c.column_name = ANY(:pks)
            """
        ),
        # information_schema stores PostgreSQL-folded (lowercase) names.
        {"tables": [t.name.lower() for t in Base.metadata.sorted_tables],
         "pks": list({c.name.lower() for t in Base.metadata.sorted_tables for c in t.primary_key.columns})},
    ).all()
    found = {(r[0].lower(), r[1].lower()): (r[2], r[3]) for r in rows}
    for table in Base.metadata.sorted_tables:
        for col in table.primary_key.columns:
            default, identity = found.get((table.name.lower(), col.name.lower()), ("", "NO"))
            ok = "nextval" in default or identity == "YES" or bool(default)
            record(
                PASS if ok else WARN,
                f"{table.name}.{col.name} has a server-side default",
                (default[:60] if default else "identity " + identity),
            )


def check_temp_table_crud() -> None:
    print("\n--- 3. Isolated CRUD on a TEMPORARY table ---")
    conn = engine.connect()
    temp = "_skillora_itest_tmp"
    try:
        conn.execute(text(f"CREATE TEMPORARY TABLE {temp} (id SERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL, score REAL, created_at TEXT)"))
        conn.commit()
        record(PASS, "CREATE TEMPORARY TABLE committed")

        # Verify the temp table survived the commit (matters for PgBouncer transaction pooling).
        survived = True
        try:
            conn.execute(text(f"SELECT count(*) FROM {temp}")).scalar()
        except Exception:  # noqa: BLE001
            survived = False
        if survived:
            record(PASS, "temp table survives commit (session-mode pooling)")
        else:
            record(INFO, "temp table did not survive commit", "pooler runs in transaction mode; re-creating")
            conn.rollback()
            conn.execute(text(f"CREATE TEMPORARY TABLE {temp} (id SERIAL PRIMARY KEY, email TEXT UNIQUE NOT NULL, score REAL, created_at TEXT)"))

        # CREATE
        conn.execute(
            text(f"INSERT INTO {temp} (email, score, created_at) VALUES (:e, :s, :c)"),
            {"e": "itest@example.invalid", "s": 86.2, "c": "2026-01-01T00:00:00"},
        )
        conn.commit()
        record(PASS, "INSERT + commit")

        # READ
        row = conn.execute(text(f"SELECT id, email, score FROM {temp} WHERE email = :e"), {"e": "itest@example.invalid"}).one()
        record(PASS if row[2] == 86.2 else FAIL, "SELECT returns inserted row", f"id={row[0]} score={row[2]}")

        # UPDATE
        conn.execute(text(f"UPDATE {temp} SET score = :s WHERE email = :e"), {"s": 91.5, "e": "itest@example.invalid"})
        conn.commit()
        updated = conn.execute(text(f"SELECT score FROM {temp} WHERE email = :e"), {"e": "itest@example.invalid"}).scalar()
        record(PASS if updated == 91.5 else FAIL, "UPDATE + commit", f"score={updated}")

        # UNIQUE violation -> rollback
        try:
            conn.execute(
                text(f"INSERT INTO {temp} (email, score) VALUES (:e, :s)"),
                {"e": "itest@example.invalid", "s": 1.0},
            )
            record(FAIL, "UNIQUE constraint enforced", "duplicate insert unexpectedly succeeded")
        except IntegrityError:
            conn.rollback()
            record(PASS, "UNIQUE constraint enforced, transaction rolled back")
        count = conn.execute(text(f"SELECT count(*) FROM {temp}")).scalar()
        record(PASS if count == 1 else FAIL, "rollback left no partial row", f"rows={count}")

        # Rollback of an uncommitted insert
        conn.execute(text(f"INSERT INTO {temp} (email) VALUES (:e)"), {"e": "rollback@example.invalid"})
        conn.rollback()
        count = conn.execute(text(f"SELECT count(*) FROM {temp}")).scalar()
        record(PASS if count == 1 else FAIL, "uncommitted INSERT discarded by rollback", f"rows={count}")

        # PostgreSQL-native case-insensitive search used by the app
        hits = conn.execute(text(f"SELECT count(*) FROM {temp} WHERE email ILIKE '%ITEST%'")).scalar()
        record(PASS if hits == 1 else FAIL, "ILIKE works natively", f"matches={hits}")

        # DELETE
        conn.execute(text(f"DELETE FROM {temp} WHERE email = :e"), {"e": "itest@example.invalid"})
        conn.commit()
        count = conn.execute(text(f"SELECT count(*) FROM {temp}")).scalar()
        record(PASS if count == 0 else FAIL, "DELETE + commit", f"rows={count}")
    finally:
        try:
            conn.execute(text(f"DROP TABLE IF EXISTS {temp}"))
            conn.commit()
            record(PASS, "temporary table dropped")
        except Exception as exc:  # noqa: BLE001
            record(WARN, "temporary table cleanup", f"{type(exc).__name__} (temp tables vanish on disconnect anyway)")
        conn.close()


def check_query_compatibility() -> None:
    print("\n--- 4. Application query compatibility ---")
    dialect = postgresql.dialect()
    patterns = {
        "login lookup (email =)": select(models.User).where(models.User.email == "x@example.com"),
        "job search (ilike)": select(models.JobRole).where(
            or_(
                models.JobRole.job_title.ilike("%backend%"),
                models.JobRole.company.ilike("%backend%"),
                models.JobRole.required_skills.ilike("%backend%"),
            )
        ),
        "resume join user": select(models.Resume).join(models.User, models.Resume.user_id == models.User.user_id),
        "analysis order by id desc": select(models.ResumeAnalysis).order_by(models.ResumeAnalysis.analysis_id.desc()).limit(10),
        "progress count": select(func.count()).select_from(models.StudentProgress),
    }
    sqlite_only = ("strftime(", "json_extract(", "PRAGMA", "AUTOINCREMENT", "last_insert_rowid", "group_concat(", "INSERT OR REPLACE")
    for label, stmt in patterns.items():
        sql = str(stmt.compile(dialect=dialect, compile_kwargs={"literal_binds": True}))
        bad = [token for token in sqlite_only if token.lower() in sql.lower()]
        record(PASS if not bad else FAIL, f"compiles for PostgreSQL: {label}", "no SQLite-only SQL" if not bad else f"found {bad}")

    # Execute representative queries read-only against the real database.
    db = SessionLocal()
    try:
        db.execute(text("SET TRANSACTION READ ONLY"))
        users = db.query(models.User).count()
        jobs = db.query(models.JobRole).filter(models.JobRole.job_title.ilike("%a%")).count()
        joined = (
            db.query(models.Resume, models.User)
            .join(models.User, models.Resume.user_id == models.User.user_id)
            .limit(5)
            .all()
        )
        record(PASS, "executed read-only app queries on Neon", f"users={users}, ilike jobs={jobs}, joined resumes={len(joined)}")
        db.rollback()
    finally:
        db.close()


def check_pooling() -> None:
    print("\n--- 5. Connection pooling / serverless compatibility ---")
    pool = engine.pool
    record(INFO, "pool class", type(pool).__name__)
    record(PASS if getattr(pool, "_pre_ping", False) else WARN, "pool_pre_ping enabled", str(getattr(pool, "_pre_ping", None)))
    record(INFO, "pool_recycle (s)", str(getattr(pool, "_recycle", "n/a")))
    record(INFO, "pool_use_lifo", str(getattr(pool, "_use_lifo", "n/a")))
    record(INFO, "pool_size / max_overflow", f"{getattr(pool, 'size', lambda: 'n/a')()} / {getattr(pool, '_max_overflow', 'n/a')}")

    conns = []
    try:
        for _ in range(min(5, pool.size() if hasattr(pool, "size") else 5)):
            c = engine.connect()
            c.execute(text("SELECT 1"))
            conns.append(c)
        record(PASS, f"checked out {len(conns)} concurrent pooled connections")
    finally:
        for c in conns:
            c.close()
    record(PASS if pool.checkedout() == 0 else FAIL, "all pooled connections returned", f"checked out={pool.checkedout()}")

    # Stale-connection recovery: the pool must not hand back a dead socket
    # (Neon suspends idle compute, so this is the serverless failure mode).
    victim = engine.connect()
    backend_pid = victim.execute(text("SELECT pg_backend_pid()")).scalar()
    victim.close()  # returned to pool while still "healthy"
    try:
        killer = engine.connect()
        killer.execute(text("SELECT pg_terminate_backend(:p)"), {"p": backend_pid})
        killer.close()
    except Exception as exc:  # noqa: BLE001
        record(WARN, "could not terminate idle backend for stale test", type(exc).__name__)

    try:
        fresh = engine.connect()
        fresh.execute(text("SELECT 1"))
        fresh.close()
        record(PASS, "pool discarded a dead connection and reconnected (pre_ping)")
    except Exception as exc:  # noqa: BLE001
        record(FAIL, "stale connection recovery", f"{type(exc).__name__}: {exc}")
    finally:
        engine.dispose()


def main() -> int:
    print("=" * 78)
    print("Skillora - Neon runtime integration tests")
    print("=" * 78)
    info = describe_url(engine.url.render_as_string(hide_password=False))
    print(f"Target: {info.get('backend')} host={info.get('host')} db={info.get('database')} "
          f"sslmode={info.get('sslmode')} pooled={info.get('pooled_endpoint')}")

    conn = engine.connect()
    try:
        before = table_counts(conn)
    finally:
        conn.close()
    record(INFO, "row counts before", ", ".join(f"{k}={v}" for k, v in before.items()))

    check_session_lifecycle()
    conn = engine.connect()
    try:
        check_identity_defaults(conn)
    finally:
        conn.close()
    check_temp_table_crud()
    check_query_compatibility()
    check_pooling()

    conn = engine.connect()
    try:
        after = table_counts(conn)
    finally:
        conn.close()
    record(INFO, "row counts after", ", ".join(f"{k}={v}" for k, v in after.items()))
    record(
        PASS if before == after else FAIL,
        "application tables untouched (before == after)",
        "identical" if before == after else f"CHANGED: {before} -> {after}",
    )

    passed = sum(1 for s, _, _ in results if s == PASS)
    failed = sum(1 for s, _, _ in results if s == FAIL)
    warned = sum(1 for s, _, _ in results if s == WARN)
    print("\n" + "=" * 78)
    print(f"SUMMARY: {passed} passed, {failed} failed, {warned} warnings")
    print("=" * 78)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
