"""moq_sync.py: pure plan logic, plus server-side enforcement on the localhost clone."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts" / "t2x_envision"))
import moq_sync  # noqa: E402
from clone_harness import clone_install_mu, clone_php  # noqa: E402

HEAD = ["ID", "SKU", "Minimum Order Quantity", "MOQ Status"]
GUARD = REPO / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-cart-price-guard.php"


def tab_values(*rows):
    return [HEAD, *[["999", sku, moq, status] for sku, moq, status in rows]]


def fake_product(pid, sku, **meta):
    return {"id": pid, "sku": sku, "meta_data": [{"key": k, "value": v} for k, v in meta.items()]}


OK = "OK - EU to UK target GBP 250 - cost: FMS EU supplier"


@pytest.mark.parametrize("status,kind", [
    (OK, "ok"), ("Needs supplier price", "needs_supplier_price"), ("Needs package size and weight", "needs_size"), ("Needs selling price", "needs_selling_price"),
    ("Not viable: price does not cover the real cost", "not_viable"), ("Not viable: even 5000 units do not reach the profit", "not_viable"),
    ("DHL: RATE ERROR - HTTP 400", "dhl_error"), ("", "unknown"), ("something new", "unknown"),
])
def test_every_status_class(status, kind):
    assert moq_sync.status_class(status) == kind


def test_ok_row_sets_display_and_enforcement_together():
    assert moq_sync.desired_meta("105", OK) == {"ff_moq": "105", "ff_moq_status": "ok", "_wcmmq_enable": "yes", "_wcmmq_min_qty": "105", "envision_enquiry_only": ""}


@pytest.mark.parametrize("status", ["Needs supplier price", "Needs package size and weight", "Needs selling price", "Not viable: x", "DHL: RATE ERROR", "", "unknown thing"])
def test_every_other_status_is_enquiry_only_with_no_moq_even_if_a_number_is_present(status):
    want = moq_sync.desired_meta("50", status)
    assert want["envision_enquiry_only"] == "yes" and want["ff_moq"] == "" and want["_wcmmq_min_qty"] == "" and want["_wcmmq_enable"] == ""


SP_DUTY = "PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier) - provisional: duty not included (add HS Code)"


def test_set_prices_row_open_only_on_duty_is_enforced():
    assert moq_sync.status_class(SP_DUTY) == "provisional_duty"
    assert moq_sync.desired_meta("17", SP_DUTY) == {"ff_moq": "17", "ff_moq_status": "provisional_duty", "_wcmmq_enable": "yes",
                                                     "_wcmmq_min_qty": "17", "envision_enquiry_only": ""}


@pytest.mark.parametrize("status", [
    "PROVISIONAL - EU to UK target GBP 250 - cost: FMS EU supplier - provisional: duty not included (add HS Code)",          # not Set Prices
    "PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier) - MOQ minimum not proven"
    " - provisional: duty not included (add HS Code)",                                                                    # another open point
    "PROVISIONAL - EU to UK target GBP 250 - cost: Set Prices (FMS EU supplier) - MOQ minimum not proven",
])
def test_other_provisional_rows_stay_unenforced(status):
    assert moq_sync.status_class(status) == "unknown"
    assert moq_sync.desired_meta("17", status)["_wcmmq_min_qty"] == ""


@pytest.mark.parametrize("raw", ["", "abc", "0", "-5", "1.5", "2.0x"])
def test_ok_status_without_a_whole_moq_never_invents_one(raw):
    want = moq_sync.desired_meta(raw, OK)
    assert want["envision_enquiry_only"] == "yes" and want["ff_moq"] == ""


@pytest.mark.parametrize("raw,moq", [("1", 1), ("105", 105), ("1,000", 1000), ("4985.0", 4985)])
def test_whole_numbers_read(raw, moq):
    assert moq_sync.whole_moq(raw) == moq


def test_join_is_by_sku_not_by_the_tab_id():
    out = moq_sync.plan(tab_values(("AB-12", "10", OK)), [fake_product(5, "ab12"), fake_product(999, "other")])
    assert [u["id"] for u in out["updates"]] == [5]
    assert out["counts"] == {"matched": 1, "unchanged": 0, "no_row": 1, "conflict": 0}


def test_delta_only_second_run_writes_nothing():
    first = moq_sync.plan(tab_values(("A1", "10", OK)), [fake_product(5, "A1")])
    applied = {m["key"]: m["value"] for m in first["updates"][0]["meta_data"]}
    second = moq_sync.plan(tab_values(("A1", "10", OK)), [fake_product(5, "A1", **applied)])
    assert second["updates"] == [] and second["counts"]["unchanged"] == 1


def test_only_changed_keys_are_sent():
    out = moq_sync.plan(tab_values(("A1", "20", OK)), [fake_product(5, "A1", ff_moq="10", ff_moq_status="ok", _wcmmq_enable="yes", _wcmmq_min_qty="10")])
    assert {m["key"] for m in out["updates"][0]["meta_data"]} == {"ff_moq", "_wcmmq_min_qty"}


def test_conflicting_duplicate_sku_is_not_written():
    out = moq_sync.plan(tab_values(("A1", "10", OK), ("a-1", "20", OK)), [fake_product(5, "A1")])
    assert out["updates"] == [] and out["counts"]["conflict"] == 1


def test_product_with_no_row_is_left_alone():
    out = moq_sync.plan(tab_values(("A1", "10", OK)), [fake_product(7, "ZZ", ff_moq="3", _wcmmq_min_qty="3")])
    assert out["updates"] == [] and out["counts"]["no_row"] == 1


@pytest.mark.parametrize("field", ["regular_price", "price", "sale_price", "stock_quantity", "status"])
def test_guard_refuses_any_price_or_stock_field(field):
    with pytest.raises(SystemExit, match="meta only"):
        moq_sync.assert_meta_only({"update": [{"id": 1, "meta_data": [], field: "9"}]})


def test_guard_refuses_a_foreign_meta_key():
    with pytest.raises(SystemExit, match="outside this sync"):
        moq_sync.assert_meta_only({"update": [{"id": 1, "meta_data": [{"key": "_price", "value": "1"}]}]})


SIZE_HEAD = ["SKU", "Minimum Order Quantity", "MOQ Status", "Package: Length (cm)", "Package: Width (cm)", "Package: Height (cm)", "Package: Weight (g)"]
SIZE_WRITE = {"weight": "0.25", "dimensions": {"length": "20", "width": "15.5", "height": "10"}}


def size_tab(*rows):
    return [SIZE_HEAD, *rows]


def test_an_ok_row_writes_the_tab_package_size_in_kg_and_cm():
    out = moq_sync.plan(size_tab(["A1", "10", OK, "20", "15.5", "10", "250"]), [fake_product(5, "A1")])
    update = out["updates"][0]
    assert (update["weight"], update["dimensions"]) == (SIZE_WRITE["weight"], SIZE_WRITE["dimensions"]) and out["size_writes"] == 1
    moq_sync.assert_meta_only({"update": [update]})


def test_size_second_run_writes_nothing():
    meta = moq_sync.desired_meta("10", OK)
    product = {**fake_product(5, "A1", **meta), "weight": "0.250", "dimensions": {"length": "20.00", "width": "15.5", "height": "10"}}
    out = moq_sync.plan(size_tab(["A1", "10", OK, "20", "15.5", "10", "250"]), [product])
    assert out["updates"] == [] and out["size_writes"] == 0 and out["counts"]["unchanged"] == 1


@pytest.mark.parametrize("row", [
    ["A1", "10", OK, "", "15", "10", "250"], ["A1", "10", OK, "20", "0", "10", "250"], ["A1", "10", OK, "20", "15", "10", "-1"],
    ["A1", "10", OK, "20", "15", "10", "n/a"], ["A1", "10", OK, "20", "15", "10", "inf"], ["A1", "10", OK, "20", "15", "10"],
])
def test_a_partial_size_is_never_written(row):
    update = moq_sync.plan(size_tab(row), [fake_product(5, "A1")])["updates"][0]
    assert "weight" not in update and "dimensions" not in update and update["meta_data"]


def test_a_row_that_is_not_ok_gets_no_size():
    update = moq_sync.plan(size_tab(["A1", "", "Needs supplier price", "20", "15", "10", "250"]), [fake_product(5, "A1")])["updates"][0]
    assert "weight" not in update


def test_duplicate_rows_with_different_sizes_keep_the_moq_and_write_no_size():
    out = moq_sync.plan(size_tab(["A1", "10", OK, "20", "15", "10", "250"], ["a-1", "10", OK, "30", "15", "10", "250"]), [fake_product(5, "A1")])
    assert "weight" not in out["updates"][0] and out["updates"][0]["meta_data"] and out["counts"]["conflict"] == 0


def test_a_tab_without_size_columns_still_syncs_the_moq():
    update = moq_sync.plan(tab_values(("A1", "10", OK)), [fake_product(5, "A1")])["updates"][0]
    assert "weight" not in update and update["meta_data"]


def test_guard_refuses_other_dimension_keys():
    with pytest.raises(SystemExit, match="length, width and height"):
        moq_sync.assert_meta_only({"update": [{"id": 1, "meta_data": [], "weight": "1", "dimensions": {"length": "1", "price": "2"}}]})


def test_read_back_catches_a_wrong_or_missing_size():
    sent = [{"id": 5, "meta_data": [], **SIZE_WRITE}]
    assert moq_sync.read_back_failures(sent, [{"id": 5, "meta_data": [], **SIZE_WRITE}]) == []
    assert moq_sync.read_back_failures(sent, [{"id": 5, "meta_data": [], "weight": "0.3", "dimensions": SIZE_WRITE["dimensions"]}]) == [5]
    assert moq_sync.read_back_failures(sent, []) == [5]


TODAY = "2026-11-05"
GOOD_CANARY = {"step": "moq_sync", "mode": "execute", "date": TODAY, "written": 10, "read_back_failures": []}


def test_a_clean_canary_opens_the_full_write():
    assert moq_sync.canary_problems(GOOD_CANARY, TODAY) == []


@pytest.mark.parametrize("field,value", [("step", "x"), ("mode", "dry_run"), ("date", "2026-11-04"), ("written", 9), ("read_back_failures", [5]), ("read_back_failures", None)])
def test_every_canary_defect_blocks_the_full_write(field, value):
    assert moq_sync.canary_problems({**GOOD_CANARY, field: value}, TODAY)


def test_no_canary_blocks_the_full_write():
    assert moq_sync.canary_problems({}, TODAY)


CASE = r"""
wp_set_current_user( get_user_by( 'login', 't2xbuyer' )->ID );
$pid = 0;
foreach ( wc_get_products( array( 'status' => 'publish', 'type' => 'simple', 'limit' => 40, 'stock_status' => 'instock', 'orderby' => 'ID' ) ) as $p ) { if ( (float) $p->get_price() > 0 ) { $pid = $p->get_id(); break; } }
$p = wc_get_product( $pid );
$p->update_meta_data( '_wcmmq_enable', 'yes' ); $p->update_meta_data( '_wcmmq_min_qty', '7' ); $p->update_meta_data( '_wcmmq_max_qty', '0' ); $p->update_meta_data( '_wcmmq_step', '1' ); $p->update_meta_data( 'ff_moq', '7' ); $p->delete_meta_data( 'envision_enquiry_only' ); $p->save();
wc_load_cart(); WC()->cart->empty_cart(); wc_clear_notices();
$below = apply_filters( 'woocommerce_add_to_cart_validation', true, $pid, 3 );
$below_notices = wc_get_notices( 'error' ); wc_clear_notices();
WC()->cart->empty_cart();
$at = apply_filters( 'woocommerce_add_to_cart_validation', true, $pid, 7 ) && WC()->cart->add_to_cart( $pid, 7 );
wc_clear_notices();
// A cart edited to below MOQ after adding must be refused at the checkout check too.
foreach ( WC()->cart->get_cart() as $key => $item ) { WC()->cart->set_quantity( $key, 2, true ); }
do_action( 'woocommerce_check_cart_items' );
$check = wc_get_notices( 'error' );
wc_clear_notices(); WC()->cart->empty_cart();
$p = wc_get_product( $pid );
$before = $p->is_purchasable();
$p->update_meta_data( 'envision_enquiry_only', 'yes' ); $p->save();
$p = wc_get_product( $pid );
$after = $p->is_purchasable();
$cart_blocked = WC()->cart->add_to_cart( $pid, 7 );
foreach ( array( 'envision_enquiry_only', '_wcmmq_enable', '_wcmmq_min_qty', '_wcmmq_max_qty', '_wcmmq_step', 'ff_moq' ) as $k ) { $p->delete_meta_data( $k ); } $p->save();
echo wp_json_encode( array( 'pid' => $pid, 'below' => (bool) $below, 'below_notice' => count( $below_notices ), 'at' => (bool) $at, 'check_notice' => count( $check ), 'purchasable_before' => $before, 'purchasable_after' => $after, 'enquiry_add' => (bool) $cart_blocked ) ), "\n";
"""


def test_clone_enforces_moq_server_side_and_enquiry_only():
    clone_install_mu(GUARD)
    out = clone_php(CASE)
    assert out["pid"] > 0
    assert out["below"] is False and out["below_notice"] >= 1, out
    assert out["at"] is True and out["check_notice"] >= 1, out
    # Founder 2026-11-06: a quote is available on every product, and any priced product can be bought.
    assert out["purchasable_before"] is True and out["purchasable_after"] is True and out["enquiry_add"], out


# --- founder 2026-11-13 "use your built in MOQ logic for making MOQ": Set Prices' proven MOQ wins over MOQ.gs -------------------

def test_a_set_prices_product_takes_its_proven_moq_not_the_tab_moq():
    out = moq_sync.plan(tab_values(("C-EXV55", "17", OK), ("OTHER", "9", OK)),
                        [fake_product(71185, "C-EXV55", ff_moq="17", ff_moq_status="ok", _wcmmq_enable="yes", _wcmmq_min_qty="17"),
                         fake_product(5, "OTHER")], {71185: 20})
    by_id = {u["id"]: {m["key"]: m["value"] for m in u["meta_data"]} for u in out["updates"]}
    assert by_id[71185] == {"ff_moq": "20", "_wcmmq_min_qty": "20"}   # status already "ok": duty priced at zero (founder 2026-11-14)
    assert by_id[5]["_wcmmq_min_qty"] == "9"                     # not priced by Set Prices: the tab still decides
    assert out["counts"]["set_prices"] == 1


def test_a_set_prices_product_needs_no_tab_row_and_is_purchasable():
    out = moq_sync.plan(tab_values(), [fake_product(8, "NEW", envision_enquiry_only="yes")], {8: 12})
    meta = {m["key"]: m["value"] for m in out["updates"][0]["meta_data"]}
    assert meta == {"ff_moq": "12", "ff_moq_status": "ok", "_wcmmq_enable": "yes", "_wcmmq_min_qty": "12",
                    "envision_enquiry_only": ""}


def test_set_prices_moqs_keeps_the_last_proven_moq_and_drops_held_products():
    receipts = [
        ("20261112T203000Z", {"rows": [{"store_id": 1, "sku": "A", "verdict": "price", "moq": 20},
                                       {"store_id": 2, "sku": "B", "verdict": "price", "moq": 8}]}),
        ("20261113T054300Z", {"rows": [{"store_id": 1, "sku": "A", "verdict": "price", "moq": None},   # check reprice: no MOQ
                                       {"store_id": 2, "sku": "B", "verdict": "hold", "moq": None}]}),
    ]
    assert moq_sync.set_prices_moqs(receipts) == {1: 20}


def test_a_set_prices_override_still_syncs_the_tab_package_size():
    """Codex PR 249 R1 P2: the MOQ override and the tab's package size land in the same update."""
    out = moq_sync.plan(size_tab(["A1", "17", OK, "20", "15.5", "10", "250"]), [fake_product(5, "A1")], {5: 20})
    update = out["updates"][0]
    assert {m["key"]: m["value"] for m in update["meta_data"]}["_wcmmq_min_qty"] == "20"
    assert (update["weight"], update["dimensions"]) == (SIZE_WRITE["weight"], SIZE_WRITE["dimensions"]) and out["size_writes"] == 1
    synced = fake_product(5, "A1", **moq_sync.set_prices_meta(20))
    out = moq_sync.plan(size_tab(["A1", "17", OK, "20", "15.5", "10", "250"]), [synced], {5: 20})
    assert out["updates"][0]["weight"] == SIZE_WRITE["weight"] and not out["updates"][0]["meta_data"]   # size only
