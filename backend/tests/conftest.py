import os
import sys
import tempfile
from pathlib import Path

_TMP = tempfile.mkdtemp(prefix="formpilot_test_")
os.environ.update({
    "ENVIRONMENT": "test",
    "DATABASE_URL": f"sqlite:///{Path(_TMP, 'test.db').as_posix()}",
    "STORAGE_DIR": str(Path(_TMP, "storage")),
    "SECRET_KEY": "test-secret-key-for-unit-tests-only",
    "AI_PROVIDER": "heuristic",
    "ANTHROPIC_API_KEY": "",
    "EMAIL_BACKEND": "console",
    "ADMIN_EMAILS": "admin@example.com",
    "PAYSTACK_SECRET_KEY": "sk_test_dummy_for_signature_tests",
    "GOOGLE_CLIENT_ID": "",
    "GOOGLE_CLIENT_SECRET": "",
    "RATE_LIMIT_AUTH_PER_MINUTE": "1000",
})
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api.deps import limiter  # noqa: E402
from app.core.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.email import OUTBOX  # noqa: E402

CSRF = {"X-Requested-With": "FormPilot"}


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    OUTBOX.clear()
    with TestClient(app, headers=CSRF) as c:
        yield c


def register(c: TestClient, email="user@example.com", password="Passw0rd!", verify=True):
    r = c.post("/api/v1/auth/register", json={"email": email, "password": password, "full_name": "Ada Lovelace",
                                              "accept_terms": True})
    assert r.status_code == 201, r.text
    if verify:
        link = [m for m in OUTBOX if m["to"] == email][-1]["body"]
        token = link.split("token=")[1].split()[0]
        assert c.post("/api/v1/auth/verify-email", json={"token": token}).status_code == 200
    return r.json()


@pytest.fixture()
def user_client(client):
    register(client)
    return client
