"""WP1 arithmetic and dry-run contracts. All external reads are replaced in tests."""
import json
import sys
from datetime import datetime, timezone
from decimal import Decimal as D
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 't2x_envision'))
import pricing_engine as pe  # noqa: E402
import set_prices as sp  # noqa: E402

NOW = datetime(2026, 12, 5, 20, tzinfo=timezone.utc)
BANK = {'bank': {'s': '0', 'phi': '0', 'f': '0'}}


@pytest.mark.parametrize('methods,k,q,g,m,v,V,want,binding', [
    # Bank: (100+200)/(10/1.2)=36.00; margin=24.00.
    (BANK, '200', 10, '100', '0', '.2', '0', '36.00', 'bank'),
    # PayPal: A=1/1.2-.035; 300/(10*A)=37.578... ->37.58; no checkout fee.
    ({**BANK, 'paypal': {'s': '0', 'phi': '.035', 'f': '0'}}, '200', 10, '100', '0', '.2', '0', '37.58', 'paypal'),
    # Card: A=1/1.2-.035; 1.20/A=1.503... ->1.51; fixed fee only in cost.
    ({'stripe': {'s': '0', 'phi': '.035', 'f': '.20'}}, '1', 1, '0', '0', '.2', '0', '1.51', 'stripe'),
    # Margin: 200/(10*.9/1.2)=26.6667 beats GP=24.12.
    (BANK, '200', 10, '1', '.1', '.2', '0', '26.67', 'bank'),
    # Sale deduction: A=.9/1.2=.75; 300/7.5=40.
    (BANK, '200', 10, '100', '0', '.2', '.1', '40.00', 'bank'),
    # Reverse charge: A=1; 300/10=30.
    (BANK, '200', 10, '100', '0', '0', '0', '30.00', 'bank'),
])
def test_b004_b009_b057_hand_vectors(methods, k, q, g, m, v, V, want, binding):
    result = pe.strategy_floor(D(k), q, D(v), D(V), D(g), D(m), methods)
    assert result['floor'] == D(want)
    assert result['binding_method'] == binding


def test_zero_V_equals_concept_and_rounds_up():
    k, q, v, g, m = D('341.17'), 7, D('.2'), D('250.01'), D('.1')
    methods = {**BANK, 'paypal': {'s': '0', 'phi': '.035', 'f': '0'}}
    concept = max(max((g+k+D(t['f']))/(q*(1+D(t['s']))*(1/(1+v)-D(t['phi']))),
                      (k+D(t['f']))/(q*(1+D(t['s']))*((1-m)/(1+v)-D(t['phi'])))) for t in methods.values())
    assert pe.strategy_floor(k,q,v,D(0),g,m,methods)['floor'] == pe.money_up(concept)
    assert D(0) <= pe.money_up(concept)-concept < D('.01')


def test_b064_denominator_and_grid():
    assert pe.strategy_floor(D(1),1,D(0),D('.99'),D(1),D(0),
                             {'bad': {'s': '0', 'phi': '.1', 'f': '0'}})['reason'] == 'nonpositive_denominator'
    assert pe.strategy_grid(D(0), D(5)) == tuple(d for d in pe.UNDERCUT_GRID if d <= .05)


def legacy_row():
    return {'ean13': '0730143315555', 'store_id': 1, 'amazon_inc': '1000', 'stock': 4,
            'supplier_location': 'EU', 'supplier_choice': {'chosen': {'country': 'EU', 'currency': 'GBP',
            'price_gbp': '10', 'stock': 4, 'observed_utc': NOW.isoformat()}},
            'sources': {'amazon': {'observed_utc': NOW.isoformat()}},
            'workings': {'pack_multiple': 1},
            'quantity_proof': {'base_uk': [{'from': 1, 'to': 2, 'dhl_total_top': '0', 'ok': True},
                                          {'from': 3, 'to': 4, 'dhl_total_top': '2000', 'ok': True}]}}


def settings():
    return {k: D(v) for k,v in {'F': '1.123457', 'V': '.012347', 'VOLUME_DISCOUNT': '.876543', 'IMPORT_VAT': '.198765'}.items()}


def generate(rows, **kw):
    kw.setdefault('pricing_settings', spine_settings())
    return sp.generate_strategy_bands(rows, {'0730143315555': {'upi_status': 'RESOLVED', 'product_key': 17}},
                                      settings(), now=NOW, public_prices={(r['store_id'], r.get('customer_location') or r.get('market') or (kw['pricing_settings'] or {}).get('market')): D('1000') for r in rows}, **kw)


def test_b065_all_q_nonmonotonic_and_clean():
    b = generate([row()])['bands'][0]
    assert not b['flags']
    assert [x['q'] for x in b['floors']] == [1,2,3,4]
    assert b['floors'][2]['floor'] > b['floors'][1]['floor']
    assert b['q_best'] == 2 and b['q_min_feasible'] == 1
    assert b['product_key'] == 17


def test_b005_route_and_upi_gaps():
    r = row(); r['customer_location'] = 'US'
    b = generate([r])['bands'][0]
    assert 'route_unconfigured' in b['flags'] and b['q_min_feasible'] is None
    got = sp.generate_strategy_bands([row()], {'0730143315555': {'upi_status':'AMBIGUOUS'}}, settings(), now=NOW)
    assert not got['bands'] and got['review'][0]['upi_status'] == 'AMBIGUOUS'
    assert got['review'][0].get('product_key') is None


def test_r25_band_exposes_route_vat_not_market_default():
    r, cfg = guarded_row(), spine_settings()
    r['customer_location'] = 'NL'
    r['supplier_location'] = 'DE'
    r['supplier_choice']['chosen']['country'] = 'DE'
    cfg['location_aliases'] = {'DE': 'a'}
    cfg['markets'][2]['vat_regime'] = {
        'rate': '.21',
        'rule_ref': 'scripts/cloud/founder_vat_rule.py:rate_for',
        'destination': 'NL',
    }
    # A route rule takes precedence over a market-default rate when rule_ref is present.
    cfg['markets'][2]['vat_regime'].pop('rate')
    band = generate([r], pricing_settings=cfg)['bands'][0]
    assert band['vat_rate_applied'] == D('0')
    assert band['vat_rate_applied'] != D('.21')
    assert band['vat_basis'] == 'INCL_VAT'
    assert band['vat_rule_source'] == 'scripts/t2x_envision/set_prices.py:strategy_vat_rate'


@pytest.mark.parametrize('change,flag', [
    ({'amazon_inc': None}, 'g9_refresh_required'),
    ({'amazon_inc': '1'}, 'g13_no_feasible_q'),
    ({'amazon_inc': '2000'}, 'g11_rise_capped'),
    ({'quantity_proof': {}}, 'g15_no_dhl'),
    ({'sources': {'amazon': {'observed_utc': '2026-12-05T10:00:00Z'}}}, 'g15_amazon_stale'),
])
def test_guardrails(change, flag):
    r = row(); r.update(change)
    if 'sources' in change: r['input_metadata']['amazon_inc']['observed_at']='2026-12-05T10:00:00Z'
    b = generate([r])['bands'][0]
    assert flag in b['flags']
    if flag == 'g11_rise_capped': assert b['capped_ceiling'] == D('1030.00')


def test_stale_cost_missing_fx_and_refresh_failure():
    r = row(); r['supplier_choice']['chosen'].update(currency='EUR', price='10', observed_utc='2026-11-01T00:00:00Z')
    r['input_metadata']['supplier_price']['observed_at']='2026-11-01T00:00:00Z'
    r['input_metadata']['fx']=dict(r['input_metadata']['public_price'])
    assert 'g15_cost_stale' in generate([r])['bands'][0]['flags']
    r['input_metadata']['supplier_price']['observed_at']=NOW.isoformat()
    assert 'g15_no_fx' in generate([r])['bands'][0]['flags']
    r['supplier_choice']['chosen']['currency']='GBP'
    r['amazon_inc'] = None
    assert 'g9_no_auto_price' in generate([r], refresh_attempted=True)['bands'][0]['flags']


def test_missing_settings_and_provisional():
    ids = {'0730143315555': {'upi_status': 'RESOLVED', 'product_key': 17}}
    b = sp.generate_strategy_bands([row()], ids, None, now=NOW, pricing_settings=spine_settings(), public_prices={(1, 'UK'):D(1000)})['bands'][0]
    assert 'gp_settings_unavailable' in b['flags'] and not b['floors']
    b = sp.generate_strategy_bands([row()], ids, None, now=NOW, provisional=True, pricing_settings=spine_settings(), public_prices={(1, 'UK'):D(1000)})['bands'][0]
    assert b['basis'] == 'provisional_runner' and b['floors']


def test_channel_adapters_real_calculators():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts'))
    import tiktok_fees
    from uk_revenue_calculator import calculator
    assert sp.strategy_channel_cost({'sales_channel': 'tiktok', 'category': 'laptop'}, D('100')) == D(str(tiktok_fees.tiktok_fee_total(100,'laptop')['total']))
    inputs = {'sales_channel': 'fba', 'category': 'Electronics', 'size_tier': 'Small Envelope'}
    # Names come from the real calculator registry, not copied fee literals.
    inputs['category'] = calculator.CATEGORIES[0]
    inputs['size_tier'] = next(iter(calculator.FBA_TIERS))
    b = calculator.calculate(inputs['category'], inputs['size_tier'],100,0,fee_discount=0)['breakdown']
    want = sum(D(str(b[k])) for k in ('total_amazon_selling_fees','fba_fulfilment_cost','storage_cost','fee_discount'))
    for alias in ('fba', 'amazon_fba'):
        assert sp.strategy_channel_cost({**inputs, 'sales_channel': alias},D(100)) == want
    with pytest.raises(ValueError, match='channel_unconfigured'):
        sp.strategy_channel_cost({},D(100))


def test_pack_and_needs_quote():
    r = row(); r['workings']['pack_multiple'] = 2
    r['quantity_proof']['base_uk'] = r['quantity_proof']['base_uk'][:1]
    b = generate([r])['bands'][0]
    assert [x['q'] for x in b['floors']] == [2,4]
    assert b['needs_quote_count'] == 1


def test_ladder_range_caps_and_destinations():
    r = row()
    r['quantity_proof'] = {'cap': 4, 'base_uk': []}
    r['ladder'] = {'tiers': [{'qty': 2, 'range_top': 4, 'dhl_total_top': '17', 'dhl_total_nl_top': '9'}]}
    assert sp.strategy_quote_total(r,1) is None
    assert sp.strategy_quote_total(r,3) == D(17)
    assert sp.strategy_quote_total(r,3,'NL') == D(9)
    assert sp.strategy_quote_total(r,3,'DE') is None
    assert sp.strategy_quote_total(r,5) is None


def test_b006_b007_b058_b066_b067_gp_arithmetic_ignores_runner_deductions():
    r = row(); r['supplier_location'] = 'UK'
    r['supplier_choice']['chosen']['country'] = 'UK'
    r['quantity_proof'] = {}
    b = generate([r])['bands'][0]
    gp = settings(); unit_cost = D(10)*gp['F']*gp['VOLUME_DISCOUNT']
    config = sp.strategy_settings(spine_settings())[1]
    expected = pe.strategy_floor(unit_cost,1,sp.UK_VAT,gp['V'],D(150),D(0),config['methods'])
    assert b['floors'][0]['floor'] == expected['floor']
    assert b['needs_quote_count'] == 0


def test_nl_route_is_separate_and_missing_quotes_are_not_g13():
    r = row(); nl = row(); nl['customer_location'] = 'NL'
    result = generate([r, nl])
    assert [b['route_class'] for b in result['bands']] == ['cross_market','same_market']
    nl = result['bands'][1]
    assert 'g15_no_dhl' in nl['flags'] and 'g13_no_feasible_q' not in nl['flags']



def test_settings_file_inside_repo_refused(tmp_path, monkeypatch):
    monkeypatch.delenv('GP_API_URL',raising=False)
    monkeypatch.delenv('GP_API_TOKEN',raising=False)
    p = tmp_path/'settings.json'; p.write_text(json.dumps({k:str(v) for k,v in settings().items()}))
    monkeypatch.setenv('GP_SETTINGS_FILE',str(p))
    monkeypatch.setattr(sp,'ROOT',tmp_path)          # the file sits inside the (patched) repo root: refused
    with pytest.raises(sp.StrategyGPSettingsError, match='gp_settings_file_unavailable'):
        sp.strategy_gp_settings()
    monkeypatch.setattr(sp,'ROOT',tmp_path/'elsewhere')   # outside the repo root: read
    assert sp.strategy_gp_settings()[1] == 'file'


@pytest.mark.parametrize('quotable', [False, True])
def test_output_redaction_and_receipt(tmp_path, monkeypatch, capsys, request, quotable):
    import tempfile
    directory=tempfile.TemporaryDirectory(prefix='wp1-test-')
    request.addfinalizer(directory.cleanup)
    tmp_path=Path(directory.name)
    p = tmp_path/'plan.json'; p.write_text(json.dumps({'rows': [row()], 'identities': {'0730143315555': {'upi_status':'RESOLVED','product_key':17}}}))
    cfg=tmp_path/'pricing.json'; cfg.write_text(json.dumps(spine_settings()))
    monkeypatch.setattr(sp,'strategy_gp_settings',lambda: (settings(),'file'))
    monkeypatch.setattr(sp,'strategy_identities',lambda rows: {'0730143315555': {'upi_status': 'RESOLVED', 'product_key': 17}})
    monkeypatch.setattr(sp,'strategy_public_prices',lambda rows, *args, **kwargs: {(1, 'UK'):D('1000')})
    monkeypatch.setattr(sp,'now_stamp',lambda: (NOW,'fixture'))
    if not quotable:
        monkeypatch.setattr(pe, 'strategy_grid', lambda *args: ())
    assert sp.main(['bands','--plan',str(p),'--settings-file',str(cfg),'--out',str(tmp_path)]) == 0
    output = capsys.readouterr().out
    assert len(output.splitlines()) == 1
    receipt = json.loads(Path(json.loads(output)['receipt']).read_text(encoding="utf-8"))
    assert receipt['rows_in'] == 1 and receipt['upi_resolved'] == 1
    private = receipt['bands'][0]
    assert private['channel'] == 'direct'
    assert private['with_band'] is quotable
    assert receipt['routes']['cross_market']['with_band'] == int(quotable)
    if quotable:
        assert private['floor'] is not None
        assert D(private['band_upper']) == max(map(D, private['grid_prices']))
    else:
        assert 'band_grid_unavailable' in private['flags']
        assert all(private[k] is None for k in ('band_upper', 'band_lower', 'floor', 'band_quantity'))
    assert set(json.loads(output)) == {'receipt'}
    assert 'floor' not in output
    assert receipt['gp_settings_source'] == 'file' and receipt['basis'] == 'gp_calculator'
    text = output + ''.join(f.read_text(encoding="utf-8") for f in tmp_path.glob('bands*'))
    for value in settings().values(): assert str(value) not in text


def test_upi_reuses_gtin_query(monkeypatch):
    monkeypatch.setattr(sp.upi_keys, 'run', lambda fn: fn('cursor'))
    monkeypatch.setattr(sp.upi_keys, 'gtin_keys', lambda cur, codes: {codes[0]: {'upi_status': 'RESOLVED', 'product_key': 17}})
    assert sp.strategy_identities([row()])['0730143315555']['product_key'] == 17


def test_b069_keepa_optional_freshness(monkeypatch):
    import set_prices_keepa as keepa
    import set_prices_sources as sources
    from contextlib import contextmanager
    @contextmanager
    def lease():
        yield False
    fresh = {'ean13': '0730143315555', 'problems': [], 'amazon': {'price_inc_vat': '100', 'age_days': 0.1}}    # 2.4 h
    old = {'ean13': '0730143315556', 'problems': [], 'amazon': {'price_inc_vat': '100', 'age_days': 0.5}}      # 12 h
    unknown = {'ean13': '0730143315557', 'problems': [], 'amazon': {'price_inc_vat': '100'}}
    no_ean = {'problems': [], 'amazon': {'price_inc_vat': '100', 'age_days': 3}}
    missing = {'ean13': '0730143315558', 'problems': [sources.NO_AMAZON], 'amazon': None}
    products = [fresh, old, unknown, no_ean, missing]
    # default: the general rule is unchanged (only the products already flagged stale or missing)
    assert sources.refresh_targets(products) == [missing]
    # 6 h strategy limit: adds the 12 h and the unknown-age price, keeps the EAN requirement and no-price-first order
    assert sources.refresh_targets(products, max_age_h=6) == [missing, old, unknown]
    calls = []
    monkeypatch.setattr(keepa, 'refresh_targets', lambda ps, every=False, max_age_h=None: calls.append((every, max_age_h)) or [])
    keepa.refresh_amazon_prices(products, now=lambda: NOW, lease=lease)
    keepa.refresh_amazon_prices(products, now=lambda: NOW, lease=lease, max_age_h=6)
    assert calls == [(False, None), (False, 6)]


def test_public_price_from_plan_only():
    r = row(); r['current_inc'] = '120'
    assert sp.strategy_public_prices([r],spine_settings(),now=NOW) == {(1, 'UK'): D('120.00')}
    assert sp.strategy_public_prices([row()],spine_settings(),now=NOW) == {}


def test_report_never_written_inside_repo(monkeypatch, capsys):
    """Floors and costs are internal: the bands report must live outside the repository."""
    monkeypatch.setattr(sp, 'strategy_gp_settings', lambda: (settings(), 'file'))
    monkeypatch.setattr(sp, 'strategy_identities', lambda rows: {})
    monkeypatch.setattr(sp, 'strategy_public_prices', lambda rows, *args, **kwargs: {})
    monkeypatch.setattr(sp, 'now_stamp', lambda: (NOW, 'fixture'))
    plan = sp.ROOT / '.tmp' / 'wp1-plan-fixture.json'
    plan.parent.mkdir(exist_ok=True)
    plan.write_text(json.dumps({'rows': [row()]}), encoding='utf-8')
    try:
        assert sp.main(['bands', '--plan', str(plan), '--out', str(sp.ROOT / '.tmp' / 'bands-out')]) == 1
        assert 'ValueError' in capsys.readouterr().out
        assert not (sp.ROOT / '.tmp' / 'bands-out').exists()
    finally:
        plan.unlink()


def spine_settings():
    controls = json.loads((sp.ROOT / 'config/crm_admin_controls.json').read_text())
    group = next(g for g in controls['groups'] if g['key'] == 'pricing')
    return {'sales_channels': ['direct'], 'market': 'UK', 'settlement_market':'UK', 'settings_version': 'settings-test-v1', 'profile_version': 'profile-test-v1',
            'values': {**{c['column']: c['initial'] for c in group['editable']}, 'pricing_confidence_approved': True, 'fx_authoritative_source':'fixture-fx'},
            'markets': [{'id': 'EU', 'group_id': 'a', 'currency': 'GBP', 'vat_regime': {'rate': '.2'}},
                        {'id': 'UK', 'group_id': 'b', 'currency': 'GBP', 'vat_regime': {'rate': '.2'}},
                        {'id': 'NL', 'group_id': 'a', 'currency': 'GBP', 'vat_regime': {'rate': '.21'}}]}


def guarded_row():
    r = legacy_row()
    r['sales_channel'] = 'direct'
    r['workings']['duty_unit'] = '0'
    meta = {'direct': True, 'authoritative': True, 'source_id': 'fixture:1', 'state': 'VALUE', 'currency': 'GBP', 'value_type': 'number', 'expected_value_type': 'number',
            'confidence': 1, 'observed_at': NOW.isoformat(), 'source':'fixture-fx'}
    r['input_metadata'] = {k: dict(meta) for k in ('amazon_inc', 'supplier_price', 'dhl', 'public_price', 'duty')}
    r['input_metadata'].update({k: dict(meta, currency='count') for k in ('stock','pack')})
    r['input_receipt_ids'] = ['offer-v1', 'cost-v1']
    return r


def guarded_generate(r, **kwargs):
    return generate([r], pricing_settings=spine_settings(), **kwargs)['bands'][0]


def test_settings_unavailable_and_version_pinned():
    result = generate([guarded_row()], pricing_settings=None)
    assert not result['bands'] and result['review'][0]['reason'] == 'channel_cost_unavailable'
    b = guarded_generate(guarded_row())
    assert b['settings_version'] == 'settings-test-v1'
    assert b['input_receipt_ids'] == ['offer-v1', 'cost-v1']
    assert 'spine_input_unlinked' not in b['flags']


def test_b059_paypal_and_card_costs_in_floor_not_at_checkout():
    b = guarded_generate(guarded_row())
    assert all(m['s'] == '0' for m in sp.strategy_settings(spine_settings())[1]['methods'].values())
    # K=200, GP=100, q=10: A=1/1.2-.035; card adds .20 => 300.20/(10*A)=37.602... ->37.61.
    methods = sp.strategy_settings(spine_settings())[1]['methods']
    got = pe.strategy_floor(D(200),10,D('.2'),D(0),D(100),D(0),methods)
    assert got['floor'] == D('37.61') and got['binding_method'] == 'stripe'
    assert b['floors'][0]['binding_method'] == 'stripe'


def test_b060_fx_conversion_cost_added_when_currency_differs():
    methods = {'stripe': {'s':'0','phi':'.035','f':'.20','fx_phi':'.02'}}
    # 300.20/(10*(1/1.2-.055))=38.569... ->38.57; domestic=37.61.
    args = (D(200),10,D('.2'),D(0),D(100),D(0),methods)
    assert pe.strategy_floor(*args,quote_currency='EUR',settlement_currency='GBP')['floor'] == D('38.57')
    assert pe.strategy_floor(*args,quote_currency='GBP',settlement_currency='GBP')['floor'] == D('37.61')
    methods['stripe']['fx_phi'] = None
    assert pe.strategy_floor(*args,quote_currency='EUR',settlement_currency='GBP')['reason'] == 'fx_cost_unconfirmed'


def test_b061_rates_carry_their_source():
    for method in sp.strategy_settings(spine_settings())[1]['methods'].values():
        assert method['rate_source'] and method['status'] in {'founder','proposed','provisional','unconfirmed'}


def test_b062_bank_transfer_costs_nothing():
    bank = sp.strategy_settings(spine_settings())[1]['methods']['bank']
    assert all(D(bank[k]) == 0 for k in ('s','phi','f'))
    assert pe.strategy_floor(D(200),10,D('.2'),D(0),D(100),D(0),{'bank':bank})['floor'] == D(36)


def test_b059_b062_bank_discount_headroom():
    # floor_bank=98, p=100 => 2%; floor_bank=99 =>1%; floor_bank=101 =>0%.
    for floor, want in [('98','.02'),('99','.01'),('101','0')]:
        assert sp.strategy_bank_discount(D(floor),D(100),D('.02')) == D(want)
    b = guarded_generate(guarded_row())
    assert b['bank_discount_label'] == 'Bank transfer discount'
    assert b['bank_discount_max'] == b['floors'][0]['bank_discount_max']


@pytest.mark.parametrize('field',['amazon_inc','supplier_price','dhl','public_price'])
def test_upf2_upm2_type_mismatch_negative_control(field):
    r = guarded_row(); r['input_metadata'][field]['value_type'] = 'text'
    b = guarded_generate(r)
    assert 'input_type_mismatch' in b['flags'] and not b['with_band'] and not b['floors']


@pytest.mark.parametrize('field',['amazon_inc','supplier_price','dhl','public_price'])
def test_upf7_unit_missing_negative_control(field):
    r = guarded_row(); r['input_metadata'][field].pop('currency')
    b = guarded_generate(r)
    assert 'input_unit_missing' in b['flags'] and not b['floors']


@pytest.mark.parametrize('field',['amazon_inc','supplier_price','dhl','public_price'])
@pytest.mark.parametrize('key',['confidence','observed_at'])
def test_upf6_null_metadata_negative_control(field,key):
    r=guarded_row(); r['input_metadata'][field][key]=None
    b=guarded_generate(r)
    assert 'input_stale_or_unknown' in b['flags'] and not b['with_band']


def test_b008_b013_b014_b015_b016_b017_b034_feasible_grid_per_route():
    b = guarded_generate(guarded_row())
    assert b['route'] == {'supplier':'EU','stock':'EU','customer':'UK'}
    for f in b['floors']:
        assert all(price >= f['floor'] for price in f['feasible_grid_prices'])
    r=guarded_row(); r.pop('input_receipt_ids')
    assert 'spine_input_unlinked' in guarded_generate(r)['flags']


def test_b068_duty_only_when_recorded():
    clean=guarded_generate(guarded_row())
    r=guarded_row(); r['workings'].pop('duty_unit'); r['workings']['duty_unit_gbp']='5'
    r['input_metadata']['duty'] = dict(r['input_metadata']['supplier_price'])
    charged=guarded_generate(r)
    assert charged['floors'][0]['floor'] > clean['floors'][0]['floor']


def test_two_neutral_profiles_and_settings_changes():
    r=guarded_row(); a=guarded_generate(r)
    cfg=spine_settings(); cfg['settings_version']='settings-v2'; cfg['values']['payment_allowance_pct']=4
    b=generate([r],pricing_settings=cfg)['bands'][0]
    assert b['floors'][0]['floor'] > a['floors'][0]['floor']
    # Arbitrary market/group names, currency and VAT come solely from the profile export.
    cfg['markets']=[{'id':'origin','group_id':'g','currency':'USD','vat_regime':{'kind':'none'}},
                    {'id':'destination','group_id':'g','currency':'USD','vat_regime':{'kind':'none'}}]
    r.update(supplier_location='origin',stock_location='origin',customer_location='destination')
    r['supplier_choice']['chosen'].update(country='origin',currency='USD',price='10')
    r['quantity_proof']['routes']={'destination':[{'from':1,'to':4,'dhl_total_top':'0'}]}
    for key,meta in r['input_metadata'].items():
        if key not in ('stock','pack'): meta['currency']='USD'
    cfg['values']['min_gp_same_market_lot']=100
    cfg['settlement_market']='destination'
    r['money_fx'] = dict(r['input_metadata']['public_price'], from_currency='GBP', to_currency='USD', rate='1.25', source='fixture-fx')
    r['input_metadata']['dhl']['currency'] = 'USD'
    b=generate([r],pricing_settings=cfg)['bands'][0]
    assert b['currency']=='USD' and b['route_class']=='same_market' and b['with_band']


def test_no_checkout_fee_code():
    # Current pricing producers must remain read-only, even in a shallow clone.
    for name in ('set_prices.py', 'pricing_engine.py'):
        text = (Path(sp.__file__).parent / name).read_text(encoding='utf-8')
        assert 'woocommerce_cart_calculate_fees' not in text and 'add_fee(' not in text


def row():
    return guarded_row()


@pytest.mark.parametrize('broken', ['empty', 'profile', 'unknown'])
def test_q892_channel_refusal(broken):
    r, cfg = row(), spine_settings()
    if broken == 'empty':
        cfg['sales_channels'] = []
    elif broken == 'profile':
        cfg.pop('sales_channels')
    else:
        r['sales_channel'] = 'unknown'
        cfg['sales_channels'] = ['unknown']
    result = generate([r], pricing_settings=cfg)
    assert not result['bands']
    assert result['review'][0]['reason'] == 'channel_cost_unavailable'


@pytest.mark.parametrize('profile_only', [False, True])
def test_profile_without_direct_is_refused(profile_only):
    r, cfg = row(), spine_settings()
    r['sales_channel'] = 'tiktok'
    cfg['sales_channels'] = ['tiktok']
    result = generate([r], pricing_settings=cfg, profile_channels_only=profile_only)
    assert result['bands'] == []
    assert result['review'] == [{'store_id': r['store_id'], 'product_key': 17,
                                 'reason': 'channel_cost_unavailable'}]


def test_row_channel_selected_without_profile_expansion():
    from test_wp6_channel_fees import facts
    r, cfg = row(), spine_settings()
    r.update(sales_channel='tiktok', channel_fee_inputs=facts())
    cfg['sales_channels'] = ['direct', 'tiktok']
    result = generate([r], pricing_settings=cfg, profile_channels_only=False)
    assert [b['channel'] for b in result['bands']] == ['tiktok']
    assert not result['review']


@pytest.mark.parametrize('broken', ['supplier', 'expected_currency'])
def test_q892_currency_refusal(broken):
    r = row()
    if broken == 'supplier':
        r['supplier_choice']['chosen'].pop('currency')
    else:
        r['input_facts'] = [dict(r['input_metadata']['supplier_price'])]
    b = generate([r])['bands'][0]
    assert 'input_unit_missing' in b['flags'] and not b['floors']


def test_q892_floor_retains_subpenny_boundary():
    result = pe.strategy_floor(D('1.001'), 1, D(0), D(0), D(0), D(0), BANK)
    assert result['raw_floor'] == D('1.001')
    assert result['raw_floor'] <= D('1.005') < result['floor']
    assert D('1.00') < result['raw_floor']


@pytest.mark.parametrize('broken',['profile_version','markets'])
def test_profile_export_missing_fails_closed(broken):
    export=spine_settings(); export.pop(broken)
    b=generate([guarded_row()],pricing_settings=export)['bands'][0]
    assert not b['with_band'] and 'profile_unavailable' in b['flags']


def test_upf2_pdef_component_mismatch_never_uses_numeric_fact():
    r=guarded_row(); r['input_facts']=[dict(r['input_metadata']['supplier_price'],pdef_component={'value_type':'text'})]
    b=guarded_generate(r)
    assert 'input_type_mismatch' in b['flags'] and not b['floors']


def test_b069_cli_refresh_reuses_adapter_with_versioned_freshness(monkeypatch,tmp_path,request):
    import tempfile
    import set_prices_keepa
    directory=tempfile.TemporaryDirectory(prefix='wp1-refresh-test-');request.addfinalizer(directory.cleanup)
    out=Path(directory.name)
    r=guarded_row();r['current_inc']='1000'
    plan=tmp_path/'refresh-plan.json';plan.write_text(json.dumps({'rows':[r], 'identities':{'0730143315555':{'upi_status':'RESOLVED','product_key':17}}}))
    cfg=spine_settings();cfg['values']['keepa_freshness_hours']=8
    file=tmp_path/'settings-export.json';file.write_text(json.dumps(cfg))
    calls=[]
    monkeypatch.setattr(set_prices_keepa,'refresh_amazon_prices',lambda products,**kwargs:calls.append(kwargs['max_age_h']))
    monkeypatch.setattr(sp,'strategy_gp_settings',lambda:(None,'none'))
    monkeypatch.setattr(sp,'now_stamp',lambda:(NOW,'refresh'))
    assert sp.main(['bands','--plan',str(plan),'--settings-file',str(file),'--keepa-refresh','--out',str(out)])==0
    assert calls==[8]


def test_recorded_route_quote_respects_existing_quantity_cap():
    r=guarded_row();r['quantity_proof']={'cap':4,'routes':{'destination':[{'from':1,'to':10,'dhl_total_top':'20'}]}}
    assert sp.strategy_quote_total(r,5,'destination') is None


def test_b060_unknown_settlement_currency_cannot_silently_skip_conversion():
    export=spine_settings();export.pop('settlement_market',None)
    b=generate([guarded_row()],pricing_settings=export)['bands'][0]
    assert 'input_unit_missing' in b['flags'] and not b['with_band']


@pytest.mark.parametrize('role',['stock','pack','duty','fx'])
@pytest.mark.parametrize('guard,mutation,flag',[
 ('UPF2','value_type','input_type_mismatch'),('UPF7','currency','input_unit_missing'),
 ('UPF6_observed_at','observed_at','input_stale_or_unknown'),('UPF6_confidence','confidence','input_stale_or_unknown')])
def test_every_consumed_role_guard_negative_control(role,guard,mutation,flag):
    r=guarded_row()
    if role=='duty': r['workings']['duty_unit_gbp']='1'
    if role=='fx':
        r['supplier_choice']['chosen'].update(currency='EUR',price='10',fx='1')
    r['input_metadata'].setdefault(role,dict(r['input_metadata']['supplier_price']))
    r['input_metadata'][role][mutation]='text' if mutation=='value_type' else None
    b=guarded_generate(r)
    assert flag in b['flags'] and not b['with_band'] and not b['floors']


@pytest.mark.parametrize('failure',[None,'http','timeout','malformed','refused'])
def test_gp_api_precedence_typed_failure_and_redaction(monkeypatch,capsys,failure):
    import requests
    sentinel='synthetic-private-token'
    monkeypatch.setenv('GP_API_URL','https://fixture.invalid/exec')
    monkeypatch.setenv('GP_API_TOKEN',sentinel)
    monkeypatch.setenv('GP_SETTINGS_FILE','must-not-read')
    class Response:
        def raise_for_status(self):
            if failure=='http': raise requests.HTTPError(sentinel)
        def json(self):
            if failure=='malformed': return {'ok':True,'settings':{}}
            if failure=='refused': return {'ok':False,'message':sentinel}
            return {'ok':True,'settings':{'ready':True,'current':{k:str(v) for k,v in settings().items()}}}
    def post(url,**kw):
        assert kw['json']=={'action':'settings','token':sentinel} and kw['timeout']>0
        if failure=='timeout': raise requests.Timeout(sentinel)
        return Response()
    monkeypatch.setattr(requests,'post',post)
    if failure:
        with pytest.raises(sp.StrategyGPSettingsError) as caught: sp.strategy_gp_settings()
        assert sentinel not in str(caught.value) and caught.value.__suppress_context__
    else: assert sp.strategy_gp_settings()[1]=='api'
    assert sentinel not in capsys.readouterr().out+capsys.readouterr().err


@pytest.mark.parametrize('provider_metadata', [False, True])
def test_q892_refresh_never_repairs_provenance(monkeypatch, tmp_path, provider_metadata):
    import tempfile
    import set_prices_keepa
    r = row(); r['current_inc'] = '1000'
    plan = tmp_path/'refresh.json'
    plan.write_text(json.dumps({'rows':[r], 'identities':{'0730143315555':{'upi_status':'RESOLVED','product_key':17}}}))
    cfg = tmp_path/'profile.json'; cfg.write_text(json.dumps(spine_settings()))
    def refresh(products, **kwargs):
        fresh = {'source':'keepa_live','price_inc_vat':'1000'}
        if provider_metadata:
            fresh['input_metadata'] = dict(r['input_metadata']['amazon_inc'])
            fresh['input_metadata'].pop('currency')
        products[0]['amazon'] = fresh
    monkeypatch.setattr(set_prices_keepa, 'refresh_amazon_prices', refresh)
    monkeypatch.setattr(sp, 'strategy_gp_settings', lambda:(settings(),'file'))
    monkeypatch.setattr(sp, 'now_stamp', lambda:(NOW,'q892'))
    with tempfile.TemporaryDirectory(prefix='q892-refresh-') as out:
        assert sp.main(['bands','--plan',str(plan),'--settings-file',str(cfg),'--keepa-refresh','--out',out]) == 0
        b = json.loads((Path(out)/'bands_q892.json').read_text())['bands'][0]
        assert 'input_unit_missing' in b['flags'] and not b['floors']


def test_q892_ceiling_uses_raw_floor(monkeypatch):
    original = pe.strategy_floor
    def floor(*args, **kwargs):
        return original(D('1.001') * args[1], args[1], D(0), D(0), D(0), D(0), BANK)
    monkeypatch.setattr(pe, 'strategy_floor', floor)
    r = row(); r['amazon_inc'] = '1.005'
    b = generate([r])['bands'][0]
    assert b['q_min_feasible'] == 1
    assert b['floors'][0]['break_even_at_ceiling']
    assert not b['floors'][0]['feasible_grid_prices']


def test_q892_channel_fees_use_only_h04_facts(monkeypatch):
    from test_wp6_channel_fees import facts
    r, cfg, seen = row(), spine_settings(), []
    r.update(sales_channel='tiktok', category='untrusted-row-category', channel_fee_inputs=facts())
    cfg['sales_channels'] = ['direct', 'tiktok']
    monkeypatch.setattr(sp, 'strategy_channel_cost', lambda route, price: seen.append(route) or D(1))
    assert generate([r], pricing_settings=cfg)['bands'][0]['with_band']
    assert seen == [facts()[0] | {'sales_channel': 'tiktok'}]


def test_q892_b005_spine_separate_bands_preserve_direct_floor():
    from test_wp6_channel_fees import facts
    r, cfg = row(), spine_settings()
    r.update(sales_channel='unknown', channel_fee_inputs=facts())
    cfg['sales_channels'] = ['direct', 'tiktok']
    result = generate([r], pricing_settings=cfg, profile_channels_only=True)
    assert [b['channel'] for b in result['bands']] == ['direct', 'tiktok']
    assert not result['review']
    cfg['sales_channels'] = ['direct']
    direct = generate([r], pricing_settings=cfg, profile_channels_only=True)['bands'][0]
    assert result['bands'][0] == direct
    assert result['bands'][1]['floors'][0]['raw_floor'] > direct['floors'][0]['raw_floor']


@pytest.mark.parametrize('regime', [{'rate': '.2'}, {'kind': 'none'},
    {'rule_ref': 'scripts/cloud/founder_vat_rule.py:rate_for', 'destination': 'UK'}])
@pytest.mark.parametrize('origin', [None, '', '   ', 'unknown'])
def test_q892_missing_origin_never_routes_on_stock(regime, origin):
    r = guarded_row(); cfg = spine_settings()
    cfg['markets'][1]['vat_regime'] = regime
    r['supplier_location'] = origin
    r['supplier_choice']['chosen'].pop('country')
    r['stock_location'] = 'UK'
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert 'origin_unavailable' in b['flags']
    assert b['route_class'] is None
    assert not b['with_band'] and not b['floors']


def euro_legacy_row(role, source_currency, fx):
    r = guarded_row(); cfg = spine_settings()
    for market in cfg['markets']:
        market['currency'] = 'EUR'
    for name, meta in r['input_metadata'].items():
        if name not in ('stock', 'pack'): meta['currency'] = 'EUR'
    supplier = r['supplier_choice']['chosen']
    supplier.update(currency='EUR', price='10')
    if role == 'supplier_price':
        supplier.pop('price')
        supplier['currency'] = source_currency
    else:
        r['workings'].pop('duty_unit')
        r['workings']['duty_unit_gbp'] = '5'
        r['input_metadata']['duty'] = dict(r['input_metadata']['public_price'])
    r['input_metadata'][role]['currency'] = source_currency
    if fx:
        supplier['fx'] = '2'
        r['input_metadata']['fx'] = dict(r['input_metadata']['public_price'],
            from_currency='GBP', to_currency='EUR')
    return r, cfg


@pytest.mark.parametrize('role', ['supplier_price', 'duty'])
@pytest.mark.parametrize('fx', [False, True])
def test_q892_legacy_gbp_cannot_be_relabelled(role, fx):
    r, cfg = euro_legacy_row(role, 'EUR', fx)
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert 'legacy_gbp_currency_unproven' in b['flags']
    assert not b['with_band'] and not b['floors']


@pytest.mark.parametrize('role', ['supplier_price', 'duty'])
def test_q892_legacy_gbp_requires_fx(role):
    r, cfg = euro_legacy_row(role, 'GBP', False)
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert 'g15_no_fx' in b['flags']
    assert not b['with_band'] and not b['floors']


@pytest.mark.parametrize('role', ['supplier_price', 'duty'])
def test_q892_legacy_gbp_converts_through_fx_role(role):
    r, cfg = euro_legacy_row(role, 'GBP', True)
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert b['with_band']
    neutral, _ = euro_legacy_row(role, 'EUR', False)
    if role == 'supplier_price':
        neutral['supplier_choice']['chosen']['price'] = '20'
    else:
        neutral['workings']['duty_unit'] = '10'
    expected = generate([neutral], pricing_settings=cfg)['bands'][0]
    assert b['floors'] == expected['floors']


@pytest.mark.parametrize('role', ['supplier_price', 'duty'])
@pytest.mark.parametrize('fault', ['missing_source_unit', 'wrong_pair', 'stale', 'wrong_type', 'not_value'])
def test_q892_legacy_conversion_requires_full_provenance(role, fault):
    r, cfg = euro_legacy_row(role, 'GBP', True)
    if fault == 'missing_source_unit':
        r['input_metadata'][role].pop('currency')
    elif fault == 'wrong_pair':
        r['input_metadata']['fx']['from_currency'] = 'USD'
    elif fault == 'stale':
        r['input_metadata']['fx']['observed_at'] = '2026-01-01T00:00:00Z'
    elif fault == 'wrong_type':
        r['input_metadata']['fx']['value_type'] = 'string'
    else:
        r['input_metadata']['fx']['state'] = 'UNKNOWN'
    b = generate([r], pricing_settings=cfg)['bands'][0]
    assert not b['with_band'] and not b['floors']


@pytest.mark.parametrize('excess_microseconds', [1, 1000000, 3600000000])
def test_q892_supplier_cost_seven_day_boundary(excess_microseconds, monkeypatch):
    from datetime import timedelta
    parse_settings = sp.strategy_settings
    for setting in (2160, 168):
        cfg = spine_settings()
        version, policies = parse_settings(cfg)
        policies['values']['input_cost_freshness_hours'] = setting
        monkeypatch.setattr(sp, 'strategy_settings', lambda export: (version, policies))
        r = guarded_row()
        r['input_metadata']['supplier_price']['observed_at'] = (NOW - timedelta(hours=168)).isoformat()
        accepted = generate([r], pricing_settings=cfg)['bands'][0]
        assert accepted['with_band'] and accepted['floors']
        r['input_metadata']['supplier_price']['observed_at'] = (
            NOW - timedelta(hours=168, microseconds=excess_microseconds)).isoformat()
        refused = generate([r], pricing_settings=cfg)['bands'][0]
        assert 'input_stale_or_unknown' in refused['flags']
        assert not refused['with_band'] and not refused['floors']


def test_q892_freshness_registry_and_migration_cap():
    registry = json.loads((sp.ROOT / 'config/crm_admin_controls.json').read_text())
    group = next(g for g in registry['groups'] if g['key'] == 'pricing')
    field = next(c for c in group['editable'] if c['column'] == 'input_cost_freshness_hours')
    assert field['max'] == 168
    from tests.linked_app_tracer.migration_cycle import load_migration
    statements = []
    migration = load_migration(sp.ROOT / 'services/crm_api/migrations/proposed/20261207_0132_pricing_input_freshness.py', statements.append)
    assert migration.FROZEN_FIELDS[0]['max'] == 168
    migration.upgrade()
    assert 'BETWEEN 1 AND 168)' in statements[0]


@pytest.mark.parametrize('channel', ['direct', 'tiktok', 'amazon_fba'])
def test_band_bounds_reuse_declared_channel_grid(channel, monkeypatch):
    cfg = spine_settings(); cfg['sales_channels'] = list(dict.fromkeys(['direct', channel]))
    cfg['values']['undercut_grid_min_pct'] = 1
    monkeypatch.setattr(sp, 'strategy_channel_cost', lambda route, price: D(0))
    r = row(); r['sales_channel'] = channel
    from test_wp6_channel_fees import facts
    r['channel_fee_inputs'] = facts()
    b = generate([r], pricing_settings=cfg)['bands'][0]
    quotable = [f for f in b['floors'] if f.get('feasible_grid_prices')]
    chosen = next(f for f in quotable if f['q'] == b['band_quantity'])
    prices = chosen['feasible_grid_prices']
    assert b['channel'] == channel
    assert b['band_upper'] == max(prices)
    assert b['band_upper'] != b['effective_ceiling']
    assert b['band_lower'] == min(prices)
    assert b['floor'] == chosen['floor']
    assert b['floor'] <= b['band_lower'] <= b['band_upper']


def test_band_bounds_absent_for_unquotable_grid(monkeypatch):
    original = pe.strategy_floor
    def floor(*args, **kwargs):
        return original(*args, **kwargs) | {'floor': D('999.01'), 'raw_floor': D('999.001')}
    monkeypatch.setattr(pe, 'strategy_floor', floor)
    cfg = spine_settings(); cfg['values']['undercut_grid_min_pct'] = 1
    b = generate([row()], pricing_settings=cfg)['bands'][0]
    assert not b['with_band']
    assert 'band_grid_unavailable' in b['flags']
    assert b['channel'] == 'direct'
    assert all(b[k] is None for k in ('band_upper', 'band_lower', 'floor', 'band_quantity'))


@pytest.mark.parametrize('value', ['0', '-1', 'Infinity', 'NaN'])
def test_band_bounds_invalid_floor_refuses(value, monkeypatch):
    original = pe.strategy_floor
    def floor(*args, **kwargs):
        return original(*args, **kwargs) | {'floor': D(value), 'raw_floor': D('0')}
    monkeypatch.setattr(pe, 'strategy_floor', floor)
    b = generate([row()])['bands'][0]
    assert not b['with_band'] and 'band_bounds_invalid' in b['flags']
    assert all(b[k] is None for k in ('band_upper', 'band_lower', 'floor', 'band_quantity'))


def test_band_quantity_keeps_bulk_floor_separate(monkeypatch):
    original = pe.strategy_floor
    def floor(*args, **kwargs):
        value = D('80') if args[1] == 50 else D('100')
        return original(*args, **kwargs) | {'floor': value, 'raw_floor': value}
    monkeypatch.setattr(pe, 'strategy_floor', floor)
    monkeypatch.setattr(pe, 'strategy_grid', lambda *args: (D('.15'),))
    r = row(); r['amazon_inc'] = '100'
    r['stock'] = r['supplier_choice']['chosen']['stock'] = 50
    r['quantity_proof'] = {'base_uk': [{'from': 1, 'to': 50, 'dhl_total_top': '0', 'ok': True}]}
    b = generate([r])['bands'][0]
    assert b['band_quantity'] == 50
    assert b['band_lower'] == D('85') and b['floor'] == D('80')
    assert b['floors'][0]['q'] == 1 and b['floors'][0]['floor'] == D('100')
    assert b['floors'][0]['feasible_grid_prices'] == []


def test_band_bounds_absent_for_blocked_row():
    r = row(); r['input_metadata']['supplier_price']['confidence'] = None
    b = generate([r])['bands'][0]
    assert not b['with_band']
    assert b['channel'] == 'direct'
    assert all(b[k] is None for k in ('band_upper', 'band_lower', 'floor'))


def test_band_bounds_include_later_quotable_quantity(monkeypatch):
    original = pe.strategy_floor
    def floor(*args, **kwargs):
        result = original(*args, **kwargs)
        if args[1] == 1:
            result.update(floor=D('999.01'), raw_floor=D('999.001'))
        return result
    monkeypatch.setattr(pe, 'strategy_floor', floor)
    cfg = spine_settings(); cfg['values']['undercut_grid_min_pct'] = 1
    b = generate([row()], pricing_settings=cfg)['bands'][0]
    assert b['q_min_feasible'] == 1 and not b['floors'][0]['feasible_grid_prices']
    chosen = next(f for f in b['floors'] if f['q'] == b['band_quantity'])
    prices = chosen['feasible_grid_prices']
    assert b['band_upper'] == max(prices)
    assert b['floor'] <= b['band_lower'] == min(prices)


@pytest.mark.parametrize('blocked', [False, True])
def test_band_vat_basis_and_preserved_invariants(blocked):
    r = row()
    if blocked:
        r['input_metadata']['supplier_price']['confidence'] = None
    current = generate([r])
    b = current['bands'][0]
    assert b.get('vat_basis') == 'INCL_VAT'
    assert b['with_band'] is (not blocked)
    if blocked:
        assert all(b[k] is None for k in ('band_upper', 'band_lower', 'floor'))
    if not blocked:
        chosen = next(f for f in b['floors'] if f['q'] == b['band_quantity'])
        assert b['band_upper'] == max(chosen['feasible_grid_prices'])
        assert b['band_lower'] == min(chosen['feasible_grid_prices'])
        assert b['floor'] == chosen['floor']
        assert b['band_upper'] in b['grid_prices']
