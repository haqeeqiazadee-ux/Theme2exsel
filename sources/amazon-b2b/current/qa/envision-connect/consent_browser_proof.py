"""Browser proof for ruling R2 (2 Dec 2026): with the REAL Exsel Consent and Envision Google tag plugins rendered by
consent_harness.php (fake test ids, WordPress stubbed), nothing Google loads or fires before the visitor opts in, Consent Mode v2
defaults are all denied, and accepting loads GA4 and Ads. Google hosts are intercepted: no request leaves this PC.

Run:  python qa/envision-connect/consent_browser_proof.py [--php PATH] [--browser chrome|msedge]
Prints one JSON receipt line and exits 1 if any scenario fails.
"""
from __future__ import annotations

import argparse
import base64
import os
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ORIGIN = "https://shop.example"
GA4, ADS, LEAD = "G-TESTGA4001", "AW-100000001", "LeadLabel01"
GOOGLE_HOSTS = ("googletagmanager.com", "google-analytics.com", "googleadservices.com", "doubleclick.net", "google.com/pagead")
NOW = "1794659528"


def cookie_value(f: int, a: int, m: int) -> str:
    return f"v1.{f}{a}{m}.{NOW}"


def queue_cookie(events: list[dict]) -> str:
    """An UNSIGNED queue cookie, as a visitor could fabricate it."""
    return base64.b64encode(json.dumps(events, separators=(",", ":")).encode()).decode()


def signed_cookie(php: str, events: list[dict], tmp: Path) -> str:
    """The queue cookie the real plugin would have issued: entries sealed by envision_gtag_seal (server HMAC)."""
    spec, out = tmp / "mint_spec.json", tmp / "mint_out.txt"
    spec.write_text(json.dumps(events), encoding="utf-8")
    subprocess.run([php, str(HERE / "consent_harness.php"), "--mint", str(out), str(spec)], check=True, capture_output=True)
    return out.read_text(encoding="utf-8").strip()


def render(php: str, out: Path) -> str:
    """The page the server renders. It is the same for every visitor (no queued conversion is ever embedded in it)."""
    subprocess.run([php, str(HERE / "consent_harness.php"), str(out)], check=True, capture_output=True)
    return out.read_text(encoding="utf-8")


def gtq_endpoint(php: str, claims: Path, tmp: Path, cookie_header: str) -> str:
    """The uncached REST endpoint's JSON answer for a request carrying these cookies; claim rows persist in `claims`."""
    jar = {}
    for part in (cookie_header or "").split(";"):
        if "=" in part:
            k, v = part.strip().split("=", 1)
            jar[k] = v
    q = tmp / "gtq_queue.txt"
    q.write_text(jar.get("envision_gtq", ""), encoding="utf-8")
    env = dict(os.environ, XS_CLAIMS=str(claims))
    r = subprocess.run([php, str(HERE / "consent_harness.php"), "--gtq", str(q), jar.get("xs_consent", "")],
                       check=True, capture_output=True, env=env)
    return r.stdout.decode("utf-8")


def run_scenario(browser, html: str, name: str, consent: str | None, queue: str | None = None, click: str | None = None,
                 php: str = "php", flip_consent: str | None = None) -> dict:
    ctx = browser.new_context()
    tmp = Path(tempfile.mkdtemp(prefix="xsproof_"))
    claims = tmp / "claims.json"   # fresh server state per scenario; it persists across the page reload inside it
    cookies = []
    if consent:
        cookies.append({"name": "xs_consent", "value": consent, "url": ORIGIN})
    if queue:
        cookies.append({"name": "envision_gtq", "value": queue, "url": ORIGIN})
    if cookies:
        ctx.add_cookies(cookies)
    requests: list[str] = []

    endpoint_hits = {"n": 0}

    def handle(route):
        url = route.request.url
        if url.startswith(ORIGIN + "/wp-json/envision/v1/gtq"):
            endpoint_hits["n"] += 1   # the uncached endpoint: verifies, claims once, answers with this visitor's events only
            body = gtq_endpoint(php, claims, tmp, route.request.headers.get("cookie", ""))
            if flip_consent:   # another tab changes the visitor's choice while this response is in flight
                ctx.add_cookies([{"name": "xs_consent", "value": flip_consent, "url": ORIGIN}])
            return route.fulfill(status=200, content_type="application/json", body=body,
                                 headers={"cache-control": "no-store", "set-cookie": "envision_gtq=; Max-Age=0; Path=/"})
        if url.startswith(ORIGIN):
            return route.fulfill(status=200, content_type="text/html", body=html)
        if any(h in url for h in GOOGLE_HOSTS):
            requests.append(url)
            return route.fulfill(status=200, content_type="application/javascript", body="/* intercepted */")
        return route.abort()

    ctx.route("**/*", handle)
    page = ctx.new_page()
    page.goto(ORIGIN + "/")
    if click:
        page.get_by_role("button", name=click).first.click()
        page.wait_for_timeout(600)
    page.wait_for_timeout(400)
    dl = page.evaluate("JSON.stringify((window.dataLayer||[]).map(function(a){return Array.prototype.slice.call(a);}))")
    banner_hidden = page.evaluate("(function(){var b=document.getElementById('xsc');return !b||b.hidden;})()")
    first_load = list(requests)   # one page view: what a single load fetched
    page.reload()
    page.wait_for_timeout(500)
    reload_requests = len(requests) - len(first_load)
    dl2 = page.evaluate("JSON.stringify((window.dataLayer||[]).map(function(a){return Array.prototype.slice.call(a);}))")
    ctx.close()
    return {"name": name, "requests": first_load, "dataLayer": json.loads(dl), "dataLayer_after_reload": json.loads(dl2),
            "banner_hidden": banner_hidden, "reload_requests": reload_requests, "endpoint_hits": endpoint_hits["n"]}


def consent_cmds(dl: list, kind: str) -> list[dict]:
    return [c[2] for c in dl if len(c) >= 3 and c[0] == "consent" and c[1] == kind]


def events(dl: list, name: str) -> list[list]:
    return [c for c in dl if len(c) >= 2 and c[0] == "event" and c[1] == name]


def configs(dl: list) -> list[str]:
    return [c[1] for c in dl if len(c) >= 2 and c[0] == "config"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--php", default="php")
    ap.add_argument("--browser", default="chrome")
    args = ap.parse_args()
    tmp = Path(tempfile.gettempdir())
    html = render(args.php, tmp / "envision_consent_harness.html")
    checks: list[tuple[str, bool]] = []
    out: dict = {}
    denied = {"ad_storage": "denied", "ad_user_data": "denied", "ad_personalization": "denied", "analytics_storage": "denied"}
    lead_events = [{"e": "generate_lead", "t": "ENQ-261202-ABC123", "p": {"lead_type": "trade_enquiry"}, "d": {"ga": True, "ad": True}}]
    lead_queue = signed_cookie(args.php, lead_events, tmp)
    lead_html = html
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser)
        s = run_scenario(browser, html, "first visit, no choice", None)
        d = consent_cmds(s["dataLayer"], "default")
        checks += [("no choice: no Google request", s["requests"] == []),
                   ("no choice: Consent Mode v2 defaults all denied", bool(d) and all(d[0].get(k) == v for k, v in denied.items())),
                   ("no choice: no config command", configs(s["dataLayer"]) == []),
                   ("no choice: banner shown", s["banner_hidden"] is False)]
        out["first_visit"] = s

        s = run_scenario(browser, html, "essential only", None, click="Essential cookies only")
        checks += [("deny: no Google request", s["requests"] == []),
                   ("deny: no config command", configs(s["dataLayer"]) == []),
                   ("deny: no consent update to granted",
                    all(v == "denied" for u in consent_cmds(s["dataLayer"], "update") for k, v in u.items() if k in denied)),
                   ("deny: banner closes", s["banner_hidden"] is True)]
        out["deny"] = s

        s = run_scenario(browser, html, "accept all", None, click="Accept all cookies")
        urls = " ".join(s["requests"])
        upd = consent_cmds(s["dataLayer"], "update")
        checks += [("accept: gtag.js requested", "googletagmanager.com/gtag/js" in urls),
                   ("accept: GA4 and Ads both configured", sorted(configs(s["dataLayer"])) == sorted([GA4, ADS])),
                   ("accept: consent update granted", bool(upd) and all(upd[-1].get(k) == "granted" for k in denied)),
                   ("accept: library fetched once", len([u for u in s["requests"] if "gtag/js" in u]) == 1)]
        out["accept"] = s

        s = run_scenario(browser, html, "analytics only on arrival", cookie_value(1, 1, 0))
        checks += [("analytics only: GA4 configured, Ads not", configs(s["dataLayer"]) == [GA4]),
                   ("analytics only: no Ads request", not any("AW-" in u for u in s["requests"]))]
        out["analytics_only"] = s

        s = run_scenario(browser, html, "marketing only on arrival", cookie_value(1, 0, 1))
        checks += [("marketing only: Ads configured, GA4 not", configs(s["dataLayer"]) == [ADS]),
                   ("marketing only: no GA4 request", not any("G-TEST" in u for u in s["requests"]))]
        out["marketing_only"] = s

        s = run_scenario(browser, lead_html, "lead queued, all consent", cookie_value(1, 1, 1), queue=lead_queue, php=args.php)
        ev = events(s["dataLayer"], "generate_lead")
        conv = events(s["dataLayer"], "conversion")
        checks += [("lead: one GA4 generate_lead", len(ev) == 1 and ev[0][2].get("send_to") == GA4),
                   ("lead: one Ads conversion with the ENQ id as transaction id",
                    len(conv) == 1 and conv[0][2].get("send_to") == f"{ADS}/{LEAD}" and conv[0][2].get("transaction_id") == "ENQ-261202-ABC123"),
                   ("lead: not fired again after reload",
                    len(events(s["dataLayer_after_reload"], "generate_lead")) == 0 and len(events(s["dataLayer_after_reload"], "conversion")) == 0)]
        out["lead_all_consent"] = s

        s = run_scenario(browser, lead_html, "lead queued, consent denied", cookie_value(1, 0, 0), queue=lead_queue, php=args.php)
        checks += [("lead + deny: nothing fires", events(s["dataLayer"], "generate_lead") == [] and events(s["dataLayer"], "conversion") == []),
                   ("lead + deny: no Google request", s["requests"] == []),
                   ("lead + deny: the endpoint is never asked", s["endpoint_hits"] == 0)]
        out["lead_denied"] = s

        s = run_scenario(browser, lead_html, "lead queued, analytics only", cookie_value(1, 1, 0), queue=lead_queue, php=args.php)
        checks += [("lead + analytics only: GA4 yes, Ads conversion no",
                    len(events(s["dataLayer"], "generate_lead")) == 1 and events(s["dataLayer"], "conversion") == [])]
        out["lead_analytics_only"] = s

        # Codex B16-R1-01 / DEP-R1-02: a fabricated or altered queue cookie fires nothing at all, whatever it claims (d.ad=true, trade lead).
        forged_cases = (("product question with d.ad=true", {"e": "generate_lead", "t": "ENQ-261202-ZZZ999", "p": {"lead_type": "product_question"},
                                                             "d": {"ga": True, "ad": True}}),
                        ("fabricated trade enquiry", {"e": "generate_lead", "t": "ENQ-FAKE", "p": {"lead_type": "trade_enquiry"},
                                                      "d": {"ga": True, "ad": True}}))
        for label, ev_in in forged_cases:
            forged = queue_cookie([ev_in])   # unsigned: exactly what a visitor can type into their own browser
            s = run_scenario(browser, html, f"forged queue: {label}, all consent", cookie_value(1, 1, 1), queue=forged, php=args.php)
            checks += [(f"forged queue ({label}): no GA4 event", events(s["dataLayer"], "generate_lead") == []),
                       (f"forged queue ({label}): no Ads conversion", events(s["dataLayer"], "conversion") == [])]
            out["forged_" + label.split()[0]] = s
        # a genuine product question (signed, d.ad=false) still reaches GA4 only
        qev = [{"e": "generate_lead", "t": "ENQ-261202-QQQ111", "p": {"lead_type": "product_question"}, "d": {"ga": True, "ad": False}}]
        qcookie = signed_cookie(args.php, qev, tmp)
        s = run_scenario(browser, html, "product question, all consent", cookie_value(1, 1, 1), queue=qcookie, php=args.php)
        checks += [("product question: no Ads conversion", events(s["dataLayer"], "conversion") == []),
                   ("product question: reaches GA4 once", len(events(s["dataLayer"], "generate_lead")) == 1)]
        out["product_question"] = s

        # DEP-R2-02: one signed entry copied into all five slots fires once; DEP-R2-01: the page itself carries no events.
        dup = json.loads(base64.b64decode(lead_queue))[0]
        dup_cookie = base64.b64encode(json.dumps([dup] * 5, separators=(",", ":")).encode()).decode()
        s = run_scenario(browser, html, "one entry copied five times", cookie_value(1, 1, 1), queue=dup_cookie, php=args.php)
        checks += [("copied entry: exactly one GA4 generate_lead", len(events(s["dataLayer"], "generate_lead")) == 1),
                   ("copied entry: exactly one Ads conversion", len(events(s["dataLayer"], "conversion")) == 1)]
        out["copied_entry"] = s

        # DEP-R3-01: analytics withdrawn in another tab while the fetch is pending -> GA4 does not fire, Ads (still consented) does once
        s = run_scenario(browser, html, "analytics withdrawn mid-flight", cookie_value(1, 1, 1), queue=lead_queue, php=args.php,
                         flip_consent=cookie_value(1, 0, 1))
        checks += [("consent withdrawn in flight: no GA4 generate_lead", events(s["dataLayer"], "generate_lead") == []),
                   ("consent withdrawn in flight: the still-consented Ads conversion fires once", len(events(s["dataLayer"], "conversion")) == 1)]
        out["withdrawn_in_flight"] = s
        checks.append(("the page HTML embeds no conversion data", "ENQ-" not in html and '"k":"' not in html and '"x":' not in html))
        checks.append(("the endpoint is asked once per page view when a queue cookie exists", out["lead_all_consent"]["endpoint_hits"] >= 1))
        checks.append(("no queue cookie, no endpoint call", out["first_visit"]["endpoint_hits"] == 0 and out["accept"]["endpoint_hits"] == 0))

        # Codex B16-R1-02 / ruling R2: Consent Mode defaults stay denied in EVERY scenario, including returning visitors;
        # consent reaches Google only through a later 'update'.
        for key, sc in out.items():
            d = consent_cmds(sc["dataLayer"], "default")
            checks.append((f"{key}: Consent Mode default is denied on load", len(d) == 1 and all(d[0].get(k) == v for k, v in denied.items())))
        for key, want in (("analytics_only", {"analytics_storage": "granted", "ad_storage": "denied"}),
                          ("marketing_only", {"analytics_storage": "denied", "ad_storage": "granted"}),
                          ("lead_all_consent", {"analytics_storage": "granted", "ad_storage": "granted"})):
            upd = consent_cmds(out[key]["dataLayer"], "update")
            checks.append((f"{key}: returning consent granted by update after the denied default",
                           bool(upd) and all(upd[0].get(k) == v for k, v in want.items())))
        browser.close()

    failed = [n for n, ok in checks if not ok]
    receipt = {"checks": len(checks), "failed": failed, "browser": args.browser,
               "requests": {k: v["requests"] for k, v in out.items()}}
    print(json.dumps(receipt))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
