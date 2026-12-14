"""WP1 kernel follows the FIN calc-link formulas merged 11 Dec (apps_script/fin_calc_link_live/Code.gs).

PR 957 (df91451f) clGpCalcCore_: UK Cost 2 = Buy x VD x F, import VAT = Cost 2 x rate;
EU Cost 2 = Buy x F, import VAT = Buy x VD x rate (VD no longer reduces EU cost).
3ca8b3fa clGpSettings_/clGpMerge_: GP settings are per market (UK / EU); defaults equal the flat values,
UK V falls back to V_UK then V, UK import VAT defaults to 0, RED must stay below AMBER or that market fails closed.
The FIN market of a line is its Supplier location (UK, else EU).
"""
import json
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 't2x_envision'))
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402
from scripts.pricing import floor_inputs as fi  # noqa: E402
from test_strategy_bands import NOW, row, spine_settings  # noqa: E402

GP = {'F': D('1.1'), 'V': D('.01'), 'VOLUME_DISCOUNT': D('.8'), 'IMPORT_VAT': D('.2')}


def test_eu_cost_ignores_volume_discount_and_import_vat_base_is_buy_x_vd():
    cost2, import_vat, deduction = sp.gp_unit_cost(D(10), GP, market='EU', inbound=True)
    assert cost2 == D(10) * D('1.1')
    assert import_vat == D(10) * D('.8') * D('.2')
    assert deduction == D('.01')


def test_uk_cost2_unchanged_and_uk_to_eu_import_vat_is_buy_x_vd_x_rate():
    cost2, import_vat, _ = sp.gp_unit_cost(D(10), GP, market='UK', inbound=True)
    assert cost2 == D(10) * D('.8') * D('1.1')
    assert import_vat == D(10) * D('.8') * D('.2')          # coordinator ruling 2026-12-12: base Buy x VD (main: x F too)
    assert sp.gp_unit_cost(D(10), GP, market='UK', inbound=False)[1] == 0
    assert sp.gp_unit_cost(D(10), GP, market='EU', inbound=False)[1] == 0


def test_unknown_market_fails_closed():
    with pytest.raises(ValueError):
        sp.gp_unit_cost(D(10), GP, market=None, inbound=True)


def _floor(unit_cost, band, route_class, q=1):
    policies = sp.strategy_settings(spine_settings())[1]
    values = policies['values']
    return pe.strategy_floor(q * unit_cost, q, band['vat_rate_applied'], GP['V'],
                             D(str(values[f'min_gp_{route_class}_lot'])), D(str(values[f'margin_{route_class}_pct'])) / 100,
                             policies['methods'], quote_currency='GBP', settlement_currency='GBP')['floor']


def _bands(rows, gp):
    return sp.generate_strategy_bands(rows, {'0730143315555': {'upi_status': 'RESOLVED', 'product_key': 17}}, gp, now=NOW,
                                      public_prices={(r['store_id'], r.get('customer_location') or 'UK'): D('1000') for r in rows},
                                      pricing_settings=spine_settings())['bands']


def test_kernel_eu_supplier_line_uses_eu_cost_model():
    band = _bands([row()], dict(GP))[0]          # EU supplier -> UK customer, inbound, freight 0 at q=1
    assert band['route_class'] == 'cross_market'
    unit = D(10) * GP['F'] + D(10) * GP['VOLUME_DISCOUNT'] * GP['IMPORT_VAT']
    assert band['floors'][0]['floor'] == _floor(unit, band, 'cross_market')


def test_kernel_uses_market_settings_per_supplier_location():
    uk = dict(GP, F=D('1.5'), V=D('.01'), IMPORT_VAT=D(0))
    gp = dict(GP, MARKETS={'EU': dict(GP), 'UK': uk})
    r = row(); r['supplier_location'] = 'UK'; r['supplier_choice']['chosen']['country'] = 'UK'; r['quantity_proof'] = {}
    band = _bands([r], gp)[0]
    assert band['route_class'] == 'same_market'
    assert band['floors'][0]['floor'] == _floor(D(10) * uk['VOLUME_DISCOUNT'] * uk['F'], band, 'same_market')


def test_kernel_market_without_settings_fails_closed():
    gp = dict(GP, MARKETS={'EU': None, 'UK': dict(GP)})
    band = _bands([row()], gp)[0]
    assert 'gp_settings_unavailable' in band['flags'] and band['with_band'] is False


def _file(monkeypatch, tmp_path, body, override=None):
    for name in ('GP_API_URL', 'GP_API_TOKEN', 'GP_LEVER_OVERRIDE_FILE'):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / 'gp.json'; path.write_text(json.dumps(body), encoding='utf-8')
    monkeypatch.setenv('GP_SETTINGS_FILE', str(path))
    if override is not None:
        o = tmp_path / 'o.json'; o.write_text(json.dumps(override), encoding='utf-8')
        monkeypatch.setenv('GP_LEVER_OVERRIDE_FILE', str(o))


def test_settings_defaults_mirror_code_gs_merge(monkeypatch, tmp_path):
    _file(monkeypatch, tmp_path, {'F': '1.1', 'V': '.02', 'V_UK': '.01', 'VOLUME_DISCOUNT': '.8', 'IMPORT_VAT': '.2'})
    values, _ = sp.strategy_gp_settings()
    eu, uk = values['MARKETS']['EU'], values['MARKETS']['UK']
    assert (eu['F'], eu['V'], eu['VOLUME_DISCOUNT'], eu['IMPORT_VAT']) == (D('1.1'), D('.02'), D('.8'), D('.2'))
    # Kernel scope (Opus P1): UK rows keep main's flat V and import VAT rate, not the Code.gs UK defaults (V_UK, 0)
    assert (uk['F'], uk['V'], uk['VOLUME_DISCOUNT'], uk['IMPORT_VAT']) == (D('1.1'), D('.02'), D('.8'), D('.2'))
    assert (values['F'], values['V']) == (D('1.1'), D('.02'))   # flat keys stay the EU / current view


def test_settings_market_overrides_and_invalid_thresholds(monkeypatch, tmp_path):
    _file(monkeypatch, tmp_path, {'F': '1.1', 'V': '.02', 'VOLUME_DISCOUNT': '.8', 'IMPORT_VAT': '.2',
                                  'UK': {'F': '1.3', 'IMPORT_VAT': '.05'}, 'EU': {'RED_BELOW': 20, 'AMBER_BELOW': 15}},
          override={'F': '1', 'V': '0', 'VOLUME_DISCOUNT': '.9'})
    values, _ = sp.strategy_gp_settings()
    assert values['MARKETS']['EU'] is None                      # RED not below AMBER: EU fails closed
    uk = values['MARKETS']['UK']
    assert (uk['F'], uk['V'], uk['VOLUME_DISCOUNT'], uk['IMPORT_VAT']) == (D(1), D(0), D('.9'), D('.05'))


def test_settings_api_reads_market_view(monkeypatch):
    class Response:
        def raise_for_status(self): pass
        def json(self):
            return {'ok': True, 'settings': {'ready': True, 'current': {'F': 1.1, 'V': .02, 'VOLUME_DISCOUNT': .8, 'IMPORT_VAT': .2},
                    'markets': {'UK': {'F': 1.4, 'V': .01, 'VOLUME_DISCOUNT': .7, 'IMPORT_VAT': 0, 'RED_BELOW': 10, 'AMBER_BELOW': 15},
                                'EU': {'F': 1.1, 'V': .02, 'VOLUME_DISCOUNT': .8, 'IMPORT_VAT': .2, 'RED_BELOW': 10, 'AMBER_BELOW': 15}}}}
    import requests
    monkeypatch.setattr(requests, 'post', lambda *a, **k: Response())
    monkeypatch.setenv('GP_API_URL', 'https://example.invalid/exec'); monkeypatch.setenv('GP_API_TOKEN', 'test-token')
    monkeypatch.delenv('GP_LEVER_OVERRIDE_FILE', raising=False)
    values, source = sp.strategy_gp_settings()
    assert source == 'api'
    assert (values['MARKETS']['UK']['F'], values['MARKETS']['UK']['VOLUME_DISCOUNT']) == (D('1.4'), D('.7'))
    assert values['MARKETS']['EU']['F'] == D('1.1')


@pytest.mark.parametrize('location,want_f,want_vat', [('UK', '1.5', '0'), ('EU', '1.1', '0.2')])
def test_h04_producer_binds_the_supplier_location_market(monkeypatch, location, want_f, want_vat):
    from test_h04_producer import contract_row
    import set_prices_sources
    row_ = contract_row()
    route = dict(row_['route'], supplier_location=location)
    product = {'channel': 'direct', 'ean13': '0730143315555', 'sku': 'sku', 'identity': row_['identity'], 'route': route,
               'source_receipt_ids': row_['source_receipt_ids'],
               'supplier': {'price': '10', 'stock': 4, 'unit': 1,
                            'input_metadata': {k: row_['inputs'][k] for k in ['supplier_price', 'stock', 'pack']}},
               'amazon': {'price_inc_vat': '1000', 'input_metadata': {'amazon_inc': row_['inputs']['amazon_inc']}},
               'input_metadata': {'tax': row_['inputs']['tax']}}
    monkeypatch.setattr(set_prices_sources, 'load_inputs', lambda eans, **kw: [product])
    monkeypatch.setattr(sp, 'join_store', lambda *args: {'store_id': 1})
    snapshot = {'public': [{'id': 1, 'sku': 'sku', 'source_provenance': row_['inputs']['public_price'], 'regular_price': '1000'}],
                'gp': dict(GP, MARKETS={'EU': dict(GP), 'UK': dict(GP, F=D('1.5'), IMPORT_VAT=D(0))}),
                'gp_metadata': {k: row_['inputs'][k] for k in ('gp_factor', 'gp_volume_discount', 'gp_deduction', 'gp_import_vat')}}
    got = sp.read_pricing_source_rows(['0730143315555'], spine_settings(), snapshot=snapshot, now=NOW)
    assert D(got[0]['inputs']['gp_factor']['value']) == D(want_f)
    assert D(got[0]['inputs']['gp_import_vat']['value']) == D(want_vat)


def test_market_of_supplier_location():
    markets = {m['id']: m for m in spine_settings()['markets']}
    assert fi.gp_market_for_origin('UK', markets, {}) == 'UK'
    assert fi.gp_market_for_origin('EU', markets, {}) == 'EU'
    assert fi.gp_market_for_origin('DE', markets, {'DE': 'a'}) == 'EU'
    assert fi.gp_market_for_origin('GB', markets, {'GB': 'b'}) == 'UK'
    assert fi.gp_market_for_origin('', markets, {}) is None


# ---- Opus P1 on PR 986 + coordinator ruling 2026-12-12: UK-supplier rows, before/after against origin/main ----
RAW = {'F': '1.1', 'V': '.02', 'V_UK': '.01', 'VOLUME_DISCOUNT': '.8', 'IMPORT_VAT': '.2'}


def _uk_row(customer):
    r = row()
    r['supplier_location'] = 'UK'; r['supplier_choice']['chosen']['country'] = 'UK'; r['customer_location'] = customer
    r['quantity_proof'] = dict(r['quantity_proof'], base_nl=r['quantity_proof']['base_uk'])   # freight 0 at q=1
    return r


def _floor_v(unit, band, route_class, v):
    policies = sp.strategy_settings(spine_settings())[1]
    values = policies['values']
    return pe.strategy_floor(unit, 1, band['vat_rate_applied'], v, D(str(values[f'min_gp_{route_class}_lot'])),
                             D(str(values[f'margin_{route_class}_pct'])) / 100, policies['methods'],
                             quote_currency='GBP', settlement_currency='GBP')['floor']


def _main_unit(buy, inbound):   # origin/main kernel: flat V and rate for every row, VAT on Buy x VD x F
    cost2 = buy * D(RAW['VOLUME_DISCOUNT']) * D(RAW['F'])
    return cost2 * (1 + (D(RAW['IMPORT_VAT']) if inbound else 0))


def test_uk_to_uk_domestic_band_is_pinned_to_main():
    gp = sp.gp_market_settings(RAW, None, None)
    band = _bands([_uk_row('UK')], gp)[0]
    assert band['route_class'] == 'same_market'
    main = _floor_v(_main_unit(D(10), False), band, 'same_market', D(RAW['V']))
    assert band['floors'][0]['floor'] == main                 # no import VAT, flat V: byte-identical to main


def test_uk_to_eu_inbound_band_is_an_eu_import_on_buy_x_vd_x_rate():
    gp = sp.gp_market_settings(RAW, None, None)
    band = _bands([_uk_row('NL')], gp)[0]
    assert band['route_class'] == 'cross_market' and band['with_band'] is True
    buy, vd, f, rate, v = D(10), D(RAW['VOLUME_DISCOUNT']), D(RAW['F']), D(RAW['IMPORT_VAT']), D(RAW['V'])
    new = _floor_v(buy * vd * f + buy * vd * rate, band, 'cross_market', v)    # V and rate as on main
    assert band['floors'][0]['floor'] == new
    main = _floor_v(_main_unit(buy, True), band, 'cross_market', v)
    assert (new < main) is (f > 1)                             # direction: lower when F > 1, higher when F < 1
    lower_f = sp.gp_market_settings(dict(RAW, F='.9'), None, None)
    b2 = _bands([_uk_row('NL')], lower_f)[0]
    assert b2['floors'][0]['floor'] > _floor_v(buy * vd * D('.9') * (1 + rate), b2, 'cross_market', v)


def test_explicit_uk_settings_that_differ_from_the_code_gs_default_apply():
    uk = sp.gp_market_settings(dict(RAW, UK={'V': '.03', 'IMPORT_VAT': '.05'}), None, None)['MARKETS']['UK']
    assert (uk['V'], uk['IMPORT_VAT']) == (D('.03'), D('.05'))
    view = {'UK': {'F': 1.1, 'V': .01, 'VOLUME_DISCOUNT': .8, 'IMPORT_VAT': 0, 'RED_BELOW': 10, 'AMBER_BELOW': 15}}
    held = sp.gp_market_settings(RAW, view, None)['MARKETS']['UK']       # API view of the Code.gs defaults: held
    assert (held['V'], held['IMPORT_VAT']) == (D('.02'), D('.2'))
