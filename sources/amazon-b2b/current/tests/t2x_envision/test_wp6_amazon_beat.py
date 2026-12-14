"""Pure Amazon-beat contract: hand vectors and fail-closed fact matrix."""
import copy
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, Inexact, localcontext
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 't2x_envision'))
import pricing_engine as pe

NOW = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)
COSTS = ('amazon_fba_fee', 'amazon_referral_fee', 'amazon_dsf',
         'amazon_storage_per_unit', 'dhl_inbound', 'import_vat', 'other_duty')
MONEY = ('band_lower', 'band_upper', 'floor', 'amazon_price', *COSTS)
FIELDS = ('amount', 'currency', 'vat_basis', 'state', 'observed_at', 'confidence', 'source', 'market', 'product_key')


def inputs():
    values = dict(band_lower='80', band_upper='90', floor='80', amazon_price='97',
                  **dict.fromkeys(COSTS, '1'))
    provenance = dict(direct=True, authoritative=True, source_id='fixture', value_type='number', expected_value_type='number')
    return dict(pricing_confidence_approved=True, market='UK', product_key='product-1', currency='GBP', now=NOW, amazon_max_age_hours=2,
                cost_max_age_hours=4, vat_rate=dict(market='UK', rate='0', state='VALUE', confidence=1,
                observed_at=NOW.isoformat(), source='verified VAT settings', **provenance), **{
                    name: dict(amount=value, **({'quantity': 1} if name in ('band_lower', 'band_upper', 'floor') else {}), market='UK', product_key='product-1', vat_rate_applied='0', currency='GBP', vat_basis=('INCL_VAT' if name == 'amazon_price' else
                                          'AS_CHARGED' if name in COSTS else 'EX_VAT'),
                               state='VALUE', observed_at=NOW.isoformat(), confidence=1,
                               source='synthetic test fact', **provenance) for name, value in values.items()})


@pytest.mark.parametrize('field', ['direct', 'authoritative', 'source_id', 'value_type', 'expected_value_type'])
def test_amazon_beat_missing_provenance_refused(field):
    args = inputs()
    for name in MONEY:
        args[name].update(direct=True, authoritative=True, source_id='fixture',
                          value_type='number', expected_value_type='number')
    args['amazon_fba_fee'].pop(field)
    assert 'amazon_fba_fee' in pe.amazon_beat(**args)['unknown_inputs']


def test_amazon_beat_approval_is_required():
    args = inputs()
    args.pop('pricing_confidence_approved', None)
    assert 'pricing_confidence_approved' in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('quantity', [None, True, 0, -1, 1.0, '50', 1, 50])
def test_band_quantity_cannot_approve_bulk_price_for_one_unit(quantity):
    args = inputs()
    args['band_lower'].update(amount='85', quantity=50)
    args['band_upper'].update(amount='85', quantity=50)
    args['floor'].update(amount='80', quantity=quantity)
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'
    args['quantity'] = 50
    assert pe.amazon_beat(**args)['result'] == ('PASS' if type(quantity) is int and quantity == 50 else 'UNKNOWN')
    args['quantity'] = 1
    args['floor'].update(amount='100', quantity=1)
    args['band_lower']['quantity'] = args['band_upper']['quantity'] = 1
    assert pe.amazon_beat(**args)['reason'] == 'BELOW_FLOOR'


def test_amazon_beat_missing_quantity_refuses():
    for name in ('floor', 'band_lower', 'band_upper'):
        args = inputs()
        del args[name]['quantity']
        assert name in pe.amazon_beat(**args)['unknown_inputs']


def test_amazon_beat_equality_and_no_mutation_or_amounts():
    args = inputs()
    before = copy.deepcopy(args)
    got = pe.amazon_beat(**args)
    assert got == dict(result='PASS', reason='AMAZON_BEAT', unknown_inputs=[],
                       terms=[f"{name}: {args[name]['vat_basis']}" for name in MONEY],
                       market='UK', currency='GBP')
    assert args == before
    assert all(isinstance(v, str) for v in got['terms'])


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('change', ['missing', 'nonvalue', 'stale', 'currency', 'vat_basis',
                                  'future', 'naive', 'bad_date', 'nan', 'infinity', 'negative',
                                  'bool_amount', 'bad_amount', 'confidence', 'source', 'empty_basis'])
def test_amazon_beat_each_invalid_fact(name, change):
    args = inputs()
    replacements = dict(nonvalue=('state', 'UNKNOWN'), stale=('observed_at', (NOW-timedelta(hours=5)).isoformat()),
                        currency=('currency', 'EUR'), vat_basis=('vat_basis', 'exclusive'),
                        future=('observed_at', (NOW+timedelta(microseconds=1)).isoformat()),
                        naive=('observed_at', NOW.replace(tzinfo=None).isoformat()),
                        bad_date=('observed_at', 'yesterday'), nan=('amount', 'NaN'),
                        infinity=('amount', 'Infinity'), negative=('amount', '-.01'),
                        bool_amount=('amount', True), bad_amount=('amount', {}),
                        confidence=('confidence', 0), source=('source', ''), empty_basis=('vat_basis', ''))
    if change == 'missing':
        del args[name]
    else:
        field, value = replacements[change]
        args[name][field] = value
    got = pe.amazon_beat(**args)
    assert (got['result'], got['reason']) == ('UNKNOWN', 'INPUT_UNKNOWN')
    assert name in got['unknown_inputs']


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('field', FIELDS)
def test_amazon_beat_every_required_field(name, field):
    args = inputs()
    del args[name][field]
    assert name in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('name', COSTS)
def test_amazon_beat_each_cost_alone_flips_result(name):
    args = inputs()
    for cost in COSTS:
        args[cost]['amount'] = '0'
    args['amazon_price']['amount'] = '90'
    assert pe.amazon_beat(**args)['result'] == 'PASS'
    args[name]['amount'] = '.01'
    assert pe.amazon_beat(**args)['reason'] == 'ABOVE_AMAZON'


@pytest.mark.parametrize('name', ('band_lower', 'band_upper', 'floor', 'amazon_price'))
def test_amazon_beat_positive_prices(name):
    args = inputs()
    args[name]['amount'] = '0'
    assert name in pe.amazon_beat(**args)['unknown_inputs']


def test_amazon_beat_floor_and_band_order():
    args = inputs()
    args['band_lower']['amount'] = '79.99'
    assert pe.amazon_beat(**args)['reason'] == 'BELOW_FLOOR'
    args['band_lower']['amount'] = '90.01'
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'


def test_amazon_beat_no_rounding_even_under_small_decimal_context():
    args = inputs()
    args['band_upper']['amount'] = '90.00000000000000000000000000001'
    with localcontext() as ctx:
        ctx.prec = 3
        assert pe.amazon_beat(**args)['reason'] == 'ABOVE_AMAZON'
    args['band_upper']['amount'] = '90.01'
    assert pe.amazon_beat(**args)['reason'] == 'ABOVE_AMAZON'


@pytest.mark.parametrize('market,currency', [('UK', 'GBP'), ('DE', 'EUR'), ('FR', 'EUR'),
    ('ES', 'EUR'), ('IT', 'EUR'), ('NL', 'EUR'), ('PL', 'EUR'), ('IE', 'EUR'),
    ('BE', 'EUR'), ('SE', 'EUR'), ('AT', 'EUR'), ('PT', 'EUR'), ('GR', 'EUR'),
    ('US', 'USD'), ('XX', 'EUR'), (None, 'GBP'), ('UK', None), ('DE', 'GBP')])
def test_amazon_beat_market_currency(market, currency):
    args = inputs()
    args.update(market=market, currency=currency)
    args['vat_rate']['market'] = market
    for name in MONEY:
        args[name]['currency'] = currency
        args[name]['market'] = market
    valid = market not in ('US', 'XX', None) and currency == ('GBP' if market == 'UK' else 'EUR')
    assert pe.amazon_beat(**args)['result'] == ('PASS' if valid else 'UNKNOWN')


@pytest.mark.parametrize('name', ('amazon_max_age_hours', 'cost_max_age_hours'))
@pytest.mark.parametrize('value', [None, 0, -1, float('inf'), float('nan'), True, '2'])
def test_amazon_beat_invalid_limits(name, value):
    args = inputs()
    args[name] = value
    assert name in pe.amazon_beat(**args)['unknown_inputs']


def test_amazon_beat_separate_age_limits_and_aware_offsets():
    args = inputs()
    args['amazon_price']['observed_at'] = (NOW-timedelta(hours=2)).isoformat()
    for name in MONEY:
        if name != 'amazon_price':
            args[name]['observed_at'] = (NOW-timedelta(hours=4)).astimezone(timezone(timedelta(hours=2))).isoformat()
    assert pe.amazon_beat(**args)['result'] == 'PASS'
    args['amazon_price']['observed_at'] = (NOW-timedelta(hours=2, microseconds=1)).isoformat()
    assert pe.amazon_beat(**args)['unknown_inputs'] == ['amazon_price']


def test_amazon_beat_freshness_is_exact_under_small_context_and_traps():
    args = inputs()
    args['amazon_price']['observed_at'] = (NOW-timedelta(hours=2, microseconds=1)).isoformat()
    with localcontext() as ctx:
        ctx.prec = 3
        ctx.traps[Inexact] = True
        assert pe.amazon_beat(**args)['unknown_inputs'] == ['amazon_price']
        args['amazon_price']['observed_at'] = (NOW-timedelta(seconds=1)).isoformat()
        assert pe.amazon_beat(**args)['result'] == 'PASS'


@pytest.mark.parametrize('now', [None, 'today', NOW.replace(tzinfo=None)])
def test_amazon_beat_invalid_now(now):
    args = inputs()
    args['now'] = now
    assert 'now' in pe.amazon_beat(**args)['unknown_inputs']


def test_amazon_beat_unknown_precedes_fail_and_collects_all_invalid_inputs():
    args = inputs()
    args['band_lower']['amount'] = '1'
    args['amazon_price'] = None
    args['dhl_inbound'] = None
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN'
    assert got['unknown_inputs'] == ['amazon_price', 'dhl_inbound']


ENGINE_SOURCE = 'scripts/t2x_envision/set_prices.py:generate_strategy_bands'
BANDS = ('band_lower', 'band_upper', 'floor')


def test_amazon_beat_basis_contract_constant():
    rules = pe.AMAZON_BEAT_VAT_BASIS
    assert set(rules) == set(MONEY)
    for name in MONEY:
        expected = (('INCL_VAT',) if name == 'amazon_price' else
                    ('INCL_VAT', 'EX_VAT') if name in BANDS else
                    ('AS_CHARGED', 'INCL_VAT'))
        assert rules[name]['accepted'] == expected
        if name in BANDS:
            assert rules[name]['incl_vat_sources'] == (ENGINE_SOURCE,)


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('basis', ['INCL_VAT', 'EX_VAT', 'AS_CHARGED', 'inclusive', None, []])
def test_amazon_beat_per_term_basis_acceptance_and_refusal(name, basis):
    args = inputs()
    args[name]['vat_basis'] = basis
    if name in BANDS and basis == 'INCL_VAT':
        for band in BANDS:
            args[band]['source'] = ENGINE_SOURCE
            args[band]['vat_basis'] = 'INCL_VAT'
    accepted = (basis == 'INCL_VAT' if name == 'amazon_price' else
                basis in ('INCL_VAT', 'EX_VAT') if name in BANDS else
                basis in ('AS_CHARGED', 'INCL_VAT'))
    got = pe.amazon_beat(**args)
    assert got['result'] == ('PASS' if accepted else 'UNKNOWN')
    if not accepted:
        assert name in got['unknown_inputs']


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('source', ['Keepa', 'matrix:keepa_buybox', 'KEEPA export'])
def test_amazon_beat_keepa_ex_vat_refused(name, source):
    args = inputs()
    args[name].update(source=source, vat_basis='EX_VAT')
    assert name in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('name', BANDS)
@pytest.mark.parametrize('source,basis', [
    (ENGINE_SOURCE, 'EX_VAT'), ('verified external band', 'INCL_VAT'),
    (ENGINE_SOURCE + ':spoof', 'INCL_VAT'), (ENGINE_SOURCE.upper(), 'INCL_VAT'),
    ('Keepa', 'EX_VAT'), ('Keepa', 'INCL_VAT'),
])
def test_amazon_beat_mislabel_never_turns_correct_fail_into_pass(name, source, basis):
    args = inputs()
    if name == 'band_upper':
        args[name]['amount'] = '96'  # wrongly shrinking this would pass
    elif name == 'band_lower':
        args[name]['amount'] = '79'
    else:
        args[name]['amount'] = '81'  # wrongly shrinking the floor would pass
    assert pe.amazon_beat(**args)['result'] == 'FAIL'
    args[name].update(source=source, vat_basis=basis)
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN'
    assert name in got['unknown_inputs']


@pytest.mark.parametrize('change', ['missing', 'not_mapping', 'missing_market', 'market',
    'missing_rate', 'missing_source', 'source', 'missing_observed_at', 'stale', 'future',
    'naive', 'bad_date', 'nan', 'inf', 'negative', 'one', 'bool', 'bad_type'])
def test_amazon_beat_invalid_vat_rate_fact(change):
    args = inputs()
    if change == 'missing':
        del args['vat_rate']
    elif change == 'not_mapping':
        args['vat_rate'] = '0.2'
    elif change.startswith('missing_'):
        del args['vat_rate'][change.removeprefix('missing_')]
    else:
        field, value = {
            'market': ('market', 'DE'), 'source': ('source', ''),
            'stale': ('observed_at', (NOW-timedelta(hours=4, microseconds=1)).isoformat()),
            'future': ('observed_at', (NOW+timedelta(microseconds=1)).isoformat()),
            'naive': ('observed_at', NOW.replace(tzinfo=None)),
            'bad_date': ('observed_at', 'yesterday'),
            'nan': ('rate', 'NaN'), 'inf': ('rate', 'Infinity'),
            'negative': ('rate', '-.01'), 'one': ('rate', 1),
            'bool': ('rate', True), 'bad_type': ('rate', {}),
        }[change]
        args['vat_rate'][field] = value
    assert 'vat_rate' in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('rate', ['0', '0.2', '0.19', '0.99999999999999999999'])
@pytest.mark.parametrize('upper,expected', [('90', 'PASS'), ('90.00000000000000000001', 'FAIL')])
def test_amazon_beat_engine_inclusive_and_external_exclusive_equivalence(rate, upper, expected):
    args = inputs()
    args['vat_rate']['rate'] = rate
    args['band_upper']['amount'] = upper
    for band in BANDS:
        args[band]['vat_rate_applied'] = rate
    with localcontext() as ctx:
        ctx.prec = 100
        tax = Decimal('90') * Decimal(rate)
        args['import_vat']['amount'] = str(1 + tax)
        args['amazon_price']['amount'] = str(97 + tax)
    assert pe.amazon_beat(**args)['result'] == expected
    for name in BANDS:
        with localcontext() as ctx:
            ctx.prec = 100
            args[name].update(source=ENGINE_SOURCE, vat_basis='INCL_VAT',
                              amount=str(Decimal(args[name]['amount']) * (1 + Decimal(rate))))
    with localcontext() as ctx:
        ctx.prec = 3
        ctx.traps[Inexact] = True
        got = pe.amazon_beat(**args)
    assert got['result'] == expected
    assert all('INCL_VAT divided by (1+rate)' in term for term in got['terms'][:3])
    assert not any(rate in term for term in got['terms'])


def test_amazon_beat_mixed_band_bases_refused():
    args = inputs()
    args['band_lower'].update(amount='96', vat_basis='INCL_VAT', source=ENGINE_SOURCE)
    args['amazon_price']['source'] = 'Keepa buybox'
    args['amazon_fba_fee']['vat_basis'] = 'INCL_VAT'
    args['vat_rate']['observed_at'] = (NOW-timedelta(hours=4)).isoformat()
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'
    args['band_upper']['amount'] = '79'
    assert {'band_lower', 'band_upper'} <= set(pe.amazon_beat(**args)['unknown_inputs'])


def test_amazon_beat_recurring_division_boundary_without_rounding():
    args = inputs()
    args['vat_rate']['rate'] = '0.2'
    for band in BANDS:
        args[band].update(vat_basis='INCL_VAT', source=ENGINE_SOURCE, vat_rate_applied='0.2')
    args['band_upper']['amount'] = '1'
    args['band_lower']['amount'] = args['floor']['amount'] = '0.1'
    for name in COSTS:
        args[name]['amount'] = '0'
    args['import_vat']['amount'] = '0.17'
    # 1 / 1.2 + .17 is strictly above the truncated recurring boundary.
    args['amazon_price']['amount'] = '1.00' + '3' * 180
    with localcontext() as ctx:
        ctx.prec = 3
        ctx.traps[Inexact] = True
        assert pe.amazon_beat(**args)['reason'] == 'ABOVE_AMAZON'
        args['amazon_price']['amount'] = '1.00' + '3' * 179 + '4'
        assert pe.amazon_beat(**args)['result'] == 'PASS'


BAD_CONFIDENCE = [None, 0, -0.01, 1.01, True, False, '1', {}, [],
                  float('nan'), float('inf'), float('-inf'),
                  Decimal('NaN'), Decimal('sNaN'), Decimal('Infinity')]


@pytest.mark.parametrize('name', (*MONEY, 'vat_rate'))
@pytest.mark.parametrize('confidence', BAD_CONFIDENCE)
def test_amazon_beat_fix9_every_fact_refuses_bad_confidence(name, confidence):
    args = inputs()
    args[name]['confidence'] = confidence
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN'
    assert got['unknown_inputs'] == [name]


@pytest.mark.parametrize('name', (*MONEY, 'vat_rate'))
def test_amazon_beat_fix9_every_fact_requires_confidence(name):
    args = inputs()
    del args[name]['confidence']
    assert pe.amazon_beat(**args)['unknown_inputs'] == [name]


@pytest.mark.parametrize('state', [None, 'UNKNOWN', 'ABSENT', True, 1])
def test_amazon_beat_fix9_vat_requires_value_state(state):
    args = inputs()
    args['vat_rate']['state'] = state
    assert pe.amazon_beat(**args)['unknown_inputs'] == ['vat_rate']


def test_amazon_beat_fix9_vat_requires_state():
    args = inputs()
    del args['vat_rate']['state']
    assert pe.amazon_beat(**args)['unknown_inputs'] == ['vat_rate']


@pytest.mark.parametrize('name', (*MONEY, 'vat_rate'))
@pytest.mark.parametrize('confidence', [1, 0.5, Decimal('0.01')])
def test_amazon_beat_fix9_valid_confidence_remains_accepted(name, confidence):
    args = inputs()
    args[name]['confidence'] = confidence
    assert pe.amazon_beat(**args)['result'] == 'PASS'


@pytest.mark.parametrize('name', (*MONEY, 'vat_rate'))
@pytest.mark.parametrize('case', ['stale', 'future_fold', 'fresh_fold'])
def test_amazon_beat_fix9_dst_uses_real_elapsed_time(name, case):
    london = ZoneInfo('Europe/London')
    if case == 'stale':
        now = datetime(2026, 10, 25, 2, 30, tzinfo=london)
        observed = datetime(2026, 10, 25, 0, 30, tzinfo=london)
    elif case == 'future_fold':
        now = datetime(2026, 10, 25, 1, 45, tzinfo=london, fold=0)
        observed = datetime(2026, 10, 25, 1, 15, tzinfo=london, fold=1)
    else:
        now = datetime(2026, 10, 25, 1, 15, tzinfo=london, fold=1)
        observed = datetime(2026, 10, 25, 1, 45, tzinfo=london, fold=0)
    args = inputs()
    args.update(now=now, amazon_max_age_hours=2, cost_max_age_hours=2)
    for fact in (*MONEY, 'vat_rate'):
        args[fact]['observed_at'] = now
    args[name]['observed_at'] = observed
    got = pe.amazon_beat(**args)
    assert got['unknown_inputs'] == ([] if case == 'fresh_fold' else [name])
    assert got['result'] == ('PASS' if case == 'fresh_fold' else 'UNKNOWN')


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('value', ['1e999999999999999999', '1e-999999999999999999', '9' * 3000])
def test_amazon_beat_fix11_bounded_amounts(name, value):
    args = inputs()
    args[name]['amount'] = value
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN' and name in got['unknown_inputs']


@pytest.mark.parametrize('name', MONEY)
def test_amazon_beat_fix11_huge_confidence(name):
    args = inputs()
    args[name]['confidence'] = 10 ** 5000
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN' and name in got['unknown_inputs']


@pytest.mark.parametrize('name', BANDS)
@pytest.mark.parametrize('basis', ['EX_VAT', 'INCL_VAT'])
@pytest.mark.parametrize('bad', [None, True, {}, [], 'NaN', 'Infinity', '0.19', 10**400])
def test_amazon_beat_fix13_applied_rate_required_and_bound(name, basis, bad):
    args = inputs()
    for band in BANDS:
        args[band].update(vat_basis=basis, source=ENGINE_SOURCE if basis == 'INCL_VAT' else 'wp1')
    args[name]['vat_rate_applied'] = bad
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN' and name in got['unknown_inputs']


@pytest.mark.parametrize('name', BANDS)
@pytest.mark.parametrize('field', ['source', 'vat_basis', 'vat_rate_applied'])
def test_amazon_beat_fix13_band_family_agrees(name, field):
    args = inputs()
    args[name][field] = {'source': 'another producer', 'vat_basis': 'INCL_VAT', 'vat_rate_applied': '0.2'}[field]
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'
    args = inputs()
    del args[name]['vat_rate_applied']
    assert name in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('name', MONEY)
@pytest.mark.parametrize('field,bad', [('market', 'FR'), ('product_key', 'other'), ('market', None), ('product_key', None)])
def test_amazon_beat_fix13_fact_identity(name, field, bad):
    args = inputs()
    args[name][field] = bad
    if name == 'amazon_price':
        args[name]['source'] = 'keepa:amazon.fr'
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN' and name in got['unknown_inputs']


@pytest.mark.parametrize('key', [None, '', ' ', True, 1, [], {}])
def test_amazon_beat_fix13_product_key_required(key):
    args = inputs()
    args['product_key'] = key
    assert 'product_key' in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('limit', ['amazon_max_age_hours', 'cost_max_age_hours'])
@pytest.mark.parametrize('value', [168.0001, Decimal('1e6'), 10**400])
def test_amazon_beat_fix13_age_cap(limit, value):
    args = inputs()
    args[limit] = value
    args['amazon_price']['observed_at'] = NOW-timedelta(hours=17520)
    assert limit in pe.amazon_beat(**args)['unknown_inputs']


@pytest.mark.parametrize('tax,expected', [('0', 'UNKNOWN'), ('10', 'UNKNOWN'), ('19.989999', 'UNKNOWN'),
                                         ('19.99', 'PASS'), ('20', 'PASS'), ('21', 'PASS')])
@pytest.mark.parametrize('basis', ['EX_VAT', 'INCL_VAT'])
def test_amazon_beat_fix13_import_vat_on_our_price(tax, expected, basis):
    args = inputs()
    args['vat_rate']['rate'] = '0.2'
    for band in BANDS:
        args[band].update(amount='120' if basis == 'INCL_VAT' else '100', vat_basis=basis,
                          source=ENGINE_SOURCE if basis == 'INCL_VAT' else 'wp1', vat_rate_applied='0.2')
    args['import_vat']['amount'] = tax
    args['amazon_price']['amount'] = '200'
    with localcontext() as ctx:
        ctx.prec = 3
        ctx.traps[Inexact] = True
        got = pe.amazon_beat(**args)
    assert got['result'] == expected
    if expected == 'UNKNOWN':
        assert got['unknown_inputs'] == ['import_vat']


@pytest.mark.parametrize('market,rate,applied,upper,amazon', [
    ('DE', '0.19', '0', '100', '90'), ('UK', '0.5', '0.2', '120', '90')])
def test_amazon_beat_fix13_opus_route_rate_probes(market, rate, applied, upper, amazon):
    args = inputs()
    cur = 'GBP' if market == 'UK' else 'EUR'
    args.update(market=market, currency=cur)
    args['vat_rate'].update(market=market, rate=rate)
    for name in MONEY:
        args[name].update(market=market, currency=cur)
    for band in BANDS:
        args[band].update(amount=upper, source=ENGINE_SOURCE, vat_basis='INCL_VAT', vat_rate_applied=applied)
    args['amazon_price']['amount'] = amazon
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'


def test_amazon_beat_fix13_reverse_charge_and_mixed_floor_probe():
    args = inputs()
    for name in BANDS:
        args[name].update(amount='100', source=ENGINE_SOURCE, vat_basis='INCL_VAT')
    args['amazon_price']['amount'] = '90'
    assert pe.amazon_beat(**args)['reason'] == 'ABOVE_AMAZON'
    args['band_lower'].update(amount='90', source='wp1', vat_basis='EX_VAT')
    args['band_upper'].update(amount='90', source='wp1', vat_basis='EX_VAT')
    assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'


@pytest.mark.parametrize('name', (*MONEY, 'vat_rate', 'now'))
@pytest.mark.parametrize('year', [1, 9999])
@pytest.mark.parametrize('offset', [-23, -1, 0, 1, 23])
def test_amazon_beat_extreme_timestamps(name, year, offset):
    stamp = datetime(year, 1 if year == 1 else 12, 1 if year == 1 else 31,
                     tzinfo=timezone(timedelta(hours=offset)))
    args = inputs()
    if name == 'now':
        args[name] = stamp
    else:
        args[name]['observed_at'] = stamp.isoformat()
    got = pe.amazon_beat(**args)
    assert got['result'] == 'UNKNOWN' and name in got['unknown_inputs']


def test_amazon_beat_hostile_scalar_matrix():
    hostile = [10**10000, float('nan'), float('inf'), [['nested']], {}, b'bytes',
               '\ud800', datetime.min.replace(tzinfo=timezone.utc),
               datetime.max.replace(tzinfo=timezone.utc)]
    for name in (*MONEY, 'vat_rate'):
        for field in inputs()[name]:
            if field == 'vat_rate_applied' and name not in BANDS:
                continue  # Only band facts declare an applied rate.
            for value in hostile:
                args = inputs()
                args[name][field] = value
                assert pe.amazon_beat(**args)['result'] == 'UNKNOWN', (name, field, type(value))
    for value in [*hostile, NOW.isoformat()]:
        args = inputs(); args['now'] = value
        assert pe.amazon_beat(**args)['result'] == 'UNKNOWN'
