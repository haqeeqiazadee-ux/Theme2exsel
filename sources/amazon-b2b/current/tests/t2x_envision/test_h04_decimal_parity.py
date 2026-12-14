"""Both consumers enforce the very same private numeric contract and vectors."""
import json
from pathlib import Path
import subprocess

from test_h04_producer import contract_row, band_result
from test_strategy_bands import sp

ROOT = Path(__file__).resolve().parents[2]


def test_decimal_contract_cross_language_parity():
    contract = json.loads((ROOT / 'scripts/pricing/h04-decimal-contract.json').read_text())
    script = """
const {load}=require('./tests/spine-test-loader.cjs');
const {assemblePricingPlan}=load('app/lib/server/spine-market-receipts.ts');
const packet=JSON.parse(require('fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(packet.vectors.map(([value])=>{
 const row=structuredClone(packet.row);row.inputs.supplier_price.value=value;
 return assemblePricingPlan([row],packet.settings,Date.parse(packet.now)).plan.rows.length===1;
})));
"""
    from test_strategy_bands import NOW, spine_settings
    row = contract_row()
    row['inputs']['tax']['value'] = '0.2'
    for fact in row['inputs'].values():
        if fact.get('currency') in ('count', 'ratio'):
            fact['unit'] = fact.pop('currency')
    packet = dict(vectors=contract['vectors'], row=row, settings=spine_settings(), now=NOW.isoformat())
    run = subprocess.run(['node', '-e', script], input=json.dumps(packet), text=True,
                         capture_output=True, cwd=ROOT / 'apps/crm_web')
    assert run.returncode == 0, run.stderr
    expected = [valid for _, valid in contract['vectors']]
    assert json.loads(run.stdout) == expected
    assert [sp.h04_decimal(value) for value, _ in contract['vectors']] == expected


def test_python_refuses_exponent_fee_without_a_floor():
    from test_strategy_bands import spine_settings
    row = contract_row()
    row['channel'] = 'tiktok'
    export = spine_settings(); export['sales_channels'] = ['tiktok']
    for role in ('fee_tiktok_commission', 'fee_tiktok_fixed'):
        row['inputs'][role] = dict(row['inputs']['supplier_price'], value='1e0', applies_to_channel='tiktok')
    assert not band_result(row, export)['bands']
