from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

ALGO = "HS256"


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8")[:72], bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8")[:72], hashed.encode())
    except ValueError:
        return False


def _fingerprint(value: str | None) -> str:
    return hashlib.sha256((value or "").encode()).hexdigest()[:16]


def create_token(subject: str, purpose: str, ttl: timedelta, **claims) -> str:
    now = datetime.now(timezone.utc)
    payload = {"sub": subject, "pur": purpose, "iat": now, "exp": now + ttl, "jti": secrets.token_urlsafe(8), **claims}
    return jwt.encode(payload, get_settings().secret_key, algorithm=ALGO)


def decode_token(token: str, purpose: str) -> dict | None:
    try:
        data = jwt.decode(token, get_settings().secret_key, algorithms=[ALGO])
    except jwt.PyJWTError:
        return None
    if data.get("pur") != purpose:
        return None
    return data


def session_token(user_id: str, token_version: int) -> str:
    s = get_settings()
    return create_token(user_id, "session", timedelta(minutes=s.access_token_ttl_minutes), tv=token_version)


def email_verification_token(user_id: str, email: str) -> str:
    return create_token(user_id, "verify_email", timedelta(hours=get_settings().email_token_ttl_hours), em=_fingerprint(email))


def password_reset_token(user_id: str, password_hash: str | None) -> str:
    # Bound to the current password hash: becomes invalid once the password changes (single use).
    return create_token(user_id, "reset_password", timedelta(minutes=get_settings().password_reset_ttl_minutes),
                        ph=_fingerprint(password_hash))


def reset_token_matches(data: dict, password_hash: str | None) -> bool:
    return data.get("ph") == _fingerprint(password_hash)


def email_token_matches(data: dict, email: str) -> bool:
    return data.get("em") == _fingerprint(email)


# ---------------------------------------------------------------- encryption
def _fernet() -> Fernet:
    s = get_settings()
    key = s.token_encryption_key
    if not key:
        if s.is_production:
            raise RuntimeError("TOKEN_ENCRYPTION_KEY must be configured in production")
        # Development only: derive a key from SECRET_KEY so tokens are still never stored in plain text.
        key = base64.urlsafe_b64encode(hashlib.sha256(("fernet:" + s.secret_key).encode()).digest()).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt(value: str | None) -> str | None:
    if value is None:
        return None
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken:
        return None
