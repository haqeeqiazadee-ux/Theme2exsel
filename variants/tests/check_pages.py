"""Check served pages of a site running the theme2exsel Designs child theme.

python variants/tests/check_pages.py --base http://127.0.0.1:8794 --design finds --online --path / --path /product/x/ ...

online (finds, shopfront, feed, outlet): no trade or quote wording a shopper can see, every price has its label, one H1, no zero price.
quote only: no price, no offer in structured data, no add-to-basket form, a quote button on products.
Elements the child stylesheet hides are ignored. Prints one line per page; exit 1 on any failure.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.request

from bs4 import BeautifulSoup

HIDDEN = [
    "script", "style", "template", "noscript", "dialog:not([open])", "#quote-panel[hidden]", ".js-quote", ".hd__act--quote",
    ".ft__routes", ".ft [data-quote-open]", "#quote-basket-box", 'a[href$="/trade-enquiry/"]', "[hidden]",
]
TRADE_WORDS = re.compile(r"\b(trade|quote|quotes|quotation|wholesale|resale|excl\. VAT)\b", re.I)
MONEY = re.compile(r"[£$€]\s?\d")
ZERO = re.compile(r"[£$€]\s?0[.,]00")


def fetch(base: str, path: str) -> str:
    with urllib.request.urlopen(base + path, timeout=120) as reply:
        return reply.read().decode("utf-8")


def check(html: str, path: str, design: str, online: bool = True) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    found = []
    for link in soup.select('main a[href^="#"], .sticky a[href^="#"]'):
        target = link["href"][1:]
        if target and not soup.find(id=target):
            found.append(f"link to missing #{target}")
    if f"t2xd-{design}" not in soup.body.get("class", []):
        found.append("design class missing")
    if len(soup.select("main h1")) != 1:
        found.append(f"{len(soup.select('main h1'))} H1 in main")
    if ZERO.search(soup.get_text(" ")):
        found.append("zero price")
    if any(not image.has_attr("alt") for image in soup.select("main img")):
        found.append("image without alt")
    if design == "trade" or not online:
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
    for price in soup.select(".t2x-price"):
        if not re.search(r"[A-Za-z]{3}", price.get_text(" ")):
            found.append(f"price without its label: {price.get_text(' ', strip=True)}")
    text = soup.get_text(" ")
    words = sorted({m.group(0).lower() for m in TRADE_WORDS.finditer(text)})
    if words:
        sample = TRADE_WORDS.search(text)
        found.append(f"trade wording {words}: ...{' '.join(text[max(0, sample.start() - 50):sample.end() + 40].split())}...")
    return found


def check_api(text: str) -> list[str]:
    """A quote-only shop's public product API: no price above zero in any field."""
    prices = re.findall(r'"(?:price|regular_price|sale_price|min_amount|max_amount)"\s*:\s*"?([\d.]+)', text)
    return ["price in the product API"] if any(float(price) > 0 for price in prices) else []


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", required=True)
    parser.add_argument("--design", choices=["trade", "shopfront", "finds", "feed", "outlet"], required=True)
    parser.add_argument("--online", action="store_true", help="the shop sells online (shopfront, finds, feed and outlet); otherwise quote only")
    parser.add_argument("--expect-buy", action="store_true", help="every product page must have an add-to-basket form")
    parser.add_argument("--path", action="append", required=True)
    args = parser.parse_args()
    failed = 0
    for path in args.path:
        html = fetch(args.base, path)
        found = check(html, path, args.design, args.online)
        if args.expect_buy and "/product/" in path and not ('form class="cart' in html or "variations_form" in html):
            found.append("nothing to buy")
        failed += bool(found)
        print("FAIL" if found else "PASS", path, "; ".join(found))
    if args.design == "trade" or not args.online:
        found = check_api(fetch(args.base, "/wp-json/wc/store/v1/products?per_page=50"))
        failed += bool(found)
        print("FAIL" if found else "PASS", "product API", "; ".join(found))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
