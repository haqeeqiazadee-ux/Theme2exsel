"""Destination commerce contract skeleton (strategy v2 §3.2, card
NL-LOC-REGION-DRIFT-20260925).

amazon-b2b is the authority for price, VAT, shipping and price presentation
per destination; the storefront renders. These tests pin the wire schema, the
invariants the contract lists, half-up rounding, the fail-closed envelope
semantics, and the founder D3 presentation table's agreement with the region
contract.
"""

from __future__ import annotations

import copy
import json
import random
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts" / "oneshot"))
import check_destination_commerce_contract as dc  # noqa: E402

CONTRACT = dc.load_contract()
REGION = json.loads((REPO / "config" / "exsel_region_contract.json").read_text(encoding="utf-8"))
GOLDEN = json.loads((REPO / "tests" / "fixtures" / "destination_commerce_golden.json").read_text(encoding="utf-8"))
CASES = {case["id"]: case for case in GOLDEN["cases"]}

# Strategy v2 §3.2 per-offer list, verbatim, plus the money meta (currency,
# exponent) the §3.2 Money rule requires and the presentation effective date
# the list names alongside presentation_rule_id.
S32_FIELDS = [
    "sku", "gtin14", "destination_country", "item_net", "item_vat", "item_gross",
    "shipping_net", "shipping_vat", "shipping_gross", "total_net", "total_vat",
    "total_gross", "vat_jurisdiction", "vat_rate_bp", "vat_rate_evidence",
    "place_of_supply_rule", "seller_vat_id", "ship_from_country",
    "b2b_validation_state", "reverse_charge", "price_presentation",
    "presentation_rule_id", "fx_rate_source", "fx_rate_timestamp",
    "shipping_promise", "cache_ttl_s", "audit_receipt_id",
]


def _envelope(case_id: str) -> dict:
    return copy.deepcopy(CASES[case_id]["envelope"])


def _golden_offer(sku: str = "EXS-0001") -> dict:
    for offer in CASES["golden_eight_destinations"]["envelope"]["offers"]:
        if offer["sku"] == sku:
            return copy.deepcopy(offer)
    raise KeyError(sku)


# ---------------------------------------------------------------------------
# The contract document itself.
# ---------------------------------------------------------------------------


def test_contract_is_schema_1_0_and_well_formed():
    assert CONTRACT["schema_version"] == "1.0"
    assert dc.contract_problems(CONTRACT, REGION) == []


def test_offer_fields_are_exactly_section_3_2_plus_the_money_meta():
    assert set(CONTRACT["offer_fields"]) == set(S32_FIELDS) | {"currency", "exponent", "presentation_effective_date"}
    for field in CONTRACT["offer_fields"]:
        assert field in CONTRACT["offer_field_notes"] or field in S32_FIELDS, field


def test_envelope_and_money_rules_match_section_3_2():
    assert CONTRACT["envelope"]["fields"] == ["schema_version", "status", "errors", "generated_at", "offers"]
    assert CONTRACT["envelope"]["status_values"] == ["ok", "partial", "error"]
    assert CONTRACT["money"]["representation"] == "integer units at the configured currency exponent; HUF uses whole forints internally"
    assert CONTRACT["money"]["currencies"]["EUR"] == 2
    assert CONTRACT["money"]["storefront_rounds"] is False
    assert CONTRACT["money"]["storefront_converts"] is False
    assert CONTRACT["fx_stale_after_hours"] == 72
    assert CONTRACT["authority"]["price_vat_shipping"] == "amazon-b2b"


def test_contract_admits_every_configured_currency_exponent():
    registry = json.loads((REPO / "roadmap/phase2/amazon_own/theme2exsel/docs/locale-registry.json").read_text(encoding="utf-8"))
    locale_currencies = {row["currency"] for row in registry.values()}
    assert CONTRACT["money"]["currencies"].keys() == locale_currencies | {"USD"}
    assert CONTRACT["money"]["currencies"]["HUF"] == 0
    assert all(exponent == 2 for code, exponent in CONTRACT["money"]["currencies"].items() if code != "HUF")
    assert REGION["currencies"]["HUF"]["exponent"] == 0


def test_invariants_are_a_machine_readable_list():
    ids = [inv["id"] for inv in CONTRACT["invariants"]]
    assert ids == dc.EXPECTED_INVARIANTS
    assert all(isinstance(inv["rule"], str) and inv["rule"] for inv in CONTRACT["invariants"])


def test_presentation_table_is_the_founder_ruling_and_agrees_with_the_region_contract():
    table = CONTRACT["presentation_rule"]["table"]
    assert table == {"GB": "net_plus_vat", "NL": "net_plus_vat", "US": "us_tax_breakdown", "*": "all_inclusive"}
    assert table == REGION["presentation_policy"]["price_presentation"]
    assert CONTRACT["presentation_rule"]["rule_id"] == REGION["presentation_policy"]["rule_id"]
    drifted = copy.deepcopy(REGION)
    drifted["presentation_policy"]["price_presentation"]["US"] = "all_inclusive"
    assert "presentation_table!=region_contract" in dc.contract_problems(CONTRACT, drifted)


# ---------------------------------------------------------------------------
# Golden cases (NL/GB/DE/FR/BE/AT/IE/US, reverse charge, pending B2B,
# stale FX, missing offer, envelope error) through the CLI gate.
# ---------------------------------------------------------------------------


def test_the_cli_gate_passes_on_the_golden_fixture(capsys):
    assert dc.main([]) == 0
    out = capsys.readouterr().out.strip()
    assert out.count("\n") == 0 and out.startswith("DESTINATION-COMMERCE-CONTRACT OK")


@pytest.mark.parametrize("case_id", sorted(CASES))
def test_every_golden_case_meets_its_expectation(case_id):
    case = CASES[case_id]
    assert sorted(dc.envelope_violations(case["envelope"], CONTRACT)) == sorted(case["expect"]["violations"])
    if "render" in case["expect"]:
        assert dc.render_decision(case["envelope"]) == case["expect"]["render"]


def test_the_golden_set_covers_the_required_destinations_and_modes():
    offers = CASES["golden_eight_destinations"]["envelope"]["offers"]
    by_dest = {o["destination_country"]: o["price_presentation"] for o in offers}
    assert by_dest == {
        "NL": "net_plus_vat", "GB": "net_plus_vat", "US": "us_tax_breakdown",
        "DE": "all_inclusive", "FR": "all_inclusive", "BE": "all_inclusive",
        "AT": "all_inclusive", "IE": "all_inclusive",
    }


def test_hand_computed_half_up_spot_checks():
    nl = _golden_offer("EXS-0001")
    assert (nl["item_net"], nl["vat_rate_bp"], nl["item_vat"]) == (1250, 2100, 263)  # 262.5 -> 263
    assert dc.round_half_up_bp(1250, 2100) == 263
    assert dc.round_half_up_bp(2345, 1900) == 446  # 445.55
    assert dc.round_half_up_bp(999, 2000) == 200  # 199.8
    assert dc.round_half_up_bp(5, 1000) == 1  # 0.5 -> 1, never banker's 0
    assert dc.round_half_up_bp(15, 1000) == 2  # 1.5 -> 2
    assert dc.round_half_up_bp(25, 1000) == 3  # 2.5 -> 3 (banker's would give 2)
    with pytest.raises(ValueError):
        dc.round_half_up_bp(-1, 2100)


def test_bankers_rounding_is_rejected():
    assert dc.envelope_violations(_envelope("negative_bankers_rounding"), CONTRACT) == {"INV-04"}


# ---------------------------------------------------------------------------
# Fail-closed semantics.
# ---------------------------------------------------------------------------


def test_stale_fx_reported_as_ok_is_a_violation_and_error_fails_closed():
    assert dc.envelope_violations(_envelope("negative_stale_fx_reported_ok"), CONTRACT) == {"INV-07"}
    env = _envelope("stale_fx_fails_closed")
    assert dc.envelope_violations(env, CONTRACT) == set()
    assert set(dc.render_decision(env).values()) == {"price_on_enquiry"}


def test_fx_exactly_at_72_hours_is_still_fresh_and_one_second_more_is_stale():
    env = _envelope("golden_eight_destinations")
    env["offers"] = [_golden_offer("EXS-0003")]
    env["offers"][0]["fx_rate_timestamp"] = "2026-09-22T10:00:00Z"
    assert dc.envelope_violations(env, CONTRACT) == set()
    env["offers"][0]["fx_rate_timestamp"] = "2026-09-22T09:59:59Z"
    assert dc.envelope_violations(env, CONTRACT) == {"INV-07"}


def test_identity_fx_is_never_stale():
    env = _envelope("golden_eight_destinations")
    gb = _golden_offer("EXS-0002")
    gb["fx_rate_timestamp"] = "2020-01-01T00:00:00Z"
    env["offers"] = [gb]
    assert dc.envelope_violations(env, CONTRACT) == set()


def test_envelope_error_renders_no_price_for_any_offer():
    env = _envelope("envelope_error_fails_closed_for_every_offer")
    assert dc.render_decision(env) == {"EXS-0001": "price_on_enquiry"}


def test_missing_offer_is_price_on_enquiry_and_may_not_also_be_offered():
    env = _envelope("missing_offer_renders_price_on_enquiry")
    assert dc.render_decision(env)["EXS-0099"] == "price_on_enquiry"
    ghost = copy.deepcopy(env["offers"][0])
    ghost["sku"] = "EXS-0099"
    env["offers"].append(ghost)
    assert "INV-10" in dc.envelope_violations(env, CONTRACT)


@pytest.mark.parametrize(
    "status,errors",
    [
        ("ok", [{"code": "upstream_unavailable", "message": "x"}]),
        ("partial", []),
        ("error", []),
        ("partial", [{"code": "upstream_unavailable", "message": "no sku"}]),
    ],
)
def test_status_and_errors_must_agree(status, errors):
    env = _envelope("golden_eight_destinations")
    env["status"], env["errors"] = status, errors
    assert "INV-10" in dc.envelope_violations(env, CONTRACT)


def test_duplicate_sku_destination_is_rejected():
    env = _envelope("golden_eight_destinations")
    env["offers"].append(copy.deepcopy(env["offers"][0]))
    assert "INV-10" in dc.envelope_violations(env, CONTRACT)


# ---------------------------------------------------------------------------
# Offer invariants, one mutation each.
# ---------------------------------------------------------------------------


def _violations_after(mutate) -> set[str]:
    offer = _golden_offer("EXS-0001")
    mutate(offer)
    env = _envelope("golden_eight_destinations")
    env["offers"] = [offer]
    return dc.envelope_violations(env, CONTRACT)


@pytest.mark.parametrize(
    "mutation,expected",
    [
        (lambda o: o.update(item_gross=o["item_gross"] + 1), "INV-01"),
        (lambda o: o.update(shipping_gross=o["shipping_gross"] + 1), "INV-02"),
        (lambda o: o.update(total_net=o["total_net"] + 1), "INV-03"),
        (lambda o: o.update(item_vat=o["item_vat"] - 1, item_gross=o["item_gross"] - 1,
                            total_vat=o["total_vat"] - 1, total_gross=o["total_gross"] - 1), "INV-04"),
        (lambda o: o.update(reverse_charge=True), "INV-05"),
        (lambda o: o.update(shipping_vat=0, shipping_gross=o["shipping_net"],
                            total_vat=o["item_vat"], total_gross=o["item_gross"] + o["shipping_net"]), "INV-06"),
        (lambda o: o.update(item_net=12.5), "INV-08"),
        (lambda o: o.update(item_net=-1), "INV-08"),
        (lambda o: o.update(exponent=0), "INV-08"),
        (lambda o: o.update(currency="HUF"), "INV-08"),
        (lambda o: o.update(price_presentation="all_inclusive"), "INV-09"),
        (lambda o: o.update(presentation_rule_id="UNRECOGNIZED"), "INV-09"),
        (lambda o: o.update(presentation_effective_date="1999-01-01"), "INV-09"),
        (lambda o: o.update(gtin14="08712345000010"), "INV-13"),
        (lambda o: o.update(shipping_promise="ship.guaranteed_next_day"), "INV-13"),
        (lambda o: o.update(shipping_promise="Arrives tomorrow"), "INV-13"),
        (lambda o: o.update(cache_ttl_s=0), "INV-13"),
        (lambda o: o.pop("audit_receipt_id"), "INV-13"),
        (lambda o: o.update(extra_field="x"), "INV-13"),
        (lambda o: o.update(b2b_validation_state="maybe"), "INV-13"),
        (lambda o: o.update(fx_rate_timestamp="2026-09-25T06:00:00"), "INV-13"),
    ],
)
def test_each_offer_invariant_catches_its_mutation(mutation, expected):
    assert expected in _violations_after(mutation)


def test_reverse_charge_requires_approved_b2b_and_zero_vat():
    reverse = copy.deepcopy(CASES["reverse_charge_de_b2b_approved"]["envelope"])
    assert dc.envelope_violations(reverse, CONTRACT) == set()
    offer = reverse["offers"][0]
    assert offer["total_vat"] == 0 and offer["total_gross"] == offer["total_net"]
    offer["b2b_validation_state"] = "pending"
    assert {"INV-05", "INV-12"} <= dc.envelope_violations(reverse, CONTRACT)


def test_presentation_rule_identity_fails_closed_codex_a_high_001():
    """Codex A-HIGH-001: the validator must fail closed on the whole
    allowlisted (presentation_rule_id, presentation_effective_date, table)
    tuple, not just check price_presentation when it happens to recognize
    the rule id. An unknown id or a wrong/stale effective_date must be
    rejected even if price_presentation looks superficially plausible, and
    a destination's price_presentation may not contradict its allowlisted
    value even when the rule id/date are correct."""
    for case_id in (
        "negative_presentation_unknown_rule_id",
        "negative_presentation_wrong_effective_date",
        "negative_presentation_nl_claims_all_inclusive",
        "negative_presentation_de_claims_net_plus_vat",
    ):
        env = _envelope(case_id)
        assert dc.envelope_violations(env, CONTRACT) == {"INV-09"}, case_id


def test_pending_b2b_charges_vat():
    env = copy.deepcopy(CASES["pending_b2b_be_charges_origin_vat"]["envelope"])
    offer = env["offers"][0]
    assert offer["b2b_validation_state"] == "pending"
    assert offer["reverse_charge"] is False and offer["item_vat"] > 0


# ---------------------------------------------------------------------------
# Invariant fuzz: 1,000 random line values (strategy §3.2 contract tests).
# ---------------------------------------------------------------------------


def test_invariant_fuzz_over_1000_random_lines():
    rng = random.Random(20260925)
    template = _golden_offer("EXS-0001")
    for _ in range(1000):
        net = rng.randint(0, 10_000_000)
        ship = rng.randint(0, 50_000)
        bp = rng.randint(0, 10000)
        iv, sv = dc.round_half_up_bp(net, bp), dc.round_half_up_bp(ship, bp)
        offer = dict(template, item_net=net, shipping_net=ship, vat_rate_bp=bp, item_vat=iv,
                     item_gross=net + iv, shipping_vat=sv, shipping_gross=ship + sv,
                     total_net=net + ship, total_vat=iv + sv, total_gross=net + iv + ship + sv)
        assert dc.offer_violations(offer, CONTRACT) == set(), (net, ship, bp)
        # Exact decimal reference: half-up of net*bp/10000.
        exact = net * bp
        assert iv == exact // 10000 + (1 if exact % 10000 >= 5000 else 0)
        if iv > 0:
            off_by_one = dict(offer, item_vat=iv - 1, item_gross=net + iv - 1,
                              total_vat=iv - 1 + sv, total_gross=net + iv - 1 + ship + sv)
            assert "INV-04" in dc.offer_violations(off_by_one, CONTRACT)


def test_the_cli_gate_fails_on_a_broken_payload(tmp_path, capsys):
    payload = copy.deepcopy(GOLDEN)
    payload["cases"][0]["envelope"]["offers"][0]["item_gross"] += 1
    target = tmp_path / "broken.json"
    target.write_text(json.dumps(payload), encoding="utf-8")
    assert dc.main(["--payload", str(target)]) == 1
    out = capsys.readouterr().out
    assert "FAIL" in out and "golden_eight_destinations" in out
