"""The pricers (hourly, daily check, lanes, plan/apply, EU) decide from the store's REST fields (regular_price, meta) and their own plan, never from
the rendered product page. So a change to the page's JSON-LD (SEO moving the price there to the inc-VAT figure, 2026-12-02) cannot make an hourly
or daily run see a mismatch and clear a listing. This pins that three ways, over an EXACT module set (a missing file fails):
  1. no module parses a response body as text/markup (`.text`, `.content`, an HTML parser, JSON-LD markers): only `.json()` of an API answer;
  2. every HTTP call a pricer makes goes to an allowlisted API target (store REST `{api}/products[/batch]`, the ITScope API), never a product URL;
  3. the detectors have negative controls: a generic requests.get(url).text price read and a GET of a permalink are both flagged."""
from __future__ import annotations

import ast
import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts" / "t2x_envision"
# Entry points of every pricing run (plan/apply, hourly, daily check, EU) plus the store helpers they call. The pricer set is the transitive
# closure of their local imports (pricing_engine, founder_vat_rule, itscope_cache, ... and anything added later), so a newly introduced pricing
# dependency is scanned automatically; a missing entry point or an empty closure fails.
ENTRY_MODULES = ("set_prices.py", "set_prices_hourly.py", "set_prices_check.py", "set_prices_eu.py", "moq_sync.py", "live_ops.py")


def local_imports(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and node.module else []
        found |= {f"{name.split('.')[0]}.py" for name in names if (SCRIPTS / f"{name.split('.')[0]}.py").is_file()}
    return found


def pricer_modules() -> list[str]:
    seen: set[str] = set()
    todo = [name for name in ENTRY_MODULES if (SCRIPTS / name).is_file()]
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo += sorted(local_imports((SCRIPTS / name).read_text(encoding="utf-8")) - seen)
    return sorted(seen)


EXTRA_RULE_FILES = ("../cloud/founder_vat_rule.py",)   # the founder VAT rule the engine mirrors; not imported, but a price rule all the same
PRICER_MODULES = tuple(pricer_modules()) + EXTRA_RULE_FILES
BODY_PARSING = (r"\.text\b", r"\.content\b", r"ld\+json", r"json_?ld", r"woocommerce-Price-amount", r"price_html", r"BeautifulSoup",
                r"\blxml\b", r"html\.parser", r"\bpermalink\b")
ALLOWED_HTTP_TARGETS = {"f'{api}/products'", "f'{api}/products/batch'", "f'{api}/orders'", "ITSCOPE_API + path", "GP_API_ENDPOINT"}   # named API endpoints only; generic url remains refused
HTTP_RECEIVER = re.compile(r"sess|requests|client|http", re.I)   # not a bare `s`: that is a dict in set_prices_sources


def body_parsing_markers(source: str) -> list[str]:
    return [m for m in BODY_PARSING if re.search(m, source, re.I)]


def http_targets(source: str) -> set[str]:
    """First argument of every get/post/put/patch/request call on a session/requests/client-like receiver."""
    out: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("get", "post", "put", "patch", "request")
                and node.args and HTTP_RECEIVER.search(ast.unparse(node.func.value))):
            out.add(ast.unparse(node.args[0]))
    return out


def test_the_pricer_module_set_is_the_import_closure_of_every_entry_point():
    assert [name for name in ENTRY_MODULES if not (SCRIPTS / name).is_file()] == []
    # the modules that decide prices must all be inside the scanned set, whatever else is added later
    assert {"pricing_engine.py", "pricing_learning.py", "set_prices_quotes.py", "supplier_api_offers.py", "itscope_cache.py",
            "set_prices_sources.py", "set_prices_keepa.py", "set_prices_db.py"} <= set(PRICER_MODULES)
    assert [name for name in EXTRA_RULE_FILES if not (SCRIPTS / name).is_file()] == []


def test_a_newly_imported_local_module_joins_the_scanned_set():
    assert local_imports("import pricing_engine\nfrom set_prices_db import x\nimport requests\n") == {"pricing_engine.py", "set_prices_db.py"}


def test_no_pricer_module_parses_a_response_body_or_page_markup():
    found = {name: body_parsing_markers((SCRIPTS / name).read_text(encoding="utf-8")) for name in PRICER_MODULES}
    assert {name: marks for name, marks in found.items() if marks} == {}


def test_every_pricer_http_call_targets_an_api_never_a_product_url():
    targets = {name: http_targets((SCRIPTS / name).read_text(encoding="utf-8")) for name in PRICER_MODULES}
    unexpected = {name: sorted(t - ALLOWED_HTTP_TARGETS) for name, t in targets.items() if t - ALLOWED_HTTP_TARGETS}
    assert unexpected == {}
    assert any(targets.values()), "the call-site scan found nothing: the detector is broken"


def test_negative_controls_the_detectors_flag_a_pricer_that_reads_a_page_price():
    generic = 'import requests\nhtml = requests.get(url).text\nprice = float(re.search(r"([0-9.]+)", html).group(1))\n'
    assert body_parsing_markers(generic) == [r"\.text\b"]
    assert http_targets(generic) == {"url"}
    session_get = 'resp = session.get(product["permalink"], timeout=60)\nbody = resp.content\n'
    assert http_targets(session_get) == {"product['permalink']"} and r"\.content\b" in body_parsing_markers(session_get)
    api_only = 'rows = session.get(f"{api}/products", params=p).json()\n'
    assert body_parsing_markers(api_only) == [] and http_targets(api_only) == {"f'{api}/products'"}
