"""Private H04 contract -> existing arithmetic; no provider or database I/O."""
from copy import deepcopy
from decimal import Decimal

import pytest
from test_strategy_bands import NOW, spine_settings, settings, sp


def test_readonly_sources_require_snapshot_before_any_live_port(monkeypatch):
    import set_prices_sources as sources
    calls = []
    def forbidden(*a, **k):
        calls.append('side_effect')
        raise AssertionError('side effect')
    monkeypatch.setattr(sources, 'connect', forbidden)
    with pytest.raises(sources.ReadOnlyViolation, match='source_snapshot_missing'):
        sources.load_inputs(['0730143315555'], read_only=True)
    assert calls == []


def test_readonly_quote_client_is_unconstructible():
    import set_prices_sources as sources
    with sources.read_only_scope():
        with pytest.raises(sources.ReadOnlyViolation, match='quote_client_forbidden'):
            sp.QuoteClient()


def test_full_producer_snapshot_has_zero_side_effect_calls(monkeypatch):
    import builtins
    import io
    import socket
    import subprocess
    import set_prices_sources as sources
    import set_prices_keepa as keepa
    from scripts.t2x_envision import h04_sources
    from scripts.t2x_envision import set_prices as managed
    import sys
    import json
    r = contract_row()
    product = dict(ean13='0730143315555', sku='sku', identity=r['identity'], route=dict(r['route'], stock_market='EU'),
                   source_receipt_ids=r['source_receipt_ids'], input_metadata=r['inputs'],
                   supplier=dict(price=10, stock=4, unit=1, input_metadata=r['inputs']),
                   amazon=dict(price_inc_vat=1000, input_metadata={'amazon_inc':r['inputs']['amazon_inc']}))
    ranged = deepcopy(product)
    ranged['freight_ranges'] = [dict(start=1,end=4,input=r['inputs']['supplier_price'])]
    unresolved = deepcopy(ranged); unresolved['identity']['status'] = 'UNKNOWN'
    stale = deepcopy(ranged); stale['amazon']['input_metadata']['amazon_inc']['observed_at'] = '2020-01-01T00:00:00Z'
    snapshot = {'products':[ranged, product, unresolved, stale], 'public':[]}
    output = io.StringIO()
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps({'eans':['0730143315555'], 'settings':spine_settings(), 'snapshot':snapshot})))
    monkeypatch.setattr(sys, 'stdout', output)
    calls = []
    def forbidden(*a, **k):
        calls.append('side_effect')
        raise AssertionError('forbidden side effect')
    original_open = builtins.open
    def safe_open(file, mode='r', *a, **k):
        if any(c in mode for c in 'wax+'):
            return forbidden()
        return original_open(file, mode, *a, **k)
    monkeypatch.setattr(builtins, 'open', safe_open)
    monkeypatch.setattr(io, 'open', safe_open)
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(subprocess, 'Popen', forbidden)
    monkeypatch.setattr(sources, 'connect', forbidden)
    monkeypatch.setattr(sources.upi_keys, 'file_proposals', forbidden)
    monkeypatch.setattr(managed, 'QuoteClient', forbidden)
    monkeypatch.setattr(managed.moq_sync, 'woo', forbidden)
    monkeypatch.setattr(managed, 'fetch_store_by_sku', forbidden)
    monkeypatch.setattr(managed, 'strategy_gp_settings', forbidden)
    monkeypatch.setattr(managed, 'now_stamp', lambda: (NOW, NOW.isoformat()))
    monkeypatch.setattr(keepa, 'refresh_amazon_prices', forbidden)
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules, 'paramiko', SimpleNamespace(SSHClient=forbidden))
    import psycopg
    monkeypatch.setattr(psycopg, 'connect', forbidden)
    assert h04_sources.main() == 0
    rows = json.loads(output.getvalue())
    assert len(rows) == 4
    assert 'refusal_reason' not in rows[0]
    assert [row.get('refusal_reason') for row in rows[1:]] == [
        'freight_ranges_missing', 'identity_unresolved', 'keepa_refresh_required']
    assert calls == []


def test_source_gather_has_no_proposal_write_capability():
    import ast
    import inspect
    import set_prices_sources as sources
    tree = ast.parse(inspect.getsource(sources.gather))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert not any(isinstance(n.func, ast.Attribute) and n.func.attr in
                   ('file_proposals', 'commit') for n in calls)
    assert not any(k.arg == 'read_only' and isinstance(k.value, ast.Constant)
                   and k.value.value is False for n in calls for k in n.keywords)


def test_legacy_gather_keeps_identity_reads_readonly(monkeypatch):
    from contextlib import contextmanager
    from types import SimpleNamespace
    import sys
    import set_prices_sources as sources
    @contextmanager
    def connect(*args):
        yield None
    monkeypatch.setattr(sources, 'connect', connect)
    monkeypatch.setattr(sources, 'offer_source', lambda: 'fms')
    monkeypatch.setattr(sources.upi_keys, 'enabled', lambda: True)
    writes = []
    connections = []
    class Connection:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def cursor(self): return self
        def execute(self, query):
            assert query in ('set transaction read only', 'set role crm_runtime')
        def rollback(self): pass
        def commit(self): writes.append('commit')
    def crm_connect(*args, **kwargs):
        connections.append(kwargs)
        assert kwargs['read_only'] is True
        return Connection()
    monkeypatch.setitem(sys.modules, 'upi_consumer', SimpleNamespace(crm_connect=crm_connect))
    monkeypatch.setattr(sources.upi_keys, 'fetch_source_identities', lambda keys: sources.upi_keys.run(lambda cur: {
        key: {'upi_status':'UNKNOWN', 'product_key':None, 'asins':[]} for key in keys}))
    monkeypatch.setattr(sources.upi_keys, 'file_proposals', lambda *a, **k: writes.append('proposal'))
    monkeypatch.setattr(sources, 'resolve_fx', lambda *a: {})
    # load_inputs binds its resolver at definition time; wrap only this external FX port.
    load = sources.load_inputs
    monkeypatch.setattr(sources, 'load_inputs', lambda *a, **k: load(*a, **k, fx_resolver=lambda *a: {}))
    monkeypatch.setattr(sp, 'fetch_store_by_sku', lambda *a: [])
    monkeypatch.setattr(sp, 'join_store', lambda *a: {})
    monkeypatch.setattr(sp, 'strategy_gp_settings', lambda **k: ({}, None, {}))
    data = sources.gather(['00730143315555'], [])
    assert data['upi']['00730143315555']['upi_status'] == 'UNKNOWN'
    assert writes == []
    assert connections == [{'read_only':True}]


def contract_row():
    def fact(value, currency='GBP'):
        return dict(value=str(value), currency=currency, state='VALUE', direct=True, authoritative=True, value_type='number',
                    expected_value_type='number', confidence=1, observed_at=NOW.isoformat(),
                    source_id='source-v1', source_receipt_id='offer-v1', settings_version='settings-test-v1')
    return dict(channel='direct', identity=dict(product_key=17, status='RESOLVED', upi_keys={'gtin_keys':['0730143315555']}, upi_as_of=NOW.isoformat()),
                route=dict(supplier_location='UK', stock_market='UK', customer_market='UK', settlement_market='UK'),
                source_receipt_ids=['offer-v1'], inputs={
                    'supplier_price':fact(10), 'amazon_inc':fact(1000), 'public_price':fact(1000),
                    'stock':fact(4,'count'), 'pack':fact(1,'count'), 'tax':fact('0.2','ratio'),
                    'gp_factor':fact(1,'ratio'), 'gp_volume_discount':fact(1,'ratio'),
                    'gp_deduction':fact(0,'ratio'), 'gp_import_vat':fact(0,'ratio')})


def compute(r, export=None):
    export = export or spine_settings()
    rows, identities = sp.pricing_plan_rows({'rows':[r]}, export, now=NOW)
    return sp.generate_strategy_bands(rows, identities, None, now=NOW,
        public_prices=sp.strategy_public_prices(rows, export, now=NOW), pricing_settings=export)['bands'][0]


def test_producer_contract_reaches_existing_band_arithmetic():
    b=compute(contract_row())
    assert b['with_band'] and [f['q'] for f in b['floors']]==[1,2,3,4]


@pytest.mark.parametrize('stamp', ['2020-01-01', '2020-01-01T00:00:00Z', 'garbage',
    '2099-01-01T00:00:00Z', '2026-12-01 12:00:00+00:00', NOW.isoformat().replace('+00:00', '+00:99'), None])
def test_identity_snapshot_is_revalidated_at_consumption(stamp):
    row = contract_row()
    row['identity']['upi_as_of'] = stamp
    band = compute(row)
    assert not band['with_band']
    assert not any(f.get('floor') is not None for f in band.get('floors', []))
    assert 'identity_stale_or_unknown' in band['flags']


def test_fresh_identity_expires_independently_of_fresh_economic_facts():
    from datetime import timedelta
    row = contract_row()
    row['identity']['upi_as_of'] = (NOW - timedelta(hours=spine_settings()['values']['input_cost_freshness_hours'] + 1)).isoformat()
    band = compute(row)
    assert not band['with_band']
    assert not any(f.get('floor') is not None for f in band['floors'])
    assert 'identity_stale_or_unknown' in band['flags']
    row['identity']['upi_as_of'] = NOW.isoformat()
    assert compute(row)['with_band']


def test_contract_count_and_ratio_units_are_not_currency_codes():
    r=contract_row()
    for f in r['inputs'].values():
        if f.get('currency') in ('count','ratio'):
            f['unit']=f.pop('currency')
    assert compute(r)['with_band']


def test_real_supplier_reader_output_passes_typescript_assembly():
    import json
    import subprocess
    from pathlib import Path
    import set_prices_sources as sources
    r = contract_row()
    r['inputs']['tax']['value'] = '0.2'
    proof = dict(r['inputs']['stock']); proof['unit'] = proof.pop('currency')
    offer = dict(price=10, currency='GBP', stock=4, unit=1, location='UK',
                 updated=NOW.isoformat(), provenance=r['inputs']['supplier_price'],
                 stock_provenance=proof, pack_provenance=proof)
    block, _ = sources.supplier_block(offer, {}, NOW, {}, pricing_settings=spine_settings())
    for role, key in [('supplier_price', 'price'), ('stock', 'stock'), ('pack', 'unit')]:
        r['inputs'][role] = dict(block['input_metadata'][role], value=str(offer[key]))
    for role, f in r['inputs'].items():
        if role not in ('supplier_price', 'stock', 'pack') and f.get('currency') in ('count', 'ratio'):
            f['unit'] = f.pop('currency')
    script = "const {load}=require('./tests/spine-test-loader.cjs');const p=JSON.parse(require('fs').readFileSync(0,'utf8'));const r=load('app/lib/server/spine-market-receipts.ts').assemblePricingPlan([p.row],p.settings,Date.parse(p.now));require('assert/strict').equal(r.plan.rows.length,1,JSON.stringify(r.reasons));"
    result = subprocess.run(['node', '-e', script], input=json.dumps(dict(row=r, settings=spine_settings(), now=NOW.isoformat())),
                            text=True, capture_output=True, cwd=Path(__file__).resolve().parents[2] / 'apps/crm_web')
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('status,increment', [('charged','3'),('uncharged','0')])
def test_dhl_charge_added_exactly_once(status,increment):
    r=contract_row();r['route']['stock_market']='EU'
    r['inputs']['dhl']=dict(r['inputs']['supplier_price'],value='0')
    r['inputs']['duty']=dict(r['inputs']['supplier_price'],value='3')
    r['duty_charge']=dict(status=status,authoritative=True,source_id='dhl-charge',source_receipt_id='offer-v1',observed_at=NOW.isoformat())
    r['freight_ranges']=[dict(start=1,end=4,input=dict(r['inputs']['dhl']))]
    export=spine_settings();export['values']['payment_allowance_pct']=0
    b=compute(r,export)
    # Existing floor includes the configured lot GP; compare like routes.
    base=deepcopy(r);base['duty_charge']['status']='uncharged'
    assert b['floors'][0]['floor']-compute(base,export)['floors'][0]['floor']==Decimal(increment)*Decimal('1.2')


def test_pooling_preserves_nonmonotonic_quantity_costs_without_quote_extrapolation():
    r=contract_row();r['pooled_quantities']=[
        dict(quantity=q, allocations=[dict(supplier_id='a',quantity=1,usable_stock=1,pack=1),dict(supplier_id='b',quantity=q-1,usable_stock=3,pack=1)],
             input=dict(r['inputs']['supplier_price'],value=str(cost))) for q,cost in [(2,10),(3,40),(4,9)]]
    b=compute(r)
    assert [f['q'] for f in b['floors'] if f.get('floor') is not None]==[2,3,4]
    assert b['floors'][2]['floor']>b['floors'][3]['floor']


@pytest.mark.parametrize('failure',['exception','undated','currency'])
def test_managed_refresh_failure_never_resumes(failure):
    r=contract_row();r['inputs']['amazon_inc']['observed_at']='2020-01-01T00:00:00Z'
    def refresh(rows, **kwargs):
        if failure=='exception':raise RuntimeError('private provider detail')
        f=deepcopy(r['inputs']['amazon_inc']);f['observed_at']=NOW.isoformat() if failure=='currency' else None
        f['currency']='EUR' if failure=='currency' else 'GBP'
        rows[0]['amazon']={'price_inc_vat':'1000','source_provenance':f}
    got=sp.refresh_pricing_plan({'rows':[r]},spine_settings(),refresh=refresh,now=NOW)
    assert not compute(got['rows'][0])['with_band']


def test_managed_refresh_valid_source_resumes():
    r=contract_row();r['inputs']['amazon_inc']['observed_at']='2020-01-01T00:00:00Z'
    def refresh(rows, **kwargs):
        f=dict(r['inputs']['amazon_inc'],observed_at=NOW.isoformat(),authoritative=True,direct=True)
        rows[0]['amazon']={'price_inc_vat':'1000','source_provenance':f}
    got=sp.refresh_pricing_plan({'rows':[r]},spine_settings(),refresh=refresh,now=NOW)
    assert compute(got['rows'][0])['with_band']


def test_real_keepa_snapshot_identity_links_refresh_without_receipt_id():
    import set_prices_keepa as keepa
    r = contract_row(); r['inputs']['amazon_inc']['observed_at'] = '2020-01-01T00:00:00Z'
    from datetime import datetime, timezone
    minute = int((NOW - datetime(2011, 1, 1, tzinfo=timezone.utc)).total_seconds() / 60)
    record = dict(asin='B000000001', lastUpdate=minute, stats={'current':[-1]*18+[100000]})
    observation = keepa.buy_box_from_record(record, NOW)
    def refresh(products, **kwargs):
        keepa._apply_live(products[0], observation, NOW)
    got = sp.refresh_pricing_plan({'rows':[r]}, spine_settings(), refresh=refresh, now=NOW)['rows'][0]
    fact = got['inputs']['amazon_inc']
    assert fact['state'] == 'SETTINGS_VERSION_MISSING'
    assert fact['confidence'] is None and fact['settings_version'] is None
    assert fact['source_id'] == observation['provenance']['source_id']
    assert not fact.get('source_receipt_id')
    assert fact['source_id'] not in got['source_receipt_ids']
    assert not compute(got)['with_band']


@pytest.mark.parametrize('channel,roles',[('tiktok',['fee_tiktok_commission','fee_tiktok_fixed']),
    ('fba',['fee_fba_fulfilment','fee_fba_referral','fee_fba_storage'])])
def test_wp6_typed_slots_are_required_only_for_their_channel(channel,roles):
    r=contract_row();r['channel']=channel
    export=spine_settings();export['sales_channels']=[channel]
    r['inputs']['dhl']=dict(r['inputs']['supplier_price'],value='0')
    r['freight_ranges']=[dict(start=1,end=4,input=dict(r['inputs']['dhl']))]
    assert not band_result(r,export)['bands']
    for role in roles:
        r['inputs'][role]=dict(r['inputs']['supplier_price'],value='1',applies_to_channel=channel)
    assert compute(r,export)['with_band']
    r['inputs'][roles[0]]['observed_at']=None
    assert not band_result(r,export)['bands']


def test_correct_fx_changes_only_supplier_and_recorded_conversion_cost():
    r=contract_row();r['inputs']['supplier_price']['currency']='EUR'
    r['inputs']['fx']=dict(r['inputs']['amazon_inc'],value='2',source='fixture-fx',from_currency='EUR',to_currency='GBP')
    r['inputs']['conversion_cost']=dict(r['inputs']['amazon_inc'],value='1')
    equivalent=contract_row();equivalent['inputs']['supplier_price']['value']='21'
    # GP factors are one: supplier conversion and its recorded cost sum exactly.
    assert compute(r)['floors']==compute(equivalent)['floors']


@pytest.mark.parametrize('currency', ['EUR', 'USD'])
def test_refresh_uses_profile_market_currency_without_a_literal(currency):
    r=contract_row(); r['inputs']['amazon_inc']['observed_at']='2020-01-01T00:00:00Z'
    export=spine_settings()
    for market in export['markets']:
        if market['id']=='UK': market['currency']=currency
    calls=[]
    def refresh(rows, **kwargs):
        calls.append(rows[0])
        source=dict(r['inputs']['amazon_inc'], currency=currency, observed_at=NOW.isoformat(), authoritative=True, direct=True)
        rows[0]['amazon']={'price_inc_vat':'1000', 'source_provenance':source}
    got=sp.refresh_pricing_plan({'rows':[r]}, export, refresh=refresh, now=NOW)
    assert len(calls)==1
    assert got['rows'][0]['inputs']['amazon_inc']['currency']==currency
    assert got['rows'][0]['inputs']['amazon_inc']['state']=='VALUE'


def test_refresh_missing_currency_has_typed_refusal():
    r=contract_row(); r['inputs']['amazon_inc']['observed_at']='2020-01-01T00:00:00Z'
    def refresh(rows, **kwargs):
        source=dict(r['inputs']['amazon_inc'], observed_at=NOW.isoformat(), authoritative=True, direct=True)
        del source['currency']
        rows[0]['amazon']={'price_inc_vat':'1000', 'source_provenance':source}
    got=sp.refresh_pricing_plan({'rows':[r]}, spine_settings(), refresh=refresh, now=NOW)
    fact=got['rows'][0]['inputs']['amazon_inc']
    assert fact.get('currency') is None
    assert fact['state']=='PROVENANCE_MISSING'



def test_source_reader_reuses_plan_readers_and_keeps_missing_provenance(monkeypatch):
    calls=[]
    row=contract_row()
    product={'channel':'direct','ean13':'0730143315555','sku':'sku','asin':'asin', 'identity':row['identity'], 'route':row['route'],
             'source_receipt_ids':row['source_receipt_ids'],
             'supplier':{'price':'10','stock':4,'unit':1,'input_metadata':{k:row['inputs'][k] for k in ['supplier_price','stock','pack']}},
             'amazon':{'price_inc_vat':'1000','input_metadata':{'amazon_inc':row['inputs']['amazon_inc']}},
             'input_metadata':{k:v for k,v in row['inputs'].items() if k.startswith('gp_') or k=='tax'}}
    import set_prices_sources
    monkeypatch.setattr(set_prices_sources,'load_inputs',lambda eans, **kw: calls.append(('sources',eans,kw)) or [product])
    monkeypatch.setattr(sp,'fetch_store_by_sku',lambda *args: calls.append(('public',)) or [{'id':1,'sku':'sku','source_provenance':row['inputs']['public_price'],'regular_price':'1000'}])
    monkeypatch.setattr(sp,'join_store',lambda *args:{'store_id':1, 'store':{'regular_price':'1000'}})
    snapshot={'public':[{'id':1,'sku':'sku','source_provenance':row['inputs']['public_price'],'regular_price':'1000'}]}
    got=sp.read_pricing_source_rows(['0730143315555'],spine_settings(),snapshot=snapshot,now=NOW)
    assert len(got)==1 and [c[0] for c in calls]==['sources']
    assert calls[0][2]['read_only'] is True
    assert calls[0][2]['refresh_amazon'] is False
    assert calls[0][2]['pricing_settings']==spine_settings()
    assert got[0]['asin'] == product['asin']
    import set_prices_keepa as keepa
    monkeypatch.setattr(keepa.upi_keys, 'enabled', lambda: True)
    stale = deepcopy(got[0]); stale['inputs']['amazon_inc']['observed_at'] = '2020-01-01T00:00:00Z'
    calls_refresh = []
    def refresh(products, **kwargs):
        # The real helper checks UPI ASIN before touching its client/budget.
        class Budget:
            def admit(self, unit): return 'offline stop after identity guard'
        class Client:
            unit = 1
        calls_refresh.append(keepa._refresh_one(products[0], Client(), Budget(), lambda: NOW))
    sp.refresh_pricing_plan({'rows':[stale]}, spine_settings(), refresh=refresh, now=NOW)
    assert calls_refresh[0]['status'] != 'NO_UPI_ASIN'
    assert got[0]['inputs']['supplier_price']['direct'] is True
    assert got[0]['inputs']['public_price']['observed_at']==NOW.isoformat()
    assert compute(got[0])['with_band']
    assert 'fx' not in got[0]['inputs']
    product['route']['stock_market'] = 'EU'
    product['freight_ranges'] = [dict(start=a, end=b, input=deepcopy(row['inputs']['supplier_price']))
                                 for a, b in [(1, 2), (3, 4)]]
    monkeypatch.setattr(sp, 'QuoteClient', lambda: pytest.fail('supplied freight must not be requoted'))
    ranged = sp.read_pricing_source_rows(['0730143315555'], spine_settings(), session=object(), api='private', now=NOW)
    assert ranged[0]['freight_ranges'] == product['freight_ranges']
    product['route']['stock_market'] = 'UK'
    del product['supplier']['input_metadata']['stock']['observed_at']
    got=sp.read_pricing_source_rows(['0730143315555'],spine_settings(),session=object(),api='private',now=NOW)
    assert 'observed_at' not in got[0]['inputs']['stock']
    assert not compute(got[0])['with_band']


def test_source_reader_approval_off_never_calls_sources(monkeypatch):
    import set_prices_sources
    monkeypatch.setattr(set_prices_sources,'load_inputs',lambda *a, **k: pytest.fail('source called'))
    export=spine_settings();export['values']['pricing_confidence_approved']=False
    assert sp.read_pricing_source_rows(['0730143315555'],export,now=NOW)==[]



def test_production_source_builder_preserves_explicit_identity_and_route(monkeypatch):
    import set_prices_sources as sources
    r=contract_row();offer={'route':r['route'], 'channel':'direct'}
    key=sources.gtin14('0730143315555')
    data={'offers':{key:[offer]},'asins':{},'amazon':[], 'run':{},
          'upi':{key:{'product_key':17,'upi_status':'RESOLVED','gtins':[key],'observed_at':NOW.isoformat()}}}
    monkeypatch.setattr(sources,'rank_offers',lambda o:o)
    monkeypatch.setattr(sources,'supplier_block',lambda *a, **k:({},[]))
    monkeypatch.setattr(sources,'amazon_block',lambda *a, **k:(None,[]))
    monkeypatch.setattr(sources,'identity_problem',lambda *a:[])
    got=sources.build_product('0730143315555',data,{},NOW)
    assert got['identity']['upi_as_of']==NOW.isoformat()
    assert got['identity']['upi_keys']['gtin_keys']==[key]
    assert got['route']==r['route']
    assert got['channel']=='direct'
    monkeypatch.setattr(sources,'load_inputs',lambda *a,**kw:[sources.build_product('0730143315555',data,{},NOW)])
    monkeypatch.setattr(sp,'fetch_store_by_sku',lambda *a:[])
    monkeypatch.setattr(sp,'join_store',lambda *a:{})
    carried=sp.read_pricing_source_rows(['0730143315555'],spine_settings(),session=object(),api='private',now=NOW)
    assert carried[0]['channel']=='direct'
    del offer['channel']
    absent=sources.build_product('0730143315555',data,{},NOW)
    assert 'channel' not in absent
    missing=sp.read_pricing_source_rows(['0730143315555'],spine_settings(),session=object(),api='private',now=NOW)
    assert 'channel' not in missing[0]
    parsed,_=sp.pricing_plan_rows({'rows':missing},spine_settings(),now=NOW)
    assert 'channel_cost_unavailable' in parsed[0]['contract_flags']
    refused=deepcopy(r);refused.pop('channel')
    assert not band_result(refused,spine_settings())['bands']
    del data['upi'][key]['observed_at']
    assert sources.build_product('0730143315555',data,{},NOW)['identity']['upi_as_of'] is None



def test_managed_private_bridge_refreshes_through_existing_helper(monkeypatch, capsys):
    import io, json, sys
    from scripts.t2x_envision import h04_sources
    from scripts.t2x_envision import set_prices as managed_sp
    calls=[]
    monkeypatch.setattr(sys,'stdin',io.StringIO(json.dumps({'eans':['code'],'settings':spine_settings(),'snapshot':{'products':[]}})))
    monkeypatch.setattr(managed_sp,'read_pricing_source_rows',lambda *a,**k:[{'identity':{'product_key':'p'}}])
    def refresh(plan, settings, *, read_only):
        assert read_only is True
        calls.append('refresh')
        return plan
    monkeypatch.setattr(managed_sp,'refresh_pricing_plan',refresh)
    assert h04_sources.main()==0
    assert calls==['refresh']
    assert json.loads(capsys.readouterr().out)==[{'identity':{'product_key':'p'}}]

@pytest.mark.parametrize("channel", [None, "direct", "unknown"])
def test_channel_refusal(channel):
    r=contract_row()
    if channel is not None:r['channel']=channel
    else:r.pop('channel')
    export=spine_settings();export['sales_channels']=['tiktok']
    rows,ids=sp.pricing_plan_rows({'rows':[r]},export,now=NOW)
    assert 'channel_cost_unavailable' in rows[0]['contract_flags']
    result=band_result(r,export)
    assert not result['bands']
    assert result['review'][0]['reason']=='channel_cost_unavailable'



@pytest.mark.parametrize('missing', [True, False])
def test_fba_profile_fee_contract(missing):
    r=contract_row();r['channel']='fba'
    export=spine_settings();export['sales_channels']=['fba']
    r['inputs']['dhl']=dict(r['inputs']['supplier_price'],value='0')
    r['freight_ranges']=[dict(start=1,end=4,input=dict(r['inputs']['dhl']))]
    for role in ['fee_fba_fulfilment','fee_fba_referral','fee_fba_storage']:
        r['inputs'][role]=dict(r['inputs']['supplier_price'],value='1',applies_to_channel='fba')
    if missing:del r['inputs']['fee_fba_storage']
    result=band_result(r,export)
    if missing:
        assert not result['bands']
        assert result['review'][0]['reason']=='channel_cost_unavailable'
        assert 'input_state_not_value' in result['review'][0]['flags']
    else:
        assert result['bands'][0]['with_band']


def band_result(r, export):
    rows, identities=sp.pricing_plan_rows({'rows':[r]},export,now=NOW)
    return sp.generate_strategy_bands(rows,identities,None,now=NOW,
        public_prices=sp.strategy_public_prices(rows,export,now=NOW),pricing_settings=export)


FEE_ROLES = {'tiktok':['fee_tiktok_commission','fee_tiktok_fixed'],
             'amazon_fba':['fee_fba_fulfilment','fee_fba_referral','fee_fba_storage']}


def marketplace_contract():
    r=contract_row()
    export=spine_settings();export['sales_channels']=['direct','tiktok','amazon_fba']
    r['inputs']['dhl']=dict(r['inputs']['supplier_price'],value='0')
    r['freight_ranges']=[dict(start=1,end=4,input=dict(r['inputs']['dhl']))]
    for channel,roles in FEE_ROLES.items():
        for role in roles:
            r['inputs'][role]=dict(r['inputs']['supplier_price'],value='1',applies_to_channel=channel)
    return r,export


def marketplace_bands(r,export):
    rows,identities=sp.pricing_plan_rows({'rows':[r]},export,now=NOW)
    return sp.generate_strategy_bands(rows,identities,None,now=NOW,profile_channels_only=True,
        public_prices=sp.strategy_public_prices(rows,export,now=NOW),pricing_settings=export)['bands']


def test_profile_channels_have_independent_product_fee_floors():
    r,export=marketplace_contract()
    bands=marketplace_bands(r,export)
    assert [b['channel'] for b in bands]==['direct','tiktok','amazon_fba']
    assert all(b['with_band'] for b in bands)
    assert bands[1]['floors'][0]['floor'] < bands[2]['floors'][0]['floor']
    assert bands[0]['floors']==compute(contract_row())['floors']
    other=deepcopy(r);other['identity']['product_key']=18
    other['inputs']['fee_tiktok_fixed']['value']='100'
    assert marketplace_bands(other,export)[1]['floors'][0]['floor'] > bands[1]['floors'][0]['floor']


@pytest.mark.parametrize('channel',list(FEE_ROLES))
@pytest.mark.parametrize('missing',['value','state','direct','authoritative','value_type','expected_value_type',
                                  'currency','confidence','observed_at','source_id','applies_to_channel'])
def test_each_missing_fee_field_blocks_only_its_channel(channel,missing):
    r,export=marketplace_contract()
    del r['inputs'][FEE_ROLES[channel][0]][missing]
    bands=marketplace_bands(r,export)
    for band in bands:
        assert band['with_band'] is (band['channel']!=channel)
        if band['channel']==channel:
            assert not band['floors'] and 'channel_cost_unavailable' in band['flags']
    assert sp.reader_refusal_counts([],bands)


def test_source_reader_copies_fee_records_without_repair(monkeypatch):
    import set_prices_sources
    r,export=marketplace_contract()
    product={'channel':'direct','identity':r['identity'],'route':r['route'],
             'source_receipt_ids':r['source_receipt_ids'],'input_metadata':deepcopy(r['inputs']),
             'supplier':{'input_metadata':{},'price':'10','stock':4,'unit':1},'amazon':{}}
    monkeypatch.setattr(set_prices_sources,'load_inputs',lambda *a,**kw:[product])
    monkeypatch.setattr(sp,'fetch_store_by_sku',lambda *a:[])
    monkeypatch.setattr(sp,'join_store',lambda *a:{})
    for missing in [None,'state','direct','authoritative','value_type','expected_value_type','currency',
                    'confidence','observed_at','source_id','applies_to_channel']:
        fee=deepcopy(r['inputs']['fee_tiktok_fixed'])
        if missing:fee.pop(missing)
        product['input_metadata']['fee_tiktok_fixed']=fee
        got=sp.read_pricing_source_rows([],export,session=object(),api='fixture',now=NOW)
        assert got[0]['inputs']['fee_tiktok_fixed']==fee


def test_fba_source_contract_uses_amazon_fba_profile_channel_without_rewriting_source():
    r,export=marketplace_contract();r['channel']='fba'
    for role in FEE_ROLES['amazon_fba']:
        r['inputs'][role]['applies_to_channel']='fba'
    before=deepcopy(r)
    bands=marketplace_bands(r,export)
    assert len(bands)==3 and all(b['with_band'] for b in bands)
    assert r==before
