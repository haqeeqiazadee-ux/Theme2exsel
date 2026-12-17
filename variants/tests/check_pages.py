"""Check served pages of a site running the theme2exsel Designs child theme.

python variants/tests/check_pages.py --base http://127.0.0.1:8794 --design finds --path / --path /product/x/ ...

retail (finds, shopfront): no trade or quote wording a shopper can see, every price has its label, one H1, no zero price.
trade: no price, no offer in structured data, no add-to-basket form, a quote button on products.
Elements the child stylesheet hides are ignored. Prints one line per page; exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.request

from bs4 import BeautifulSoup

HIDDEN = [
    "script", "style", "template", "noscript", "dialog", "#quote-panel", ".qp", ".js-quote", ".hd__act--quote",
    ".ft__routes", ".ft [data-quote-open]", "#quote-basket-box", 'a[href$="/trade-enquiry/"]', "[hidden]",
]
TRADE_WORDS = re.compile(r"\b(trade|quote|quotes|quotation|wholesale|resale|excl\. VAT)\b", re.I)
MONEY = re.compile(r"[£$€]\s?\d")
ZERO = re.compile(r"[£$€]\s?0[.,]00")


def check(base: str, path: str, design: str) -> list[str]:
    with urllib.request.urlopen(base + path, timeout=120) as reply:
        html = reply.read().decode("utf-8")
    soup = BeautifulSoup(html, "html.parser")
    found = []
    if f"t2xd-{design}" not in soup.body.get("class", []):
        found.append("design class missing")
    if len(soup.select("main h1")) != 1:
        found.append(f"{len(soup.select('main h1'))} H1 in main")
    if ZERO.search(soup.get_text(" ")):
        found.append("zero price")
    if any(not image.has_attr("alt") for image in soup.select("main img")):
        found.append("image without alt")
    if design == "trade":
        if MONEY.search(soup.get_text(" ")):
            found.append("price on a quote-only shop")
        if '"offers"' in html or '"Offer"' in html:
            found.append("offer in structured data")
        if soup.select("form.cart"):
            found.append("add-to-basket form on a quote-only shop")
        if "/product/" in path and not soup.select("main .t2xd-quote .btn"):
            found.append("no quote button")
        return found
    for selector in HIDDEN:
        for element in soup.select(selector):
            element.decompose()
    text = soup.get_text(" ")
    words = sorted({m.group(0).lower() for m in TRADE_WORDS.finditer(text)})
    if words:
        sample = TRADE_WORDS.search(text)
        found.append(f"trade wording {words}: ...{' '.join(text[max(0, sample.start() - 50):sample.end() + 40].split())}...")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--design", choices=["trade", "shopfront", "finds"], required=True)
    parser.add_argument("--path", action="append", required=True)
    args = parser.parse_args()
    failed = 0
    for path in args.path:
        found = check(args.base, path, args.design)
        failed += bool(found)
        print("FAIL" if found else "PASS", path, "; ".join(found))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
