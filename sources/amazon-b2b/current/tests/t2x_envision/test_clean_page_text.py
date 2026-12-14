"""clean_page_text.py: usage/compliance 'according to' wording is rewritten to neutral wording, while real source notes are
still caught by the NOTE check (controller 2026-11-30: rewrite the phrasing, never loosen the text gate)."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "reports/envision_bestseller_b2b/20261124_t0t2_b1/clean_page_text.py"


@pytest.fixture(scope="module")
def cpt():
    argv = sys.argv
    sys.argv = ["clean_page_text.py"]
    try:
        spec = importlib.util.spec_from_file_location("clean_page_text", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
    return mod


def clean(mod, text):
    hits = []
    out = mod.walk(text, "", "0000000000000", hits, set())
    return out, hits


@pytest.mark.parametrize("before, after", [
    ("1. Apply the colour according to the provided instructions.", "1. Apply the colour following the provided instructions."),
    ("Apply the mixture according to the instructions in the packaging.", "Apply the mixture following the instructions in the packaging."),
    ("Apply according to instructions provided on the pack.", "Apply following instructions provided on the pack."),
    ("Odourless, manufactured according to EU regulations", "Odourless, manufactured in line with EU regulations"),
    ("HEMA and TPO free according to applicable regulations", "HEMA and TPO free in line with applicable regulations"),
    ("applies noise cancellation according to your surroundings", "applies noise cancellation to suit your surroundings"),
])
def test_usage_wording_is_rewritten_and_passes(cpt, before, after):
    out, hits = clean(cpt, before)
    assert out == after and not hits


@pytest.mark.parametrize("note", [
    "According to the manufacturer it lasts 10 hours.",
    "according to Amazon reviews it is quiet",
    "Waterproof per the spec sheet.",
    "Battery: 5000 mAh (as stated on the box)",
    "according to the retailer listing",
    "According to the spec sheet instructions, the battery lasts 10 hours.",   # Codex r1 P2
    "according to the manufacturer's instructions",
    "according to the datasheet instructions",
    "According to the instructions supplied by the manufacturer, the battery lasts 10 hours.",   # Codex r2 P2
    "According to the product instructions, it is waterproof to 50 m.",
    "Use according to the instructions provided by the manufacturer.",
])
def test_real_source_notes_are_still_caught(cpt, note):
    _, hits = clean(cpt, note)
    assert hits, note


def test_note_pattern_itself_still_flags_the_phrase(cpt):
    assert re.search(cpt.NOTE, "according to the box") and re.search(cpt.NOTE, "per the datasheet")
