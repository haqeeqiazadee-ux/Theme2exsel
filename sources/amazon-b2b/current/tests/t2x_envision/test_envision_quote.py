"""Envision_Quote.gs under Node with the real DHL_Shipping.gs loaded. Only Apps Script services and the DHL HTTP leg are stubbed."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SHEET = REPO / "scripts" / "dhl_sheet"
NODE_CASES = r"""
const vm = require('vm'), fs = require('fs'), crypto = require('crypto');
const props = {};
global.PropertiesService = { getScriptProperties: () => ({ getProperty: k => props[k] || null }), getUserProperties: () => ({ getProperty: () => null }) };
const seen = {};
global.CacheService = { getScriptCache: () => ({ get: k => seen[k] || null, put: (k, v) => { seen[k] = v; } }) };
global.ContentService = { MimeType: { JSON: 'json' }, createTextOutput: t => ({ text: t, setMimeType() { return this; } }) };
global.Utilities = { computeHmacSha256Signature: (t, s) => Array.from(crypto.createHmac('sha256', s).update(t).digest()).map(b => b > 127 ? b - 256 : b) };
global.console = console;
for (const f of process.argv.slice(1)) vm.runInThisContext(fs.readFileSync(f, 'utf8'), { filename: f });
const settings = { originCountryCode: 'NL', destinationCountryCode: 'GB', destinationPostalCode: 'IP33 3YB', defaultPackageType: '', fallbackDimensionsCm: '', currencyCode: 'GBP' };
const jobs = [];
let answer = { total: 41.5, productName: 'EXPRESS WORLDWIDE', duties: 98765.43, importVat: 98765.43, freight: 98765.43 };
global.dhlGetSettings_ = () => settings;
global.dhlGetCredentials_ = () => ({ user: 'x' });
global.dhlCachedQuote_ = (job) => { jobs.push(job); return answer; };
const sign = (secret, t, body) => 't=' + t + ',v1=' + crypto.createHmac('sha256', secret).update(t + '.' + body).digest('hex');
const now = () => Math.floor(Date.now() / 1000);
const out = {};
// Same job as the sheet's own DHL_QUOTE for the same input, apart from the line's labels.
DHL_QUOTE(2.5, '30 x 20 x 10', 120, 'GB', 'IP33 3YB', '8471.30');
const sheetJob = jobs.pop();
const line = { id: 7, qty: 1, kg: 2.5, cm: [30, 20, 10], value: 120, hs: '8471.30' };
const siteJob = envQuoteBuildJob_(line, { country: 'GB', postcode: 'IP33 3YB' }, settings);
out.job_diff = Object.keys({ ...sheetJob, ...siteJob }).filter(k => JSON.stringify(sheetJob[k]) !== JSON.stringify(siteJob[k]));
out.qty_carried = envQuoteBuildJob_({ ...line, qty: 8 }, { country: 'GB' }, settings).quantity;
out.no_weight = envQuoteBuildJob_({ ...line, kg: 0 }, { country: 'GB' }, settings);
// Signature controls.
const H = envQuoteHmacHex_;
out.sig_good = envQuoteSignatureOk_(sign('s', now(), 'b'), 'b', 's', now(), H);
out.sig_wrong_secret = envQuoteSignatureOk_(sign('x', now(), 'b'), 'b', 's', now(), H);
out.sig_other_body = envQuoteSignatureOk_(sign('s', now(), 'b'), 'c', 's', now(), H);
out.sig_old = envQuoteSignatureOk_(sign('s', now() - 1000, 'b'), 'b', 's', now(), H);
out.sig_no_secret = envQuoteSignatureOk_(sign('s', now(), 'b'), 'b', null, now(), H);
out.sig_garbage = envQuoteSignatureOk_('nope', 'b', 's', now(), H);
// The web entry: answers only the allowed fields.
props.ENVISION_QUOTE_SECRET = 's';
const post = (secret, nonce, lines) => {
  const body = JSON.stringify({ country: 'GB', postcode: 'IP33 3YB', lines, nonce });
  return JSON.parse(doPost({ postData: { contents: JSON.stringify({ signature: sign(secret, now(), body), body }) } }).text);
};
out.post_good = post('s', 'n1', [line, { ...line, id: 8, qty: 2 }]);
out.post_replay = post('s', 'n1', [line]);
out.post_bad_sig = post('x', 'n2', [line]);
out.post_no_nonce = post('s', '', [line]);
out.post_too_many = post('s', 'n3', Array(41).fill(line));
answer = { total: null, status: 'RATE ERROR' };
out.post_engine_fail = post('s', 'n4', [line]);
answer = { total: 0 };
out.post_zero = post('s', 'n5', [line]);
out.post_broken = JSON.parse(doPost({ postData: { contents: 'not json' } }).text);
// The live DHL Settings answer in EUR and the store is GBP.
answer = { total: 41.5, productName: 'EXPRESS WORLDWIDE' };
settings.currencyCode = 'EUR';
settings.moqFxEurToGbp = '0.83321';
out.fx_good = post('s', 'n6', [line]);
out.fx_two_lines = post('s', 'n7', [line, { ...line, id: 8 }]);
settings.moqFxEurToGbp = '';
out.fx_missing = post('s', 'n8', [line]);
settings.moqFxEurToGbp = '#N/A';
out.fx_error = post('s', 'n9', [line]);
settings.moqFxEurToGbp = '83.321';
out.fx_implausible = post('s', 'n10', [line]);
settings.moqFxEurToGbp = '0.83321';
settings.currencyCode = 'USD';
out.fx_other_currency = post('s', 'n11', [line]);
// One order is one shipment: one engine call, on the order's totals, packed by the real carton code.
settings.currencyCode = 'GBP';
settings.cartonMaxKg = 25; settings.cartonMaxLitres = 96; settings.cartonFillFactor = 1.15; settings.cartonTareKg = 0.5;
answer = { total: 40, productName: 'ECONOMY SELECT' };
jobs.length = 0;
const a = { id: 1, qty: 2, kg: 0.9, cm: [38.5, 12.5, 10.9], value: 52.04, hs: '84433' };
const b = { id: 2, qty: 3, kg: 0.74, cm: [36.6, 11.2, 9.7], value: 34.15, hs: '' };
out.one_call = post('s', 'n20', [a, b]);
const consolidated = jobs.slice();
out.one_call_jobs = consolidated.length;
const pk = dhlBuildPackages_(consolidated[0], settings);
out.packed_kg = pk.reduce((s, c) => s + c.weight, 0);
out.packed_pieces = pk.length;
out.longest_kept = Math.max(...pk.map(c => c.dimensions.length));
out.goods_kg = 0.9 * 2 + 0.74 * 3;
out.job_value = consolidated[0].unitValue * consolidated[0].quantity;
out.goods_value = 52.04 * 2 + 34.15 * 3;
out.mixed_hs = consolidated[0].hsCode;
jobs.length = 0;
post('s', 'n24', [{ ...a, hs: '8443.32' }, { ...b, hs: '84433 2' }]);
out.same_hs = jobs[0].hsCode;
jobs.length = 0;
out.single_line = post('s', 'n21', [a]);
out.single_job = { kg: jobs[0].weight, qty: jobs[0].quantity, length: jobs[0].dims.length, preset: jobs[0].presetPackages === undefined };
out.no_size = post('s', 'n22', [a, { ...b, cm: [0, 0, 0] }]);
const heavy = [];
for (let i = 0; i < 3; i++) heavy.push({ id: i, qty: 10, kg: 2, cm: [40, 30, 20], value: 10, hs: '' });
jobs.length = 0;
post('s', 'n23', heavy);
const heavyPack = dhlBuildPackages_(jobs[0], settings);
out.heavy_pieces = heavyPack.length;
out.heavy_max_carton_kg = Math.max(...heavyPack.map(c => c.weight));
out.key_differs = dhlCacheKey_(jobs[0], settings) !== dhlCacheKey_({ ...jobs[0], presetPackages: [{ weight: 1, dimensions: { length: 1, width: 1, height: 1 } }] }, settings);
out.too_many = post('s', 'n25', [{ id: 1, qty: 500, kg: 20, cm: [60, 40, 40], value: 10, hs: '' }, { id: 2, qty: 500, kg: 20, cm: [60, 40, 40], value: 10, hs: '' }]);
// Codex EU punch list #15: a rate in another currency is never read as ours, nor compared with ours.
out.pick_other_currency = dhlPickPrice_([{ currencyType: 'BILLC', priceCurrency: 'GBP', price: 100 }], 'EUR');
out.pick_exact = dhlPickPrice_([{ currencyType: 'PULCL', priceCurrency: 'GBP', price: 100 }, { currencyType: 'BILLC', priceCurrency: 'EUR', price: 116 }], 'EUR').price;
out.select_same_currency = dhlSelectProduct_([
  { productCode: 'G', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'GBP', price: 90 }] },
  { productCode: 'E', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 100 }] }
], { currencyCode: 'EUR' }).productCode;
out.landed_other_currency = dhlReadLandedCost_({ totalPrice: [{ priceCurrency: 'GBP', price: 300 }],
  detailedPriceBreakdown: [{ priceCurrency: 'GBP', breakdown: [{ typeCode: 'DUTY', price: 10 }] }] }, 'EUR');
const eurSettings = { ...settings, currencyCode: 'EUR', moqFxEurToGbp: 0.86 };
out.declared_eur = envQuoteBuildJob_({ ...line, value: 86 }, { country: 'GB', postcode: 'IP33 3YB' }, eurSettings).unitValue;
out.declared_no_fx = envQuoteBuildJob_({ ...line, value: 86 }, { country: 'GB', postcode: 'IP33 3YB' }, { ...eurSettings, moqFxEurToGbp: '' });
out.declared_gbp = envQuoteBuildJob_({ ...line, value: 86 }, { country: 'GB', postcode: 'IP33 3YB' }, settings).unitValue;
// B9 (2 Dec 2026): the store names the service it ships, and says when DHL insurance applies.
const svcProducts = [
  { productName: 'ECONOMY SELECT', productCode: 'H', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 29.96 }] },
  { productName: 'EXPRESS WORLDWIDE', productCode: 'P', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 38.58 }] },
  { productName: 'EXPRESS 12:00', productCode: 'T', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 46.08 }] },
  { productName: 'EXPRESS EASY', productCode: 'N', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 50.5 }] }
];
const eurS = { ...settings, currencyCode: 'EUR' };
out.svc_default = dhlSelectProduct_(svcProducts, eurS).productName;
out.svc_economy = dhlSelectProduct_(svcProducts, eurS, 'economy').productName;
out.svc_express = dhlSelectProduct_(svcProducts, eurS, 'express1200').productName;
out.svc_unknown_key = dhlSelectProduct_(svcProducts, eurS, 'overnight');
out.svc_missing = dhlSelectProduct_(svcProducts.filter(p => p.productName !== 'EXPRESS 12:00'), eurS, 'express1200');
out.svc_unpriced_is_skipped = dhlSelectProduct_([{ productName: 'EXPRESS 12:00', totalPrice: [{ currencyType: 'BILLC', priceCurrency: 'EUR', price: 0 }] }], eurS, 'express1200');
const baseReq = { country: 'GB', postcode: 'IP33 3YB' };
const j0 = envQuoteBuildJob_(line, baseReq, settings);
const j1 = envQuoteBuildJob_(line, { ...baseReq, service: 'express1200', insured: true }, settings);
out.job_default = [j0.serviceKey, j0.insured];
out.job_express_insured = [j1.serviceKey, j1.insured];
out.job_bad_service = envQuoteBuildJob_(line, { ...baseReq, service: 'overnight' }, settings);
out.job_insured_must_be_true = envQuoteBuildJob_(line, { ...baseReq, insured: 'yes' }, settings).insured;
const k0 = dhlCacheKey_(j0, settings), k1 = dhlCacheKey_({ ...j0, serviceKey: 'express1200' }, settings), k2 = dhlCacheKey_({ ...j0, insured: true }, settings);
out.cache_keys_differ = [k0 !== k1, k0 !== k2, k1 !== k2];
const lc = (job) => dhlBuildLandedCostPayload_({ ...j0, ...job, hsCode: '8517620000', madeIn: 'CN', unitValue: 50 }, { ...settings, isInsuranceRequested: 'false' }, { user: 'x', account: 'a' }, 'H', 20).isInsuranceRequested;
out.landed_insurance = [lc({}), lc({ insured: true })];
global.dhlPlannedShippingDateTime_ = () => '2026-12-03T10:00:00GMT+00:00';   // the real one reads the sheet
const ratesPayload = (job) => dhlBuildRatesPayload_({ ...j0, unitValue: 500, quantity: 2, ...job }, { ...settings, currencyCode: 'EUR', preferredProductCode: '' }, { user: 'x', account: 'a' });
out.rates_vas = [ratesPayload({}).valueAddedServices === undefined, ratesPayload({ insured: true }).valueAddedServices,
                 ratesPayload({ insured: true, unitValue: null }).valueAddedServices === undefined];
const insProduct = (rows) => ({ productName: 'ECONOMY SELECT', detailedPriceBreakdown: rows });
out.read_insurance = [
  dhlReadInsurance_(insProduct([{ priceCurrency: 'EUR', breakdown: [{ name: 'ECONOMY SELECT', price: 30 }, { name: 'SHIPMENT INSURANCE', price: 11 }] }]), 'EUR'),
  dhlReadInsurance_(insProduct([{ priceCurrency: 'GBP', breakdown: [{ name: 'SHIPMENT INSURANCE', price: 9 }] }]), 'EUR'),
  dhlReadInsurance_(insProduct([{ priceCurrency: 'EUR', breakdown: [{ name: 'FUEL SURCHARGE', price: 4 }] }]), 'EUR'),
  dhlReadInsurance_({ productName: 'x' }, 'EUR')];
jobs.length = 0;
const svcBody = JSON.stringify({ country: 'GB', postcode: 'IP33 3YB', lines: [line, { ...line, id: 8, qty: 2 }], nonce: 'n95', service: 'express1200', insured: true });
const svcRes = JSON.parse(doPost({ postData: { contents: JSON.stringify({ signature: sign('s', now(), svcBody), body: svcBody }) } }).text);
out.post_service = { ok: svcRes.ok, job: [jobs[0].serviceKey, jobs[0].insured] };
// insurance price: only on an insured request, in GBP, null when DHL returned none
const insAnswer = (insured, insurance) => envQuoteTotal_({ ...baseReq, lines: [line], insured }, settings, {}, () => ({ total: 41.5, productName: 'ECONOMY SELECT', insurance }));
out.ins_asked_priced = insAnswer(true, 12.34);
out.ins_asked_none = insAnswer(true, null);
out.ins_not_asked = insAnswer(false, 12.34);
const lcRead = (name, typeCode) => dhlReadLandedCost_({ totalPrice: [{ priceCurrency: 'GBP', price: 100 }], detailedPriceBreakdown: [{ priceCurrency: 'GBP', breakdown: [
  { name: 'SCUSV', price: 60 }, { name: 'MFCHG', price: 30 }, { name: name, typeCode: typeCode, price: 10 }] }] }, 'GBP').insurance;
out.lc_insurance = [lcRead('INSURANCE', 'FEE'), lcRead('Shipment Insurance', undefined), lcRead('STSCH', undefined)];
// UPI M15: a line's internal product_key never reaches the DHL job, single or consolidated.
const keyed = { ...line, product_key: '424242' };
out.key_single_job = JSON.stringify(envQuoteBuildJob_(keyed, { country: 'GB', postcode: 'IP33 3YB' }, settings));
out.key_order_job = JSON.stringify(envQuoteConsolidate_([keyed, { ...keyed, id: 8, product_key: '434343' }], { country: 'GB', postcode: 'IP33 3YB' }, settings));
jobs.length = 0;
props.ENVISION_QUOTE_SECRET = 's';
out.key_post = post('s', 'n90', [keyed]);
out.key_post_job = JSON.stringify(jobs);
process.stdout.write(JSON.stringify(out));
"""


def run_quote_harness() -> dict:
    done = subprocess.run(["node", "-e", NODE_CASES, str(SHEET / "DHL_Shipping.gs"), str(SHEET / "Envision_Quote.gs")], capture_output=True, stdin=subprocess.DEVNULL)
    assert done.returncode == 0, done.stderr.decode("utf-8", "replace")[-800:]
    return json.loads(done.stdout)


RESULT = None


def out() -> dict:
    global RESULT
    if RESULT is None:
        RESULT = run_quote_harness()
    return RESULT


def test_the_site_job_is_the_sheet_job_for_the_same_input():
    assert set(out()["job_diff"]) <= {"partNumber", "productName", "serviceKey", "insured"}   # B9: the store names a service; the sheet never does


def test_quantity_reaches_the_engine_and_a_missing_weight_gives_no_job():
    assert out()["qty_carried"] == 8 and out()["no_weight"] is None


def test_signature_rejects_every_bad_case():
    data = out()
    assert data["sig_good"] is True
    for key in ("sig_wrong_secret", "sig_other_body", "sig_old", "sig_no_secret", "sig_garbage"):
        assert data[key] is False, key


def test_answer_holds_only_price_currency_service():
    good = out()["post_good"]
    assert good == {"ok": True, "total": 41.5, "currency": "GBP", "service": "EXPRESS WORLDWIDE"}
    assert "98765.43" not in json.dumps(out())


def test_every_refusal_looks_the_same():
    data = out()
    for key in ("post_replay", "post_bad_sig", "post_no_nonce", "post_too_many", "post_engine_fail", "post_zero", "post_broken"):
        assert data[key] == {"ok": False}, key


def test_a_eur_engine_answer_reaches_the_site_in_gbp():
    data = out()
    assert data["fx_good"] == {"ok": True, "total": 34.58, "currency": "GBP", "service": "EXPRESS WORLDWIDE"}
    assert data["fx_two_lines"]["total"] == 34.58, "one order is one shipment"


def test_no_usable_rate_means_by_quote_not_a_guessed_price():
    data = out()
    for key in ("fx_missing", "fx_error", "fx_implausible", "fx_other_currency"):
        assert data[key] == {"ok": False}, key


def test_one_order_is_one_shipment_on_its_totals():
    r = out()
    assert r["one_call_jobs"] == 1 and r["one_call"]["total"] == 40.0
    assert abs(r["job_value"] - r["goods_value"]) < 0.05
    # The carton weight is the goods plus packing, never less than the goods.
    assert r["goods_kg"] <= r["packed_kg"] <= r["goods_kg"] + 0.5 * r["packed_pieces"] + 0.01


def test_real_sizes_reach_dhl_not_an_averaged_box():
    assert out()["longest_kept"] >= 37


def test_a_single_line_order_keeps_its_exact_job():
    assert out()["single_job"] == {"kg": 0.9, "qty": 2, "length": 38.5, "preset": True}


def test_mixed_lines_send_no_hs_code_and_shared_ones_keep_it():
    r = out()
    assert r["mixed_hs"] == "" and r["same_hs"] == "844332"


def test_a_line_with_no_size_or_too_many_cartons_gives_by_quote_not_a_guess():
    r = out()
    assert r["no_size"]["ok"] is False and r["too_many"]["ok"] is False


def test_a_heavy_order_still_splits_into_cartons_within_the_cap():
    r = out()
    assert r["heavy_pieces"] >= 3 and r["heavy_max_carton_kg"] <= 25


def test_the_quote_cache_tells_different_orders_apart():
    assert out()["key_differs"] is True


def test_a_dhl_rate_in_another_currency_is_never_read_or_compared_as_ours():   # Codex EU punch list #15
    data = out()
    assert data["pick_other_currency"] is None                      # GBP 100 was read as EUR 100, then GBP 86 on the site
    assert data["pick_exact"] == 116
    assert data["select_same_currency"] == "E"                      # GBP 90 is not "cheaper" than EUR 100
    assert data["landed_other_currency"] is None


def test_the_stores_gbp_value_is_declared_in_the_accounts_currency():
    data = out()
    assert data["declared_eur"] == 100.0                            # GBP 86 at 0.86 GBP per EUR = EUR 100
    assert data["declared_gbp"] == 86
    assert data["declared_no_fx"] is None                           # no usable rate: by-quote, not a mislabelled value


def test_the_upi_product_key_never_reaches_dhl():
    """UPI M15 / contract 4.10: the store sends product_key to our endpoint only; the DHL job is built field by field."""
    o = out()
    for k in ("key_single_job", "key_order_job", "key_post_job"):
        assert "424242" not in o[k] and "434343" not in o[k] and "product_key" not in o[k], k
    assert o["key_post"]["ok"] is True and set(o["key_post"]) == {"ok", "total", "currency", "service"}


def test_the_store_names_the_service_and_the_service_is_never_swapped():
    o = out()
    assert [o["svc_default"], o["svc_economy"], o["svc_express"]] == ["ECONOMY SELECT", "ECONOMY SELECT", "EXPRESS 12:00"]
    assert o["svc_unknown_key"] is None, "an unknown service key never falls back to the cheapest product"
    assert o["svc_missing"] is None, "Express 12:00 asked for and not offered: no quote, never Economy"
    assert o["svc_unpriced_is_skipped"] is None


def test_the_request_carries_service_and_insurance_into_the_job():
    o = out()
    assert o["job_default"] == ["", False] and o["job_express_insured"] == ["express1200", True]
    assert o["job_bad_service"] is None, "an unknown service means by-quote"
    assert o["job_insured_must_be_true"] is False, "only the boolean true asks for insurance"
    assert o["post_service"] == {"ok": True, "job": ["express1200", True]}, "the consolidated order job keeps the request's service and insurance"


def test_service_and_insurance_never_share_a_cached_quote_and_insurance_reaches_dhl():
    o = out()
    assert o["cache_keys_differ"] == [True, True, True]
    assert o["landed_insurance"] == [False, False], "the landed-cost switch is no longer used for the store (it returns none)"


def test_the_insurance_price_is_dhls_own_and_only_on_an_insured_request():
    o = out()
    assert o["ins_asked_priced"] == {"ok": True, "total": 41.5, "currency": "GBP", "service": "ECONOMY SELECT", "insurance": 12.34}
    assert o["ins_asked_none"]["insurance"] is None, "DHL returned no insurance price: the answer says so, it never invents one"
    assert "insurance" not in o["ins_not_asked"], "an uninsured request gets the usual four-field answer"
    assert o["lc_insurance"] == [10, 10, None], "any DHL line named insurance counts; other surcharges do not"


def test_insurance_is_requested_in_the_rates_call_on_the_goods_value_and_read_back():
    o = out()
    assert o["rates_vas"] == [True, [{"serviceCode": "II", "value": 1000, "currency": "EUR"}], True], "II on unit value x quantity, only when insured and a value exists"
    assert o["read_insurance"] == [11, None, None, None], "DHL's own SHIPMENT INSURANCE line, in the billing currency only"
