from typing import Any

from pydantic import BaseModel, Field


class BlockOut(BaseModel):
    block_index: int
    timestamp: str
    data: dict[str, Any] = Field(default_factory=dict)
    previous_hash: str
    nonce: int
    hash: str


class ChainVerifyOut(BaseModel):
    valid: bool
    length: int
    tampered_block: int | None = None
    status: str  # "verified" | "tampered" | "empty" | "unavailable"
    reason: str
    verification_duration_ms: float = 0.0
    latest_block: BlockOut | None = None
    latest_ga_block: BlockOut | None = None


class BlocksPageOut(BaseModel):
    items: list[BlockOut] = Field(default_factory=list)
    offset: int
    limit: int
    has_more: bool
