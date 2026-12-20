import mimetypes

from fastapi import APIRouter, HTTPException, Query, Response, status

from app.services.storage_service import read_object_bytes, verify_local_token

router = APIRouter()


@router.get("/local/{bucket}/{storage_path:path}")
def download_signed_local_object(
    bucket: str,
    storage_path: str,
    expires: int = Query(...),
    signature: str = Query(...),
) -> Response:
    """Serve a locally stored file ONLY when accompanied by a valid, unexpired HMAC signature."""
    if not verify_local_token(bucket, storage_path, expires, signature):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or expired file access signature.",
        )

    content = read_object_bytes(bucket, storage_path)
    guessed_type, _ = mimetypes.guess_type(storage_path)
    media_type = guessed_type or "application/octet-stream"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )
