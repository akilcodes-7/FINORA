from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from .security import decode_access_token
from ..models import User

SESSION_COOKIE_NAME = "finora_session"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def _unauthorized(code: str, message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"code": code, "message": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """
    Strictly authenticate user from Bearer JWT header or HttpOnly session cookie.
    Never falls back to a default user unless DEV_AUTH_BYPASS_ENABLED=True
    in an explicit local development environment AND no credentials were supplied.
    """
    effective_token = token or request.cookies.get(SESSION_COOKIE_NAME)

    if not effective_token:
        if settings.dev_auth_bypass_enabled and settings.is_local_dev and not settings.is_production_like:
            dev_user = db.scalar(select(User).where(User.is_active == True).order_by(User.id.asc()))
            if dev_user:
                return dev_user
        raise _unauthorized("unauthorized", "Authentication token missing or invalid")

    payload = decode_access_token(effective_token)
    if not payload or "sub" not in payload:
        raise _unauthorized("invalid_token", "Could not validate credentials")

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise _unauthorized("invalid_token", "Invalid token subject")

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise _unauthorized("user_inactive", "User account inactive or not found")
    return user


def get_optional_current_user(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """
    Optional authentication for explicitly public endpoints.
    Never falls back to a default user. Rejects invalid tokens with 401.
    """
    effective_token = token or request.cookies.get(SESSION_COOKIE_NAME)
    if not effective_token:
        return None
    return get_current_user(request=request, token=effective_token, db=db)
