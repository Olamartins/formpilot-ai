import io
import json

import docx

from app.services.email import OUTBOX
from tests.conftest import CSRF, register
from tests.dataset import build_cases


def _case(name):
    return next(c for c in build_cases() if c.name == name)


def upload(c, data: bytes, filename: str):
    return c.post("/api/v1/documents/upload", files={"file": (filename, data, "application/octet-stream")})


def convert(c, data, filename):
    r = upload(c, data, filename)
    assert r.status_code == 201, r.text
    doc_id = r.json()["document"]["id"]
    r = c.post("/api/v1/conversions", json={"document_id": doc_id})
    assert r.status_code == 202, r.text
    conv_id = r.json()["conversion"]["id"]
    # TestClient runs background tasks before returning, so the result is ready.
    return c.get(f"/api/v1/conversions/{conv_id}").json()["conversion"]


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    r = client.get("/api/health/ready")
    assert r.status_code == 200 and r.json()["checks"]["database"] is True


def test_full_workflow(user_client):
    c = user_client
    case = _case("research_multisection")
    conv = convert(c, case.data, "research.docx")
    assert conv["status"] in ("completed", "completed_with_warnings")
    assert conv["question_count"] == 6 and conv["section_count"] == 3
    assert conv["engine"] == "heuristic"
    form_id = conv["form_id"]

    form = c.get(f"/api/v1/forms/{form_id}").json()["form"]
    schema = form["schema"]
    assert schema["schema_version"] == "1.0"
    assert [s["title"] for s in schema["sections"]] == ["Section A: Demographics", "Section B: Work Patterns", "Section C: Opinions"]

    # edit -> new version
    schema["sections"][0]["questions"][0]["text"] = "Your age in years"
    r = c.put(f"/api/v1/forms/{form_id}", json=schema)
    assert r.status_code == 200, r.text
    new = r.json()["form"]
    assert new["version"] == 2 and len(new["versions"]) == 2

    # invalid schema rejected
    bad = dict(schema, sections=[])
    assert c.put(f"/api/v1/forms/{new['id']}", json=bad).status_code == 422

    for fmt, magic in (("json", b"{"), ("csv", "﻿".encode()), ("docx", b"PK"), ("pdf", b"%PDF"), ("microsoft", b"PK")):
        r = c.get(f"/api/v1/forms/{new['id']}/export", params={"format": fmt})
        assert r.status_code == 200 and r.content.startswith(magic), fmt
    exported = json.loads(c.get(f"/api/v1/forms/{new['id']}/export?format=json").content)
    assert exported["sections"][0]["questions"][0]["text"] == "Your age in years"

    # Microsoft Quick Import document layout
    r = c.post("/api/v1/integrations/microsoft/export", json={"form_id": new["id"]})
    d = docx.Document(io.BytesIO(r.content))
    texts = [p.text for p in d.paragraphs]
    assert "1. Your age in years (Number)" in texts
    i = texts.index("2. Highest level of education")
    assert texts[i + 1:i + 6] == ["A. Secondary", "B. Bachelor's degree", "C. Master's degree", "D. Doctorate", "E. Other"]

    # history, filters, dashboard
    hist = c.get("/api/v1/conversions", params={"q": "research"}).json()
    assert hist["total"] == 1
    assert c.get("/api/v1/conversions", params={"status": "failed"}).json()["total"] == 0
    summary = c.get("/api/v1/dashboard/summary").json()
    assert summary["totals"]["successful"] == 1 and summary["usage"]["used"] == 1
    pubs = c.get(f"/api/v1/forms/{new['id']}").json()["form"]["publications"]
    assert {p["provider"] for p in pubs} == {"microsoft_quick_import"}

    # original download + delete
    doc_id = conv["document_id"]
    assert c.get(f"/api/v1/documents/{doc_id}/download").content == case.data
    assert c.delete(f"/api/v1/documents/{doc_id}").status_code == 200
    assert c.get(f"/api/v1/conversions/{conv['id']}").status_code == 404


def test_usage_limit_enforced_server_side(user_client):
    c = user_client
    data = _case("simple_numbered").data
    for _ in range(3):
        assert convert(c, data, "s.docx")["status"] in ("completed", "completed_with_warnings")
    doc = upload(c, data, "s.docx").json()["document"]["id"]
    r = c.post("/api/v1/conversions", json={"document_id": doc})
    assert r.status_code == 402 and r.json()["error"]["code"] == "conversion_limit_reached"


def test_failed_conversion_is_not_billed_and_is_retryable(user_client):
    c = user_client
    conv = convert(c, _case("scanned_pdf").data, "scan.pdf")
    assert conv["status"] == "failed"
    assert "scanned" in conv["error_message"].lower()
    assert c.get("/api/v1/subscriptions").json()["usage"]["used"] == 0
    r = c.post(f"/api/v1/conversions/{conv['id']}/retry")
    assert r.status_code == 202


def test_upload_validation(user_client):
    c = user_client
    assert upload(c, b"hello", "x.docx").json()["error"]["code"] == "unsupported_type"
    assert upload(c, b"%PDF-1.4 garbage", "x.docx").json()["error"]["code"] == "type_mismatch"
    assert upload(c, _case("simple_numbered").data, "x.pdf").json()["error"]["code"] == "unsupported_type"
    assert upload(c, b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"0" * 100, "old.doc").json()["error"]["code"] == "unsupported_type"
    big = b"%PDF-" + b"0" * (6 * 1024 * 1024)  # free plan limit is 5 MB
    r = upload(c, big, "big.pdf")
    assert r.status_code == 413
    # zip that is not a docx
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("hello.txt", "hi")
    assert upload(c, b.getvalue(), "x.docx").json()["error"]["code"] == "invalid_file"


def test_user_isolation(client):
    register(client, "a@example.com")
    conv = convert(client, _case("simple_numbered").data, "a.docx")
    client.post("/api/v1/auth/logout")
    register(client, "b@example.com")
    assert client.get(f"/api/v1/conversions/{conv['id']}").status_code == 404
    assert client.get(f"/api/v1/forms/{conv['form_id']}").status_code == 404
    assert client.get(f"/api/v1/documents/{conv['document_id']}").status_code == 404
    assert client.delete(f"/api/v1/documents/{conv['document_id']}").status_code == 404
    assert client.get("/api/v1/conversions").json()["total"] == 0


def test_auth_flows(client):
    register(client, verify=False)
    me = client.get("/api/v1/auth/me").json()["user"]
    assert me["email_verified"] is False
    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.post("/api/v1/auth/login", json={"email": "user@example.com", "password": "wrong"}).status_code == 401
    assert client.post("/api/v1/auth/register", json={"email": "user@example.com", "password": "Passw0rd!",
                                                      "accept_terms": True}).status_code == 409
    assert client.post("/api/v1/auth/register", json={"email": "z@example.com", "password": "short",
                                                      "accept_terms": True}).status_code == 422
    # password reset
    OUTBOX.clear()
    client.post("/api/v1/auth/forgot-password", json={"email": "user@example.com"})
    token = OUTBOX[-1]["body"].split("token=")[1].split()[0]
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": "NewPassw0rd"}).status_code == 200
    # single use
    assert client.post("/api/v1/auth/reset-password", json={"token": token, "password": "Another1x"}).status_code == 400
    r = client.post("/api/v1/auth/login", json={"email": "user@example.com", "password": "NewPassw0rd"})
    assert r.status_code == 200
    # unknown email gets same response
    assert client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"}).status_code == 200


def test_csrf_header_required_for_cookie_auth(user_client):
    r = user_client.post("/api/v1/auth/logout-all", headers={"X-Requested-With": ""})
    assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_failed"


def test_bearer_token_auth(client):
    token = register(client)["access_token"]
    client.cookies.clear()
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200


def test_profile_consent_and_account_deletion(user_client):
    c = user_client
    r = c.put("/api/v1/users/me", json={"ai_processing_consent": True, "organisation": "UNILAG", "retention_days": 30})
    assert r.json()["user"]["profile"]["ai_processing_consent"] is True
    convert(c, _case("simple_numbered").data, "s.docx")
    assert c.request("DELETE", "/api/v1/users/me", json={"password": "Passw0rd!", "confirm": "DELETE"}).status_code == 200
    assert c.post("/api/v1/auth/login", json={"email": "user@example.com", "password": "Passw0rd!"}).status_code == 401


def test_google_requires_configuration_and_plan(user_client):
    r = user_client.post("/api/v1/integrations/google/connect")
    assert r.status_code == 503 and r.json()["error"]["code"] == "google_not_configured"
    conv = convert(user_client, _case("simple_numbered").data, "s.docx")
    r = user_client.post("/api/v1/integrations/google/publish", json={"form_id": conv["form_id"]})
    assert r.status_code == 402  # Free plan has no Google Forms publishing


def test_admin_access(client):
    register(client, "user@example.com")
    assert client.get("/api/v1/admin/overview").status_code == 403
    client.post("/api/v1/auth/logout")
    register(client, "admin@example.com")
    ov = client.get("/api/v1/admin/overview").json()
    assert ov["users"]["total"] == 2
    users = client.get("/api/v1/admin/users").json()["items"]
    uid = next(u["id"] for u in users if u["email"] == "user@example.com")
    assert client.patch(f"/api/v1/admin/users/{uid}", json={"plan_code": "pro"}).status_code == 200
    users = client.get("/api/v1/admin/users").json()["items"]
    assert next(u for u in users if u["email"] == "user@example.com")["plan"] == "pro"
    r = client.patch("/api/v1/admin/plans/pro", json={"monthly_conversions": 40})
    assert r.json()["plan"]["monthly_conversions"] == 40
    assert client.get("/api/v1/plans").json()["items"][1]["monthly_conversions"] == 40
    assert client.get("/api/v1/admin/audit-logs").json()["items"]


def test_error_format(client):
    r = client.get("/api/v1/conversions")
    assert r.status_code == 401
    assert set(r.json()["error"]) == {"code", "message", "details"}
