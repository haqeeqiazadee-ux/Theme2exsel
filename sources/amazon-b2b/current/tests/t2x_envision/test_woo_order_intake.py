"""Web orders into Quote Requests: what is written, what is refused, and that a second run writes nothing."""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("woo_order_intake", ROOT / "scripts" / "cloud" / "woo_order_intake.py")
intake = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intake)


def order(status="processing", currency="GBP", **kw):
    base = {
        "id": 500, "status": status, "currency": currency, "date_created": "2026-11-06T10:30:00",
        "billing": {"company": "Acme Ltd", "first_name": "A", "last_name": "B", "country": "GB", "postcode": "IP33 3YB", "city": "Bury"},
        "shipping": {"country": "NL", "postcode": "2288 GK", "city": "Rijswijk"},
        "line_items": [{"id": 9, "sku": "abc1", "name": "Widget", "quantity": 2, "total": "100.00", "total_tax": "20.00"}],
    }
    return {**base, **kw}


OFFERS = {"ABC1": {"vendor": "Vendor One", "price_gbp": "40.005"}}


def test_a_paid_line_fills_everything_sales_support_would_type():
    rows, skipped = intake.order_lines(order(), OFFERS, "Website")
    assert skipped == []
    row = rows[0]
    assert re.fullmatch(r"QR-\d{8}-[0-9A-F]{8}", row["Request ID"])
    assert row["Woo Order Ref"] == "WOO-500-9"
    assert row["Customer"] == "Acme Ltd" and row["SKU"] == "abc1" and row["QTY"] == 2 and row["Sales Rep"] == "Website"
    assert row["Status"] == "Requested" and row["Source"] == intake.SOURCE and row["Order Confirmed"] is True
    assert row["Customer Price Including VAT"] == 60.0
    assert row["Currency"] == "GBP"
    assert row["Delivery Country"] == "NL" and row["Delivery Postcode"] == "2288 GK"


def test_supplier_cost_comes_from_the_cheapest_offer_and_offer_price_from_the_sales_log_formula():
    row = intake.order_lines(order(), OFFERS, "Website")[0][0]
    assert row["Supplier Name"] == "Vendor One"
    assert row["Supplier Price Including Shipping"] == 40.01
    assert row["Offered To Kash"] == 44.01


def test_a_line_with_no_live_offer_is_added_blank_and_listed():
    result = intake.plan([order()], set(), {}, "Website")
    row = result["new"][0]
    assert row["Supplier Name"] == "" and row["Supplier Price Including Shipping"] == "" and row["Offered To Kash"] == ""
    assert result["no_offer"] == ["abc1"]
    assert row["Source"] == intake.SOURCE_NO_OFFER and row["Status"] == "Requested"


def test_a_paid_line_reaches_a_sales_log_deal_downstream():
    import sys
    sys.path[:0] = [str(ROOT / "scripts" / "oneshot"), str(ROOT / "scripts" / "cloud")]
    import quote_deal_automation as deals
    import reconcile_quote_lines as lines

    row = intake.order_lines(order(), OFFERS, "Website")[0][0]
    assert lines.quote_stage("OK | x", "Approved") == ("negotiation", None)
    assert lines._line_currency(row["Currency"], row["Customer Price Including VAT"], "EUR")[0] == "GBP"
    values, reason = deals._deal_values({"sku": row["SKU"], "supplier": row["Supplier Name"], "qty": row["QTY"], "supplier_price": row["Supplier Price Including Shipping"],
                                         "offered": row["Offered To Kash"], "rep": row["Sales Rep"], "product": row["Product Name"], "price": row["Customer Price Including VAT"]}, "2026-11-06")
    assert reason is None and values["Supplier"] == "Vendor One" and values["Sales Rep"] == "Website" if "Sales Rep" in values else reason is None


def test_unpaid_and_cancelled_orders_are_not_written():
    for status in ("on-hold", "pending", "cancelled", "refunded", "failed"):
        rows, skipped = intake.order_lines(order(status=status), OFFERS, "Website")
        assert rows == [] and skipped[0]["reason"] == f"status_{status}"


def test_a_non_gbp_order_is_listed_not_written():
    rows, skipped = intake.order_lines(order(currency="EUR"), OFFERS, "Website")
    assert rows == [] and skipped[0]["reason"] == "non_gbp"


def test_a_paid_line_with_no_sku_is_written_with_the_marker_and_only_no_price_is_skipped():
    items = [{"id": 1, "sku": "", "quantity": 1, "total": "5", "total_tax": "1"}, {"id": 2, "sku": "x", "quantity": 1, "total": "0", "total_tax": "0"},
             {"id": 3, "sku": "abc1", "quantity": 1, "total": "5", "total_tax": "1"}]
    rows, skipped = intake.order_lines(order(line_items=items), OFFERS, "Website")
    assert [r["Woo Order Ref"] for r in rows] == ["WOO-500-1", "WOO-500-3"]
    assert (rows[0]["SKU"], rows[0]["Source"], rows[0]["Supplier Name"]) == ("", intake.SOURCE_NO_SKU, "")
    assert rows[0]["Status"] == intake.STATUS and rows[0]["_no_sku"] is True
    assert [s["reason"] for s in skipped] == ["no_price"]
    result = intake.plan([order(line_items=items)], set(), OFFERS, "Website")
    assert result["no_sku"] == 1 and "" not in result["no_offer"]


def test_a_second_run_writes_nothing():
    first = intake.plan([order()], set(), OFFERS, "Website")
    ids = {r["Request ID"] for r in first["new"]}
    second = intake.plan([order()], ids, OFFERS, "Website")
    assert second["new"] == [] and second["already"] == 1


def test_the_request_id_is_stable_and_differs_by_line():
    one = order()
    assert intake.request_id(one, {"id": 9}) == intake.request_id(one, {"id": 9})
    assert intake.request_id(one, {"id": 9}) != intake.request_id(one, {"id": 10})


class Sheet:
    """Records what would reach Google."""

    def __init__(self):
        self.updates, self.appends = [], []

    def spreadsheets(self):
        return self

    def values(self):
        return self

    def update(self, **kw):
        self.updates.append(kw)
        return self

    def append(self, **kw):
        self.appends.append(kw)
        return self

    def execute(self):
        return {}


def test_rows_are_written_raw_by_header_name_and_missing_columns_go_to_the_right():
    sheet = Sheet()
    header = [*intake.REQUIRED_HEADERS]
    rows = intake.plan([order()], set(), OFFERS, "Website")["new"]
    assert intake.write_rows(sheet, "sid", header, rows) == 1
    assert sheet.updates[0]["range"].endswith("!K1") and sheet.updates[0]["valueInputOption"] == "RAW"
    assert sheet.updates[0]["body"]["values"][0] == list(intake.EXTRA_HEADERS)
    assert sheet.appends[0]["valueInputOption"] == "RAW"
    written = sheet.appends[0]["body"]["values"][0]
    assert written[:1] == [rows[0]["Request ID"]] and len(written) == len(header) + len(intake.EXTRA_HEADERS)
    assert written[len(header) + intake.EXTRA_HEADERS.index("Woo Order Ref")] == "WOO-500-9"


def test_missing_credentials_are_a_quiet_no_op(monkeypatch):
    for key in ("WOO_EU_BASE_URL", "WOO_EU_CONSUMER_KEY", "WOO_EU_CONSUMER_SECRET"):
        monkeypatch.delenv(key, raising=False)
    assert intake.run(None, None, True)["status"] == "not_configured"


def test_the_step_never_reads_the_private_real_price():
    source = (ROOT / "scripts" / "cloud" / "woo_order_intake.py").read_text(encoding="utf-8").lower()
    assert "vat calculator" not in source and "sheet_b" not in source and "realprice" not in source


def test_the_reconciler_reads_this_rows_currency_from_the_currency_column():
    source = (ROOT / "scripts" / "oneshot" / "reconcile_quote_lines.py").read_text(encoding="utf-8")
    assert '"currency": "Currency"' in source
    assert json.loads((ROOT / "config" / "crm_notifications.json").read_text(encoding="utf-8"))["quote_requests_header"] == list(intake.REQUIRED_HEADERS)
