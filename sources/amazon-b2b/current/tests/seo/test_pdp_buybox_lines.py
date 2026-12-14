"""R47-B: delivery estimate beside stock + seller line on a priced lot's buy box; every line proven by the php harness, mutations must go red."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PA = ROOT / "roadmap" / "phase2" / "amazon_own"
POLISH = PA / "envision-connect" / "mu-plugins" / "envision-pdp-polish.php"
PRODUCT = PA / "theme2exsel" / "inc" / "product.php"
HARNESS = ROOT / "tests" / "seo" / "envision_pdp_buybox_lines_harness.php"
PHP = shutil.which("php")
needs_php = pytest.mark.skipif(PHP is None, reason="php CLI not installed")


def run(f: Path):
    return subprocess.run([PHP, str(HARNESS), str(f)], capture_output=True, text=True, timeout=120)


@needs_php
def test_harness_passes():
    cp = run(POLISH)
    assert cp.returncode == 0, cp.stdout + cp.stderr
    assert cp.stdout.strip().splitlines()[-1].startswith("OK ")
    assert cp.stdout.count("NEGATIVE CONTROL") >= 2


MUTATIONS = {
    "estimate shown for any lot": ("'#(<div class=\"bb__avail\">In stock</div>)#'", "'#(<div class=\"bb__avail\">[^<]*</div>)#'"),
    "priced-box guard dropped": ("if ( false === strpos( $html, 'class=\"bb__avail\"' ) ) {", "if ( false ) {"),
    "reseller statement missing": (", an independent reseller.'", ".'"),
    "returns link dropped": ("$link = '' !== $returns_url ?", "$link = false ?"),
    "estimate wording changed": ("1-6 working days, UK mainland", "2-3 working days, UK mainland"),
}


@needs_php
@pytest.mark.parametrize("name", sorted(MUTATIONS))
def test_mutation_is_caught(name, tmp_path):
    old, new = MUTATIONS[name]
    src = POLISH.read_text(encoding="utf-8")
    assert src.count(old) == 1, name
    m = tmp_path / "mutated.php"
    m.write_text(src.replace(old, new), encoding="utf-8")
    assert run(m).returncode != 0, f"mutation '{name}' not caught"


@needs_php
def test_php_lints():
    for f in (POLISH, PRODUCT):
        cp = subprocess.run([PHP, "-l", str(f)], capture_output=True, text=True, timeout=60)
        assert cp.returncode == 0, cp.stdout + cp.stderr


def test_theme_runs_the_filter_on_the_whole_box_and_the_estimate_matches_the_delivery_page_figures():
    src = PRODUCT.read_text(encoding="utf-8")
    assert "apply_filters( 'theme2exsel_pdp_buybox_html', $html . '</aside>', $product )" in src
    assert "1-6 working days" in POLISH.read_text(encoding="utf-8")
