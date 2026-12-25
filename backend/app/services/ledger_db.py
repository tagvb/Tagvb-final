"""REST client for the SECOND, dedicated Supabase project storing the GA audit ledger.

Uses httpx against Supabase PostgREST (/rest/v1/blocks) with the ledger project's
service-role key. Never touches the primary application database or local storage.
"""

from typing import Any

import httpx

from app.core.config import get_settings


class LedgerError(Exception):
    """Base exception for blockchain ledger operations."""


class LedgerNotConfiguredError(LedgerError):
    """Raised when LEDGER_SUPABASE_URL or LEDGER_SUPABASE_SERVICE_ROLE_KEY is missing."""


class LedgerConflictError(LedgerError):
    """Raised on primary key (block_index) or idempotency key conflicts."""


class LedgerUnavailableError(LedgerError):
    """Raised when the second Supabase project cannot be reached or rejects the request."""


class LedgerSupabaseClient:
    """Lightweight REST client for the dedicated blockchain ledger Supabase project."""

    def __init__(
        self,
        url: str | None = None,
        service_role_key: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        settings = get_settings()
        raw_url = (url if url is not None else (settings.LEDGER_SUPABASE_URL or "")).strip().rstrip("/")
        if raw_url.endswith("/rest/v1"):
            raw_url = raw_url[: -len("/rest/v1")]
        self.url = raw_url
        self.service_role_key = (
            service_role_key
            if service_role_key is not None
            else (settings.LEDGER_SUPABASE_SERVICE_ROLE_KEY or "")
        ).strip()
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else settings.LEDGER_REQUEST_TIMEOUT_SECONDS
        )

    def is_configured(self) -> bool:
        return bool(self.url and self.service_role_key)

    def _ensure_configured(self) -> None:
        if not self.is_configured():
            raise LedgerNotConfiguredError(
                "Ledger Supabase credentials (LEDGER_SUPABASE_URL, "
                "LEDGER_SUPABASE_SERVICE_ROLE_KEY) are not configured."
            )

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "apikey": self.service_role_key,
            "Authorization": f"Bearer {self.service_role_key}",
            "Content-Type": "application/json",
        }
        if extra:
            headers.update(extra)
        return headers

    @property
    def _blocks_endpoint(self) -> str:
        return f"{self.url}/rest/v1/blocks"

    def get_latest_block(self) -> dict[str, Any] | None:
        self._ensure_configured()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(
                    self._blocks_endpoint,
                    headers=self._headers(),
                    params={
                        "select": "block_index,timestamp,data,previous_hash,nonce,hash",
                        "order": "block_index.desc",
                        "limit": "1",
                    },
                )
        except httpx.HTTPError as exc:
            raise LedgerUnavailableError(f"Failed to query latest block: {exc}") from exc

        if resp.status_code >= 400:
            raise LedgerUnavailableError(
                f"Ledger Supabase error {resp.status_code}: {resp.text[:300]}"
            )
        rows = resp.json()
        return rows[0] if rows else None

    def get_block_by_index(self, block_index: int) -> dict[str, Any] | None:
        self._ensure_configured()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(
                    self._blocks_endpoint,
                    headers=self._headers(),
                    params={
                        "select": "block_index,timestamp,data,previous_hash,nonce,hash",
                        "block_index": f"eq.{block_index}",
                        "limit": "1",
                    },
                )
        except httpx.HTTPError as exc:
            raise LedgerUnavailableError(f"Failed to query block {block_index}: {exc}") from exc

        if resp.status_code >= 400:
            raise LedgerUnavailableError(
                f"Ledger Supabase error {resp.status_code}: {resp.text[:300]}"
            )
        rows = resp.json()
        return rows[0] if rows else None

    def get_block_by_run_id(self, optimization_run_id: str) -> dict[str, Any] | None:
        self._ensure_configured()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(
                    self._blocks_endpoint,
                    headers=self._headers(),
                    params={
                        "select": "block_index,timestamp,data,previous_hash,nonce,hash",
                        "data->>optimization_run_id": f"eq.{optimization_run_id}",
                        "limit": "1",
                    },
                )
        except httpx.HTTPError as exc:
            raise LedgerUnavailableError(
                f"Failed to check idempotency for run {optimization_run_id}: {exc}"
            ) from exc

        if resp.status_code >= 400:
            raise LedgerUnavailableError(
                f"Ledger Supabase error {resp.status_code}: {resp.text[:300]}"
            )
        rows = resp.json()
        return rows[0] if rows else None

    def insert_block(self, block: dict[str, Any]) -> dict[str, Any]:
        self._ensure_configured()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.post(
                    self._blocks_endpoint,
                    headers=self._headers({"Prefer": "return=representation"}),
                    json=block,
                )
        except httpx.HTTPError as exc:
            raise LedgerUnavailableError(f"Failed to insert block: {exc}") from exc

        if resp.status_code == 409:
            raise LedgerConflictError(
                f"Block conflict at index {block.get('block_index')}: {resp.text[:200]}"
            )
        if resp.status_code >= 400:
            body_lower = resp.text.lower()
            if "duplicate key" in body_lower or "23505" in body_lower:
                raise LedgerConflictError(
                    f"Duplicate block key at index {block.get('block_index')}: {resp.text[:200]}"
                )
            raise LedgerUnavailableError(
                f"Ledger Supabase insert error {resp.status_code}: {resp.text[:300]}"
            )

        rows = resp.json()
        return rows[0] if isinstance(rows, list) and rows else block

    def fetch_blocks_page(self, offset: int = 0, limit: int = 200) -> list[dict[str, Any]]:
        self._ensure_configured()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(
                    self._blocks_endpoint,
                    headers=self._headers(),
                    params={
                        "select": "block_index,timestamp,data,previous_hash,nonce,hash",
                        "order": "block_index.asc",
                        "offset": str(offset),
                        "limit": str(limit),
                    },
                )
        except httpx.HTTPError as exc:
            raise LedgerUnavailableError(f"Failed to fetch blocks page: {exc}") from exc

        if resp.status_code >= 400:
            raise LedgerUnavailableError(
                f"Ledger Supabase error {resp.status_code}: {resp.text[:300]}"
            )
        return resp.json()


def get_ledger_db() -> LedgerSupabaseClient:
    """Return a configured REST client for the dedicated blockchain ledger Supabase project."""
    return LedgerSupabaseClient()
