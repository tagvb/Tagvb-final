"""Automated tests for TAG-VB's custom Supabase-backed GA audit blockchain ledger."""

import copy
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.optimization import OptimizationRun
from app.services import blockchain_service
from app.services.ledger_db import (
    LedgerConflictError,
    LedgerUnavailableError,
    get_ledger_db,
)
from tests.test_ga_audit import _create_admin_token, _create_vendor, _get_categories, _register_customer_headers


class InMemoryMockLedgerClient:
    """Thread-safe mock of LedgerSupabaseClient enforcing PK & idempotency constraints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.blocks: dict[int, dict] = {}

    def is_configured(self) -> bool:
        return True

    def get_latest_block(self) -> dict | None:
        with self._lock:
            if not self.blocks:
                return None
            max_idx = max(self.blocks.keys())
            return copy.deepcopy(self.blocks[max_idx])

    def get_block_by_index(self, block_index: int) -> dict | None:
        with self._lock:
            blk = self.blocks.get(block_index)
            return copy.deepcopy(blk) if blk else None

    def get_block_by_run_id(self, optimization_run_id: str) -> dict | None:
        with self._lock:
            for idx in sorted(self.blocks.keys()):
                blk = self.blocks[idx]
                if blk.get("data", {}).get("optimization_run_id") == optimization_run_id:
                    return copy.deepcopy(blk)
            return None

    def insert_block(self, block: dict) -> dict:
        with self._lock:
            idx = int(block["block_index"])
            if idx in self.blocks:
                raise LedgerConflictError(f"Duplicate block_index {idx}")
            run_id = (block.get("data") or {}).get("optimization_run_id")
            if run_id:
                for existing in self.blocks.values():
                    if (existing.get("data") or {}).get("optimization_run_id") == run_id:
                        raise LedgerConflictError(f"Duplicate optimization_run_id {run_id}")
            stored = copy.deepcopy(block)
            self.blocks[idx] = stored
            return copy.deepcopy(stored)

    def fetch_blocks_page(self, offset: int = 0, limit: int = 200) -> list[dict]:
        with self._lock:
            ordered = [copy.deepcopy(self.blocks[i]) for i in sorted(self.blocks.keys())]
            return ordered[offset : offset + limit]


def test_canonical_hashing_and_timestamp_normalization():
    ts_utc = datetime(2026, 12, 25, 10, 30, 0, 123456, tzinfo=timezone.utc)
    ts_iso_z = "2026-12-25T10:30:00.123456Z"
    ts_iso_offset = "2026-12-25T16:00:00.123456+05:30"

    assert blockchain_service.normalize_timestamp(ts_utc) == ts_iso_z
    assert blockchain_service.normalize_timestamp(ts_iso_offset) == ts_iso_z

    data = {"b": 2, "a": {"z": 9, "y": 1}}
    h1 = blockchain_service.compute_block_hash(1, ts_iso_z, data, "00abc", 42)
    h2 = blockchain_service.compute_block_hash(1, ts_iso_offset, {"a": {"y": 1, "z": 9}, "b": 2}, "00abc", 42)
    assert h1 == h2

    # Changing data or nonce changes hash
    h_diff_data = blockchain_service.compute_block_hash(1, ts_iso_z, {"b": 3, "a": {"y": 1, "z": 9}}, "00abc", 42)
    h_diff_nonce = blockchain_service.compute_block_hash(1, ts_iso_z, data, "00abc", 43)
    assert h1 != h_diff_data
    assert h1 != h_diff_nonce


def test_genesis_initialization_and_idempotency():
    mock_db = InMemoryMockLedgerClient()
    g1 = blockchain_service.ensure_genesis_block(mock_db, difficulty="00")
    g2 = blockchain_service.ensure_genesis_block(mock_db, difficulty="00")

    assert g1["block_index"] == 0
    assert g1["previous_hash"] == "0"
    assert g1["hash"].startswith("00")
    assert g1["hash"] == g2["hash"]
    assert len(mock_db.blocks) == 1


def test_mining_persistence_and_idempotent_run_id():
    mock_db = InMemoryMockLedgerClient()

    b1 = blockchain_service.mine_and_save_block(
        {"record_type": "GA_OPTIMIZATION", "optimization_run_id": "run-1", "score": 0.85},
        client=mock_db,
        difficulty="00",
    )
    assert b1["block_index"] == 1
    assert b1["previous_hash"] == mock_db.blocks[0]["hash"]
    assert b1["hash"].startswith("00")
    assert b1["idempotent_hit"] is False

    # Same optimization_run_id should return existing block idempotently
    b1_dup = blockchain_service.mine_and_save_block(
        {"record_type": "GA_OPTIMIZATION", "optimization_run_id": "run-1", "score": 0.85},
        client=mock_db,
        difficulty="00",
    )
    assert b1_dup["block_index"] == 1
    assert b1_dup["idempotent_hit"] is True
    assert len(mock_db.blocks) == 2

    # Bounded PoW failure handling
    with pytest.raises(blockchain_service.LedgerMiningError):
        blockchain_service.mine_block_fields(
            2, "2026-12-25T10:30:00.000000Z", {"x": 1}, b1["hash"], difficulty="000000", max_nonce=5
        )


def test_concurrent_block_creation_optimistic_retries():
    mock_db = InMemoryMockLedgerClient()
    blockchain_service.ensure_genesis_block(mock_db, difficulty="00")

    def worker(i: int) -> dict:
        return blockchain_service.mine_and_save_block(
            {"record_type": "GA_OPTIMIZATION", "optimization_run_id": f"concurrent-{i}"},
            client=mock_db,
            difficulty="00",
            max_retries=10,
        )

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(worker, range(8)))

    assert len(results) == 8
    assert len(mock_db.blocks) == 9  # Genesis + 8 concurrent blocks
    indices = sorted(mock_db.blocks.keys())
    assert indices == list(range(9))

    verify_res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert verify_res["valid"] is True
    assert verify_res["length"] == 9
    assert verify_res["tampered_block"] is None


def test_verify_chain_tamper_detection_and_pagination():
    mock_db = InMemoryMockLedgerClient()

    # Empty chain
    empty_res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert empty_res["valid"] is True
    assert empty_res["length"] == 0

    for i in range(1, 5):
        blockchain_service.mine_and_save_block(
            {"record_type": "GA_OPTIMIZATION", "optimization_run_id": f"r-{i}"},
            client=mock_db,
            difficulty="00",
        )

    # Paginated valid verification (page_size=2 across 5 blocks)
    ok = blockchain_service.verify_chain(client=mock_db, difficulty="00", page_size=2)
    assert ok["valid"] is True
    assert ok["length"] == 5

    # 1. Tamper block data
    saved_b2 = copy.deepcopy(mock_db.blocks[2])
    mock_db.blocks[2]["data"]["optimization_run_id"] = "hacked"
    res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert res["valid"] is False
    assert res["tampered_block"] == 2
    mock_db.blocks[2] = saved_b2

    # 2. Tamper hash (invalid PoW)
    mock_db.blocks[3]["hash"] = "ff" + mock_db.blocks[3]["hash"][2:]
    res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert res["valid"] is False
    assert res["tampered_block"] == 3
    mock_db.blocks[3]["hash"] = saved_b2["hash"] if False else blockchain_service.compute_block_hash(
        3, mock_db.blocks[3]["timestamp"], mock_db.blocks[3]["data"], mock_db.blocks[3]["previous_hash"], mock_db.blocks[3]["nonce"]
    )

    # 3. Broken previous_hash link
    saved_prev = mock_db.blocks[4]["previous_hash"]
    mock_db.blocks[4]["previous_hash"] = "00deadbeef"
    res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert res["valid"] is False
    assert res["tampered_block"] == 4
    mock_db.blocks[4]["previous_hash"] = saved_prev

    # 4. Missing block
    removed = mock_db.blocks.pop(2)
    res = blockchain_service.verify_chain(client=mock_db, difficulty="00")
    assert res["valid"] is False
    assert res["tampered_block"] == 2
    mock_db.blocks[2] = removed


def test_ga_endpoint_records_blockchain_and_survives_ledger_failure(
    client: TestClient, db_session: Session, monkeypatch
):
    mock_db = InMemoryMockLedgerClient()
    monkeypatch.setattr("app.services.blockchain_service.get_ledger_db", lambda: mock_db)
    monkeypatch.setattr("app.services.ga_optimizer.get_ledger_db", lambda: mock_db)
    monkeypatch.setattr("app.api.routes.blockchain.get_ledger_db", lambda: mock_db)

    admin_token = _create_admin_token(client, db_session)
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    cust_headers = _register_customer_headers(client, "chain_cust@example.com")
    cats = _get_categories(client, admin_token)
    ev_date = date.today() + timedelta(days=40)

    _create_vendor(
        client,
        admin_headers,
        email="chain_c1@example.com",
        business_name="Chain Catering",
        cat_name="Catering",
        cat_id=cats["catering"],
        price="35000",
        ev_date=ev_date,
    )
    _create_vendor(
        client,
        admin_headers,
        email="chain_p1@example.com",
        business_name="Chain Photo",
        cat_name="Photography",
        cat_id=cats["photography"],
        price="25000",
        ev_date=ev_date,
    )

    ev = client.post(
        "/api/v1/events",
        headers=cust_headers,
        json={
            "event_name": "Blockchain Audited Gala",
            "event_date": ev_date.isoformat(),
            "location": "Coimbatore",
            "city": "Coimbatore",
            "guest_count": 100,
            "total_budget": "150000.00",
            "required_categories": [
                {"category_id": cats["catering"]},
                {"category_id": cats["photography"]},
            ],
        },
    ).json()

    opt_res = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={"random_seed": 42, "force_rerun": True},
    )
    assert opt_res.status_code == 200
    body = opt_res.json()
    assert body["status"] == "completed"
    assert body["blockchain"]["recorded"] is True
    assert body["blockchain"]["status"] == "confirmed"
    assert body["blockchain"]["block_index"] == 1
    assert body["blockchain"]["transaction_type"] == "GA_OPTIMIZATION"

    # Verify hash and block metadata are also persisted in the primary DB
    import uuid as _uuid

    primary_run = db_session.get(OptimizationRun, _uuid.UUID(body["id"]))
    assert primary_run is not None
    assert primary_run.blockchain_hash == body["blockchain"]["hash"]
    assert primary_run.blockchain_block_index == 1
    assert primary_run.blockchain_status == "confirmed"

    # Verify stored block contains actual GA metadata
    blk = mock_db.blocks[1]["data"]
    assert blk["record_type"] == "GA_OPTIMIZATION"
    assert blk["optimization_run_id"] == body["id"]
    assert blk["parameters"]["population_size"] == 50
    assert blk["parameters"]["generations"] == 100
    assert blk["output"]["best_fitness_score"] == float(body["bundles"][0]["fitness_score"])
    assert "algorithm_source_hash" in blk["integrity"]

    # Verify RBAC on /verify-chain (customer forbidden, admin allowed)
    assert client.get("/api/v1/verify-chain", headers=cust_headers).status_code == 403
    verify_http = client.get("/api/v1/verify-chain", headers=admin_headers)
    assert verify_http.status_code == 200
    v_body = verify_http.json()
    assert v_body["valid"] is True
    assert v_body["length"] == 2
    assert v_body["tampered_block"] is None

    # Simulate ledger outage: GA optimization MUST still succeed and return status='failed'
    class FailingLedger:
        def is_configured(self):
            return True

        def get_block_by_run_id(self, _):
            raise LedgerUnavailableError("Simulated network outage")

    monkeypatch.setattr("app.services.blockchain_service.get_ledger_db", lambda: FailingLedger())
    outage_res = client.post(
        f"/api/v1/events/{ev['id']}/optimize",
        headers=cust_headers,
        json={"random_seed": 43, "force_rerun": True},
    )
    assert outage_res.status_code == 200
    outage_body = outage_res.json()
    assert outage_body["status"] == "completed"
    assert len(outage_body["bundles"]) >= 1
    assert outage_body["blockchain"]["recorded"] is False
    assert outage_body["blockchain"]["status"] == "failed"

    outage_run = db_session.get(OptimizationRun, _uuid.UUID(outage_body["id"]))
    assert outage_run is not None
    assert outage_run.blockchain_hash is None
    assert outage_run.blockchain_status == "failed"


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_LEDGER_TEST") != "1",
    reason="Set RUN_LIVE_LEDGER_TEST=1 after executing ledger_supabase_schema.sql on the second Supabase project.",
)
def test_live_second_supabase_ledger_connectivity():
    client = get_ledger_db()
    assert client.is_configured()
    res = blockchain_service.verify_chain(client=client)
    assert "valid" in res
