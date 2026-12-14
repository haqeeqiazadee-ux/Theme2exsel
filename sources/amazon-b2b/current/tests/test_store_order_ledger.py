"""R47 loader (scripts/cloud/store_order_ledger.py): Woo order -> app.store_order row. Pure; no network, no DB."""
from __future__ import annotations

import importlib.util
import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("store_order_ledger", ROOT / "scripts" / "cloud" / "store_order_ledger.py")
L = importlib.util.module_from_spec(SPEC)
sys.modules["store_order_ledger"] = L
SPEC.loader.exec_module(L)
WS, STORE, K = "ws", "envision-connect.com", L.META_KEYS


def order(**kw):
    o = {"id": 501, "status": "completed", "currency": "GBP", "payment_method": "ppcp-gateway", "total": "120.00", "shipping_total": "10.00",
         "date_created_gmt": "2026-12-01T10:00:00", "date_paid_gmt": "2026-12-01T10:05:00", "date_completed_gmt": "2026-12-03T09:00:00",
         "billing": {"first_name": "Real", "company": "Acme Ltd", "email": "buyer@acme.example"},
         "line_items": [{"sku": "ab-1", "quantity": 2, "total": "90.00"}],
         "meta_data": [{"key": K["gclid"], "value": "CLICK-ABC"}, {"key": K["utm_source"], "value": "google"},
                       {"key": K["utm_medium"], "value": "cpc"}, {"key": K["utm_campaign"], "value": "g3-brand-exact"},
                       {"key": K["delivered_at"], "value": "2026-12-03T12:00:00Z"}]}
    o.update(kw)
    return o


COSTS = {"AB-1": Decimal("30.00")}


CARRIER = {501: 800, 502: 800}          # the real carrier charge (GBP 8.00 ex VAT) from the carrier-cost history


ACTUAL = {(o, k): v for o in (501, 502) for k, v in (("purchase_cost", 6_000), ("payment_fee", 378))}   # the real invoice / settlement figures


def row(o=None, **kw):
    kw.setdefault("carrier_costs", CARRIER)
    kw.setdefault("actual_costs", ACTUAL)
    return L.build_row(o or order(), WS, STORE, COSTS, **kw)


def test_full_order_is_computed_with_every_part():
    r = row()
    assert (r["order_id"], r["payment_class"], r["click_id_type"], r["click_id"]) == (501, "card_wallet", "gclid", "CLICK-ABC")
    assert (r["utm_source"], r["utm_medium"], r["utm_campaign"]) == ("google", "cpc", "g3-brand-exact")
    assert r["revenue_ex_vat_minor"] == 10_000 and r["cost_ex_vat_minor"] == 6_000     # 90 + 10 ex VAT; 2 x 30
    assert r["payment_fee_minor"] == 378          # 2.9% of 120.00 = 348 + 30p
    assert r["delivery_cost_minor"] == 800
    assert r["net_margin_minor"] == 10_000 - 6_000 - 378 - 800 == 2_822
    assert r["margin_status"] == "computed" and not r["is_test"] and r["reversed_at"] is None
    assert r["delivered_at"].isoformat().startswith("2026-12-03T12:00")


def test_bank_transfer_has_no_fee_and_is_its_own_class():
    r = row(order(payment_method="bacs"), actual_costs={(501, "purchase_cost"): 6_000, (501, "payment_fee"): 0})   # a RECORDED zero fee
    assert r["payment_class"] == "bank_transfer" and r["payment_fee_minor"] == 0
    assert r["margin_status"] == "computed" and r["net_margin_minor"] == 10_000 - 6_000 - 800
    r = row(order(payment_method="bacs"), actual_costs={(501, "purchase_cost"): 6_000})        # Codex P1: no fee entry -> NOT computed, even for bacs
    assert r["margin_status"] == "estimated" and r["net_margin_minor"] is None and "payment_fee" in r["margin_basis"] and r["payment_fee_minor"] == 0
    r = row(order(payment_method="bacs"), actual_costs={(501, "purchase_cost"): 6_000, (501, "payment_fee"): 50})  # a recorded nonzero fee is honoured
    assert r["net_margin_minor"] == 10_000 - 6_000 - 50 - 800


def test_margin_basis_fits_the_60_char_column():
    assert len(row(actual_costs={}, carrier_costs={})["margin_basis"]) <= 60


def test_va1_estimates_are_never_counted_each_missing_actual():
    """Master VA-1: computed needs the REAL purchase cost, the REAL fee and the REAL carrier cost; an estimate is stored, never in the margin."""
    only_fee = {(501, "payment_fee"): 378}
    only_cost = {(501, "purchase_cost"): 6_000}
    for kw, missing in (({"actual_costs": only_fee}, "purchase_cost"), ({"actual_costs": only_cost}, "payment_fee"),
                        ({"actual_costs": {}}, "purchase_cost,payment_fee"), ({"carrier_costs": {}}, "carrier_cost")):
        r = row(**kw)
        assert r["margin_status"] == "estimated" and r["net_margin_minor"] is None, kw
        assert "estimate_missing:" + missing in r["margin_basis"], kw
    r = row(actual_costs={})                      # estimate shown for review: FMS cheapest offer (2 x 30) and the 2.9% + 30p rate
    assert (r["cost_ex_vat_minor"], r["payment_fee_minor"]) == (6_000, 378)
    r = row(actual_costs={(501, "purchase_cost"): 7_000, (501, "payment_fee"): 100})   # actuals win over estimates
    assert (r["cost_ex_vat_minor"], r["payment_fee_minor"], r["net_margin_minor"]) == (7_000, 100, 10_000 - 7_000 - 100 - 800)
    assert row(actual_costs={(999, "purchase_cost"): 1, (999, "payment_fee"): 1})["margin_status"] == "estimated"   # another order's actuals never leak
    assert row(actual_costs={(501, "purchase_cost"): 0, (501, "payment_fee"): 0})["margin_status"] == "computed"    # a genuine zero is real


def test_unknown_gateway_is_other():
    assert row(order(payment_method="cod"))["payment_class"] == "other"
    assert row(order(payment_method=None))["payment_class"] == "other"


def test_missing_cost_leaves_the_margin_missing_not_zero():
    r = L.build_row(order(), WS, STORE, {})
    assert r["margin_status"] == "estimated" and r["net_margin_minor"] is None and r["cost_ex_vat_minor"] is None


def test_no_real_carrier_cost_is_estimated_never_computed_shipping_charged_is_not_a_stand_in():
    r = row(carrier_costs={})
    assert r["margin_status"] == "estimated" and "carrier_cost" in r["margin_basis"]
    assert r["delivery_cost_minor"] is None and r["net_margin_minor"] is None      # no stand-in number is stored at all
    assert row()["margin_status"] == "computed" and "carrier_cost" in row()["margin_basis"]
    assert row(carrier_costs={999: 800})["margin_status"] == "estimated"          # a cost for a different order never leaks in
    assert row(carrier_costs={501: 0})["margin_status"] == "computed"             # a genuine zero-charge shipment is a real cost


def test_no_delivered_date_means_no_delivered_at_unless_the_fallback_is_on():
    o = order()
    o["meta_data"] = [m for m in o["meta_data"] if m["key"] != K["delivered_at"]]
    assert row(o)["delivered_at"] is None
    assert row(o, delivered_from_completed=True)["delivered_at"].isoformat().startswith("2026-12-03T09:00")
    assert row(order(status="processing"), delivered_from_completed=True)["delivered_at"] is None   # not completed: no delivery clock at all, from any source


def test_fallback_needs_a_completed_order():
    o = order(status="processing")
    o["meta_data"] = [m for m in o["meta_data"] if m["key"] != K["delivered_at"]]
    assert row(o, delivered_from_completed=True)["delivered_at"] is None


def test_refund_cancel_and_dispute_set_a_reversal():
    assert row(order(status="refunded"))["reversal_kind"] == "refund"
    assert row(order(refunds=[{"date_created_gmt": "2026-12-04T00:00:00"}]))["reversal_kind"] == "refund"     # partial refund too
    assert row(order(status="cancelled"))["reversal_kind"] == "cancel"
    o = order()
    o["meta_data"].append({"key": K["dispute_at"], "value": "2026-12-05T00:00:00Z"})
    r = row(o)
    assert r["reversal_kind"] == "dispute" and r["reversed_at"].day == 5
    assert row(order())["reversal_kind"] is None


def test_reversed_at_and_kind_always_travel_together():
    for o in (order(), order(status="refunded"), order(status="failed")):
        r = row(o)
        assert (r["reversed_at"] is None) == (r["reversal_kind"] is None)


def test_no_click_id_means_no_click_columns_and_the_pair_rule_holds():
    o = order()
    o["meta_data"] = [m for m in o["meta_data"] if m["key"] != K["gclid"]]
    r = row(o)
    assert r["click_id"] is None and r["click_id_type"] is None


def test_one_click_id_gclid_wins_over_gbraid():
    o = order()
    o["meta_data"].append({"key": K["gbraid"], "value": "GB-1"})
    assert row(o)["click_id_type"] == "gclid"
    o["meta_data"] = [m for m in o["meta_data"] if m["key"] != K["gclid"]]
    assert row(o)["click_id_type"] == "gbraid"


def test_test_orders_are_flagged_by_every_rule():
    assert row(order(billing={"first_name": "TEST", "company": "", "email": "x@y.example"}))["is_test"]
    assert row(order(billing={"first_name": "A", "company": "Test Trading", "email": "x@y.example"}))["is_test"]
    assert row(order(billing={"first_name": "A", "company": "A", "email": "test-b18@y.example"}))["is_test"]
    assert row(order(billing={"first_name": "A", "company": "A", "email": "ops@envision-connect.com"}))["is_test"]
    o = order()
    o["meta_data"].append({"key": K["test"], "value": "1"})
    assert row(o)["is_test"]
    assert not row(order())["is_test"]


def test_a_row_holds_no_personal_data_and_the_receipt_counts_only():
    r = row()
    blob = json.dumps(r, default=str).lower()
    for pii in ("buyer@acme", "acme ltd", "real"):
        assert pii not in blob
    rec = L.summary([r, row(order(id=502, status="refunded"))])
    assert rec["orders"] == 2 and rec["reversed"] == 1 and rec["with_click_id"] == 2
    assert "CLICK-ABC" not in json.dumps(rec) and "501" not in json.dumps(rec)


def test_orders_without_id_or_date_are_skipped_not_guessed():
    assert L.plan([{"id": "x"}, {"id": 1}, order()], WS, STORE, COSTS)["skipped"] == 2


def test_meta_keys_are_overridable(monkeypatch):
    monkeypatch.setenv("STORE_ORDER_META_KEYS", json.dumps({"gclid": "_other_key"}))
    o = order()
    o["meta_data"].append({"key": "_other_key", "value": "NEW"})
    assert L.build_row(o, WS, STORE, COSTS)["click_id"] == "NEW"


def test_upsert_statement_covers_every_column_and_is_idempotent_on_the_primary_key():
    sql = L.upsert_statement()
    assert "ON CONFLICT (workspace_id, store_code, order_id) DO UPDATE" in sql
    assert sql.count("%s") == len(L.COLUMNS) + 5
    assert len(L.db_values(row())) == len(L.COLUMNS) + 5
    assert "DELETE" not in sql.upper()


# ---- Codex round 1 fixes (fail closed) -----------------------------------------------------------------------------------
def test_a_missing_or_invalid_money_input_makes_the_margin_missing_never_a_silent_zero():
    for bad in ({"line_items": [{"sku": "ab-1", "quantity": 2, "total": None}]},
                {"line_items": [{"sku": "ab-1", "quantity": 2, "total": "abc"}]},
                {"total": None}, {"total": "NaN"}, {"shipping_total": None}, {"shipping_total": "x"}):
        r = row(order(**bad))
        assert r["margin_status"] == "missing" and r["net_margin_minor"] is None, bad
    assert row(order())["margin_status"] == "computed"      # the positive control


def test_a_malformed_quantity_stores_the_order_uncountable_and_does_not_abort_the_batch():
    for qty in ("", None, "two", 0, -1):
        o = order(line_items=[{"sku": "ab-1", "quantity": qty, "total": "90.00"}])
        assert row(o)["margin_status"] == "missing", qty
    planned = L.plan([order(line_items=[{"sku": "ab-1", "quantity": "", "total": "9"}]), order(id=502)], WS, STORE, COSTS)
    assert [r["order_id"] for r in planned["rows"]] == [501, 502]


def test_a_missing_currency_is_never_gbp():
    o = order()
    del o["currency"]
    assert row(o)["currency"] == "UNK"
    assert row(order(currency=""))["currency"] == "UNK" and row(order(currency="gbp"))["currency"] == "GBP"


def test_bank_transfer_is_an_exact_gateway_id_not_a_prefix():
    for card in ("bankcard", "bank_card_gateway", "banking-wallet", "bacs-card"):
        assert L.payment_class(card) != "bank_transfer", card
    for bank in ("bacs", "BACS", " bank_transfer ", "bank", "wire"):
        assert L.payment_class(bank) == "bank_transfer", bank
    assert L.payment_class("bankcard") == "card_wallet" and L.payment_class("cod") == "other"


def test_an_ambiguous_timestamp_without_an_offset_is_refused_but_gmt_fields_are_utc():
    o = order()
    o["meta_data"] = [m for m in o["meta_data"] if m["key"] != K["delivered_at"]] + [{"key": K["delivered_at"], "value": "2026-12-03T12:00:00"}]
    assert row(o)["delivered_at"] is None                                    # wall time with no offset: never counted
    o["meta_data"][-1]["value"] = "2026-12-03T12:00:00+01:00"
    assert row(o)["delivered_at"].isoformat() == "2026-12-03T11:00:00+00:00"  # an offset is honoured and converted
    o["meta_data"][-1]["value"] = 1796299200
    assert row(o)["delivered_at"] is not None                                 # unix seconds are unambiguous
    assert row(order())["paid_at"].isoformat() == "2026-12-01T10:05:00+00:00"  # *_gmt: naive means UTC
    assert row(order(date_paid_gmt=None, date_paid="2026-12-01T10:05:00"))["paid_at"] is None   # a local date is never used


def test_a_reversal_without_store_timestamps_is_deterministic():
    a = row(order(status="refunded"))
    b = row(order(status="refunded"))
    assert a["reversed_at"] == b["reversed_at"] == L._stamp("2026-12-01T10:00:00", True)


def test_a_write_error_reports_the_class_only_and_writes_nothing(monkeypatch, tmp_path):
    secret = "host=db.example.invalid user=admin password=hunter2"

    class Boom:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql, params=None):
            raise RuntimeError(secret)

    fake = type(sys)("upi_consumer")
    fake.crm_connect = lambda *a, read_only=False, **k: Boom()
    monkeypatch.setitem(sys.modules, "upi_consumer", fake)
    f = tmp_path / "orders.json"
    f.write_text(json.dumps([order()]), encoding="utf-8")
    monkeypatch.setattr(L, "unit_costs_for", lambda orders: COSTS)
    receipt = L.run(True, str(f))
    assert receipt["status"] == "write_failed:RuntimeError" and receipt["written"] == 0
    assert secret not in json.dumps(receipt) and "hunter2" not in json.dumps(receipt)


def test_dry_run_connects_to_nothing(monkeypatch, tmp_path):
    fake = type(sys)("upi_consumer")
    fake.crm_connect = lambda **k: (_ for _ in ()).throw(AssertionError("dry run must not connect"))
    monkeypatch.setitem(sys.modules, "upi_consumer", fake)
    f = tmp_path / "orders.json"
    f.write_text(json.dumps([order()]), encoding="utf-8")
    monkeypatch.setattr(L, "unit_costs_for", lambda orders: COSTS)
    receipt = L.run(False, str(f))
    assert receipt["mode"] == "dry_run" and receipt["orders"] == 1 and "status" not in receipt


def test_currency_is_an_exact_three_letter_code():
    for bad in ("GBPX", "GB", "G B", "12 ", "", None, "£"):
        assert L.currency_code(bad) == "UNK", bad
    assert L.currency_code(" gbp ") == "GBP" and L.currency_code("EUR") == "EUR"
    assert row(order(currency="GBPX"))["currency"] == "UNK"


def test_an_extreme_timestamp_is_refused_not_raised():
    for huge in (10 ** 15, "99999999999999999", -(10 ** 15)):
        assert L._stamp(huge) is None
    planned = L.plan([order(date_created_gmt=10 ** 15), order(id=502)], WS, STORE, COSTS)
    assert [r["order_id"] for r in planned["rows"]] == [502] and planned["skipped"] == 1


def test_the_meta_keys_are_the_ones_theme2exsel_writes():
    assert (K["gclid"], K["gbraid"], K["wbraid"]) == ("_envision_click_gclid", "_envision_click_gbraid", "_envision_click_wbraid")
    assert K["utm_campaign"] == "_envision_click_utm_campaign" and K["utm_source"] == "_envision_click_utm_source"
    o = order()
    o["meta_data"] = [{"key": "_envision_click_gclid", "value": "TAG-1"}, {"key": "_envision_click_utm_source", "value": "google"},
                      {"key": "_envision_click_utm_medium", "value": "cpc"}, {"key": "_envision_click_utm_campaign", "value": "g3-brand-exact"},
                      {"key": "_envision_click_basis", "value": "basket_session"}]
    r = L.build_row(o, WS, STORE, COSTS, delivered_from_completed=True, carrier_costs={})
    assert (r["click_id_type"], r["click_id"], r["utm_campaign"]) == ("gclid", "TAG-1", "g3-brand-exact")
    assert r["delivered_at"] is not None and r["margin_status"] == "estimated"     # no carrier cost recorded yet
    assert L.build_row(order(meta_data=[]), WS, STORE, COSTS)["click_id"] is None   # no _envision_click_* = not tied


def test_the_connection_helper_the_scripts_import_really_exists():
    """The live first run failed with ModuleNotFoundError: 'upi' (the scripts imported a module that is not in the repo). Import the REAL one, no fake."""
    import importlib
    sys.modules.pop("upi_consumer", None)
    mod = importlib.import_module("upi_consumer")
    assert callable(mod.crm_connect)
    for name in ("store_order_ledger", "carrier_cost_entry", "actual_cost_entry", "enquiry_flags"):
        text = (Path(__file__).resolve().parents[1] / "scripts" / "cloud" / f"{name}.py").read_text(encoding="utf-8")
        assert "import upi_consumer as upi" in text and "\n    import upi  " not in text, name


def test_writer_scripts_connect_with_the_admin_dsn_not_the_runtime_login():
    """Live run 3 Dec 2026: crm_connect() defaults to CRM_DATABASE_URL (runtime login), which cannot write app.*: InsufficientPrivilege."""
    for name in ("store_order_ledger", "carrier_cost_entry", "actual_cost_entry", "enquiry_flags"):
        text = (Path(__file__).resolve().parents[1] / "scripts" / "cloud" / f"{name}.py").read_text(encoding="utf-8")
        assert 'ADMIN_DSN_ENVS = ("CRM_ADMIN_DATABASE_URL",)' in text and "crm_connect(ADMIN_DSN_ENVS" in text, name
