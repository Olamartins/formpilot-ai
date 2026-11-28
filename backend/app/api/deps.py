from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.core.security import decode_token
from app.models import User

UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "x-requested-with"


def _token_from_request(request: Request) -> tuple[str | None, bool]:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip(), False
    return request.cookies.get(get_settings().cookie_name), True


def get_current_user_optional(request: Request, db: Session = Depends(get_db)) -> User | None:
    token, via_cookie = _token_from_request(request)
    if not token:
        return None
    data = decode_token(token, "session")
    if not data:
        return None
    # CSRF: cookie-authenticated state-changing requests must carry a custom header,
    # which cross-site forms cannot set (SameSite=Lax cookies add a second layer).
    if via_cookie and request.method in UNSAFE and not request.headers.get(CSRF_HEADER):
        raise AppError(403, "csrf_failed", "Missing CSRF header.")
    try:
        user = db.get(User, uuid.UUID(data["sub"]))
    except (ValueError, KeyError):
        return None
    if user is None or not user.is_active or user.token_version != data.get("tv"):
        return None
    return user


def get_current_user(user: User | None = Depends(get_current_user_optional)) -> User:
    if user is None:
        raise AppError(401, "unauthorized", "Please sign in to continue.")
    return user


def get_verified_user(user: User = Depends(get_current_user)) -> User:
    if not user.email_verified:
        raise AppError(403, "email_not_verified", "Please verify your email address first.")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise AppError(403, "forbidden", "Administrator access required.")
    return user


class RateLimiter:
    """Simple in-process sliding-window limiter. For multi-instance deployments
    replace with a shared store (e.g. Redis) behind the same interface."""

    def __init__(self):
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str, limit: int, window: float = 60.0) -> bool:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > window:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True

    def reset(self):
        with self.lock:
            self.hits.clear()


limiter = RateLimiter()


def rate_limit(bucket: str, per_minute: int | None = None):
    def dep(request: Request):
        s = get_settings()
        limit = per_minute or (s.rate_limit_auth_per_minute if bucket == "auth" else s.rate_limit_default_per_minute)
        ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "?")
        if not limiter.check(f"{bucket}:{ip}", limit):
            raise AppError(429, "rate_limited", "Too many requests. Please slow down and try again shortly.")

    return dep
