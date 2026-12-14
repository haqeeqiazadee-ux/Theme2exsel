from datetime import datetime, timezone
import pytest
from test_strategy_bands import sp

@pytest.mark.parametrize('state', [None, 'APPLICABILITY_UNKNOWN', 'UNKNOWN_CONTRACT', 'PROVIDER_NULL'])
def test_non_value_fact_negative_control(state):
    now = datetime.now(timezone.utc)
    meta = dict(state=state, value_type='number', expected_value_type='number', currency='GBP', confidence=1, observed_at=now.isoformat())
    assert 'input_state_not_value' in sp.strategy_input_flags(meta, 'GBP', now, 1)
