"""Read-only, same-origin Envision sitemap and public-page regression audit.

This checks HTTP/content health only. Browser workflows and payments have
separate acceptance cases in RUNBOOK.md; a clean crawl is not launch approval.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

ORIGIN = "https://envision-connect.com"
MAX_BYTES = 8 * 1024 * 1024
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def allowed(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    return (parsed.scheme == "https" and parsed.netloc == "envision-connect.com"
            and not parsed.fragment and not parsed.query)


class SameOriginRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, throttle=None):
        self.throttle = throttle

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):
            raise ValueError("Refused off-origin or parameterized redirect")
        if self.throttle:
            self.throttle()
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class Client:
    def __init__(self, interval: float = 0.5):
        self.interval = interval
        self.last_started = 0.0
        self.lock = threading.Lock()
        self.local = threading.local()

    def throttle(self):
        with self.lock:
            time.sleep(max(0.0, self.interval - (time.monotonic() - self.last_started)))
            self.last_started = time.monotonic()

    def get(self, url: str) -> tuple[str, bytes, str, int]:
        if not allowed(url):
            raise ValueError("Refused URL outside the production audit scope")
        if not hasattr(self.local, "opener"):
            self.local.opener = urllib.request.build_opener(SameOriginRedirect(self.throttle))
        self.throttle()
        req = urllib.request.Request(url, headers={
            "User-Agent": "Envision-Launch-QA/1.0 (owner-authorized read-only audit)",
            "Accept-Encoding": "identity",
        })
        with self.local.opener.open(req, timeout=25) as response:
            body = response.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise ValueError("Response exceeded the 8 MiB audit limit")
            return (response.geturl(), body,
                    response.headers.get_content_charset() or "utf-8", response.status)


class TextProbe(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.in_title = False
        self.title: list[str] = []
        self.text: list[str] = []
        self.h1 = 0
        self.main = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden += 1
        if tag == "title":
            self.in_title = True
        if not self.hidden:
            self.h1 += tag == "h1"
            self.main += tag == "main"

    def handle_endtag(self, tag):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden = max(0, self.hidden - 1)
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        elif not self.hidden:
            self.text.append(data)


def inspect_html(html: str) -> dict:
    probe = TextProbe()
    probe.feed(html)
    text = " ".join(probe.text)
    failures = []
    if any(marker in text for marker in (
        "parent.decodeEntities(", "function controls_data (", ".ec-section-one {",
    )):
        failures.append("template_or_stylesheet_code_in_page_content")
    if any(marker in text.lower() for marker in (
        "fatal error:", "there has been a critical error on this website",
    )):
        failures.append("application_error")
    title = "".join(probe.title).strip()
    if not title:
        failures.append("missing_document_title")
    warnings = []
    if probe.h1 != 1:
        warnings.append(f"h1_count:{probe.h1}")
    if probe.main != 1:
        warnings.append(f"main_landmark_count:{probe.main}")
    return {"title": title, "failures": failures, "warnings": warnings}


def sitemap_urls(body: bytes, entry: str) -> list[str]:
    root = ET.fromstring(body)
    values = [element.text or "" for element in root.findall(f"s:{entry}/s:loc", NS)]
    if not values or any(not allowed(url) for url in values):
        raise ValueError("Empty sitemap or sitemap URL outside the allowed origin")
    return list(dict.fromkeys(values))


def discover(client: Client, scope: str) -> list[str]:
    if scope == "core":
        _, body, _, _ = client.get(ORIGIN + "/page-sitemap.xml")
        return sitemap_urls(body, "url")
    _, body, _, _ = client.get(ORIGIN + "/sitemap_index.xml")
    indexes = sitemap_urls(body, "sitemap")
    urls = []
    for index in indexes:
        _, body, _, _ = client.get(index)
        urls.extend(sitemap_urls(body, "url"))
    return list(dict.fromkeys(urls))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("core", "all", "inventory"), default="core")
    parser.add_argument("--output", type=Path, required=True, help="Use a new run directory")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1,
                        help="At most four concurrent reads; shared request-start cap stays 2/second")
    parser.add_argument("--resume-from", type=Path, help="Prior all-scope results.jsonl; never modified")
    args = parser.parse_args(argv)
    if args.resume_from and args.scope != "all":
        parser.error("--resume-from requires --scope all")
    args.output.mkdir(parents=True, exist_ok=False)
    client = Client()
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    try:
        urls = discover(client, args.scope)
        previous = load_resume(args.resume_from, urls) if args.resume_from else []
        # Prior findings are retested; their original records remain in the prior run.
        results = [row for row in previous if not row["failures"] and not row["warnings"]]
    except (OSError, ValueError, ET.ParseError) as error:
        (args.output / "summary.json").write_text(json.dumps({
            "started_at": started, "scope": args.scope, "verdict": "ERROR",
            "error": type(error).__name__, "launch_approved": False,
        }, indent=2), encoding="utf-8")
        print(f"ERROR: sitemap discovery failed ({type(error).__name__})")
        return 2
    (args.output / "inventory.json").write_text(json.dumps(urls, indent=2), encoding="utf-8")
    checked = {row["url"] for row in results}
    with (args.output / "results.jsonl").open("w", encoding="utf-8") as stream:
        for row in results:
            stream.write(json.dumps(row) + "\n")
        stream.flush()
        if args.scope != "inventory":
            pending = (url for url in urls if url not in checked)
            for row in scan_pending(client, pending, args.workers):
                results.append(row)
                stream.write(json.dumps(row) + "\n")
                stream.flush()
    failed = sum(bool(row["failures"]) for row in results)
    summary = {
        "started_at": started, "finished_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": args.scope, "discovered": len(urls), "checked": len(results),
        "workers": args.workers, "resumed": len(checked),
        "rechecked_prior_findings": len(previous) - len(checked),
        "failed": failed, "warnings": sum(bool(row["warnings"]) for row in results),
        "verdict": "INVENTORY_ONLY" if args.scope == "inventory" else ("FAIL" if failed else "HTTP_CONTENT_PASS"),
        "launch_approved": False,
        "limitations": "No JavaScript, login, transactions, email delivery or fulfilment verification.",
    }
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))
    return int(failed > 0)


def load_resume(path: Path, urls: list[str]) -> list[dict]:
    """Keep prior evidence intact and reject ambiguous or foreign records."""
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    seen = set()
    permitted = set(urls)
    for row in rows:
        if (not isinstance(row, dict) or not isinstance(row.get("url"), str) or row["url"] not in permitted
                or row["url"] in seen or not isinstance(row.get("checked_at"), str)
                or not isinstance(row.get("failures"), list) or not isinstance(row.get("warnings"), list)):
            raise ValueError("Invalid or duplicate resume record")
        try:
            timestamp = dt.datetime.fromisoformat(row["checked_at"].replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("Invalid resume timestamp") from error
        if timestamp.tzinfo is None or any(not isinstance(item, str) for item in row["failures"] + row["warnings"]):
            raise ValueError("Invalid resume timestamp or findings")
        if not row["failures"] and (row.get("http_status") != 200
                or not isinstance(row.get("final_url"), str) or not allowed(row["final_url"])
                or not isinstance(row.get("title"), str) or not row["title"].strip()):
            raise ValueError("Successful resume record lacks HTTP/content evidence")
        seen.add(row["url"])
    return rows


def scan_pending(client: Client, urls, workers: int):
    """Bound outstanding work as well as active requests; write completed rows promptly."""
    iterator = iter(urls)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        active = {pool.submit(inspect_url, client, url) for url in
                  (next(iterator, None) for _ in range(workers)) if url is not None}
        while active:
            finished, active = wait(active, return_when=FIRST_COMPLETED)
            for future in finished:
                yield future.result()
                url = next(iterator, None)
                if url is not None:
                    active.add(pool.submit(inspect_url, client, url))


def inspect_url(client: Client, url: str) -> dict:
    row = {"url": url, "checked_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    try:
        final, body, charset, status = client.get(url)
        row.update(inspect_html(body.decode(charset, errors="replace")))
        row.update(final_url=final, http_status=status)
        if status != 200:
            row["failures"].append("unexpected_http_status")
    except (OSError, ValueError, LookupError) as error:
        row.update(failures=[type(error).__name__], warnings=[])
        if isinstance(error, urllib.error.HTTPError):
            row["http_status"] = error.code
    return row


if __name__ == "__main__":
    raise SystemExit(main())
