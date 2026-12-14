"""R4 regressions: bands stay isolated from legacy runner behavior."""
import pytest
from test_strategy_bands import sp, row, generate, spine_settings
from test_strategy_bands import NOW, settings


def test_f1_gbp_only_price_is_never_treated_as_supplier_eur():
    r = row()
    s = spine_settings()
    s['markets'][1]['currency'] = 'EUR'
    r['supplier_choice']['chosen']['currency'] = 'EUR'
    r['supplier_choice']['chosen'].pop('price', None)
    for key in ('amazon_inc', 'public_price', 'supplier_price', 'duty'):
        r['input_metadata'][key]['currency'] = 'EUR'
    r['money_fx'] = dict(r['input_metadata']['public_price'], from_currency='GBP', to_currency='EUR', rate='1.2')
    assert not generate([r], pricing_settings=s)['bands'][0]['with_band']
    r['supplier_choice']['chosen']['currency']='GBP'
    r['input_metadata']['supplier_price']['currency']='GBP'
    r['supplier_choice']['chosen']['currency']='GBP'
    r['input_metadata']['dhl']['currency']='EUR'
    r['supplier_choice']['chosen']['fx']='1.2'
    r['input_metadata']['fx']=dict(r['input_metadata']['public_price'],from_currency='GBP',to_currency='EUR')
    converted=generate([r],pricing_settings=s)['bands'][0]
    assert converted['with_band']
    r['supplier_choice']['chosen'].update(price='12',currency='EUR')
    r['input_metadata']['supplier_price']['currency']='EUR'
    assert converted['floors']==generate([r],pricing_settings=s)['bands'][0]['floors']


def test_f3_legacy_decimal_characterisation_and_strict_bands():
    assert sp.dec('1,234.00') == sp.Decimal('1234.00')
    assert sp.band_dec('1,234.00') is None


def test_f4_freshness_migration_only_changes_freshness_column():
    from tests.linked_app_tracer.test_scheduler_contract import load
    migration, commands = load('20261207_0132_pricing_input_freshness.py')
    migration.upgrade()
    migration.downgrade()
    assert len(commands) == 2
    assert all('project_profile' not in sql for sql in commands)
    assert 'ADD COLUMN input_cost_freshness_hours' in commands[0]
    assert 'DROP COLUMN input_cost_freshness_hours' in commands[1]


@pytest.mark.parametrize('provider_currency', ['GBP', 'EUR'])
@pytest.mark.parametrize('provider_metadata',[False,True])
def test_f5_refresh_preserves_provider_currency_or_refuses_missing(monkeypatch, tmp_path, provider_metadata, provider_currency):
    import argparse
    import json
    import tempfile
    from pathlib import Path
    import set_prices_keepa
    r=row()
    r['current_inc']='1000'
    s=spine_settings()
    s['markets'][1]['currency']='EUR'
    r['supplier_choice']['chosen'].update(currency='EUR',price='10')
    for key in ('amazon_inc','supplier_price','public_price','dhl','duty'):
        r['input_metadata'][key]['currency']='EUR'
    r['money_fx']=dict(r['input_metadata']['public_price'],from_currency='GBP',to_currency='EUR',rate='1.2')
    plan=tmp_path/'plan.json';cfg=tmp_path/'settings.json'
    plan.write_text(json.dumps({'rows':[r],'identities':{'0730143315555':{'upi_status':'RESOLVED','product_key':17}}}))
    cfg.write_text(json.dumps(s))
    def refresh(products,**kwargs):
        for p in products:
            p['amazon']={'price_inc_vat':1000,'source':'keepa_live','observed_utc':NOW.isoformat()}
            if provider_metadata:
                p['amazon']['input_metadata']=dict(r['input_metadata']['amazon_inc'],currency=provider_currency,
                                                 settings_version=s['settings_version'])
    monkeypatch.setattr(set_prices_keepa,'refresh_amazon_prices',refresh)
    monkeypatch.setattr(sp,'strategy_gp_settings',lambda:(settings(),'file'))
    monkeypatch.setattr(sp,'now_stamp',lambda:(NOW,'f5'))
    original=sp.generate_strategy_bands
    captured=[]
    def compute(rows,*args,**kwargs):
        captured.extend(rows)
        return original(rows,*args,**kwargs)
    monkeypatch.setattr(sp,'generate_strategy_bands',compute)
    with tempfile.TemporaryDirectory() as out:
        result=sp.run_bands(argparse.Namespace(out=out,plan=str(plan),settings_file=str(cfg),keepa_refresh=True,provisional_runner_basis=False))
        receipt=json.loads(Path(result['receipt']).read_text())
        assert sum(c['with_band'] for c in receipt['routes'].values()) == int(provider_metadata and provider_currency == 'EUR')
    proof = captured[0]['input_metadata']['amazon_inc']
    expected = (dict(r['input_metadata']['amazon_inc'], currency=provider_currency, settings_version=s['settings_version'])
                if provider_metadata else {
                    'currency': None, 'observed_at': None, 'source_id': None,
                    'value_type': None, 'expected_value_type': None, 'confidence': None,
                    'settings_version': None, 'state': 'PROVENANCE_MISSING'})
    assert proof == expected


@pytest.mark.parametrize('aliases', [None, [], {'EU':7}, {7:'a'}, {'EU':'absent'}, {'UK':'a'}, {'':'a'}])
def test_f6_invalid_aliases_raise_typed_error(aliases):
    s=spine_settings();s['location_aliases']=aliases
    with pytest.raises(sp.StrategyProfileError,match='profile_location_aliases_invalid'):
        generate([row()],pricing_settings=s)


def test_f6_valid_alias_resolves_existing_group():
    s=spine_settings();s['location_aliases']={'origin':'a'}
    r=row();r['stock_location']='origin'
    assert generate([r],pricing_settings=s)['bands'][0]['route_class']=='cross_market'


def _sales_summary(monkeypatch, product_key):
    import argparse
    import io
    import json
    import tempfile
    import hashlib
    from test_h04_producer import contract_row
    r=contract_row();r['identity']['product_key']=product_key
    export=spine_settings()
    plan={'as_of':NOW.isoformat(),'settings_version':export['settings_version'],
          'profile_version':export['profile_version'],'rows':[r]}
    plan['content_sha256']=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
    packet={'settings':export,'plan':plan,'input_receipt_ids':['offer','cost']}
    monkeypatch.setattr(sp.sys,'stdin',io.StringIO(json.dumps(packet)))
    monkeypatch.setattr(sp,'strategy_gp_settings',lambda:(settings(),'file'))
    monkeypatch.setattr(sp,'now_stamp',lambda:(NOW,'g14'))
    with tempfile.TemporaryDirectory() as out:
        return sp.run_bands(argparse.Namespace(out=out,spine_input=True,keepa_refresh=False,provisional_runner_basis=False))


def test_g14_upm1_sales_allowlist_negative_control(monkeypatch):
    summary=_sales_summary(monkeypatch,17)
    assert set(summary)=={'settings_version','rows_in','with_band','review','config_hash','git_head','bank_discount_label','basis','gp_settings_source'}
    assert not {'band_upper','band_lower','channel','floor','cost','margin','factor','GP','F','V','VD','IMPORT_VAT'} & summary.keys()


def test_g14_sales_projection_refuses_nested_economic_values(monkeypatch):
    summary=_sales_summary(monkeypatch,{'cost':{'floor':123,'margin':1,'factor':2,'GP':3}})
    assert all(not isinstance(v,(dict,list)) for v in summary.values())
