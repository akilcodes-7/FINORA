import hashlib
import hmac
import os
import secrets
from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from .config import settings

_EPHEMERAL_DEV_SECRET: str | None = None


def _get_jwt_secret() -> str:
    """
    Return configured SECRET_KEY.
    In production/staging, missing SECRET_KEY fails immediately.
    In local development/testing without an env secret, generate an ephemeral
    per-process random secret (never hardcoded).
    """
    global _EPHEMERAL_DEV_SECRET
    configured = (settings.secret_key or "").strip()
    if configured:
        return configured
    if settings.is_production_like:
        raise RuntimeError("SECRET_KEY must be configured in production or staging.")
    if _EPHEMERAL_DEV_SECRET is None:
        _EPHEMERAL_DEV_SECRET = secrets.token_urlsafe(32)
    return _EPHEMERAL_DEV_SECRET


def get_password_hash(password: str) -> str:
    """Generate a secure PBKDF2-HMAC-SHA256 password hash with salt."""
    salt = os.urandom(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return f"pbkdf2:sha256:100000${salt.hex()}${key.hex()}"


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against stored hash."""
    if not hashed_password or not plain_password:
        return False
    try:
        parts = hashed_password.split("$")
        if len(parts) == 3 and parts[0].startswith("pbkdf2:sha256"):
            iterations = int(parts[0].split(":")[2])
            salt = bytes.fromhex(parts[1])
            expected_key = bytes.fromhex(parts[2])
            key = hashlib.pbkdf2_hmac("sha256", plain_password.encode("utf-8"), salt, iterations)
            return hmac.compare_digest(key, expected_key)
        # Fallback if bcrypt hash
        if hashed_password.startswith("$2"):
            import bcrypt
            return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except Exception:
        return False
    return False


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT access token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode.update({"exp": expire, "iat": now})
    encoded_jwt = jwt.encode(to_encode, _get_jwt_secret(), algorithm=settings.jwt_algorithm)
    return encoded_jwt


def decode_access_token(token: str) -> dict | None:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(token, _get_jwt_secret(), algorithms=[settings.jwt_algorithm])
        return payload
    except JWTError:
        return None
