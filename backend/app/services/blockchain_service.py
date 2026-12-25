"""Tamper-evident custom hash-chain ledger service for TAG-VB GA optimization audits.

Note: This is a centralized, append-only hash-chain audit ledger stored in a dedicated
second Supabase PostgreSQL project. Its Proof-of-Work is a lightweight demonstration
mechanism, not decentralized consensus.
"""

import hashlib
import json
import logging
import time as perf_time
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import get_settings
from app.services.ledger_db import (
    LedgerConflictError,
    LedgerError,
    LedgerSupabaseClient,
    get_ledger_db,
)

logger = logging.getLogger(__name__)

ALGORITHM_VERSION = "tag-vb-ga-v1.1"
FITNESS_FUNCTION_VERSION = "tag-vb-fitness-v1.0"
FITNESS_FORMULA = "F(B) = w_T*T(B) + w_Q*Q(B) + w_C*C(B) - w_P*P(B) - w_R*R(B)"


class LedgerMiningError(LedgerError):
    """Raised when Proof-of-Work exceeds the configured maximum nonce attempts."""


def normalize_timestamp(ts: datetime | str | None = None) -> str:
    """Normalize a datetime or ISO-8601 string to UTC YYYY-MM-DDTHH:MM:SS.ffffffZ."""
    if ts is None:
        dt = datetime.now(timezone.utc)
    elif isinstance(ts, datetime):
        dt = ts.astimezone(timezone.utc) if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
    else:
        raw = str(ts).strip()
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        dt = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def normalize_json_value(value: Any) -> Any:
    """Recursively normalize Python/DB values into deterministic JSON-serializable types."""
    if isinstance(value, dict):
        return {str(k): normalize_json_value(v) for k, v in sorted(value.items(), key=lambda x: str(x[0]))}
    if isinstance(value, (list, tuple)):
        return [normalize_json_value(v) for v in value]
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime):
        return normalize_timestamp(value)
    return value


def canonical_block_json(
    block_index: int,
    timestamp: str,
    data: dict[str, Any],
    previous_hash: str,
    nonce: int,
) -> str:
    """Serialize block fields deterministically (excluding `hash`)."""
    block_fields = {
        "block_index": int(block_index),
        "timestamp": normalize_timestamp(timestamp),
        "data": normalize_json_value(data),
        "previous_hash": str(previous_hash),
        "nonce": int(nonce),
    }
    return json.dumps(
        block_fields,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def compute_block_hash(
    block_index: int,
    timestamp: str,
    data: dict[str, Any],
    previous_hash: str,
    nonce: int,
) -> str:
    """Compute deterministic SHA-256 hex digest for a block."""
    payload = canonical_block_json(block_index, timestamp, data, previous_hash, nonce)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def mine_block_fields(
    block_index: int,
    timestamp: str,
    data: dict[str, Any],
    previous_hash: str,
    *,
    difficulty: str | None = None,
    max_nonce: int | None = None,
) -> tuple[int, str, float, int]:
    """Run bounded Proof-of-Work nonce search until hash starts with `difficulty`."""
    settings = get_settings()
    target_prefix = difficulty if difficulty is not None else settings.LEDGER_POW_DIFFICULTY
    nonce_limit = max_nonce if max_nonce is not None else settings.LEDGER_MAX_NONCE

    norm_ts = normalize_timestamp(timestamp)
    norm_data = normalize_json_value(data)

    started = perf_time.perf_counter()
    for nonce in range(nonce_limit):
        digest = compute_block_hash(block_index, norm_ts, norm_data, previous_hash, nonce)
        if digest.startswith(target_prefix):
            duration_ms = round((perf_time.perf_counter() - started) * 1000, 3)
            return nonce, digest, duration_ms, nonce + 1

    raise LedgerMiningError(
        f"Proof-of-Work failed to find hash with prefix '{target_prefix}' "
        f"within {nonce_limit} attempts."
    )


@lru_cache(maxsize=1)
def get_ga_algorithm_integrity() -> dict[str, str]:
    """Compute SHA-256 integrity hash of the GA optimizer source file."""
    ga_path = Path(__file__).resolve().parent / "ga_optimizer.py"
    source_bytes = ga_path.read_bytes()
    return {
        "algorithm_version": ALGORITHM_VERSION,
        "algorithm_source_hash": hashlib.sha256(source_bytes).hexdigest(),
        "fitness_function_version": FITNESS_FUNCTION_VERSION,
        "fitness_formula": FITNESS_FORMULA,
        "fitness_formula_hash": hashlib.sha256(FITNESS_FORMULA.encode("utf-8")).hexdigest(),
    }


def ensure_genesis_block(
    client: LedgerSupabaseClient | None = None,
    *,
    difficulty: str | None = None,
    max_nonce: int | None = None,
) -> dict[str, Any]:
    """Create Genesis block (index 0) if the ledger is empty, handling concurrent races safely."""
    db = client or get_ledger_db()
    latest = db.get_latest_block()
    if latest is not None:
        return latest

    genesis_data = {
        "record_type": "GENESIS",
        "system": "TAG-VB",
        "version": ALGORITHM_VERSION,
        "description": "TAG-VB Genetic Algorithm Audit Ledger Genesis Block",
    }
    ts = normalize_timestamp()
    nonce, digest, _, _ = mine_block_fields(
        0,
        ts,
        genesis_data,
        "0",
        difficulty=difficulty,
        max_nonce=max_nonce,
    )
    genesis_block = {
        "block_index": 0,
        "timestamp": ts,
        "data": genesis_data,
        "previous_hash": "0",
        "nonce": nonce,
        "hash": digest,
    }
    try:
        return db.insert_block(genesis_block)
    except LedgerConflictError:
        existing = db.get_block_by_index(0)
        if existing is not None:
            return existing
        raise


def mine_and_save_block(
    data: dict[str, Any],
    *,
    client: LedgerSupabaseClient | None = None,
    difficulty: str | None = None,
    max_nonce: int | None = None,
    max_retries: int | None = None,
) -> dict[str, Any]:
    """Mine and persist a new block with optimistic concurrency & idempotency support."""
    settings = get_settings()
    db = client or get_ledger_db()
    retries = max_retries if max_retries is not None else settings.LEDGER_MAX_CONCURRENCY_RETRIES
    norm_data = normalize_json_value(data)

    run_id = norm_data.get("optimization_run_id") if isinstance(norm_data, dict) else None
    if run_id:
        existing = db.get_block_by_run_id(str(run_id))
        if existing is not None:
            return {
                **existing,
                "recorded": True,
                "idempotent_hit": True,
                "mining_duration_ms": 0.0,
                "mining_attempts": 0,
                "insert_duration_ms": 0.0,
                "concurrency_retries": 0,
            }

    ensure_genesis_block(db, difficulty=difficulty, max_nonce=max_nonce)

    last_conflict: Exception | None = None
    for attempt in range(retries + 1):
        latest = db.get_latest_block()
        if latest is None:
            latest = ensure_genesis_block(db, difficulty=difficulty, max_nonce=max_nonce)

        next_index = int(latest["block_index"]) + 1
        prev_hash = str(latest["hash"])
        ts = normalize_timestamp()

        nonce, digest, mining_ms, mining_attempts = mine_block_fields(
            next_index,
            ts,
            norm_data,
            prev_hash,
            difficulty=difficulty,
            max_nonce=max_nonce,
        )
        candidate = {
            "block_index": next_index,
            "timestamp": ts,
            "data": norm_data,
            "previous_hash": prev_hash,
            "nonce": nonce,
            "hash": digest,
        }

        insert_started = perf_time.perf_counter()
        try:
            saved = db.insert_block(candidate)
            insert_ms = round((perf_time.perf_counter() - insert_started) * 1000, 3)
            return {
                **saved,
                "recorded": True,
                "idempotent_hit": False,
                "mining_duration_ms": mining_ms,
                "mining_attempts": mining_attempts,
                "insert_duration_ms": insert_ms,
                "concurrency_retries": attempt,
            }
        except LedgerConflictError as exc:
            last_conflict = exc
            if run_id:
                existing = db.get_block_by_run_id(str(run_id))
                if existing is not None:
                    return {
                        **existing,
                        "recorded": True,
                        "idempotent_hit": True,
                        "mining_duration_ms": mining_ms,
                        "mining_attempts": mining_attempts,
                        "insert_duration_ms": 0.0,
                        "concurrency_retries": attempt,
                    }
            logger.warning(
                "Blockchain optimistic concurrency conflict at block_index=%s (retry %d/%d)",
                next_index,
                attempt + 1,
                retries,
            )

    raise LedgerConflictError(
        f"Failed to append block after {retries} concurrency retries: {last_conflict}"
    )


def verify_chain(
    *,
    client: LedgerSupabaseClient | None = None,
    difficulty: str | None = None,
    page_size: int = 200,
) -> dict[str, Any]:
    """Verify full chain integrity using paginated reads from the second Supabase project."""
    settings = get_settings()
    db = client or get_ledger_db()
    target_prefix = difficulty if difficulty is not None else settings.LEDGER_POW_DIFFICULTY

    started = perf_time.perf_counter()
    offset = 0
    total_length = 0
    expected_index = 0
    prev_hash = "0"
    latest_block: dict[str, Any] | None = None
    latest_ga_block: dict[str, Any] | None = None

    while True:
        page = db.fetch_blocks_page(offset=offset, limit=page_size)
        if not page:
            break

        for block in page:
            total_length += 1
            latest_block = block
            b_data = block.get("data") or {}
            if isinstance(b_data, dict) and b_data.get("record_type") == "GA_OPTIMIZATION":
                latest_ga_block = block

            idx = int(block["block_index"])
            if idx != expected_index:
                return {
                    "valid": False,
                    "length": total_length,
                    "tampered_block": expected_index,
                    "reason": f"Missing or non-continuous block_index: expected {expected_index}, got {idx}.",
                    "verification_duration_ms": round((perf_time.perf_counter() - started) * 1000, 3),
                    "latest_block": latest_block,
                    "latest_ga_block": latest_ga_block,
                }

            stored_prev = str(block["previous_hash"])
            if idx == 0 and stored_prev != "0":
                return {
                    "valid": False,
                    "length": total_length,
                    "tampered_block": 0,
                    "reason": "Genesis block previous_hash must be '0'.",
                    "verification_duration_ms": round((perf_time.perf_counter() - started) * 1000, 3),
                    "latest_block": latest_block,
                    "latest_ga_block": latest_ga_block,
                }
            if idx > 0 and stored_prev != prev_hash:
                return {
                    "valid": False,
                    "length": total_length,
                    "tampered_block": idx,
                    "reason": f"Broken previous_hash link at block {idx}.",
                    "verification_duration_ms": round((perf_time.perf_counter() - started) * 1000, 3),
                    "latest_block": latest_block,
                    "latest_ga_block": latest_ga_block,
                }

            stored_hash = str(block["hash"])
            if not stored_hash.startswith(target_prefix):
                return {
                    "valid": False,
                    "length": total_length,
                    "tampered_block": idx,
                    "reason": f"Block {idx} hash does not meet PoW difficulty '{target_prefix}'.",
                    "verification_duration_ms": round((perf_time.perf_counter() - started) * 1000, 3),
                    "latest_block": latest_block,
                    "latest_ga_block": latest_ga_block,
                }

            recomputed = compute_block_hash(
                idx,
                str(block["timestamp"]),
                b_data,
                stored_prev,
                int(block["nonce"]),
            )
            if recomputed != stored_hash:
                return {
                    "valid": False,
                    "length": total_length,
                    "tampered_block": idx,
                    "reason": f"SHA-256 hash mismatch at block {idx} (data or metadata tampered).",
                    "verification_duration_ms": round((perf_time.perf_counter() - started) * 1000, 3),
                    "latest_block": latest_block,
                    "latest_ga_block": latest_ga_block,
                }

            prev_hash = stored_hash
            expected_index += 1

        if len(page) < page_size:
            break
        offset += page_size

    duration_ms = round((perf_time.perf_counter() - started) * 1000, 3)
    if total_length == 0:
        return {
            "valid": True,
            "length": 0,
            "tampered_block": None,
            "reason": "Ledger is empty (Genesis block not yet initialized).",
            "verification_duration_ms": duration_ms,
            "latest_block": None,
            "latest_ga_block": None,
        }

    return {
        "valid": True,
        "length": total_length,
        "tampered_block": None,
        "reason": "All blocks, hashes, PoW difficulties, and previous_hash links verified.",
        "verification_duration_ms": duration_ms,
        "latest_block": latest_block,
        "latest_ga_block": latest_ga_block,
    }
