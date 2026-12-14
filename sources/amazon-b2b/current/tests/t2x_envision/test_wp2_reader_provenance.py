"""Offline source packets; negative controls never expose monetary values."""
from datetime import timedelta
from decimal import Decimal

import pytest
from test_strategy_bands import NOW, sp, spine_settings, guarded_row, generate
import set_prices_sources as sources


def approved():
    export = spine_settings()
    export['values'].update(pricing_confidence_approved=True, confidence_direct=1,
                            confidence_refused=0, fx_freshness_hours=24,
                            fx_authoritative_source='fixture-fx')
    return export


def packet(**changes):
    return dict(state='VALUE', authoritative=True, direct=True, currency='AAA',
                observed_at=NOW.isoformat(), source_id='immutable:fixture:1',
                value_type='number', expected_value_type='number',
                **dict({'settings_version': approved()['settings_version'], 'confidence': 1}, **changes))


@pytest.mark.parametrize('mutation,reason', [({'settings_version':'OLD'}, 'SETTINGS_VERSION_MISMATCH'),
    ({'settings_version':None}, 'SETTINGS_VERSION_MISSING'), ({'confidence':None}, 'CONFIDENCE_MISSING'),
    *[({'confidence':v}, 'CONFIDENCE_INVALID') for v in (True, False, '1', -1, 1.01, float('nan'), float('inf'))]])
def test_qa_provenance_reproductions_never_reach_band(mutation, reason):
    from pricing_provenance import input_metadata
    good = packet(); good['currency'] = 'GBP'
    row = guarded_row()
    row['input_metadata']['supplier_price'] = input_metadata(1, good, approved(), now=NOW, role='supplier_price')
    assert generate([row], pricing_settings=approved())['bands'][0]['with_band']
    proof = packet(**mutation)
    proof['currency'] = 'GBP'
    if mutation.get('confidence', 1) is None: proof.pop('confidence')
    offer = dict(currency='GBP', price=1, provenance=proof)
    block, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=approved())
    meta = block['input_metadata']['supplier_price']
    assert meta['state'] == reason
    assert meta['settings_version'] == proof.get('settings_version')
    assert meta['confidence'] is None
    row = guarded_row()
    row['input_metadata']['supplier_price'] = meta
    assert not generate([row], pricing_settings=approved())['bands'][0]['with_band']


@pytest.mark.parametrize('case', ['stale_feed', 'estimated_quote', 'missing_fx', 'switch_off', 'type_mismatch', 'missing_version', 'missing_date'])
def test_wp2_refusal_negative_control(case):
    from pricing_provenance import input_metadata
    settings, source = approved(), packet()
    if case == 'stale_feed': source['observed_at'] = (NOW-timedelta(days=8)).isoformat()
    if case == 'estimated_quote': source['direct'] = False
    if case == 'missing_fx': settings['values']['fx_authoritative_source'] = ''
    if case == 'switch_off': settings['values']['pricing_confidence_approved'] = False
    if case == 'type_mismatch': source['pdef_component'] = {'value_type': 'text'}
    if case == 'missing_version': source['source_id'] = None
    if case == 'missing_date': source['observed_at'] = None
    meta = input_metadata(1, source, settings, now=NOW, role='fx' if case == 'missing_fx' else 'supplier_price')
    assert meta['confidence'] is None if case == 'switch_off' else meta['confidence'] == 0
    if case != 'switch_off': assert meta['state'] != 'VALUE'
    if case == 'type_mismatch': assert meta['pdef_component']['value_type'] == 'text'


def test_wp2_direct_dated_positive_and_unapproved_negative_control():
    from pricing_provenance import input_metadata
    before = packet()
    meta = input_metadata(1, before, approved(), now=NOW, role='supplier_price')
    assert meta['state'] == 'VALUE' and meta['confidence'] == 1
    assert meta['source_id'] == before['source_id'] and meta['observed_at'] == before['observed_at']
    assert input_metadata(1, before, None, now=NOW, role='supplier_price')['confidence'] is None


@pytest.mark.parametrize('value', [True, float('nan'), 'not-a-number'])
def test_wp2_nonnumeric_source_negative_control(value):
    from pricing_provenance import input_metadata
    meta = input_metadata(value, packet(), approved(), now=NOW, role='pack')
    assert meta['state'] != 'VALUE' and meta['confidence'] == 0


def test_wp2_invalid_settings_version_negative_control():
    from pricing_provenance import input_metadata
    settings = approved()
    settings['settings_version'] = 1
    assert input_metadata(1, packet(), settings, now=NOW, role='supplier_price')['confidence'] is None


def test_wp2_history_and_summary_preserve_metadata():
    offer = dict(supplier='fixture', currency='AAA', price=1, stock=2, unit=1,
                 updated=NOW.isoformat(), product_id='p', source='fixture', provenance=packet(),
                 stock_provenance=dict(packet(), currency='count', confidence=1),
                 pack_provenance=dict(packet(), currency='count', confidence=1))
    block, _ = sources.supplier_block(offer, {}, NOW, {'run_id': 'run1'}, pricing_settings=approved())
    assert block['input_metadata']['supplier_price']['source_id']
    assert block['input_metadata']['stock']['currency'] == 'count'
    result = sp.offer_summary({'offer': block, 'cost': Decimal(1), 'stock': 2}, 1)
    assert result['input_metadata'] == block['input_metadata']


def test_wp2_quote_metadata_preserves_legacy_return_and_refuses_scalar():
    client = object.__new__(sp.QuoteClient)
    client.cache = {}
    client.ask = lambda *args: {'1': {'total': '3', 'input_metadata': packet()}, '2': '4'}
    result = client.quotes_with_metadata(1, Decimal(1), [1, 2], pricing_settings=approved(), now=NOW)
    assert result[1]['input_metadata']['dhl']['confidence'] == 1
    assert result[2]['input_metadata']['dhl']['state'] != 'VALUE'
    assert client.quotes(1, Decimal(1), [1, 2]) == {1: Decimal(3), 2: Decimal(4)}


def test_wp2_amazon_source_timestamp_not_fetch_time_negative_control():
    obs = sources.dynamic_buy_box('fixture', {'Current': 100, 'Shipping': 0, 'Landing Shape': 'api_minor_units_v1'}, NOW)
    block, _ = sources.amazon_block(obs, NOW, pricing_settings=approved())
    assert block is None or block['input_metadata']['amazon_inc']['state'] != 'VALUE'


def test_wp2_bands_switch_off_negative_control():
    export = approved()
    export['values']['pricing_confidence_approved'] = False
    result = generate([guarded_row()], pricing_settings=export)['bands'][0]
    assert not result['floors'] and 'input_stale_or_unknown' in result['flags']


@pytest.mark.parametrize('mutation', [{'state':'PROVIDER_NULL'}, {'direct':False}, {'authoritative':False}])
def test_wp2_history_does_not_upgrade_refusal_negative_control(mutation):
    offer = dict(currency='AAA', price=1, stock=2, updated=NOW.isoformat(), product_id='p', provenance=packet())
    offer['provenance'].update(mutation)
    block, _ = sources.supplier_block(offer, {}, NOW, {'run_id':'r'}, pricing_settings=approved())
    assert block['input_metadata']['supplier_price']['state'] != 'VALUE'
    assert block['input_metadata']['supplier_price']['confidence'] == 0


def test_wp2_feed_stock_override_does_not_reuse_db_proof_negative_control():
    product = {'problems':[], 'supplier':{'price':1, 'stock':2, 'currency':'AAA',
                'input_metadata':{'stock':packet()}}, 'offers':[]}
    result = sources.apply_feed(product, {'row':1,'stock':3}, None, NOW, NOW)
    assert result['supplier']['input_metadata']['stock']['state'] != 'VALUE'


def test_wp2_refresh_original_evidence_can_be_revalidated_with_settings():
    obs = sources.dynamic_buy_box('fixture', {'Current':100,'Shipping':0,'Last Update':int((NOW-sources.KEEPA_EPOCH).total_seconds()/60)}, NOW)
    block, _ = sources.amazon_block(obs, NOW)
    from pricing_provenance import input_metadata
    meta = input_metadata(block['price_inc_vat'], block['source_provenance'], approved(), now=NOW, role='amazon_inc')
    assert meta['confidence'] is None and meta['state'] == 'SETTINGS_VERSION_MISSING'


def test_wp2_load_inputs_refresh_uses_approved_version_negative_control(monkeypatch):
    monkeypatch.setattr(sources, 'build_product', lambda *args, **kwargs: {'ean13':'0730143315555','supplier':None,'amazon':None,'problems':[]})
    def refresh(products):
        obs = sources.dynamic_buy_box('fixture', {'Current':100,'Shipping':0,'Last Update':int((NOW-sources.KEEPA_EPOCH).total_seconds()/60)}, NOW)
        products[0]['amazon'] = sources.amazon_block(obs, NOW)[0]
        return {}
    result = sources.load_inputs(['0730143315555'], refresh_amazon=True, now=NOW,
        gatherer=lambda *args: {}, fx_resolver=lambda *args: {}, refresher=refresh, pricing_settings=approved())
    meta = result[0]['amazon']['input_metadata']['amazon_inc']
    assert meta['confidence'] is None and meta['settings_version'] is None
    assert meta['state'] == 'SETTINGS_VERSION_MISSING'


@pytest.mark.parametrize('mutation', ['stale', 'unnamed'])
def test_wp2_band_money_fx_negative_control(mutation):
    export = approved()
    row = guarded_row()
    export['markets'][1]['currency'] = 'BBB'
    row['supplier_choice']['chosen'].update(price='10',currency='BBB')
    for role, meta in row['input_metadata'].items():
        if role not in ('stock','pack'): meta['currency'] = 'BBB'
    row['workings']['duty_unit_gbp'] = '1'
    row['input_metadata']['duty'] = dict(row['input_metadata']['public_price'], currency='GBP')
    row['supplier_choice']['chosen']['fx'] = '1'
    row['money_fx'] = dict(row['input_metadata']['public_price'], rate='1', from_currency='GBP', to_currency='BBB', source='fixture-fx')
    if mutation == 'stale': row['money_fx']['observed_at'] = (NOW-timedelta(hours=25)).isoformat()
    else: export['values']['fx_authoritative_source'] = ''
    row['input_metadata']['fx'] = row['money_fx']
    result = generate([row], pricing_settings=export)['bands'][0]
    assert not result['with_band'] and 'g15_no_fx' in result['flags']


@pytest.mark.parametrize('field', ['state', 'authoritative', 'direct', 'value_type', 'expected_value_type'])
def test_history_missing_contract_field(field):
    proof = packet()
    del proof[field]
    offer = dict(currency='AAA', price=1, stock=2, unit=1, updated=NOW.isoformat(), product_id='p', provenance=proof)
    block, _ = sources.supplier_block(offer, {}, NOW, {'run_id':'r'}, pricing_settings=approved())
    meta = block['input_metadata']['supplier_price']
    assert meta['state'] == 'PROVENANCE_MISSING'
    assert meta['confidence'] != 1


@pytest.mark.parametrize('role', ['supplier_price', 'stock', 'pack'])
@pytest.mark.parametrize('field', ['currency','state','direct','authoritative','value_type','expected_value_type','confidence','observed_at','source_id'])
def test_summary_deletion_control(role, field):
    metadata = {r: dict(packet(), confidence=1) for r in ('supplier_price','stock','pack')}
    del metadata[role][field]
    result = sp.offer_summary({'offer': {'input_metadata':metadata}, 'cost':None, 'stock':None}, 1)
    assert result['input_metadata'][role]['state'] != 'VALUE'
    assert result['input_metadata'][role]['confidence'] != 1


def test_summary_missing_role_control():
    result = sp.offer_summary({'offer': {'input_metadata':{'stock':dict(packet(), confidence=1)}}, 'cost':None, 'stock':None}, 1)
    assert result['input_metadata']['supplier_price']['state'] == 'PROVENANCE_MISSING'


@pytest.mark.parametrize('role', ['supplier_price','stock','pack','amazon_inc','fx','dhl'])
@pytest.mark.parametrize('field', ['currency','state','direct','authoritative','value_type','expected_value_type','observed_at','source_id','confidence'])
def test_reader_gate_deletion_control(role, field):
    from pricing_provenance import input_metadata
    proof, settings = packet(), approved()
    if role == 'fx': proof['source'] = 'fixture-fx'
    if field == 'confidence':
        del settings['values']['confidence_direct']
    else:
        del proof[field]
    meta = input_metadata(1, proof, settings, now=NOW, role=role)
    assert meta['confidence'] != 1
    if field != 'confidence': assert meta['state'] != 'VALUE'


def test_typed_reader_refusal_counts():
    rows = [{'input_metadata': {str(i): {'state': reason} for i, reason in enumerate(
        ['PROVENANCE_MISSING','UNKNOWN_CONTRACT','STALE_OR_UNDATED','FX_SOURCE_UNAPPROVED','PROVENANCE_MISSING','VALUE'])}}]
    assert sp.reader_refusal_counts(rows) == dict(PROVENANCE_MISSING=2, UNKNOWN_CONTRACT=1,
        STALE_OR_UNDATED=1, FX_SOURCE_UNAPPROVED=1)


@pytest.mark.parametrize('reader', ['supplier','stock','pack','keepa','fx'])
@pytest.mark.parametrize('field', ['currency','state','direct','authoritative','value_type','expected_value_type','observed_at','source_id','confidence'])
def test_adapter_deletion_control(reader, field):
    proof, settings = packet(), approved()
    if field == 'confidence':
        del settings['values']['confidence_direct']
    else:
        del proof[field]
    if reader in ('supplier','stock','pack'):
        block, _ = sources.supplier_block(dict(currency='AAA',price=1,stock=1,unit=1,updated=NOW.isoformat(),product_id='p',provenance=proof), {}, NOW, {'run_id':'r'}, pricing_settings=settings)
        meta = block['input_metadata']['supplier_price' if reader == 'supplier' else reader]
    elif reader == 'keepa':
        block, _ = sources.amazon_block(dict(price_inc_vat=1,observed=NOW,source='fixture',provenance=proof), NOW, pricing_settings=settings)
        meta = block['input_metadata']['amazon_inc']
    else:
        block, _ = sources.supplier_block(dict(currency='EUR',price=1,provenance=packet()), dict(rate=1,source='fixture-fx',observed_utc=NOW.isoformat(),provenance=proof), NOW, {}, pricing_settings=settings)
        meta = block['input_metadata']['fx']
    if field != 'confidence': assert meta['state'] != 'VALUE'
    assert meta['confidence'] != 1


@pytest.mark.parametrize('currency', ['', '   '])
def test_supplier_blank_currency_not_repaired(currency):
    proof = packet()
    proof['currency'] = currency
    block, _ = sources.supplier_block(dict(currency='AAA',price=1,stock=1,unit=1,provenance=proof), {}, NOW, {}, pricing_settings=approved())
    assert all(block['input_metadata'][r]['state'] != 'VALUE' for r in ('supplier_price','stock','pack'))


@pytest.mark.parametrize("field", ["currency", "state", "direct", "authoritative", "value_type", "expected_value_type", "observed_at", "source_id", "confidence"])
def test_dhl_wrapper_missing_provenance(field):
    proof, settings = packet(), approved()
    if field == "confidence":
        del settings["values"]["confidence_direct"]
    else:
        del proof[field]
    client = object.__new__(sp.QuoteClient)
    client.cache = {}
    client.ask = lambda *args: {"1": {"total": "3", "input_metadata": proof}}
    meta = client.quotes_with_metadata(1, Decimal(1), [1], pricing_settings=settings, now=NOW)[1]["input_metadata"]["dhl"]
    if field != "confidence": assert meta["state"] != "VALUE"
    assert meta["confidence"] != 1


@pytest.mark.parametrize("dated", [True, False])
def test_live_keepa_date_provenance(dated):
    from set_prices_keepa import buy_box_from_record
    record = {"asin": "fixture", "stats": {"current": [100] * 19}}
    if dated:
        record["lastUpdate"] = int((NOW-sources.KEEPA_EPOCH).total_seconds()/60)
    obs = buy_box_from_record(record, NOW)
    block, _ = sources.amazon_block(obs, NOW, pricing_settings=approved())
    meta = block["input_metadata"]["amazon_inc"]
    assert meta["state"] == ("SETTINGS_VERSION_MISSING" if dated else "UNKNOWN_CONTRACT")
    assert meta["confidence"] is None


@pytest.mark.parametrize('role', ['duty','public_price','amazon_inc','supplier_price','stock','pack','dhl'])
@pytest.mark.parametrize('field', ['currency','state','direct','authoritative','value_type','expected_value_type','observed_at','source_id','confidence'])
def test_band_wrapper_deletion_control(role, field):
    row = guarded_row()
    row['workings']['duty_unit_gbp'] = '1'
    row['input_metadata']['duty'] = dict(packet(), currency='GBP', confidence=1)
    for name, meta in row['input_metadata'].items():
        meta.update(direct=True, authoritative=True, source_id='fixture:1', pdef_component={'value_type':'number'})
    positive = generate([row], pricing_settings=approved())['bands'][0]
    assert positive['with_band']
    del row['input_metadata'][role][field]
    result = generate([row], pricing_settings=approved())['bands'][0]
    assert not result['with_band']


def test_component_wrapper_requires_explicit_expected_currency():
    row = guarded_row()
    for meta in row['input_metadata'].values():
        meta.update(direct=True, authoritative=True, source_id='fixture:1')
    row['input_facts'] = [dict(packet(), currency='GBP', expected_currency='GBP', confidence=1)]
    assert generate([row], pricing_settings=approved())['bands'][0]['with_band']
    del row['input_facts'][0]['expected_currency']
    assert not generate([row], pricing_settings=approved())['bands'][0]['with_band']


def test_conflicting_expected_type_refused():
    from pricing_provenance import input_metadata
    proof = packet()
    proof.update(expected_value_type='text', pdef_component={'value_type':'number'})
    meta = input_metadata(1, proof, approved(), now=NOW, role='supplier_price')
    assert meta['state'] == 'TYPE_MISMATCH'
    assert meta['confidence'] == 0


def test_fx_provenance_pair_is_not_repaired():
    proof = packet()
    fx = dict(rate=1, source='fixture-fx', provenance=proof)
    offer = dict(currency='EUR', price=1, provenance=packet())
    block, _ = sources.supplier_block(offer, fx, NOW, {}, pricing_settings=approved())
    meta = block['input_metadata']['fx']
    assert all(key not in meta for key in ('from_currency', 'to_currency', 'source'))


@pytest.mark.parametrize('module', ['set_prices.py','set_prices_sources.py','set_prices_keepa.py'])
def test_core_currency_codes_are_configured(module):
    import ast
    from pathlib import Path
    tree = ast.parse((Path('scripts/t2x_envision') / module).read_text())
    assert not any(isinstance(n, ast.Constant) and n.value in ('GBP','EUR','USD')
                   for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str))


@pytest.mark.parametrize('present', [False, True])
def test_reject_independent_quantity_proof(present):
    offer = dict(price=1, currency='AAA', provenance=packet())
    if present: offer.update(stock=2, unit=1)
    block, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=approved())
    for role in ('stock', 'pack'):
        assert block['input_metadata'][role]['state'] == 'PROVENANCE_MISSING'


@pytest.mark.parametrize('shipping', [None, 'bad', False, -1, float('inf')])
def test_reject_shipping_default(shipping):
    data = {'Current':100, 'Shipping':shipping, 'Last Update':100}
    assert sources.dynamic_buy_box('fixture', data, NOW) is None


def test_explicit_zero_shipping_is_source_value():
    obs = sources.dynamic_buy_box('fixture', {'Current':100, 'Shipping':0, 'Last Update':100}, NOW)
    assert obs is not None
    assert obs['price_inc_vat'] == 1


@pytest.mark.parametrize('role', ['stock', 'pack'])
@pytest.mark.parametrize('missing', ['unit','state','direct','authoritative','value_type','expected_value_type','confidence','observed_at','source_id'])
def test_quantity_requires_each_independent_field(role, missing):
    proof = dict(packet(), unit='count', confidence=1)
    proof.pop('currency')
    offer = dict(price=1, stock=2, unit=1, currency='AAA', provenance=packet(),
                 stock_provenance=dict(proof), pack_provenance=dict(proof))
    good, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=approved())
    assert good['input_metadata'][role]['state'] == 'VALUE'
    del offer[role + '_provenance'][missing]
    bad, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=approved())
    assert bad['input_metadata'][role]['state'] != 'VALUE'


def test_quantity_confidence_never_increases():
    proof = dict(packet(), unit='count', confidence=0)
    proof.pop('currency')
    offer = dict(price=1, stock=2, unit=1, provenance=packet(), stock_provenance=proof)
    block, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=approved())
    assert block['input_metadata']['stock']['confidence'] == 0
