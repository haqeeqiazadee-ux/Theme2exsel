"""R47-C lot page gate: one good page passes, and every rule is shown failing on a deliberately broken copy; the CSV carries the pass column."""
import csv
import re
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision" / "page_gate"))
import lot_gate as g  # noqa: E402

ROW = {"id": "910-007119", "link": "https://envision-connect.com/product/x/", "price": "721.44 GBP", "condition": "new", "multipack": "60"}


def page(total="721.44", ld="721.44", cond="https://schema.org/NewCondition", seller="Envision Connect BV, an independent reseller.", eta=g.ETA,
         vat="excl. VAT", link='<a href="https://envision-connect.com/returns-policy/">Returns and cancellation terms</a>'):
    node = {"@type": "Product", "@id": "https://envision-connect.com/product/x/#product", "offers": {"price": ld, "itemCondition": cond}}
    if cond is None:
        del node["offers"]["itemCondition"]
    return (f'<html><script type="application/ld+json">{json.dumps({"@graph": [node]})}</script><body>'
            f'<p>Minimum order: 60 units, total £{total} incl. VAT (£601.20 {vat})</p>'
            f'<aside class="bb" id="buybox"><div class="bb__price">£ 10.02</div><div class="bb__avail">In stock</div><p class="bb__eta">{eta}</p>'
            f'<table><tr><th>Sold by</th><td>{seller} {link}</td></tr></table></aside></body></html>')


def check(p, row=ROW, total="721.44"):
    return g.evaluate(p, row, total)


def test_good_page_passes():
    r = check(page())
    assert r["pass"] is True and r["failed"] == "" and r["page_total"] == r["jsonld_price"] == r["feed_price"] == r["checkout_total"] == "721.44"


def test_each_rule_fails_on_a_broken_copy():
    cases = {
        "total_match": [check(page(total="721.20")), check(page(ld="721.20")), check(page(), total="721.20"), check(page(), row={**ROW, "price": "721.20 GBP"})],
        "condition_new": [check(page(cond="https://schema.org/UsedCondition")), check(page(), row={**ROW, "condition": "refurbished"})],
        "seller": [check(page(seller="Envision Connect BV")), check(page(seller="Someone Else Ltd, an independent reseller."))],
        "vat_shown": [check(page(vat="ex tax"))],
        "delivery_estimate": [check(page(eta="Delivered soon"))],
        "returns_link": [check(page(link=""))],
    }
    for rule, rows in cases.items():
        for r in rows:
            assert r["pass"] is False and rule in r["failed"].split(";"), (rule, r)


def test_unreadable_page_and_missing_checkout_total_fail_closed():
    assert check(None)["pass"] is False and set(check(None)["failed"].split(";")) == set(g.CHECKS)
    assert check(page(), total=None)["pass"] is False
    assert check("")["pass"] is False


def test_condition_absent_in_jsonld_is_ok_when_feed_says_new_but_feed_must_say_new():
    assert check(page(cond=None))["pass"] is True
    assert check(page(cond=None), row={**ROW, "condition": ""})["pass"] is False


def test_single_unit_lot_uses_the_buy_box_total():
    html = ('<html><script type="application/ld+json">' + json.dumps({"@graph": [{"@type": "Product", "@id": "u#product", "offers": {"price": "72.52", "itemCondition": "NewCondition"}}]}) + '</script>'
            f'<aside class="bb"><div class="bb__price">£ 60.43 excl. VAT VAT £ 12.09 Total incl. VAT £ 72.52</div><div class="bb__avail">In stock</div><p>{g.ETA}</p>'
            '<table><tr><th>Sold by</th><td>Envision Connect BV, an independent reseller. <a href="/returns-policy/">r</a></td></tr></table></aside></html>')
    r = g.evaluate(html, {**ROW, "multipack": "", "price": "72.52 GBP"}, "72.52")
    assert r["pass"] is True, r


def test_csv_has_the_pass_column_the_ads_engine_reads(tmp_path):
    out = tmp_path / "g.csv"
    g.write_csv([check(page()), check(page(eta="x"))], out)
    rows = list(csv.DictReader(open(out, encoding="utf-8")))
    assert rows[0]["pass"] == "true" and rows[1]["pass"] == "false" and rows[1]["failed"] == "delivery_estimate"
    assert list(rows[0].keys())[:4] == ["id", "link", "moq", "pass"]


def test_gate_is_read_only():
    src = Path(g.__file__).read_text(encoding="utf-8")
    for banned in ("POST", "add_to_cart", "wp post", "update_post_meta", "wp option", "DELETE", "INSERT", "UPDATE "):
        assert banned not in src, banned


def test_vat_must_be_next_to_the_price_not_anywhere_on_the_page():
    p = page(vat="ex tax").replace("</body>", "<footer>Prices incl. VAT and excl. VAT are explained in our terms</footer></body>")
    assert "vat_shown" in check(p)["failed"].split(";")


def test_price_regexes_do_not_depend_on_the_source_encoding():
    src = Path(g.__file__).read_text(encoding="utf-8")
    assert chr(0xc2) + chr(0xa3) not in src  # no mojibake pound sign
    assert src.count(chr(92) + "u00a3") >= 3  # the pound sign is written as an escape inside the regexes, not as a source-encoded character
    assert not any(ord(ch) > 127 for ch in "".join(re.findall(r"re\.(?:compile|search)\(r\".*", src)))


def test_feed_or_wp_failure_replaces_the_csv_with_one_failing_row(tmp_path, monkeypatch):
    out = tmp_path / "gate.csv"
    out.write_text("id,link,moq,pass,failed\nOLD,x,1,true,\n", encoding="utf-8")  # a stale passing file must not survive
    monkeypatch.setattr(g, "_get", lambda *_a, **_k: (_ for _ in ()).throw(OSError("down")))
    assert g.main(["--out", str(out)]) == 2
    rows = list(csv.DictReader(open(out, encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["pass"] == "false" and rows[0]["failed"].startswith("gate_unavailable")
    feed = "id\tlink\tprice\tcondition\tmultipack\n910\thttps://envision-connect.com/product/x/\t721.44 GBP\tnew\t60\n"
    monkeypatch.setattr(g, "_get", lambda *_a, **_k: feed)
    monkeypatch.setattr(g, "checkout_totals", lambda _rows: (_ for _ in ()).throw(RuntimeError("ssh down")))
    out.write_text("id,link,moq,pass,failed\nOLD,x,1,true,\n", encoding="utf-8")
    assert g.main(["--out", str(out)]) == 2
    assert [r["pass"] for r in csv.DictReader(open(out, encoding="utf-8"))] == ["false"]


def test_remote_command_writes_no_file():
    src = Path(g.__file__).read_text(encoding="utf-8")
    assert "/tmp" not in src and "rm -f" not in src and "> /" not in src and "eval-file" not in src


def test_page_lot_size_must_equal_the_feed_pack_size():
    other = page().replace("Minimum order: 60 units", "Minimum order: 10 units")
    r = check(other)  # feed multipack 60, page says 10 units, every figure otherwise matches
    assert r["pass"] is False and "total_match" in r["failed"].split(";")
