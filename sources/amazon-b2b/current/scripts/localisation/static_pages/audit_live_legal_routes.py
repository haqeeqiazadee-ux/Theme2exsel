"""Record live status and content hashes for every configured review-draft route."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json"


class Heading(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_h1 = False
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "h1" and not self.parts:
            self.in_h1 = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "h1":
            self.in_h1 = False

    def handle_data(self, data: str) -> None:
        if self.in_h1:
            self.parts.append(data)


def audit(route: tuple[str, str, str]) -> dict[str, object]:
    locale, key, url = route
    row: dict[str, object] = {"locale": locale, "key": key, "url": url}
    request = Request(url, headers={"User-Agent": "Mozilla/5.0 Exsel-legal-route-audit/1.0", "Cache-Control": "no-cache"})
    try:
        with urlopen(request, timeout=25) as response:
            body = response.read()
            row["status"] = response.status
            row["final_url"] = response.url
            row["sha256"] = sha256(body).hexdigest()
            row["bytes"] = len(body)
            html = body.decode("utf-8", "replace")
            heading = Heading()
            heading.feed(html)
            row["h1"] = " ".join(" ".join(heading.parts).split())
            row["noindex"] = "noindex" in html.lower()
            row["review_marker"] = "exsel-review-" in response.url
            row["visible_review_notice"] = 'class="legal-review-notice"' in html
    except HTTPError as exc:
        row["status"] = exc.code
        row["error"] = str(exc)
    except (URLError, TimeoutError, OSError) as exc:
        row["status"] = None
        row["error"] = str(exc)
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base", default="https://shop.exsel.ai")
    parser.add_argument("--workers", type=int, default=2)
    args = parser.parse_args()
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    routes = []
    for locale, row in registry.items():
        prefix = "" if row["slug"] == "en" else "/" + row["slug"]
        for key, path in row["legal_review_pages"].items():
            routes.append((locale, key, args.base.rstrip("/") + prefix + "/" + path + "/"))
    if len(registry) != 31 or len(routes) != 279:
        raise SystemExit("Expected 31 locales and 279 routes")
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 20))) as pool:
        futures = [pool.submit(audit, route) for route in routes]
        for future in as_completed(futures):
            rows.append(future.result())
    rows.sort(key=lambda row: (str(row["locale"]), str(row["key"])))
    counts: dict[str, int] = {}
    for row in rows:
        key = str(row["status"])
        counts[key] = counts.get(key, 0) + 1
    visible_notices = sum(row.get("visible_review_notice") is True for row in rows)
    result = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "expected_routes": 279,
        "observed_routes": len(rows),
        "status_counts": counts,
        "visible_review_notices": visible_notices,
        "rows": rows,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "expected": 279, "status_counts": counts}))


if __name__ == "__main__":
    main()
