"""Private configuration validation and fail-closed entry points."""
import ast
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from scripts.t2x_envision import private_factors as pf


def configure(tmp_path, monkeypatch, contents):
    path = tmp_path / "inputs.json"
    path.write_text(contents, encoding="utf-8")
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(path))
    pf.reset_cache()
    return path


@pytest.mark.parametrize("kind", ["missing", "json", "missing_key", "unknown_key", "zero", "large", "nan", "infinite", "flat_one", "above_cap", "numeric"])
def test_invalid_config_is_value_free(tmp_path, monkeypatch, private_factors, kind):
    raw = private_factors.copy()
    if kind == "missing_key":
        raw.pop("uk_price_factor")
    elif kind == "unknown_key":
        raw["extra"] = "sensitive-sentinel"
    elif kind in ("zero", "large", "nan", "infinite", "numeric"):
        raw["uk_price_factor"] = {"zero": "0", "large": "2", "nan": "NaN", "infinite": "Infinity", "numeric": 1}[kind]
    elif kind == "flat_one":
        raw["flat_rate_vat"] = "1"
    elif kind == "above_cap":
        raw["real_price_factor_eu"] = "1"
    path = configure(tmp_path, monkeypatch, "broken-sensitive-sentinel" if kind == "json" else json.dumps(raw))
    if kind == "missing":
        path.unlink()
    with pytest.raises(pf.PrivateFactorsError) as exc:
        pf.load_factors()
    assert str(exc.value) == "refused: private pricing config ENVISION_PRICING_FACTORS_FILE is missing or invalid"


def test_in_repo_file_refused(monkeypatch):
    path = Path(pf.__file__).with_name("private_factors.example.json")
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(path))
    pf.reset_cache()
    with pytest.raises(pf.PrivateFactorsError):
        pf.load_factors()


def test_relative_in_repo_file_refused(monkeypatch):
    root = Path(pf.__file__).resolve().parents[2]
    monkeypatch.chdir(root)
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE",
                       "scripts/t2x_envision/private_factors.example.json")
    pf.reset_cache()
    with pytest.raises(pf.PrivateFactorsError):
        pf.load_factors()


def test_symlink_into_repo_refused(tmp_path, monkeypatch):
    target = Path(pf.__file__).with_name("private_factors.example.json")
    link = tmp_path / "linked.json"
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip("OS does not permit creating test symlinks")
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(link))
    pf.reset_cache()
    with pytest.raises(pf.PrivateFactorsError):
        pf.load_factors()


def pricing_module(name, monkeypatch):
    # Production one-off scripts use sibling imports; resolve them from this checkout.
    monkeypatch.syspath_prepend(str(Path(pf.__file__).parent))
    monkeypatch.syspath_prepend(str(Path(pf.__file__).parent / "fms_sync"))
    return importlib.import_module(name)


def forbid_pricing_io(tmp_path, monkeypatch):
    import socket
    import moq_sync
    import requests

    missing = tmp_path / "missing.json"
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(missing))
    pf.reset_cache()
    read = Path.read_text

    def fail(*args, **kwargs):
        pytest.fail("pricing I/O reached before private config validation", pytrace=False)

    def config_only(path, *args, **kwargs):
        if path != missing:
            fail()
        return read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", config_only)
    monkeypatch.setattr(Path, "write_text", fail)
    monkeypatch.setattr(Path, "mkdir", fail)
    monkeypatch.setattr(moq_sync, "moq_load_env", fail)
    monkeypatch.setattr(moq_sync, "woo", fail)
    if "hide_stock" in sys.modules:
        for name in ("fetch_store", "fetch_fms", "set_prices_skus"):
            monkeypatch.setattr(sys.modules["hide_stock"], name, fail)
    monkeypatch.setattr(requests, "Session", fail)
    monkeypatch.setattr(socket, "create_connection", fail)


@pytest.mark.parametrize("module,args", [
    ("set_prices", ["bands", "--plan", "absent", "--out", "absent-output"]),
    ("set_prices", ["plan"]),
    ("set_prices", ["apply", "--plan", "absent", "--stamp", "test"]),
    ("set_prices", ["sheet", "--plan", "absent"]),
    ("set_prices", ["check"]),
    ("set_prices", ["eu"]),
    ("price_catalogue", ["plan"]),
    ("hide_stock", ["plan"]),
    ("hide_stock", ["apply", "--stamp", "test"]),
    ("hide_stock", ["--self-test"]),
    ("price_vs_cost", None),
    ("price_catalogue", ["apply", "--plan", "absent", "--stamp", "test"]),
    ("supplier_api_offers", None),
    ("set_prices_sources", ["--feed", "absent"]),
    ("scripts.t2x_envision.tier_pricing.profit_list", None),
])
def test_pricing_cli_gate_blocks_io(module, args, tmp_path, monkeypatch, capsys):
    target = pricing_module(module, monkeypatch)
    before = set(tmp_path.iterdir())
    forbid_pricing_io(tmp_path, monkeypatch)
    assert (target.main() if args is None else target.main(args)) == 2
    packet = json.loads(capsys.readouterr().out)
    assert packet["error"] == "refused: private pricing config ENVISION_PRICING_FACTORS_FILE is missing or invalid"
    assert set(tmp_path.iterdir()) == before


@pytest.mark.parametrize("module,entry,args", [
    ("price_catalogue", "run_plan", (None,)),
    ("hide_stock", "run_plan", ()),
    ("hide_stock", "run_apply", ("test", None)),
    ("hide_stock", "self_test", ()),
    ("price_vs_cost", "run", ()),
    ("price_catalogue", "run_apply", ("test", "absent")),
    ("set_prices", "run_bands", (None,)),
    ("set_prices", "run_sheet", (None,)),
    ("set_prices", "run_check", (None,)),
    ("set_prices_sources", "load_inputs", ([],)),
    ("set_prices_sources", "gather", ([], [])),
    ("supplier_api_offers", "fetch_api_offers", ([], {}, None, None, None)),
])
def test_direct_pricing_gate_blocks_io(module, entry, args, tmp_path, monkeypatch):
    target = pricing_module(module, monkeypatch)
    before = set(tmp_path.iterdir())
    forbid_pricing_io(tmp_path, monkeypatch)
    with pytest.raises(pf.PrivateFactorsError):
        getattr(target, entry)(*args)
    assert set(tmp_path.iterdir()) == before


def test_default_path_uses_runtime_home(tmp_path, monkeypatch, private_factors):
    monkeypatch.delenv("ENVISION_PRICING_FACTORS_FILE", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    path = tmp_path / ".config/exsel/envision-pricing-factors.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(private_factors), encoding="utf-8")
    pf.reset_cache()
    assert str(pf.get_factor("uk_price_factor")) == private_factors["uk_price_factor"]


def test_cold_import_does_not_require_config(tmp_path):
    root = Path(pf.__file__).resolve().parents[2]
    env = dict(os.environ, ENVISION_PRICING_FACTORS_FILE=str(tmp_path / "missing.json"),
               SET_PRICES_OUT=str(tmp_path))
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "import set_prices, pricing_engine, set_prices_sources, supplier_api_offers")
    result = subprocess.run([sys.executable, "-c", code, str(Path(pf.__file__).parent)],
                            cwd=root, env=env, capture_output=True, text=True)
    assert result.returncode == 0
    assert not result.stdout and not result.stderr


@pytest.mark.parametrize("bands", [False, True])
def test_cold_import_blocks_environment_and_pricing_io(tmp_path, bands):
    root = Path(pf.__file__).resolve().parents[2]
    env = dict(os.environ, ENVISION_PRICING_FACTORS_FILE=str(tmp_path / "missing.json"))
    env.pop("SET_PRICES_OUT", None)
    code = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[2])
sys.argv = ['set_prices.py'] + (['bands'] if sys.argv[3] == 'True' else [])
import moq_sync
def fail(*args, **kwargs):
    raise AssertionError('import reached environment or pricing I/O')
moq_sync.env_local_value = fail
moq_sync.moq_load_env = fail
moq_sync.woo = fail
Path.read_text = fail
Path.write_text = fail
import set_prices
import hide_stock
hide_stock.fetch_store = fail
hide_stock.fetch_fms = fail
hide_stock.set_prices_skus = fail
import price_vs_cost
assert 'OUT' not in vars(set_prices)
assert 'PRODUCTS_JSON' not in vars(set_prices)
if sys.argv[1:] == ['bands']:
    import tempfile
    assert set_prices.OUT == Path(tempfile.gettempdir())
else:
    set_prices.state_folder = lambda: Path('synthetic-state')
    assert set_prices.OUT == Path('synthetic-state')
set_prices.OUT = Path('overridden-state')
assert set_prices._state_value('OUT') == Path('overridden-state')
assert set_prices.PRODUCTS_JSON == Path('overridden-state/products.json')
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(Path(pf.__file__).parent),
         str(Path(pf.__file__).parent / "fms_sync"), str(bands)],
        cwd=root, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stdout and not result.stderr


def test_cache_reset(tmp_path, monkeypatch, private_factors):
    path = configure(tmp_path, monkeypatch, json.dumps(private_factors))
    first = pf.get_factor("uk_price_factor")
    path.write_text("{}", encoding="utf-8")
    assert pf.get_factor("uk_price_factor") == first
    pf.reset_cache()
    with pytest.raises(pf.PrivateFactorsError):
        pf.load_factors()


def test_float_callers_keep_float_types():
    import set_prices_sources as sources
    import supplier_api_offers as offers
    assert isinstance(sources.EU_TO_UK_FACTOR, float)
    assert isinstance(offers.landed_unit({"location": "EU", "price_gbp": 100.0}), float)


def test_every_offer_ranking_requires_config(tmp_path, monkeypatch):
    import set_prices_sources as sources
    import supplier_api_offers as offers
    import set_prices_hourly as hourly
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(tmp_path / "missing.json"))
    pf.reset_cache()
    with pytest.raises(pf.PrivateFactorsError):
        offers.landed_unit({"cost_rule": offers.COST_RULE_QOGITA_UK, "price_gbp": 100.0})
    with pytest.raises(pf.PrivateFactorsError):
        sources.rank_offers([])
    receipt, code = hourly.run(False)
    assert code != 0 and "ENVISION_PRICING_FACTORS_FILE" in receipt["error"]


@pytest.mark.parametrize("module,args", [("set_prices", ["plan"]), ("set_prices", ["apply", "--plan", "absent", "--stamp", "test"]), ("set_prices_hourly", ["--execute"])])
def test_entry_refuses_before_io(module, args, tmp_path, monkeypatch, capsys):
    target = importlib.import_module(module)
    monkeypatch.setenv("ENVISION_PRICING_FACTORS_FILE", str(tmp_path / "missing.json"))
    pf.reset_cache()
    assert target.main(args) != 0
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 1
    assert "ENVISION_PRICING_FACTORS_FILE" in lines[0]
    assert "Traceback" not in lines[0]


def test_factor_names_have_no_numeric_assignments():
    root = Path(pf.__file__).parent
    names = {"REAL_PRICE_FACTOR", "MAX_REAL_PRICE_FACTOR", "UK_PRICE_FACTOR", "FLAT_RATE_VAT", "EU_TO_UK_FACTOR"}
    for path in root.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in node.targets):
                assert not any(isinstance(n, ast.Constant) and isinstance(n.value, (str, float, int)) for n in ast.walk(node.value)), path.name


def test_price_vs_cost_imports_this_checkouts_hide_stock_in_a_fresh_interpreter():
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    code = ("import importlib.util,sys;"
            "p=r'%s';spec=importlib.util.spec_from_file_location('pvc',p);m=importlib.util.module_from_spec(spec);"
            "spec.loader.exec_module(m);print(m.hs.__file__)") % (root / "scripts/t2x_envision/fms_sync/price_vs_cost.py")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=root, timeout=60)
    assert out.returncode == 0, out.stderr[-300:]
    assert Path(out.stdout.strip()).resolve() == (root / "scripts/t2x_envision/fms_sync/hide_stock.py").resolve()
