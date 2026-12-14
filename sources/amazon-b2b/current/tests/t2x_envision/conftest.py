"""Synthetic private inputs, installed before test module collection."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

_ENGINE = str(Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision")
if _ENGINE not in __import__("sys").path:   # the engine modules import each other by bare name
    __import__("sys").path.insert(0, _ENGINE)

_folder = TemporaryDirectory(prefix="envision-test-factors-")
_path = Path(_folder.name) / "factors.json"
SYNTHETIC = {"real_price_factor_eu": "0.60", "max_real_price_factor": "0.60",
             "uk_price_factor": "0.90", "flat_rate_vat": "0.05"}
_path.write_text(json.dumps(SYNTHETIC), encoding="utf-8")
_previous = os.environ.get("ENVISION_PRICING_FACTORS_FILE")
os.environ["ENVISION_PRICING_FACTORS_FILE"] = str(_path)
# Keep imports away from developer environment files.
os.environ.setdefault("SET_PRICES_OUT", _folder.name)


@pytest.fixture(autouse=True)
def private_factors(monkeypatch):
    from scripts.t2x_envision.private_factors import reset_cache
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(_path))
    reset_cache()
    yield SYNTHETIC.copy()
    reset_cache()


def pytest_unconfigure(config):
    if _previous is None:
        os.environ.pop("ENVISION_PRICING_FACTORS_FILE", None)
    else:
        os.environ["ENVISION_PRICING_FACTORS_FILE"] = _previous
    _folder.cleanup()
