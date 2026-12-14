"""Neutral, offline provenance gate. Never derives evidence from numeric values."""
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import math


def input_metadata(value, source, settings, *, now=None, role):
    """Return a complete typed packet; caller supplies authoritative source evidence."""
    source = source if isinstance(source, dict) else {}
    settings = settings if isinstance(settings, dict) else {}
    values = settings.get('values')
    values = values if isinstance(values, dict) else {}
    now = now or datetime.now(timezone.utc)
    meta = {key: source.get(key) for key in ('currency', 'observed_at', 'source_id', 'value_type', 'expected_value_type')}
    for key in ('pdef_component', 'from_currency', 'to_currency', 'source', 'direct', 'authoritative',
                'source_receipt_id', 'applies_to_channel', 'unit'):
        if key in source:
            meta[key] = source[key]
    meta['confidence'] = None
    meta['settings_version'] = source.get('settings_version')
    definition = source.get('pdef_component')
    expected = definition.get('value_type') if isinstance(definition, dict) else source.get('expected_value_type')
    expected_unit = 'count' if role in ('stock', 'pack') else 'ratio' if role == 'tax' or role.startswith('gp_') else None
    try:
        stamp = datetime.fromisoformat(str(source.get('observed_at')).replace('Z', '+00:00'))
        hours = (now - stamp).total_seconds() / 3600
    except (ValueError, TypeError):
        hours = None
    limit = values.get('fx_freshness_hours' if role == 'fx' else
                       'keepa_freshness_hours' if role == 'amazon_inc' else 'input_cost_freshness_hours')
    reason = None
    try:
        numeric = not isinstance(value, bool) and Decimal(str(value)).is_finite()
    except (ValueError, InvalidOperation):
        numeric = False
    if any(source.get(k) is None or source.get(k) == '' for k in ('state', 'authoritative', 'direct', 'value_type', 'expected_value_type')):
        reason = 'PROVENANCE_MISSING'
    elif value is None:
        reason = 'PROVIDER_NULL'
    elif not numeric or source.get('value_type') != 'number' or expected != 'number' or source.get('expected_value_type') != expected:
        reason = 'TYPE_MISMATCH'
    elif source.get('state') != 'VALUE' or source.get('authoritative') is not True or source.get('direct') is not True:
        reason = 'UNKNOWN_CONTRACT'
    elif not isinstance(meta.get('source_id'), str) or not meta['source_id'].strip() or (
            (meta.get('unit') != expected_unit or meta.get('currency') is not None) if expected_unit else
            not (isinstance(meta.get('currency'), str) and meta['currency'].strip())):
        reason = 'PROVENANCE_MISSING'
    elif hours is None or type(limit) not in (int, float) or not math.isfinite(limit) or not 0 <= hours <= limit:
        reason = 'STALE_OR_UNDATED'
    elif role == 'fx' and (not values.get('fx_authoritative_source') or source.get('source') != values['fx_authoritative_source']):
        reason = 'FX_SOURCE_UNAPPROVED'
    elif not isinstance(meta['settings_version'], str) or not meta['settings_version'].strip():
        reason = 'SETTINGS_VERSION_MISSING'
    elif meta['settings_version'] != settings.get('settings_version'):
        reason = 'SETTINGS_VERSION_MISMATCH'
    elif source.get('confidence') is None:
        reason = 'CONFIDENCE_MISSING'
    elif type(source['confidence']) not in (int, float) or not math.isfinite(source['confidence']) or not 0 <= source['confidence'] <= 1:
        reason = 'CONFIDENCE_INVALID'
    meta['state'] = reason or 'VALUE'
    if expected_unit and meta.get('currency') is None:
        meta.pop('currency', None)
    key = 'confidence_refused' if reason else 'confidence_direct'
    confidence = values.get(key)
    if (reason not in ('SETTINGS_VERSION_MISSING', 'SETTINGS_VERSION_MISMATCH', 'CONFIDENCE_MISSING', 'CONFIDENCE_INVALID')
            and values.get('pricing_confidence_approved') is True and isinstance(settings.get('settings_version'), str) and settings['settings_version']
            and type(confidence) in (int, float) and math.isfinite(confidence) and 0 <= confidence <= 1):
        supplied = source.get('confidence')
        meta['confidence'] = min(confidence, supplied) if type(supplied) in (int, float) and math.isfinite(supplied) and 0 <= supplied <= 1 else None
    return meta
