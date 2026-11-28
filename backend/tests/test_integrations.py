"""Unit tests for provider adapters. External HTTP is replaced with local
fakes here; these tests verify request construction, signature checks and
error handling — they are NOT evidence that live Google/Paystack/Claude calls
succeed. Live verification requires real sandbox credentials (see docs/deployment.md)."""
import hashlib
import hmac
import json
from types import SimpleNamespace

import httpx

from app.ai.normalize import normalize
from app.integrations import google_forms
from app.integrations.payments import PaystackProvider, VerifiedPayment
from app.schemas.form_schema import FormSchema
from tests.conftest import register

FORM = {
    "title": "Quiz", "document_type": "quiz", "scoring": {"is_quiz": True},
    "sections": [
        {"id": "s1", "title": "", "questions": [
            {"id": "q1", "number": "1", "text": "Pick one", "type": "single_choice", "required": True,
             "options": [{"label": "A", "value": "a"}, {"label": "B", "value": "b"}],
             "answer_key": {"correct_values": ["b"], "points": 2}},
            {"id": "q2", "text": "Rate", "type": "rating", "scale": {"min": 1, "max": 5, "min_label": "Bad", "max_label": "Good"}},
        ]},
        {"id": "s2", "title": "Part 2", "questions": [
            {"id": "q3", "text": "Agree?", "type": "likert", "statements": ["X", "Y"],
             "scale": {"min": 1, "max": 3, "labels": ["Disagree", "Neutral", "Agree"]}},
            {"id": "q4", "text": "Age", "type": "number"},
            {"id": "q5", "text": "When", "type": "date"},
        ]},
    ],
}


def test_google_request_mapping():
    plan = google_forms.build_requests(FormSchema.model_validate(FORM))
    kinds = [list(r)[0] for r in plan.requests]
    assert kinds[0] == "updateSettings"
    items = [r["createItem"]["item"] for r in plan.requests if "createItem" in r]
    q1 = items[0]["questionItem"]["question"]
    assert q1["choiceQuestion"]["type"] == "RADIO" and q1["required"] is True
    assert q1["grading"] == {"pointValue": 2, "correctAnswers": {"answers": [{"value": "B"}]}}
    assert items[1]["questionItem"]["question"]["scaleQuestion"] == {"low": 1, "high": 5, "lowLabel": "Bad", "highLabel": "Good"}
    assert "pageBreakItem" in items[2] and items[2]["title"] == "Part 2"
    grid = items[3]["questionGroupItem"]
    assert [q["rowQuestion"]["title"] for q in grid["questions"]] == ["X", "Y"]
    assert "dateQuestion" in items[5]["questionItem"]["question"]
    assert any(s["id"] == "q4" for s in plan.skipped)  # number validation limitation is reported
    indexes = [r["createItem"]["location"]["index"] for r in plan.requests if "createItem" in r]
    assert indexes == list(range(len(indexes)))


def test_google_publish_reads_back_real_state(monkeypatch):
    calls = []

    def handler(req: httpx.Request):
        calls.append((req.method, req.url.path, dict(req.url.params)))
        if req.url.path == "/v1/forms" and req.method == "POST":
            return httpx.Response(200, json={"formId": "F1"})
        if req.url.path.endswith(":batchUpdate"):
            return httpx.Response(200, json={})
        if req.url.path.endswith(":setPublishSettings"):
            return httpx.Response(200, json={})
        if req.method == "GET":
            return httpx.Response(200, json={"formId": "F1", "responderUri": "https://docs.google.com/forms/d/e/x/viewform",
                                             "items": [{}] * 6,
                                             "publishSettings": {"publishState": {"isPublished": True, "isAcceptingResponses": True}}})
        return httpx.Response(404)

    real = httpx.Client
    monkeypatch.setattr(google_forms.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    res = google_forms.FormsClient("tok").publish(FormSchema.model_validate(FORM))
    assert calls[0][2] == {"unpublished": "true"}
    assert [c[1] for c in calls] == ["/v1/forms", "/v1/forms/F1:batchUpdate", "/v1/forms/F1:setPublishSettings", "/v1/forms/F1"]
    assert res.is_published is True and res.responder_url.endswith("viewform") and res.items_created == 6


def test_google_api_error_surfaces(monkeypatch):
    real = httpx.Client
    handler = lambda req: httpx.Response(403, json={"error": {"message": "Forms API has not been enabled"}})  # noqa: E731
    monkeypatch.setattr(google_forms.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    try:
        google_forms.FormsClient("tok").publish(FormSchema.model_validate(FORM))
        raise AssertionError("expected GoogleError")
    except google_forms.GoogleError as e:
        assert "not been enabled" in e.message


def _sign(body: bytes) -> str:
    return hmac.new(b"sk_test_dummy_for_signature_tests", body, hashlib.sha512).hexdigest()


def test_paystack_webhook_signature_and_server_verification(client, monkeypatch):
    register(client)
    monkeypatch.setattr(PaystackProvider, "initialize", lambda self, *a, **k: SimpleNamespace(
        reference="fp_ref1", authorization_url="https://checkout.paystack.com/x"))
    r = client.post("/api/v1/subscriptions/checkout", json={"plan_code": "pro"})
    assert r.status_code == 200 and r.json()["reference"] == "fp_ref1"

    body = json.dumps({"event": "charge.success", "data": {"reference": "fp_ref1"}}).encode()
    # unsigned / badly signed webhooks are rejected
    assert client.post("/api/v1/subscriptions/webhook", content=body).status_code == 401
    assert client.post("/api/v1/subscriptions/webhook", content=body, headers={"x-paystack-signature": "bad"}).status_code == 401

    # tampered amount: verification reports less than the plan price -> no access
    monkeypatch.setattr(PaystackProvider, "verify", lambda self, ref: VerifiedPayment(ref, "success", 100, "NGN", {}))
    assert client.post("/api/v1/subscriptions/webhook", content=body, headers={"x-paystack-signature": _sign(body)}).status_code == 200
    assert client.get("/api/v1/subscriptions").json()["plan"]["code"] == "free"

    # genuine
    monkeypatch.setattr(PaystackProvider, "initialize", lambda self, *a, **k: SimpleNamespace(
        reference="fp_ref2", authorization_url="https://checkout.paystack.com/y"))
    client.post("/api/v1/subscriptions/checkout", json={"plan_code": "pro"})
    monkeypatch.setattr(PaystackProvider, "verify", lambda self, ref: VerifiedPayment(ref, "success", 500000, "NGN", {}))
    r = client.post("/api/v1/subscriptions/verify", json={"reference": "fp_ref2"})
    assert r.json()["payment"]["status"] == "success"
    sub = client.get("/api/v1/subscriptions").json()
    assert sub["plan"]["code"] == "pro" and sub["usage"]["limit"] == 30
    # idempotent
    client.post("/api/v1/subscriptions/verify", json={"reference": "fp_ref2"})
    assert len([p for p in client.get("/api/v1/payments/history").json()["items"] if p["status"] == "success"]) == 1


def test_anthropic_provider_parses_structured_output(monkeypatch):
    from app.ai import anthropic_provider
    from app.core.config import get_settings
    from app.document_processing.parser import Block, ParsedDocument

    raw = {"title": "T", "description": "", "document_type": "survey", "instructions": "", "is_quiz": False, "unsupported": [],
           "sections": [{"title": "", "description": "", "questions": [{
               "number": "1", "text": "Colour?", "description": "", "type": "single_choice", "required": False,
               "options": ["Red", "Blue"], "allow_other": False, "scale_min": 0, "scale_max": 0, "scale_labels": [],
               "statements": [], "correct_answers": [], "points": 0, "confidence": 0.97, "source_excerpt": "", "page": 0, "notes": []}]}]}
    msg = SimpleNamespace(model="claude-opus-5-5", stop_reason="end_turn", content=[SimpleNamespace(type="text", text=json.dumps(raw))],
                          usage=SimpleNamespace(input_tokens=1000, output_tokens=200))

    class FakeStream:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def get_final_message(self):
            return msg

    captured = {}

    class FakeMessages:
        def stream(self, **kw):
            captured.update(kw)
            return FakeStream()

    s = get_settings()
    monkeypatch.setattr(s, "anthropic_api_key", "sk-ant-test")
    p = anthropic_provider.AnthropicProvider()
    p.client = SimpleNamespace(messages=FakeMessages())
    res = p.extract(ParsedDocument("docx", [Block("paragraph", "1. Colour? Red / Blue", 0)]))
    assert captured["output_config"]["format"]["type"] == "json_schema"
    assert "<document" in captured["messages"][0]["content"][-1]["text"]
    form = normalize(res.raw)
    q = form.sections[0].questions[0]
    assert q.type.value == "single_choice" and [o.label for o in q.options] == ["Red", "Blue"]
    assert res.input_tokens == 1000

    msg.stop_reason = "refusal"
    try:
        p.extract(ParsedDocument("docx", [Block("paragraph", "x", 0)]))
        raise AssertionError
    except anthropic_provider.AIProviderError:
        pass


def test_schema_rejects_bad_data():
    import pytest
    from pydantic import ValidationError

    bad = json.loads(json.dumps(FORM))
    bad["sections"][0]["questions"][0]["type"] = "matrix"
    with pytest.raises(ValidationError):
        FormSchema.model_validate(bad)
    bad = json.loads(json.dumps(FORM))
    bad["sections"][1]["questions"][0]["id"] = "q1"
    with pytest.raises(ValidationError):
        FormSchema.model_validate(bad)
    bad = json.loads(json.dumps(FORM))
    bad["unexpected"] = 1
    with pytest.raises(ValidationError):
        FormSchema.model_validate(bad)
