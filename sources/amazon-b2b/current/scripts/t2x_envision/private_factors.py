"""Private pricing inputs. Importing this module does not read configuration."""
from functools import lru_cache
import json
import os
import sys
from pathlib import Path
from decimal import Decimal, InvalidOperation

# Package and direct-script imports share one process cache and exception type.
sys.modules.setdefault("private_factors", sys.modules[__name__])
sys.modules.setdefault("scripts.t2x_envision.private_factors", sys.modules[__name__])


class PrivateFactorsError(ValueError):
    """Pricing must stop because private configuration is unavailable or invalid."""


KEYS = frozenset(("real_price_factor_eu", "max_real_price_factor", "uk_price_factor", "flat_rate_vat"))


@lru_cache(maxsize=1)
def load_factors():
    """Return validated Decimals; clear with reset_cache after changing configuration."""
    path = Path(os.environ.get("ENVISION_PRICING_FACTORS_FILE") or
                Path.home() / ".config/exsel/envision-pricing-factors.json")
    message = "refused: private pricing config ENVISION_PRICING_FACTORS_FILE is missing or invalid"
    try:
        path = path.resolve()
        root = Path(__file__).resolve().parents[2]
        if path.is_relative_to(root):
            raise PrivateFactorsError(message)
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or set(raw) != KEYS:
            raise PrivateFactorsError(message)
        if any(not isinstance(value, str) for value in raw.values()):
            raise PrivateFactorsError(message)
        values = {key: Decimal(value) for key, value in raw.items()}
        if any(not value.is_finite() or not Decimal(0) < value <= Decimal(1)
               for value in values.values()):
            raise PrivateFactorsError(message)
        if values["flat_rate_vat"] >= 1 or values["real_price_factor_eu"] > values["max_real_price_factor"]:
            raise PrivateFactorsError(message)
        return values
    except (OSError, ValueError, InvalidOperation, RuntimeError):
        raise PrivateFactorsError(message) from None


def reset_cache():
    load_factors.cache_clear()


def get_factor(key):
    return load_factors()[key]
