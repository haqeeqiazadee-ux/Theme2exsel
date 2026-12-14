"""Installed private entry point acquires sources solely through read-only DB ports."""
import io
import json
import sys
import pytest
from contextlib import contextmanager

from test_h04_producer import contract_row
from test_strategy_bands import NOW, spine_settings


@pytest.mark.parametrize('mismatch', [None, 'supplier_code', 'offer_key', 'updated',
    *['missing_' + f for f in ('settings_version','confidence','currency','unit','observed_at','source_id','value_type')],
    'old_settings_version'])
def test_installed_entrypoint_builds_snapshot_from_readonly_db(monkeypatch, mismatch):
    import set_prices_sources as sources
    from scripts.t2x_envision import h04_sources, set_prices as managed
    row = contract_row()
    for fact in row['inputs'].values():
        if fact.get('currency') in ('count', 'ratio'):
            fact['unit'] = fact.pop('currency')
    opened = []
    @contextmanager
    def connection(name, problems, *, env_only):
        assert env_only is True
        opened.append(name)
        yield object()
    monkeypatch.setattr(sources, 'connect', connection)
    key = '00730143315555'
    offer = dict(supplier_code='s', offer_key='sku', price=10, price_gbp=10, location='UK', currency='GBP', stock=4, unit=1, updated=NOW.isoformat(),
                 route=row['route'], input_metadata=row['inputs'],
                 source_receipt_ids=row['source_receipt_ids'], provenance=row['inputs']['supplier_price'],
                 stock_provenance=row['inputs']['stock'], pack_provenance=row['inputs']['pack'])
    if mismatch:
        offer[mismatch] = '2020-01-01T00:00:00Z' if mismatch == 'updated' else 'other'
    def db_rows(conn, query, params=None):
        assert query.lstrip().lower().startswith('select')
        if 'fms_daily_products' in query:
            return [dict(product_id=17, ean='0730143315555', mpn='sku', suppliers=[offer], run_id='run', built_at=NOW)]
        if 'keepa_dynamic' in query:
            return []
        if 'keepa_history_observation' in query:
            return [dict(asin='B000000001', value=100000, value_unit='cents', observed_at=NOW)]
        raise AssertionError('unexpected DB query')
    monkeypatch.setattr(sources, '_rows', db_rows)
    class IdentityDB:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def cursor(self): return self
        def rollback(self): pass
        def execute(self, query, params=None): self.query = query
        def fetchone(self):
            assert self.query == 'select transaction_timestamp()'
            return (NOW,)
        def fetchall(self):
            if 'resolve_product' in self.query: return [(key, 17, 'RESOLVED')]
            if 'min(recorded_from)' in self.query: return [(17, NOW)]
            if 'v_product_identifier' in self.query:
                return [(17, 'gtin', '0730143315555'), (17, 'asin', 'B000000001')]
            raise AssertionError('unexpected identity query')
    from types import SimpleNamespace
    def crm_connect(*args, **kwargs):
        assert kwargs == {'read_only':True}
        opened.append('CRM_DATABASE_URL:read_only')
        return IdentityDB()
    monkeypatch.setitem(sys.modules, 'upi_consumer', SimpleNamespace(crm_connect=crm_connect))
    monkeypatch.setattr(managed, 'now_stamp', lambda: (NOW, NOW.isoformat()))
    calls = []
    def forbidden(*args, **kwargs):
        calls.append('forbidden'); raise AssertionError('side effect')
    for name in ('fetch_offers_from_apis', 'resolve_fx', 'fx_from_moq_sheet', 'fx_from_ecb'):
        monkeypatch.setattr(sources, name, forbidden)
    monkeypatch.setattr(sources.upi_keys, 'file_proposals', forbidden)
    monkeypatch.setattr(managed, 'QuoteClient', forbidden)
    monkeypatch.setattr(managed, 'fetch_store_by_sku', forbidden)
    monkeypatch.setattr(managed, 'strategy_gp_settings', forbidden)
    import socket
    from types import SimpleNamespace
    monkeypatch.setitem(sys.modules, 'paramiko', SimpleNamespace(SSHClient=forbidden))
    monkeypatch.setattr(socket, 'socket', forbidden)
    monkeypatch.setattr(socket, 'create_connection', forbidden)
    monkeypatch.setattr(managed.moq_sync, 'woo', forbidden)
    output = io.StringIO()
    keepa = dict(id='keepa-v1', envelope=dict(hop_id='H02', entity_id='keepa_observation',
        canonical_components=dict(asin='B000000001', observed_at=NOW.isoformat()),
        body=dict(currency='GBP', normalized=dict(current_major=1000), input_metadata={'amazon_inc':row['inputs']['amazon_inc']})))
    from copy import deepcopy
    stale = deepcopy(keepa); stale['id'] = 'stale-keepa'
    stale['envelope']['canonical_components']['observed_at'] = '2020-01-01T00:00:00Z'
    supplier = dict(id='offer-v1', envelope=dict(hop_id='H01', entity_id='offer_supplier_price',
        canonical_components=dict(supplier_id='s', supplier_sku='sku'),
        body=dict(product_key=17, price='10', stock=4, pack=1, currency='GBP', observed_at=NOW.isoformat(),
                  state='VALUE', confidence=1, settings_version='settings-test-v1', input_metadata=row['inputs'])))
    if mismatch and mismatch.startswith('missing_'):
        field = mismatch.removeprefix('missing_')
        role = 'stock' if field == 'unit' else 'supplier_price'
        supplier['envelope']['body']['input_metadata'][role].pop(field)
    if mismatch == 'old_settings_version':
        supplier['envelope']['body']['input_metadata']['supplier_price']['settings_version'] = 'OLD'
    monkeypatch.setattr(sys, 'stdin', io.StringIO(json.dumps(dict(eans=['0730143315555'], settings=spine_settings(), source_receipts=[keepa,stale,supplier]))))
    monkeypatch.setattr(sys, 'stdout', output)
    assert h04_sources.main() == 0
    rows = json.loads(output.getvalue())
    assert len(rows) == 1
    assert rows[0].get('refusal_reason') is None
    assert rows[0]['inputs']['public_price'] == row['inputs']['public_price']
    assert rows[0]['identity']['product_key'] == 17
    assert rows[0]['inputs']['amazon_inc']['source_receipt_id'] == 'keepa-v1'
    # Run the actual TS assembler over the installed reader's output too.
    from pathlib import Path
    import subprocess
    script = "const {load}=require('./tests/spine-test-loader.cjs');const p=JSON.parse(require('fs').readFileSync(0,'utf8'));const r=load('app/lib/server/spine-market-receipts.ts').assemblePricingPlan(p.rows,p.settings,Date.parse(p.now));require('assert/strict').equal(r.plan.rows.length,p.expected,JSON.stringify(r.reasons));"
    run = subprocess.run(['node','-e',script], input=json.dumps(dict(rows=rows, settings=spine_settings(), now=NOW.isoformat(), expected=0 if mismatch else 1)),
                         text=True, capture_output=True, cwd=Path(__file__).resolve().parents[2] / 'apps/crm_web')
    assert run.returncode == 0, run.stderr
    assert opened == ['CRM_DATABASE_URL:read_only', 'FMS_DATABASE_URL']
    assert calls == []


def test_snapshot_connections_enforce_readonly_at_open(monkeypatch):
    import psycopg
    import set_prices_sources as sources
    from scripts.warehouse import _db
    monkeypatch.setitem(sys.modules, 'warehouse', __import__('scripts.warehouse', fromlist=['_db']))
    opened = []
    class Connection:
        def close(self): pass
    def connect(dsn, **kwargs):
        opened.append(kwargs)
        assert 'default_transaction_read_only=on' in kwargs['options']
        return Connection()
    monkeypatch.setattr(psycopg, 'connect', connect)
    monkeypatch.setattr(_db, 'require_dsn', lambda name: 'private-test-only')
    monkeypatch.setenv('FMS_DATABASE_URL', 'private-test-only')
    with sources.connect('FMS_DATABASE_URL', [], env_only=True) as conn:
        assert isinstance(conn, Connection)
    assert len(opened) == 1


def test_missing_process_dsn_never_reads_an_environment_file(monkeypatch):
    import set_prices_sources as sources
    from scripts.warehouse import _db
    calls = []
    monkeypatch.delenv('FMS_DATABASE_URL', raising=False)
    monkeypatch.setattr(_db, 'load_env', lambda *args: calls.append('env-file'))
    problems = []
    with sources.connect('FMS_DATABASE_URL', problems, env_only=True) as conn:
        assert conn is None
    assert calls == []
    assert len(problems) == 1


def test_identity_snapshot_asof_is_the_readonly_database_snapshot(monkeypatch):
    import upi_keys
    from datetime import datetime, timezone
    class DB:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def cursor(self): return self
        def execute(self, query, params=None): self.query = query
        def rollback(self): pass
        def fetchone(self): return (NOW,)
        def fetchall(self): return [(17, datetime(2020, 1, 1, tzinfo=timezone.utc))]
    monkeypatch.setattr(upi_keys, 'source_identities', lambda cur, codes: {
        '00730143315555':dict(product_key=17, upi_status='RESOLVED', gtins=['00730143315555'], asins=['B000000001'])})
    result = upi_keys.fetch_pricing_identities(['00730143315555'], connector=DB)
    assert result['00730143315555']['observed_at'] == NOW.isoformat()
