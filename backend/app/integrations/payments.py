"""Payment provider abstraction. Paystack is implemented (NGN); Stripe is a
ready slot behind the same interface.

Access is never granted from a frontend success message: plans activate only
after `verify()` confirms the transaction server-side, or a webhook whose
HMAC-SHA512 signature verifies against the secret key.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import get_settings


class PaymentError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


@dataclass
class CheckoutSession:
    reference: str
    authorization_url: str


@dataclass
class VerifiedPayment:
    reference: str
    status: str  # success | failed | abandoned | pending
    amount_minor: int
    currency: str
    raw: dict


class PaymentProvider(ABC):
    name: str

    @abstractmethod
    def configured(self) -> bool: ...

    @abstractmethod
    def initialize(self, email: str, amount_minor: int, currency: str, callback_url: str, metadata: dict) -> CheckoutSession: ...

    @abstractmethod
    def verify(self, reference: str) -> VerifiedPayment: ...

    @abstractmethod
    def verify_webhook(self, body: bytes, signature: str | None) -> bool: ...


class PaystackProvider(PaymentProvider):
    name = "paystack"

    def __init__(self):
        s = get_settings()
        self.secret = s.paystack_secret_key
        self.base = s.paystack_base_url.rstrip("/")

    def configured(self) -> bool:
        return bool(self.secret)

    @property
    def test_mode(self) -> bool:
        return self.secret.startswith("sk_test_")

    def _h(self):
        return {"Authorization": f"Bearer {self.secret}", "Content-Type": "application/json"}

    def initialize(self, email, amount_minor, currency, callback_url, metadata) -> CheckoutSession:
        if not self.configured():
            raise PaymentError("Payments are not configured on this server (PAYSTACK_SECRET_KEY missing).")
        reference = f"fp_{secrets.token_hex(10)}"
        try:
            r = httpx.post(f"{self.base}/transaction/initialize", headers=self._h(), timeout=30, json={
                "email": email, "amount": amount_minor, "currency": currency, "reference": reference,
                "callback_url": callback_url, "metadata": metadata,
            })
        except httpx.HTTPError as e:
            raise PaymentError("Could not reach Paystack.") from e
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code != 200 or not data.get("status"):
            raise PaymentError(f"Paystack could not start the payment: {data.get('message', r.status_code)}")
        return CheckoutSession(reference=data["data"]["reference"], authorization_url=data["data"]["authorization_url"])

    def verify(self, reference: str) -> VerifiedPayment:
        if not self.configured():
            raise PaymentError("Payments are not configured on this server.")
        try:
            r = httpx.get(f"{self.base}/transaction/verify/{reference}", headers=self._h(), timeout=30)
        except httpx.HTTPError as e:
            raise PaymentError("Could not reach Paystack.") from e
        data = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        if r.status_code != 200 or not data.get("status"):
            raise PaymentError(f"Paystack verification failed: {data.get('message', r.status_code)}")
        d = data["data"]
        st = d.get("status")
        status = {"success": "success", "failed": "failed", "abandoned": "abandoned"}.get(st, "pending")
        return VerifiedPayment(reference=d["reference"], status=status, amount_minor=int(d.get("amount", 0)),
                               currency=d.get("currency", ""), raw=d)

    def verify_webhook(self, body: bytes, signature: str | None) -> bool:
        if not self.secret or not signature:
            return False
        expected = hmac.new(self.secret.encode(), body, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, signature)


class StripeProvider(PaymentProvider):  # pragma: no cover - placeholder for international expansion
    name = "stripe"

    def configured(self) -> bool:
        return False

    def initialize(self, *a, **k):
        raise PaymentError("Stripe payments are not enabled yet.")

    def verify(self, reference):
        raise PaymentError("Stripe payments are not enabled yet.")

    def verify_webhook(self, body, signature):
        return False


def get_payment_provider(currency: str = "NGN") -> PaymentProvider:
    return PaystackProvider() if currency == "NGN" else StripeProvider()
