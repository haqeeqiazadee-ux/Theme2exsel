"""Offline tests for the guest-checkout probe verdicts (no network). python -m pytest -q scripts/t2x_envision/test_guest_test_path.py"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import guest_test_path as g  # noqa: E402


def good_tester() -> dict:
    return {"add_item": {"status": 200}, "store_api_checkout": 200, "product_page": {"sign_in_to_buy": False, "add_to_cart_form": True},
            "checkout_page": {"status": 200, "on_checkout": True, "login_required_text": False, "has_place_order": True, "payment_methods": 2},
            "cart_cleanup": "ok"}


def good_public() -> dict:
    return {"add_item": {"status": 401}, "store_api_checkout": 401, "product_page": {"sign_in_to_buy": True, "add_to_cart_form": False},
            "cart_cleanup": "nothing added"}


def test_good_runs_pass() -> None:
    assert g.test_path_works(good_tester()) and g.public_stays_closed(good_public())


@pytest.mark.parametrize("mutate", [
    lambda r: r["checkout_page"].update(on_checkout=False),                        # redirected away (e.g. to the cart)
    lambda r: r["checkout_page"].update(has_place_order=False, payment_methods=0),  # empty or error page with HTTP 200
    lambda r: r["checkout_page"].update(login_required_text=True),
    lambda r: r["checkout_page"].update(status=500),
    lambda r: r.update(store_api_checkout=401),                                    # Store API still closed
    lambda r: r["add_item"].update(status=401),
    lambda r: r["product_page"].update(sign_in_to_buy=True),
    lambda r: r.update(cart_cleanup="FAILED: remove-item 400"),                  # basket left populated
    lambda r: r.update(error="ReadTimeout"),
    lambda r: r.pop("checkout_page"),
])
def test_tester_needs_positive_evidence(mutate: Any) -> None:
    r = good_tester()
    mutate(r)
    assert g.test_path_works(r) is False


@pytest.mark.parametrize("mutate", [
    lambda r: r.update(store_api_checkout=200),
    lambda r: r["add_item"].update(status=200),
    lambda r: r["product_page"].update(add_to_cart_form=True),
    lambda r: r.update(error="ConnectionError"),
    lambda r: r.update(cart_cleanup="FAILED: basket not empty"),
])
def test_public_must_stay_closed_everywhere(mutate: Any) -> None:
    r = good_public()
    mutate(r)
    assert g.public_stays_closed(r) is False


class _R:
    def __init__(self, status: int = 200, body: Any = None, headers: dict | None = None, url: str = "") -> None:
        self.status_code, self._b, self.headers, self.url, self.text = status, body, headers or {}, url, ""

    def json(self) -> Any:
        return self._b


class _Session:
    """Add succeeds, then the checkout read times out: cleanup must still run and be verified."""
    def __init__(self, remove_status: int = 200) -> None:
        self.removed: list[str] = []
        self.remove_status = remove_status
        self.headers: dict = {}
        self.cookies = type("C", (), {"set": lambda *a, **k: None})()

    def get(self, url: str, **kw: Any) -> _R:
        if url.endswith("/checkout/") or url.endswith("/checkout"):
            raise TimeoutError("checkout slow")
        if url.endswith("/cart"):
            return _R(200, {"items": [] if self.removed and self.remove_status == 200 else [{"key": "k1"}]}, {"Nonce": "n"})
        return _R(200, None, {"content-type": "text/html"})

    def post(self, url: str, **kw: Any) -> _R:
        if url.endswith("add-item"):
            return _R(200, {"items": [{"key": "k1"}]}, {"content-type": "application/json"})
        self.removed.append(kw["json"]["key"])
        return _R(self.remove_status, {})


def run(monkeypatch: Any, sess: _Session) -> dict:
    monkeypatch.setattr(g.requests, "Session", lambda: sess)
    return g.guest_run("t", None, {"id": 1, "name": "x", "permalink": "https://envision-connect.com/p/", "min": 1})


def test_cleanup_runs_even_when_checkout_times_out(monkeypatch: Any) -> None:
    sess = _Session()
    out = run(monkeypatch, sess)
    assert out["error"] == "TimeoutError" and sess.removed == ["k1"] and out["cart_cleanup"] == "ok"
    assert g.test_path_works(out) is False, "an error is never a pass"


def test_a_rejected_cleanup_is_reported_not_ignored(monkeypatch: Any) -> None:
    out = run(monkeypatch, _Session(remove_status=400))
    assert out["cart_cleanup"] == "FAILED: remove-item 400"


class _Lost(_Session):
    """add-item commits on the server but the response is lost (timeout); the cart then holds the item."""
    def __init__(self) -> None:
        super().__init__()
        self.cart = []

    def get(self, url: str, **kw: Any) -> _R:
        if url.endswith("/cart"):
            return _R(200, {"items": list(self.cart)}, {"Nonce": "n"})
        return super().get(url, **kw)

    def post(self, url: str, **kw: Any) -> _R:
        if url.endswith("add-item"):
            self.cart.append({"key": "kLOST"})
            raise TimeoutError("response lost")
        self.removed.append(kw["json"]["key"])
        self.cart = [i for i in self.cart if i["key"] != kw["json"]["key"]]
        return _R(200, {})


def test_cleanup_recovers_an_item_whose_add_response_was_lost(monkeypatch: Any) -> None:
    sess = _Lost()
    out = run(monkeypatch, sess)
    assert out["error"] == "TimeoutError" and sess.removed == ["kLOST"] and sess.cart == [] and out["cart_cleanup"] == "ok"
    assert g.test_path_works(out) is False


class _ClosedGate:
    """The real public configuration: the Store API gate answers 401 to the cart, add-item and checkout reads."""
    def __init__(self, add: Any = 401, cart: int = 401) -> None:
        self.add, self.cart, self.removed = add, cart, []
        self.headers: dict = {}
        self.cookies = type("C", (), {"set": lambda *a, **k: None})()

    def get(self, url: str, **kw: Any) -> _R:
        if url.endswith("/cart"):
            return _R(self.cart, {"code": "rest_forbidden"}, {})
        if "/wc/store/v1/checkout" in url:
            return _R(401, {"code": "rest_forbidden"}, {})
        r = _R(200, None, {"content-type": "text/html"})
        r.text = "Sign in to buy"
        r.url = url
        return r

    def post(self, url: str, **kw: Any) -> _R:
        if url.endswith("add-item"):
            if isinstance(self.add, BaseException):
                raise self.add
            return _R(self.add, {"code": "rest_forbidden"}, {"content-type": "application/json"})
        self.removed.append(kw["json"]["key"])
        return _R(200, {})


def test_a_correctly_closed_public_gate_passes_the_probe(monkeypatch: Any) -> None:
    out = run(monkeypatch, _ClosedGate())   # B11-R3-01: the cart read is also 401 and that must not fail the probe
    assert out["add_item"]["status"] == 401 and out["cart_cleanup"] == "nothing added"
    assert g.public_stays_closed(out) is True


@pytest.mark.parametrize("sess", [
    _ClosedGate(add=TimeoutError("slow")),     # add outcome unknown: cart unreadable is a failure
    _ClosedGate(add=200),                      # the add was ACCEPTED but the cart cannot be read: uncertain, never "nothing added"
    _ClosedGate(cart=500),                     # server error on the cart read
])
def test_uncertain_cleanup_still_fails(monkeypatch: Any, sess: Any) -> None:
    out = run(monkeypatch, sess)
    assert str(out["cart_cleanup"]).startswith("FAILED") and g.public_stays_closed(out) is False


def test_mint_cookie_shape_matches_server_contract():
    """DEP-R1-01: '<expiry>.<nonce16hex>.<hmac64hex>' over 'guest-checkout-test|<expiry>|<nonce>'; fresh nonce each time."""
    import hashlib
    import hmac as _hmac
    import re as _re

    from guest_test_path import mint

    secret = "k" * 40
    a, b = mint(secret), mint(secret)
    m = _re.fullmatch(r"(\d+)\.([0-9a-f]{16})\.([0-9a-f]{64})", a)
    assert m and a != b
    exp, nonce, sig = m.groups()
    assert sig == _hmac.new(secret.encode(), f"guest-checkout-test|{exp}|{nonce}".encode(), hashlib.sha256).hexdigest()


def test_the_store_api_answers_201_for_an_added_item_and_that_counts() -> None:
    assert g.test_path_works({**good_tester(), "add_item": {"status": 201}})
    assert not g.test_path_works({**good_tester(), "add_item": {"status": 401}})


def test_the_login_wall_pattern_ignores_the_assistants_quote_of_the_terms() -> None:
    import re
    quote = "Products without a price are priced on enquiry. A trade account is needed to order."
    assert not re.search(g.LOGIN_WALL, quote, re.I)
    assert re.search(g.LOGIN_WALL, "You must be logged in to checkout", re.I) and re.search(g.LOGIN_WALL, "Please sign in to continue to checkout", re.I)
