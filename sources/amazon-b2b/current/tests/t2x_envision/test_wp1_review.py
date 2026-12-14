"""Regression controls for the ordered WP1 review fixes."""
import json
from pathlib import Path
from datetime import timedelta

import pytest
from test_strategy_bands import sp, row, generate, spine_settings
from test_strategy_bands import NOW, settings


@pytest.mark.parametrize('origin', ['CN', 'QOGITA', 'US'])
def test_o1_real_profile_unknown_origin_refused(origin):
    settings = spine_settings()
    settings['markets'] = json.loads(Path('config/project_profile_seed.json').read_text())['profile']['markets']
    r = row()
    r.update(supplier_location=origin, stock_location='UK', customer_location='UK')
    band = generate([r], pricing_settings=settings)['bands'][0]
    assert not band['with_band']
    assert 'route_unconfigured' in band['flags']
    assert 'formula_default_zero_rate' in band['flags']


@pytest.mark.parametrize('days,stale', [(3, False), (8, True)])
def test_o2_seven_day_cost_freshness(days, stale):
    r = row()
    r['input_metadata']['supplier_price']['observed_at'] = (NOW - timedelta(days=days)).isoformat()
    b = generate([r])['bands'][0]
    assert ('g15_cost_stale' in b['flags']) is stale
    assert b['with_band'] is (not stale)


def test_o2_setting_contract():
    assert spine_settings()['values']['input_cost_freshness_hours'] == 168


@pytest.mark.parametrize('origin,stock,customer,kind', [
    ('DE','DE','FR','same_market'), ('EU','EU','UK','cross_market'),
    ('NL','NL','NL','same_market'), ('QOGITA','QOGITA','UK',None)])
def test_o3_real_seed_route_groups(origin, stock, customer, kind):
    profile = json.loads(Path('config/project_profile_seed.json').read_text())['profile']
    s = spine_settings() | profile
    r = row()
    r.update(supplier_location=origin, stock_location=stock, customer_location=customer)
    b = generate([r], pricing_settings=s)['bands'][0]
    assert b['route_class'] == kind
    if kind is None:
        assert 'route_unconfigured' in b['flags']


@pytest.mark.parametrize('target,ok', [('GBP', True), ('USD', False)])
def test_o4_supplier_currency_and_fx_pair(target, ok):
    r = row()
    r['supplier_choice']['chosen'].update(currency='EUR', price='10', fx='.85')
    r['input_metadata']['supplier_price']['currency'] = 'EUR'
    r['input_metadata']['fx'] = dict(r['input_metadata']['amazon_inc'], from_currency='EUR', to_currency=target)
    b = generate([r])['bands'][0]
    assert b['with_band'] is ok


def test_o4_profile_currency_money_needs_no_invented_base_fx():
    s = spine_settings()
    s['markets'][1]['currency'] = 'EUR'
    r = row()
    r['supplier_choice']['chosen'].update(currency='EUR', price='10')
    for meta in r['input_metadata'].values():
        if meta['currency'] == 'GBP':
            meta['currency'] = 'EUR'
    b = generate([r], pricing_settings=s)['bands'][0]
    assert b['with_band']
    assert 'g15_no_fx' not in b['flags']


@pytest.mark.parametrize('successful', [True, False])
@pytest.mark.parametrize('missing_currency', [True, False])
@pytest.mark.parametrize('approval', [True, False])
def test_o6_b069_refresh_unblocks_stale_row(monkeypatch, tmp_path, successful, approval, missing_currency):
    import argparse
    import tempfile
    import set_prices_keepa
    from test_strategy_bands import settings
    r = row()
    r['current_inc'] = '1000'
    r['sources']['amazon']['source'] = 'keepa_live'
    r['input_metadata']['amazon_inc']['observed_at'] = (NOW-timedelta(days=2)).isoformat()
    plan = tmp_path/'plan.json'
    plan.write_text(json.dumps({'rows':[r], 'identities':{'0730143315555':{'upi_status':'RESOLVED','product_key':17}}}))
    cfg = tmp_path/'settings.json'
    export = spine_settings()
    export['values'].update(pricing_confidence_approved=approval,
                            confidence_direct=1, confidence_refused=0)
    cfg.write_text(json.dumps(export))
    def refresh(products, **kwargs):
        if not successful:
            return
        for p in products:
            p['amazon'] = {'price_inc_vat':1000, 'source':'keepa_live', 'currency':'GBP', 'observed_utc':NOW.isoformat(),
                           'source_provenance': {'state':'VALUE', 'authoritative':True, 'direct':True,
                               'currency':'GBP', 'observed_at':NOW.isoformat(), 'source_id':'fixture:refresh:1',
                               'value_type':'number', 'expected_value_type':'number', 'confidence':1, 'settings_version':'settings-test-v1'}}
            if missing_currency:
                del p['amazon']['source_provenance']['currency']
    monkeypatch.setattr(set_prices_keepa, 'refresh_amazon_prices', refresh)
    monkeypatch.setattr(sp, 'strategy_gp_settings', lambda:(settings(),'file'))
    monkeypatch.setattr(sp, 'now_stamp', lambda:(NOW,'o6'))
    with tempfile.TemporaryDirectory() as out:
        result = sp.run_bands(argparse.Namespace(out=out, plan=str(plan), settings_file=str(cfg), keepa_refresh=True, provisional_runner_basis=False))
        receipt = json.loads(Path(result['receipt']).read_text())
        assert sum(c['with_band'] for c in receipt['routes'].values()) == int(successful and approval and not missing_currency)
        if successful and missing_currency:
            assert receipt['input_refusals'] == {'PROVENANCE_MISSING': 1}
        elif not approval:
            assert receipt['input_refusals'] == {}


def test_o9_checkout_guard_uses_current_tree_without_git(monkeypatch):
    import subprocess
    import test_strategy_bands
    calls = []
    def run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, stdout='', stderr='')
    monkeypatch.setattr(subprocess, 'run', run)
    test_strategy_bands.test_no_checkout_fee_code()
    assert calls == []


@pytest.mark.parametrize('pack', [0, None])
def test_o10_missing_or_zero_pack_refused(pack):
    r = row()
    r['workings']['pack_multiple'] = pack
    b = generate([r])['bands'][0]
    assert not b['with_band']
    assert 'stock_unavailable' in b['flags']


def test_o10_stock_below_pack_flagged():
    r = row()
    r['workings']['pack_multiple'] = 5
    assert 'stock_below_pack' in generate([r])['bands'][0]['flags']


def test_o10_ambiguous_decimal_refused():
    assert sp.band_dec('1,234') is None


def test_o10_one_missing_quote_does_not_block_other_quantities():
    r = row()
    r['quantity_proof']['base_uk'] = r['quantity_proof']['base_uk'][:1]
    assert generate([r])['bands'][0]['with_band']


def test_o10_gp_file_failure_typed(monkeypatch):
    monkeypatch.delenv('GP_API_URL', raising=False)
    monkeypatch.delenv('GP_API_TOKEN', raising=False)
    monkeypatch.setenv('GP_SETTINGS_FILE', str(Path.home()/'absent-wp1-gp.json'))
    with pytest.raises(sp.StrategyGPSettingsError, match='gp_settings_file_unavailable'):
        sp.strategy_gp_settings()


def test_o10_http_provider_refused_before_network(monkeypatch):
    import requests
    calls=[]
    monkeypatch.setattr(requests, 'post', lambda *a, **k: calls.append(1))
    monkeypatch.setenv('GP_API_URL', 'http://invalid.test')
    monkeypatch.setenv('GP_API_TOKEN', 'fixture')
    with pytest.raises(sp.StrategyGPSettingsError):
        sp.strategy_gp_settings()
    assert not calls


def test_q1_reuse_citations_match_final_tree():
    import re
    doc = Path('docs/pricing/WP1_REUSE_EVIDENCE.md').read_text(encoding='utf-8')
    for symbol, path, line in re.findall(r'\| `([^`]+)` \| `([^`:]+):(\d+)`', doc):
        assert symbol in Path(path).read_text(encoding='utf-8').splitlines()[int(line)-1], (symbol,path,line)


@pytest.mark.parametrize('fact', ['missing', 'unproven', 'zero'])
def test_low1_cross_market_duty_requires_explicit_provenance(fact):
    r = row()
    r['workings'].pop('duty_unit', None)
    r['workings'].pop('duty_unit_gbp', None)
    r['input_metadata'].pop('duty', None)
    if fact != 'missing':
        r['workings']['duty_unit'] = '0'
    if fact == 'zero':
        r['input_metadata']['duty'] = dict(r['input_metadata']['supplier_price'])
    b = generate([r])['bands'][0]
    assert b['with_band'] is (fact == 'zero')
    if fact != 'zero':
        assert 'duty_unavailable' in b['flags']
        assert not b['floors'] and b['floor'] is None


@pytest.mark.parametrize('channel', ['tiktok', 'amazon_fba'])
def test_low2_non_direct_without_ceiling_has_no_floor(channel, monkeypatch):
    cfg = spine_settings(); cfg['sales_channels'] = ['direct', channel]
    r = row(); r.update(amazon_inc=None, sales_channel=channel)
    monkeypatch.setattr(sp, 'strategy_channel_cost', lambda *args: pytest.fail('no ceiling for channel fees'))
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert 'channel_ceiling_unavailable' in b['flags']
    assert not b['floors'] and not b['with_band']
    assert all(b[k] is None for k in ('floor', 'band_upper', 'band_lower'))


def test_low4_implicit_nl_never_reuses_uk_price():
    r = row(); r['nl'] = {'verdict': 'price'}
    b = generate([r])['bands'][1]
    assert 'market_price_unavailable' in b['flags']
    assert b['ceiling'] is None and not b['floors'] and not b['with_band']


def test_low4_public_prices_are_per_customer():
    from decimal import Decimal as D
    uk = row(); uk.update(customer_location='UK', current_inc='1000')
    nl = row(); nl.update(customer_location='NL', stock_location='NL', current_inc='200', amazon_inc='200')
    prices = sp.strategy_public_prices([uk, nl], spine_settings(), now=NOW)
    assert prices == {(1, 'UK'): D(1000), (1, 'NL'): D(200)}
    result = sp.generate_strategy_bands([uk, nl], {'0730143315555': {'upi_status': 'RESOLVED', 'product_key': 17}},
        settings(), now=NOW, public_prices=prices, pricing_settings=spine_settings())
    assert [b['effective_ceiling'] for b in result['bands']] == [D(1000), D(200)]
    assert all(b['with_band'] for b in result['bands'])


def test_profile_channels_parameter_and_packet_routing_restored():
    import inspect
    assert inspect.signature(sp.generate_strategy_bands).parameters['profile_channels_only'].default is False
    assert 'profile_channels_only=bool(packet)' in inspect.getsource(sp.run_bands)


def test_o4_non_gbp_money_without_fx_refused():
    # Legacy denomination requires its explicit conversion; neutral market costs do not.
    s = spine_settings()
    s['markets'][1]['currency'] = 'EUR'
    r = row()
    r['supplier_choice']['chosen'].update(currency='EUR', price='10')
    for meta in r['input_metadata'].values():
        if meta['currency'] == 'GBP':
            meta['currency'] = 'EUR'
    r['workings'].pop('duty_unit', None)
    r['workings']['duty_unit_gbp'] = '1'
    r['input_metadata']['duty'] = dict(r['input_metadata']['supplier_price'], currency='GBP')
    r['input_metadata'].pop('fx', None)
    b = generate([r], pricing_settings=s)['bands'][0]
    assert 'g15_no_fx' in b['flags']
    assert not b['with_band'] and not b['floors']
