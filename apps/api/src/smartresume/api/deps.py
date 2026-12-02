"""FastAPI shared dependencies (auth, settings, storage, model router)."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Request, UploadFile, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from smartresume.ai.router import ModelRouter
from smartresume.config import Settings, get_settings
from smartresume.db.models import User
from smartresume.db.session import get_db_session
from smartresume.integrations.storage import StorageBackend, build_storage
from smartresume.services.auth_service import AuthError, decode_access_token

_bearer_scheme = HTTPBearer(auto_error=False)
MAX_UPLOAD_BYTES = 8 * 1024 * 1024  # 8 MB hard cap for CV PDFs, DOCX, TXT, and resume images


async def read_upload_bounded(file: UploadFile, max_bytes: int = MAX_UPLOAD_BYTES) -> bytes:
    """Read an uploaded file in bounded chunks, rejecting oversized payloads before buffering in RAM."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 512 * 1024
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            mb = max(1, max_bytes // (1024 * 1024))
            raise HTTPException(
                status_code=413,
                detail=f"Uploaded file exceeds the {mb} MB maximum size limit.",
            )
        chunks.append(chunk)
    data = b"".join(chunks)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    return data


def get_app_settings() -> Settings:
    return get_settings()


def get_storage(cfg: Settings = Depends(get_app_settings)) -> StorageBackend:
    return build_storage(cfg)


def get_model_router(cfg: Settings = Depends(get_app_settings)) -> ModelRouter:
    return ModelRouter(cfg)


async def get_current_user(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
    cfg: Settings = Depends(get_app_settings),
) -> User:
    """Resolve authenticated user from Authorization Bearer header or HttpOnly cookie."""
    raw_token: str | None = None
    if bearer is not None and bearer.credentials:
        raw_token = bearer.credentials
    else:
        raw_token = request.cookies.get(cfg.access_cookie_name)

    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    if raw_token.startswith("sr_ext_"):
        from smartresume.services.auth_service import AuthService

        user = await AuthService(session, cfg).authenticate_extension_token(raw_token)
        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked extension token.",
            )
        return user

    try:
        user_id = decode_access_token(raw_token, cfg)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive.",
        )
    return user
