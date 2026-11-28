from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.v1 import admin, auth, billing, conversions, dashboard, documents, forms, integrations, users
from app.core.config import get_settings
from app.core.database import SessionLocal, engine
from app.core.errors import install_handlers
from app.services.billing import seed_plans


class JsonFormatter(logging.Formatter):
    def format(self, record):
        d = {"ts": self.formatTime(record), "level": record.levelname, "logger": record.name, "msg": record.getMessage()}
        for k in ("request_id", "path", "status", "ms"):
            if hasattr(record, k):
                d[k] = getattr(record, k)
        if record.exc_info:
            d["exc"] = self.formatException(record.exc_info)
        return json.dumps(d)


def configure_logging():
    s = get_settings()
    h = logging.StreamHandler()
    h.setFormatter(JsonFormatter() if s.is_production else logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [h]
    root.setLevel(logging.DEBUG if s.debug else logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    configure_logging()
    if s.is_production:
        problems = s.validate_for_production()
        if problems:
            raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))
    if s.environment != "production" and s.database_url.startswith("sqlite"):
        # Local dev convenience. Production schema is managed by Alembic migrations.
        from app.core.database import Base
        import app.models  # noqa: F401

        Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        seed_plans(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="FormPilot AI API", version="1.0.0", lifespan=lifespan,
                  description="Document-to-form conversion API. Errors use {error: {code, message, details}}.",
                  docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json")
    install_handlers(app)
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "Authorization", "X-Requested-With"])

    access = logging.getLogger("formpilot.access")

    @app.middleware("http")
    async def _headers(request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        start = time.monotonic()
        response = await call_next(request)
        ms = int((time.monotonic() - start) * 1000)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if s.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        if request.url.path.startswith("/api/v1"):
            response.headers.setdefault("Cache-Control", "no-store")
        access.info("%s %s %s %dms", request.method, request.url.path, response.status_code, ms,
                    extra={"request_id": rid, "path": request.url.path, "status": response.status_code, "ms": ms})
        return response

    v1 = APIRouter(prefix=s.api_prefix)
    for r in (auth.router, users.router, documents.router, conversions.router, forms.router,
              integrations.router, billing.router, dashboard.router, admin.router):
        v1.include_router(r)
    app.include_router(v1)

    @app.get("/api/health", tags=["health"])
    def health():
        return {"status": "ok"}

    @app.get("/api/health/ready", tags=["health"])
    def ready():
        try:
            with engine.connect() as c:
                c.execute(text("SELECT 1"))
            db_ok = True
        except Exception:  # noqa: BLE001
            db_ok = False
        from app.document_processing.ocr import paddle_available
        from app.integrations import google_forms
        from app.integrations.payments import PaystackProvider

        checks = {"database": db_ok, "ai_provider": s.ai_provider,
                  "ai_configured": s.ai_provider == "heuristic" or bool(s.anthropic_api_key),
                  "ocr_local": paddle_available(), "google": google_forms.is_configured(),
                  "paystack": PaystackProvider().configured()}
        from fastapi.responses import JSONResponse

        return JSONResponse({"status": "ok" if db_ok else "degraded", "checks": checks}, status_code=200 if db_ok else 503)

    return app


app = create_app()
