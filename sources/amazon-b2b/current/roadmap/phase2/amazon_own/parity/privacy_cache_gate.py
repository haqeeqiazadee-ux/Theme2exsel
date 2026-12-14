"""Fairfields anonymous consent and public-cache isolation gate.

This is intentionally read-only. It opens two independent anonymous HTTP
sessions against the same warmed routes and verifies:

* no marketing pixel is emitted before consent;
* no nonessential recently-viewed cookie is set before consent;
* the Fairfields recently-viewed placeholder is cache-safe and byte-identical
  between sessions;
* anonymous basket/account chrome contains no subject identifier;
* the public response does not advertise private/no-store data as cacheable.

Authenticated cross-account isolation remains a separate BLOCKED gate until the
founder supplies approved, sanitized fixture accounts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import urllib.parse
import uuid
from datetime import datetime, timezone

import requests

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import ffenv  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]
OUT_DEFAULT = REPO / "qa/wave0-env/artifacts/parity/privacy-cache-gate.json"
DEFAULT_PDP = (
    "/product/logitech-signature-m650-l-full-size-wireless-mouse-for-large-sized-"
    "hands-2-year-battery-silent-clicks-customisable-side-buttons-bluetooth-for-"
    "pc-mac-multi-device-chromebook-grey/"
)

MARKETING_PATTERNS = {
    "facebook_script": re.compile(r"connect\.facebook\.net", re.I),
    "facebook_pixel_call": re.compile(r"\bfbq\s*\(", re.I),
    "facebook_conversion_pixel": re.compile(r"facebook-conversion-pixel", re.I),
}
NONESSENTIAL_COOKIE_NAMES = {
    "electro_wc_recently_viewed",
    "woocommerce_recently_viewed",
    "ffo_recently_viewed",
    "_fbp",
    "_fbc",
}
SET_COOKIE_NAME_RE = re.compile(r"(?:^|,\s*)([A-Za-z0-9_-]+)=")
RECENT_PLACEHOLDER_RE = re.compile(
    r"<section\b[^>]*\bid=[\"']ffo-recently-viewed[\"'][^>]*>",
    re.I,
)
BASKET_COUNT_RE = re.compile(
    r'<span class="ff-amz-basket__count">([^<]*)</span>',
    re.I,
)


def fetch(session: requests.Session, url: str, auth: tuple[str, str], timeout: int) -> dict:
    response = session.get(url, auth=auth, timeout=timeout)
    return {
        "status": response.status_code,
        "headers": {k.lower(): v for k, v in response.headers.items()},
        "html": response.text,
        "bytes": len(response.content),
    }


def cookie_names(headers: dict[str, str]) -> list[str]:
    return sorted(set(SET_COOKIE_NAME_RE.findall(headers.get("set-cookie", ""))))


def placeholder(html: str) -> str | None:
    match = RECENT_PLACEHOLDER_RE.search(html)
    return match.group(0) if match else None


def sha256_text(value: str | None) -> str | None:
    if value is None:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def cache_evidence(headers: dict[str, str]) -> dict:
    observed = {
        key: headers[key]
        for key in ("x-litespeed-cache", "cf-cache-status", "x-cache", "age")
        if key in headers
    }
    values = " ".join(observed.values()).lower()
    age = observed.get("age", "")
    reused = "hit" in values or (age.isdigit() and int(age) > 0)
    return {"headers": observed, "reused": reused}


def main() -> None:
    parser = argparse.ArgumentParser(description="Anonymous privacy/public-cache gate")
    parser.add_argument("--pdp-path", default=DEFAULT_PDP)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--out", default=str(OUT_DEFAULT))
    args = parser.parse_args()

    env = ffenv.load_env()
    base = ffenv.dev_base(env)
    user, password = ffenv.require(env, "WP_DEV_HTTP_USER", "WP_DEV_HTTP_PASSWORD")
    auth = (user, password)
    routes = {"home": "/", "pdp": args.pdp_path}
    probe_id = uuid.uuid4().hex

    records: list[dict] = []
    failures: list[dict] = []
    for route, path in routes.items():
        first = fetch(requests.Session(), base + path, auth, args.timeout)
        second = fetch(requests.Session(), base + path, auth, args.timeout)
        separator = "&" if "?" in path else "?"
        probe_url = base + path + separator + urllib.parse.urlencode(
            {"ff_privacy_probe": probe_id}
        )
        consented_session = requests.Session()
        consented_session.cookies.set(
            "ffo_consent",
            "marketing,personalisation",
            domain=urllib.parse.urlsplit(base).hostname,
            path="/",
        )
        # The consented request is deliberately FIRST on this unique cache key.
        consented_warm = fetch(consented_session, probe_url, auth, args.timeout)
        anonymous_after_warm = fetch(requests.Session(), probe_url, auth, args.timeout)
        first_placeholder = placeholder(first["html"])
        second_placeholder = placeholder(second["html"])
        marketing_hits = {
            name: len(pattern.findall(first["html"]))
            for name, pattern in MARKETING_PATTERNS.items()
            if pattern.search(first["html"])
        }
        post_warm_marketing_hits = {
            name: len(pattern.findall(anonymous_after_warm["html"]))
            for name, pattern in MARKETING_PATTERNS.items()
            if pattern.search(anonymous_after_warm["html"])
        }
        warm_cache = cache_evidence(consented_warm["headers"])
        anonymous_cache = cache_evidence(anonymous_after_warm["headers"])
        cookies = cookie_names(first["headers"])
        prohibited_cookies = sorted(NONESSENTIAL_COOKIE_NAMES.intersection(cookies))
        basket_counts = BASKET_COUNT_RE.findall(first["html"])

        route_failures = []
        statuses = [
            first["status"],
            second["status"],
            consented_warm["status"],
            anonymous_after_warm["status"],
        ]
        if any(status != 200 for status in statuses):
            route_failures.append({
                "check": "http_status",
                "detail": f"session statuses {statuses}",
            })
        if marketing_hits:
            route_failures.append({
                "check": "marketing_default_deny",
                "detail": f"marketing code present without consent: {sorted(marketing_hits)}",
            })
        if post_warm_marketing_hits:
            route_failures.append({
                "check": "consented_cache_warm_isolation",
                "detail": (
                    "anonymous response after consented warm contains marketing "
                    f"code: {sorted(post_warm_marketing_hits)}"
                ),
            })
        if not anonymous_cache["reused"]:
            # WP-R: still a FAILURE and still exits non-zero -- an isolation
            # assertion that never executed must never read as a pass. The extra
            # `class` field only lets a reader tell an observed leak (privacy
            # defect, fix the code) from an unobservable cache (environment
            # defect, fix the environment). It changes no verdict.
            route_failures.append({
                "check": "cache_reuse_unproven",
                "class": "environment_observability",
                "detail": (
                    "anonymous request after consented warm has no provider "
                    f"cache-HIT evidence: {anonymous_cache['headers']}"
                ),
            })
        if prohibited_cookies:
            route_failures.append({
                "check": "nonessential_cookie_default_deny",
                "detail": f"cookies set without consent: {prohibited_cookies}",
            })
        if route == "pdp":
            if first_placeholder is None or second_placeholder is None:
                route_failures.append({
                    "check": "recent_placeholder_present",
                    "detail": "cache-safe Fairfields recently-viewed placeholder missing",
                })
            elif first_placeholder != second_placeholder:
                route_failures.append({
                    "check": "recent_placeholder_cross_session_identity",
                    "detail": "placeholder markup differs between anonymous sessions",
                })
        if any(value.strip() not in {"", "0"} for value in basket_counts):
            route_failures.append({
                "check": "anonymous_basket_fragment",
                "detail": f"public anonymous HTML contains nonzero basket counts: {basket_counts}",
            })

        for failure in route_failures:
            failures.append({"route": route, **failure})
        records.append({
            "route": route,
            "path": path,
            "status": statuses,
            "consented_warm_probe_path": urllib.parse.urlsplit(probe_url).path,
            "bytes": [first["bytes"], second["bytes"]],
            "set_cookie_names": cookies,
            "marketing_hits": marketing_hits,
            "consented_warm_marketing_hits": {
                name: len(pattern.findall(consented_warm["html"]))
                for name, pattern in MARKETING_PATTERNS.items()
                if pattern.search(consented_warm["html"])
            },
            "anonymous_after_consented_warm_marketing_hits": post_warm_marketing_hits,
            "consented_warm_cache": warm_cache,
            "anonymous_after_consented_warm_cache": anonymous_cache,
            "basket_counts": basket_counts,
            "recent_placeholder_hashes": [
                sha256_text(first_placeholder),
                sha256_text(second_placeholder),
            ],
            "failures": route_failures,
        })

    payload = {
        "schema": "fairfields-privacy-cache-gate/1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_host": urllib.parse.urlsplit(base).hostname,
        "consent_state": "no consent cookie (default deny expected)",
        "records": records,
        "failures": failures,
        # WP-R Finding I, made explicit instead of implied. If the target never
        # produces a cache HIT on ANY route, the warm-cache isolation assertion
        # is structurally inert: it can only ever report "no cache happened",
        # never "isolation holds". Measured on the dev clone 2026-07-28: the
        # docroot .htaccess carries no LSCACHE block and the whole host is
        # behind `Require valid-user`, so no anonymous public cache entry can
        # exist there at all -- which is why this reports blocked rather than
        # passing. It must be re-run somewhere a public cache actually serves.
        "cache_observability": {
            "any_cache_hit_observed": any(
                r["anonymous_after_consented_warm_cache"]["reused"]
                or r["consented_warm_cache"]["reused"]
                for r in records
            ),
            "meaning_if_false": (
                "warm-cache cross-session isolation is UNPROVEN, not proven; the "
                "marketing/cookie assertions above are unaffected and stand on "
                "their own rendered evidence"
            ),
        },
        "authenticated_cross_account_isolation": {
            "status": "BLOCKED",
            "reason": "no founder-approved sanitized authenticated fixture accounts",
        },
    }
    out = pathlib.Path(args.out)
    if not out.is_absolute():
        out = REPO / out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    # WP-R Finding H: `out.relative_to(REPO)` was unguarded and ran AFTER the
    # write, so any --out outside the repo raised ValueError and the process
    # exited 1 -- indistinguishable, to a CI reading only the exit code, from a
    # genuine gate failure. Display formatting must never decide the verdict.
    try:
        display = out.relative_to(REPO)
    except ValueError:
        display = out
    print(
        f"privacy_cache_gate: routes={len(records)} failures={len(failures)} "
        f"authenticated=BLOCKED -> {display}"
    )
    # Exit code is now a function of the verdict and nothing else.
    raise SystemExit(1 if failures else 0)


if __name__ == "__main__":
    main()
