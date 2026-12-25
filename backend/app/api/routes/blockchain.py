from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.dependencies import require_admin
from app.models.user import User
from app.schemas.blockchain import BlocksPageOut, ChainVerifyOut
from app.services import blockchain_service
from app.services.ledger_db import LedgerError, LedgerNotConfiguredError, get_ledger_db

router = APIRouter()


@router.get("/verify-chain", response_model=ChainVerifyOut)
def verify_blockchain_ledger(
    _admin: User = Depends(require_admin),
) -> ChainVerifyOut:
    """Verify integrity, PoW, and hash linkage of the GA audit ledger (Admin only)."""
    try:
        res = blockchain_service.verify_chain()
    except LedgerNotConfiguredError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except LedgerError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if not res["valid"]:
        chain_status = "tampered"
    elif res["length"] == 0:
        chain_status = "empty"
    else:
        chain_status = "verified"

    return ChainVerifyOut(
        valid=res["valid"],
        length=res["length"],
        tampered_block=res["tampered_block"],
        status=chain_status,
        reason=res["reason"],
        verification_duration_ms=res["verification_duration_ms"],
        latest_block=res["latest_block"],
        latest_ga_block=res["latest_ga_block"],
    )


@router.get("/blockchain/blocks", response_model=BlocksPageOut)
def list_ledger_blocks(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=25, ge=1, le=200),
    _admin: User = Depends(require_admin),
) -> BlocksPageOut:
    """Paginated read-only inspection of blockchain ledger blocks (Admin only)."""
    try:
        db = get_ledger_db()
        rows = db.fetch_blocks_page(offset=offset, limit=limit + 1)
    except LedgerError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    has_more = len(rows) > limit
    return BlocksPageOut(
        items=rows[:limit],
        offset=offset,
        limit=limit,
        has_more=has_more,
    )
