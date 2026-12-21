"""One-shot idempotent migration script to transfer all existing application data
from local SQLite (`backend/local_tagvb.db`) into Supabase PostgreSQL (`DATABASE_URL`).

Safety guarantees:
- Opens SQLite in read-only mode; never modifies or deletes the source database.
- Never drops, truncates, recreates, or alters destination Supabase tables.
- Preserves original primary keys, UUIDs, timestamps, and foreign-key relationships.
- Skips records whose primary key (or unique slug/email) already exists in Supabase;
  never overwrites existing Supabase records.
- Runs inside a single PostgreSQL transaction (all-or-nothing on error).
- Resets any PostgreSQL serial/identity sequences if present.

Usage:
    cd backend
    .\\.venv\\Scripts\\python.exe -m app.scripts.migrate_sqlite_to_postgres
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum as SAEnum,
    JSON,
    MetaData,
    Numeric,
    Table,
    Time,
    Uuid,
    create_engine,
    inspect,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID as PGUUID

from app.core.config import BACKEND_DIR, get_settings

# Foreign-key topological order (parents before children)
TABLE_ORDER: list[str] = [
    "vendor_categories",
    "users",
    "customer_profiles",
    "vendor_profiles",
    "vendor_services",
    "vendor_packages",
    "vendor_availability",
    "vendor_portfolio_images",
    "vendor_verification_documents",
    "trust_metrics",
    "vendor_compatibility",
    "events",
    "event_requirements",
    "optimization_runs",
    "optimization_bundles",
    "optimization_bundle_items",
    "bookings",
    "booking_items",
    "reviews",
    "review_moderation_logs",
    "notifications",
]

UNIQUE_KEY_COLS: dict[str, str] = {
    "vendor_categories": "slug",
    "users": "email",
}


def _norm_key(val: Any) -> str:
    """Normalize UUIDs (with or without dashes) and scalar PK/FK values to canonical strings."""
    if isinstance(val, uuid.UUID):
        return str(val)
    s = str(val).strip()
    try:
        return str(uuid.UUID(s))
    except ValueError:
        return s


def _convert_value(val: Any, col_type: Any) -> Any:
    if val is None:
        return None

    if isinstance(col_type, (Uuid, PGUUID)) or "UUID" in str(col_type).upper():
        return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))

    if isinstance(col_type, Boolean) or "BOOL" in str(col_type).upper():
        if isinstance(val, bool):
            return val
        if isinstance(val, (int, float)):
            return bool(val)
        return str(val).strip().lower() in ("1", "true", "t", "yes")

    if isinstance(col_type, (JSON, JSONB)) or "JSON" in str(col_type).upper():
        if isinstance(val, str):
            return json.loads(val)
        return val

    if isinstance(col_type, DateTime) or "TIMESTAMP" in str(col_type).upper():
        if isinstance(val, datetime):
            dt = val
        else:
            dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        if getattr(col_type, "timezone", False) and dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt

    if isinstance(col_type, Date):
        if isinstance(val, date) and not isinstance(val, datetime):
            return val
        return date.fromisoformat(str(val)[:10])

    if isinstance(col_type, Time):
        if isinstance(val, time):
            return val
        return time.fromisoformat(str(val))

    if isinstance(col_type, Numeric):
        return val if isinstance(val, Decimal) else Decimal(str(val))

    if isinstance(col_type, SAEnum):
        return str(val)

    return val


def _normalize_pg_url(raw_url: str) -> str:
    url = raw_url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


def migrate_sqlite_to_postgres(sqlite_path: Path | None = None) -> dict[str, dict[str, int]]:
    db_file = sqlite_path or (BACKEND_DIR / "local_tagvb.db")
    if not db_file.exists():
        raise FileNotFoundError(f"Source SQLite database not found: {db_file}")

    raw_pg_url = os.environ.get("DATABASE_URL") or get_settings().DATABASE_URL
    pg_url = _normalize_pg_url(raw_pg_url)
    if pg_url.startswith("sqlite"):
        raise RuntimeError(
            "Destination DATABASE_URL points to SQLite. Configure Supabase PostgreSQL DATABASE_URL."
        )

    # Read-only SQLite connection
    sqlite_uri = f"sqlite:///file:{db_file.resolve().as_posix()}?mode=ro&uri=true"
    sqlite_eng = create_engine(sqlite_uri)

    connect_args = {"sslmode": "require"} if "sslmode=" not in pg_url else {}
    pg_eng = create_engine(pg_url, connect_args=connect_args, pool_pre_ping=True)

    s_insp = inspect(sqlite_eng)
    p_insp = inspect(pg_eng)
    s_tables = set(s_insp.get_table_names())
    p_tables = set(p_insp.get_table_names())

    pg_meta = MetaData()
    stats: dict[str, dict[str, int]] = {}
    pks_by_table: dict[str, set[str]] = {}
    category_id_remap: dict[str, str] = {}

    with sqlite_eng.connect() as s_conn, pg_eng.begin() as pg_conn:
        for table_name in TABLE_ORDER:
            if table_name not in s_tables or table_name not in p_tables:
                raise RuntimeError(f"Table '{table_name}' missing in source or destination.")

            pg_table = Table(table_name, pg_meta, autoload_with=pg_conn)
            pk_cols = p_insp.get_pk_constraint(table_name).get("constrained_columns") or ["id"]
            pk_col = pk_cols[0]

            existing_pks = {
                _norm_key(r[0])
                for r in pg_conn.execute(select(pg_table.c[pk_col])).fetchall()
            }
            pks_by_table[table_name] = existing_pks

            fk_checks: list[tuple[str, str]] = []
            for fk in p_insp.get_foreign_keys(table_name):
                ref_table = fk.get("referred_table")
                constrained = fk.get("constrained_columns") or []
                if ref_table in pks_by_table and len(constrained) == 1:
                    fk_checks.append((constrained[0], ref_table))

            unique_col = UNIQUE_KEY_COLS.get(table_name)
            existing_uniques: dict[str, str] = {}
            if unique_col:
                existing_uniques = {
                    str(r[1]).lower(): _norm_key(r[0])
                    for r in pg_conn.execute(
                        select(pg_table.c[pk_col], pg_table.c[unique_col])
                    ).fetchall()
                    if r[1] is not None
                }

            s_rows = s_conn.execute(text(f'SELECT * FROM "{table_name}"')).mappings().all()
            to_insert: list[dict[str, Any]] = []
            skipped_dup = 0
            skipped_orphan = 0

            for row in s_rows:
                pk_val = _norm_key(row[pk_col])
                if pk_val in existing_pks:
                    skipped_dup += 1
                    continue
                if unique_col and row[unique_col] is not None:
                    u_key = str(row[unique_col]).lower()
                    if u_key in existing_uniques:
                        if table_name == "vendor_categories":
                            category_id_remap[pk_val] = existing_uniques[u_key]
                        skipped_dup += 1
                        continue

                row_dict = dict(row)
                if (
                    "category_id" in row_dict
                    and row_dict["category_id"] is not None
                    and _norm_key(row_dict["category_id"]) in category_id_remap
                ):
                    row_dict["category_id"] = category_id_remap[_norm_key(row_dict["category_id"])]

                orphan_fk = False
                for fk_col, ref_table in fk_checks:
                    fk_val = row_dict.get(fk_col)
                    if fk_val is not None and _norm_key(fk_val) not in pks_by_table[ref_table]:
                        orphan_fk = True
                        break
                if orphan_fk:
                    skipped_orphan += 1
                    continue

                converted = {
                    col.name: _convert_value(row_dict[col.name], col.type)
                    for col in pg_table.columns
                    if col.name in row_dict
                }
                to_insert.append(converted)
                existing_pks.add(pk_val)
                if unique_col and row[unique_col] is not None:
                    existing_uniques[str(row[unique_col]).lower()] = pk_val

            if to_insert:
                pg_conn.execute(pg_table.insert(), to_insert)

            # Reset any serial/identity sequences if present
            seq_cols = pg_conn.execute(
                text(
                    """
                    SELECT column_name
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name = :tbl
                      AND (column_default LIKE 'nextval%' OR is_identity = 'YES')
                    """
                ),
                {"tbl": table_name},
            ).fetchall()
            for (scol,) in seq_cols:
                pg_conn.execute(
                    text(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence(:tbl, :col),
                            COALESCE((SELECT MAX("{scol}") FROM "{table_name}"), 1),
                            true
                        )
                        """
                    ),
                    {"tbl": table_name, "col": scol},
                )

            stats[table_name] = {
                "sqlite_count": len(s_rows),
                "inserted": len(to_insert),
                "skipped_duplicate": skipped_dup,
                "skipped_orphan_fk": skipped_orphan,
            }

    return stats


if __name__ == "__main__":
    results = migrate_sqlite_to_postgres()
    print("=== SQLITE -> SUPABASE POSTGRESQL MIGRATION SUMMARY ===")
    total_src = 0
    total_ins = 0
    total_dup = 0
    total_orphan = 0
    for tbl, info in results.items():
        total_src += info["sqlite_count"]
        total_ins += info["inserted"]
        total_dup += info["skipped_duplicate"]
        total_orphan += info["skipped_orphan_fk"]
        print(
            f"  {tbl:30s} | sqlite={info['sqlite_count']:4d} | inserted={info['inserted']:4d} | skipped_dup={info['skipped_duplicate']:4d} | skipped_orphan={info['skipped_orphan_fk']:4d}"
        )
    print(
        f"TOTAL: sqlite={total_src}, inserted={total_ins}, skipped_duplicate={total_dup}, skipped_orphan_fk={total_orphan}"
    )
