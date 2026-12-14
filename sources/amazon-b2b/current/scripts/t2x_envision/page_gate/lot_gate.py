"""R47-C lot page gate for paid clicks (read-only). One row per lot in the Merchant feed; the ads engine reads `pass`.

A lot passes only when ALL of these hold on its live page (a page that cannot be read fails: fail closed):
  total_match       page total == JSON-LD price == feed price == the checkout's total for one lot (WooCommerce, server side)
  condition_new     feed condition is "new" and the JSON-LD offer, when it names a condition, is NewCondition
  seller            the buy box names the legal seller and says "an independent reseller"
  vat_shown         the lot-total line says incl. and excl. VAT ("Minimum order ... total £X incl. VAT (£Y excl. VAT)"), or the buy box shows "Total incl. VAT" and excl. VAT
  delivery_estimate the buy box carries the delivery estimate (same words as /delivery/)
  returns_link      the buy box links to the returns policy page
usage: lot_gate.py [--out lot-page-gate.csv] [--limit N] [--feed-url URL]     (needs the CRAWL-LOCK for a full run)
Reads only: public pages, the public feed, and one read-only wp eval for the checkout totals (no cart, no order)."""
import argparse
import base64
import csv
import html as htmllib
import io
import json
import os
import re
import sys
import time
import urllib.request
from decimal import Decimal

BASE = "https://envision-connect.com"
FEED_URL = BASE + "/feeds/merchant-uk.tsv"
UA = {"User-Agent": "Mozilla/5.0 (envision lot gate)"}
SELLER_NAME = "Envision Connect BV"
ETA = "Estimated delivery: 1-6 working days, UK mainland"
CHECKS = ("total_match", "condition_new", "seller", "vat_shown", "delivery_estimate", "returns_link")
COLUMNS = ("id", "link", "moq", "pass", "failed", "checkout_total", "page_total", "jsonld_price", "feed_price") + CHECKS


LOT_LINE = re.compile(r"Minimum order:\s*\d+\s*units?,\s*total\s*\u00a3\s*[\d,]+\.\d{2}\s*incl\.\s*VAT\s*\(\s*\u00a3\s*[\d,]+\.\d{2}\s*excl\.\s*VAT\s*\)")


def _text(fragment: str) -> str:
    t = re.sub(r"<(script|style)\b.*?</\1>", " ", fragment, flags=re.S | re.I)
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def _money(s):
    try:
        return str(Decimal(str(s).replace(",", "").split()[0]).quantize(Decimal("0.01")))
    except Exception:
        return None


def _buybox(page: str) -> str:
    m = re.search(r'<aside class="bb".*?</aside>', page, re.S)
    return m.group(0) if m else ""


def _jsonld_offer(page: str) -> dict:
    for blk in re.findall(r'<script type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            j = json.loads(blk)
        except Exception:
            continue
        for g in j.get("@graph", [j]) if isinstance(j, dict) else []:
            if isinstance(g, dict) and g.get("@type") == "Product" and str(g.get("@id", "")).endswith("#product"):
                off = g.get("offers") or {}
                return off[0] if isinstance(off, list) and off else off
    return {}


def page_total(page: str, moq: int):
    """The total the page shows for one lot: the 'Minimum order ... total £X incl. VAT' line for a lot, the buy box 'Total incl. VAT' for a single unit."""
    t = _text(page)
    m = re.search(r"Minimum order:\s*(\d+)\s*units?,\s*total\s*\u00a3\s*([\d,]+\.\d{2})\s*incl\.\s*VAT", t)
    if m:
        # the page's lot size must be the feed's pack size: a page selling another lot size never matches, whatever its figures
        return _money(m.group(2)) if int(m.group(1)) == max(moq, 1) else None
    if moq <= 1:
        m = re.search(r"Total incl\. VAT\s*\u00a3\s*([\d,]+\.\d{2})", _text(_buybox(page)))
        return _money(m.group(1)) if m else None
    return None


def evaluate(page, feed_row: dict, checkout_total) -> dict:
    """Pure: the six checks for one lot. `page` is the page HTML (None when it could not be read)."""
    moq = int(feed_row.get("multipack") or 1) if str(feed_row.get("multipack") or "1").isdigit() else 1
    row = {"id": feed_row.get("id", ""), "link": feed_row.get("link", ""), "moq": moq, "checkout_total": _money(checkout_total) or "",
           "feed_price": _money(feed_row.get("price", "")) or ""}
    res = {c: False for c in CHECKS}
    pt = jp = None
    if page:
        box = _buybox(page)
        bt = _text(box)
        offer = _jsonld_offer(page)
        pt, jp = page_total(page, moq), _money(offer.get("price")) if offer.get("price") is not None else None
        ct = row["checkout_total"]
        res["total_match"] = bool(ct) and pt == ct and jp == ct and row["feed_price"] == ct
        cond = str(offer.get("itemCondition", ""))
        res["condition_new"] = str(feed_row.get("condition", "")).strip().lower() == "new" and (not cond or cond.endswith("NewCondition"))
        res["seller"] = SELLER_NAME in bt and "an independent reseller" in bt
        res["vat_shown"] = bool(LOT_LINE.search(_text(page))) or ("Total incl. VAT" in bt and "excl. VAT" in bt)
        res["delivery_estimate"] = ETA in bt
        res["returns_link"] = bool(re.search(r'<a [^>]*href="[^"]*returns-policy[^"]*"', box))
    row.update({"page_total": pt or "", "jsonld_price": jp or ""})
    row.update(res)
    failed = [c for c in CHECKS if not res[c]]
    row["failed"] = ";".join(failed)
    row["pass"] = not failed
    return row


def _get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read().decode("utf-8", "replace")


def checkout_totals(feed_rows):
    """{sku: '721.44'} from WooCommerce server side (read-only wp eval over ssh): what one lot costs at checkout, tax on the whole line."""
    sys.path.insert(0, "C:/q/t2x-env")
    import sshlib  # noqa: PLC0415 (only a live run needs the ssh helper)
    slugs = [r["link"].rstrip("/").split("/")[-1] for r in feed_rows]
    php = ('global $wpdb; $s=' + json.dumps(slugs) + ';$in=implode(",",array_map(function($x)use($wpdb){return $wpdb->prepare("%s",$x);},$s));'
           '$ids=$wpdb->get_results("SELECT ID,post_name FROM {$wpdb->posts} WHERE post_type=\'product\' AND post_status=\'publish\' AND post_name IN ($in)");$o=array();'
           'foreach($ids as $r){$p=wc_get_product($r->ID);if(!$p)continue;$moq=max(1,(int)get_post_meta($r->ID,\'ff_moq\',true));$net=(float)get_post_meta($r->ID,\'_price\',true);'
           '$o[$r->post_name]=number_format(wc_get_price_including_tax($p,array(\'qty\'=>$moq,\'price\'=>$net)),2,".","");}echo json_encode($o);')
    b = base64.b64encode(php.encode()).decode()
    c = sshlib.client()
    rc, out, _ = sshlib.run(c, f"cd ~/domains/xtreme-sols.com/public_html && wp --skip-plugins=one-click-demo-import eval \"$(echo {b} | base64 -d)\" 2>&1 | tail -1")
    by_slug = json.loads(out)
    return {r["id"]: by_slug.get(r["link"].rstrip("/").split("/")[-1]) for r in feed_rows}


def write_csv(rows, out):
    tmp = f"{out}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (str(v).lower() if isinstance(v, bool) else v) for k, v in r.items()})
    os.replace(tmp, out)


def closed_state(out, why):
    """The gate could not run: replace the output with one failing row so the ads engine can never read a stale pass."""
    write_csv([{"id": "*", "link": "", "moq": "", "pass": False, "failed": "gate_unavailable:" + why[:80]}], out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="lot-page-gate.csv")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--feed-url", default=FEED_URL)
    a = ap.parse_args(argv)
    try:
        feed = list(csv.DictReader(io.StringIO(_get(a.feed_url)), delimiter="\t"))
        if a.limit:
            feed = feed[: a.limit]
        if not feed:
            raise ValueError("empty feed")
        totals = checkout_totals(feed)
    except Exception as e:  # noqa: BLE001 fail closed on anything: one failing row replaces any stale file
        closed_state(a.out, type(e).__name__)
        print(f"gate_unavailable={type(e).__name__} out={a.out}")
        return 2
    rows = []
    for fr in feed:
        time.sleep(1)
        try:
            page = _get(fr["link"] + "?lotgate=" + str(int(time.time())))
        except Exception:
            page = None
        rows.append(evaluate(page, fr, totals.get(fr["id"])))
    write_csv(rows, a.out)
    ok = sum(1 for r in rows if r["pass"])
    print(f"lots={len(rows)} pass={ok} fail={len(rows) - ok} out={a.out}")
    return 0 if rows else 2


if __name__ == "__main__":
    sys.exit(main())
