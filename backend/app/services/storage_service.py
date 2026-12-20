import hashlib
import hmac
import re
import time
import uuid
from pathlib import Path
from typing import Iterable
from urllib.parse import quote

import httpx
from fastapi import HTTPException, UploadFile, status

from app.core.config import BACKEND_DIR, get_settings

ALLOWED_IMAGE_TYPES: dict[str, set[str]] = {
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
    "image/webp": {".webp"},
}

ALLOWED_DOCUMENT_TYPES: dict[str, set[str]] = {
    "application/pdf": {".pdf"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/png": {".png"},
}

LOCAL_STORAGE_ROOT = BACKEND_DIR / "storage_local"


def _sanitize_filename(filename: str | None) -> str:
    base = Path(filename or "file").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", base).strip("._")
    return cleaned[:100] or "upload"


def _detect_magic_mime(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    return None


async def read_and_validate_upload(
    file: UploadFile,
    allowed_types: dict[str, set[str]],
    max_mb: int,
) -> tuple[bytes, str, str]:
    """Read UploadFile bytes and validate size, extension, declared MIME, and magic header."""
    content = await file.read()
    max_bytes = max_mb * 1024 * 1024
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb} MB.",
        )

    safe_name = _sanitize_filename(file.filename)
    ext = Path(safe_name).suffix.lower()
    detected_mime = _detect_magic_mime(content)
    declared_mime = (file.content_type or "").lower().split(";")[0].strip()

    if detected_mime is None or detected_mime not in allowed_types:
        allowed_desc = ", ".join(sorted(allowed_types.keys()))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported or invalid file content. Allowed types: {allowed_desc}.",
        )

    if declared_mime and declared_mime not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported Content-Type '{declared_mime}'.",
        )

    allowed_exts: Iterable[str] = allowed_types[detected_mime]
    if ext and ext not in allowed_exts:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File extension '{ext}' does not match detected content type '{detected_mime}'.",
        )

    return content, detected_mime, safe_name


def _use_supabase_storage() -> bool:
    settings = get_settings()
    has_creds = bool(settings.SUPABASE_URL and settings.SUPABASE_SERVICE_ROLE_KEY)
    if settings.STORAGE_BACKEND == "supabase":
        if not has_creds:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase Storage is not configured on the server.",
            )
        return True
    if settings.STORAGE_BACKEND == "local":
        if settings.APP_ENV == "production":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Local storage is disabled in production.",
            )
        return False
    # "auto"
    if has_creds and "your-project-ref" not in (settings.SUPABASE_URL or ""):
        return True
    if settings.APP_ENV == "production":
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase Storage credentials are required in production.",
        )
    return False


def _sign_local_token(bucket: str, storage_path: str, expires_at: int) -> str:
    settings = get_settings()
    message = f"{bucket}:{storage_path}:{expires_at}".encode("utf-8")
    return hmac.new(settings.JWT_SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_local_token(bucket: str, storage_path: str, expires_at: int, signature: str) -> bool:
    if expires_at < int(time.time()):
        return False
    expected = _sign_local_token(bucket, storage_path, expires_at)
    return hmac.compare_digest(expected, signature)


def _resolve_local_file(bucket: str, storage_path: str) -> Path:
    root = LOCAL_STORAGE_ROOT.resolve()
    target = (root / bucket / storage_path).resolve()
    if not target.is_relative_to(root):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")
    return target


def build_vendor_storage_path(vendor_id: uuid.UUID, subfolder: str, safe_filename: str) -> str:
    return f"vendors/{vendor_id}/{subfolder}/{uuid.uuid4().hex}_{safe_filename}"


def upload_bytes(bucket: str, storage_path: str, content: bytes, content_type: str) -> str | None:
    """Upload bytes to Supabase Storage (or local fallback in dev/test). Returns public URL if applicable."""
    settings = get_settings()
    if _use_supabase_storage():
        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/{bucket}/{quote(storage_path, safe='/')}"
        headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
            "Content-Type": content_type,
            "x-upsert": "true",
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.post(url, content=content, headers=headers)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to upload file to Supabase Storage.",
            ) from exc

        if resp.status_code not in (200, 201):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Supabase Storage upload error ({resp.status_code}).",
            )
        if bucket == settings.SUPABASE_PORTFOLIO_BUCKET:
            return f"{base_url}/storage/v1/object/public/{bucket}/{quote(storage_path, safe='/')}"
        return None

    target = _resolve_local_file(bucket, storage_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    return None


def delete_object(bucket: str, storage_path: str) -> None:
    settings = get_settings()
    if _use_supabase_storage():
        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/{bucket}/{quote(storage_path, safe='/')}"
        headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                client.delete(url, headers=headers)
        except httpx.HTTPError:
            pass
        return

    target = _resolve_local_file(bucket, storage_path)
    if target.exists() and target.is_file():
        target.unlink()


def create_signed_access_url(bucket: str, storage_path: str, api_prefix: str) -> str:
    """Create a short-lived signed URL for Supabase Storage or authenticated local media route."""
    settings = get_settings()
    expires_in = settings.SIGNED_URL_EXPIRES_SECONDS
    if _use_supabase_storage():
        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/sign/{bucket}/{quote(storage_path, safe='/')}"
        headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json={"expiresIn": expires_in}, headers=headers)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to create signed URL from Supabase Storage.",
            ) from exc

        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to generate signed file URL.",
            )
        signed_path = resp.json().get("signedURL") or resp.json().get("signedUrl")
        if not signed_path:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase Storage did not return a signed URL.",
            )
        if signed_path.startswith("http"):
            return signed_path
        return f"{base_url}/storage/v1{signed_path}"

    expires_at = int(time.time()) + expires_in
    sig = _sign_local_token(bucket, storage_path, expires_at)
    return (
        f"{api_prefix}/storage/local/{quote(bucket)}/{quote(storage_path, safe='/')}"
        f"?expires={expires_at}&signature={sig}"
    )


def read_object_bytes(bucket: str, storage_path: str) -> bytes:
    """Read raw file bytes from Supabase Storage or local storage after authorization checks."""
    settings = get_settings()
    if _use_supabase_storage():
        base_url = settings.SUPABASE_URL.rstrip("/")
        url = f"{base_url}/storage/v1/object/{bucket}/{quote(storage_path, safe='/')}"
        headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                resp = client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to read file from Supabase Storage.",
            ) from exc
        if resp.status_code == 404:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to retrieve file from storage.",
            )
        return resp.content

    target = _resolve_local_file(bucket, storage_path)
    if not target.exists() or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return target.read_bytes()
