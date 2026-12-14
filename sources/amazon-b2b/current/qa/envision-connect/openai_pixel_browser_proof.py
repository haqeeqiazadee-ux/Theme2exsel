"""Browser proof for ruling R2 (2 Dec 2026) on the OpenAI Ads pixel: with the REAL Exsel Consent and Envision OpenAI pixel plugins
rendered by openai_pixel_harness.php (WordPress stubbed), nothing OpenAI loads or fires before the visitor opts in or after they
withdraw; accepting loads the SDK once and queues init, page_viewed (and order_created on an order page). The OpenAI host is
intercepted, so no request leaves this PC.

Run:  python qa/envision-connect/openai_pixel_browser_proof.py [--php PATH] [--browser chrome|msedge]
Prints one JSON receipt line and exits 1 if any scenario fails.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ORIGIN = "https://shop.example"
OPENAI = "bzrcdn.openai.com"
PIXEL_ID = "6Uv3q2cFLRe3YALM1i7shf"
NOW = "1794659528"
QUEUE_JS = (
    "JSON.stringify(window.oaiq && window.oaiq.q ? "
    "Array.prototype.map.call(window.oaiq.q, function(a){return Array.prototype.slice.call(a);}) : null)"
)


def cookie_value(f: int, a: int, m: int) -> str:
    return f"v1.{f}{a}{m}.{NOW}"


def render(php: str, out: Path, mode: str = "") -> str:
    subprocess.run([php, str(HERE / "openai_pixel_harness.php"), str(out), mode], check=True, capture_output=True)
    return out.read_text(encoding="utf-8")


def run_scenario(browser, html: str, name: str, consent: str | None, clicks: tuple[str, ...] = (), reload: bool = False) -> dict:
    ctx = browser.new_context()
    if consent:
        ctx.add_cookies([{"name": "xs_consent", "value": consent, "url": ORIGIN}])
    requests: list[str] = []

    def handle(route):
        url = route.request.url
        if url.startswith(ORIGIN):
            return route.fulfill(status=200, content_type="text/html", body=html)
        if OPENAI in url:
            requests.append(url)
            return route.fulfill(status=200, content_type="application/javascript", body="/* intercepted */")
        return route.abort()

    ctx.route("**/*", handle)
    page = ctx.new_page()
    page.goto(ORIGIN + "/")
    page.wait_for_timeout(300)
    start = {"requests": list(requests), "queue": json.loads(page.evaluate(QUEUE_JS))}
    for label in clicks:
        if label == "Cookie settings":
            page.locator("#xsc-fab").click()
        else:
            page.get_by_role("button", name=label).first.click()
        page.wait_for_timeout(700)  # a withdrawal reloads the page
    page.wait_for_timeout(300)
    end = {"requests": list(requests), "queue": json.loads(page.evaluate(QUEUE_JS))}
    after_reload = None
    if reload:
        page.reload()
        page.wait_for_timeout(500)
        after_reload = {"requests": list(requests), "queue": json.loads(page.evaluate(QUEUE_JS))}
    ctx.close()
    return {"name": name, "start": start, "end": end, "after_reload": after_reload}


def events(queue: list | None, name: str) -> list[list]:
    return [c for c in (queue or []) if len(c) >= 2 and c[0] == "measure" and c[1] == name]


def inits(queue: list | None) -> list[list]:
    return [c for c in (queue or []) if c and c[0] == "init"]


def sdk_requests(s: dict) -> int:
    return len([u for u in s["end"]["requests"] if "oaiq.min.js" in u])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--php", default="php")
    ap.add_argument("--browser", default="chrome")
    args = ap.parse_args()
    tmp = Path(tempfile.gettempdir())
    page_html = render(args.php, tmp / "envision_openai_harness.html")
    order_html = render(args.php, tmp / "envision_openai_harness_order.html", "order")
    lead_html = render(args.php, tmp / "envision_openai_harness_lead.html", "lead")
    checks: list[tuple[str, bool]] = []
    out: dict = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser)

        s = run_scenario(browser, page_html, "first visit, no choice", None)
        checks += [("no choice: no OpenAI request", s["end"]["requests"] == []),
                   ("no choice: oaiq never defined", s["end"]["queue"] is None)]
        out["no_choice"] = s

        s = run_scenario(browser, order_html, "order page, no choice", None)
        checks += [("order page, no choice: no OpenAI request and no event", s["end"]["requests"] == [] and s["end"]["queue"] is None)]
        out["order_no_choice"] = s

        s = run_scenario(browser, page_html, "essential only", None, clicks=("Essential cookies only",))
        checks += [("deny: no OpenAI request", s["end"]["requests"] == []), ("deny: oaiq never defined", s["end"]["queue"] is None)]
        out["deny"] = s

        s = run_scenario(browser, page_html, "accept all", None, clicks=("Accept all cookies",))
        q = s["end"]["queue"]
        checks += [("accept: SDK requested once", sdk_requests(s) == 1),
                   ("accept: init called once with the pixel id", len(inits(q)) == 1 and inits(q)[0][1].get("pixelId") == PIXEL_ID),
                   ("accept: page_viewed measured once", len(events(q, "page_viewed")) == 1),
                   ("accept: no order_created off the order page", events(q, "order_created") == [])]
        out["accept"] = s

        s = run_scenario(browser, page_html, "analytics only on arrival", cookie_value(1, 1, 0))
        checks += [("analytics only: no OpenAI request (marketing not granted)", s["end"]["requests"] == [] and s["end"]["queue"] is None)]
        out["analytics_only"] = s

        s = run_scenario(browser, page_html, "returning visitor with marketing consent", cookie_value(1, 0, 1))
        q = s["end"]["queue"]
        checks += [("returning marketing consent: SDK requested once and page_viewed measured once",
                    sdk_requests(s) == 1 and len(events(q, "page_viewed")) == 1)]
        out["returning_marketing"] = s

        s = run_scenario(browser, order_html, "order page, marketing consent", cookie_value(1, 0, 1))
        ev = events(s["end"]["queue"], "order_created")
        checks += [("order page + consent: one order_created", len(ev) == 1),
                   ("order page + consent: event_id and amount",
                    len(ev) == 1 and ev[0][3].get("event_id") == "order-77" and ev[0][2].get("amount") == 2400)]
        out["order_consent"] = s

        s = run_scenario(browser, lead_html, "enquiry confirmation, no choice", None)
        checks += [("lead page, no choice: no OpenAI request and no event", s["end"]["requests"] == [] and s["end"]["queue"] is None)]
        out["lead_no_choice"] = s

        s = run_scenario(browser, lead_html, "enquiry confirmation, refused", None, clicks=("Essential cookies only",))
        checks += [("lead page, refused: no OpenAI request and no event", s["end"]["requests"] == [] and s["end"]["queue"] is None)]
        out["lead_refused"] = s

        s = run_scenario(browser, lead_html, "enquiry confirmation, marketing consent", cookie_value(1, 0, 1), reload=True)
        ev = events(s["end"]["queue"], "lead_created")
        checks += [("lead page + consent: one lead_created with the ENQ event_id",
                    len(ev) == 1 and ev[0][2] == {"type": "contents"} and ev[0][3].get("event_id") == "enquiry-ENQ-261202-ABC123"),
                   ("lead page + consent: not sent again after a reload", len(events(s["after_reload"]["queue"], "lead_created")) == 0),
                   ("lead page + consent: page_viewed still measured on the reload", len(events(s["after_reload"]["queue"], "page_viewed")) == 1)]
        out["lead_consent"] = s

        # Withdrawal: consented on arrival (SDK loads), then Cookie settings -> Essential only reloads the page; after it nothing loads.
        s = run_scenario(browser, page_html, "withdraw after consent", cookie_value(1, 0, 1), clicks=("Cookie settings", "Essential cookies only"))
        before = len(s["start"]["requests"])
        checks += [("withdraw: SDK was loaded while consent stood", before == 1),
                   ("withdraw: no further OpenAI request after withdrawal", len(s["end"]["requests"]) == before),
                   ("withdraw: after withdrawal the reloaded page has no oaiq", s["end"]["queue"] is None)]
        out["withdraw"] = s
        browser.close()

    failed = [n for n, ok in checks if not ok]
    print(json.dumps({"checks": len(checks), "failed": failed, "browser": args.browser,
                      "requests": {k: v["end"]["requests"] for k, v in out.items()}}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
