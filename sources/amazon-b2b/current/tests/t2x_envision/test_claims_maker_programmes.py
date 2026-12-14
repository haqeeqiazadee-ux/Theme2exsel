"""Manufacturer programme wording is allowed by exact phrase (media360 scan, controller ruling, 2 Dec 2026).

Ten real public IT pages quote the MAKER's programmes: cartridge take-back (HP Planet Partners, Canon, Brother, Epson), the Brother
EcoPro subscription delivery, HP's warranty length under the page's warranty heading. They are fixtures here. Our own
returns, delivery and price promises must still be found, on those same pages.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "t2x_envision" / "page_gate"))
import claims  # noqa: E402
import claims_maker_programmes as maker  # noqa: E402

PAGES = ROOT / "tests" / "fixtures" / "t2x_envision" / "claims_allowlist_pages.json.gz"
IDS = ["113951", "119255", "52247", "54346", "66909", "70813", "71046", "71185", "71649", "71822"]


@pytest.fixture(scope="module")
def pages() -> dict:
    return json.loads(gzip.decompress(PAGES.read_bytes()).decode("utf-8"))


def test_the_ten_pages_are_the_fixtures(pages):
    assert sorted(pages) == IDS


def test_each_page_is_clean_with_the_allowlist(pages):
    for pid in IDS:
        assert claims.check_page_claims(pages[pid]) == [], pid


def test_each_page_is_flagged_without_it_so_the_allowlist_is_doing_the_work(pages, monkeypatch):
    # every one of the ten is a finding under the plain rule list: the allowlist, not a looser rule, clears it
    monkeypatch.setattr(maker, "MAKER_ALLOWED", {})
    for pid in IDS:
        assert claims.check_page_claims(pages[pid]), pid


def test_every_phrase_is_normalised_names_its_programme_and_gives_a_reason():
    for phrase, why in maker.MAKER_ALLOWED.items():
        assert phrase == claims._norm(phrase), phrase                  # matched verbatim after _norm: lower case, one space
        assert why and any(b in why for b in ("HP", "Canon", "Brother", "Epson")), phrase      # the reason names the maker
        if "warranty" not in phrase:   # the take-back and subscription phrases carry the brand in their own wording
            assert any(b in phrase for b in ("brother", "canon", "hp ", "epson")), phrase
        assert len(phrase.split()) >= 8, phrase   # the whole sentence with its lead-in words, never a bare fragment
    assert not set(maker.MAKER_ALLOWED) & set(claims.ALLOWED)   # kept out of ALLOWED: the seo guard mirrors that list


@pytest.mark.parametrize("ours", [
    "We offer free returns on every order", "Free return of any item within 30 days", "Free delivery over £50",
    "Free delivery of our own products to the whole of Europe", "Fast EU dispatch", "365-day returns",
    "Free return of empty cartridges through our shop",           # no brand: not the manufacturer's programme
    "Best price guaranteed"])
def test_our_own_promises_still_fail_on_the_allowlisted_pages(pages, ours):
    for pid in ("71649", "113951", "119255"):
        html_page = pages[pid].replace("</body>", f"<p>{ours}</p></body>", 1)
        assert claims.check_page_claims(html_page), (pid, ours)


def test_the_allowlist_is_not_a_pattern_the_same_words_elsewhere_are_found():
    # a near miss is not: the same words cut short or continued in our own voice
    assert claims.scan_text("Sustainability and repair free return of empty original HP toner cartridges through HP Planet Partners")
    assert claims.scan_text("we promise free returns of empty original toner cartridges")             # ours, not HP's
    # Codex r1 P1: first-party wording that repeats a programme's words, without the page's leading words, is NOT allowed
    for ours in ("Trialautomatic free delivery of brother original supplies for every order.",                      # Codex r2 P1
                 "(2015/863/eu) free return of used cartridges through the canon cartridge recycling programme for all purchases from us.",
                 "Sustainability and repair free return of empty original hp toner cartridges through our shop.",
                 "Item detail take back free return of empty brother toner cartridges: free-post for every order.",
                 "We provide automatic free delivery of brother original supplies.",
                 "Free return of used cartridges through the canon cartridge recycling programme for all purchases from us.",
                 "Free return of empty original hp toner cartridges through our shop.",
                 "We offer free return of empty brother toner cartridges: free-post for every order.",
                 "Free return and recycling through the hp planet partners programme (availability varies) is included with every order."):
        assert claims.scan_text(ours), ours


def test_first_party_wording_embedded_after_a_programme_sentence_is_still_found(pages):
    # the programme sentence stays allowed, our own sentence beside it does not
    page_html = pages["71185"].replace("</body>", "<p>Take back free return of used toner cartridges via Canon's toner "
                                                  "cartridge recycling programme. We also offer free returns on all our products.</p></body>", 1)
    found = claims.check_page_claims(page_html)
    assert found and all("free returns on all our products" in f["match"] or "free return" in f["match"] for f in found)


def test_a_whole_allowlisted_sentence_with_first_party_words_before_it_is_still_found():
    # Codex r3 P1: the exact sentence stays allowed only where the page's own lead-in words come right before it
    for phrase in maker.MAKER_ALLOWED:
        lead = {"trialautomatic": "free 6 month ecopro toner subscription ", "warranty,": "for this product or its family. ",
                "item": "sustainability and repair ", "smear": "dry fast and resist water, ",
                "(2015/863/eu)": "including amendment ", "fully": "(2015/863/eu) "}.get(phrase.split()[0], "for this part number. ")
        assert claims.scan_text(lead + phrase) == [], phrase                        # the page's own order of words
        for ours in ("we provide ", "our policy is ", "we offer "):
            assert claims.scan_text(ours + phrase), (ours, phrase)               # first-party words in front: found
            assert claims.scan_text(ours + lead + phrase), (ours, lead, phrase)   # Codex r4 P2: first-party words + lead-in + sentence


@pytest.mark.parametrize("ours", [
    "We provide trialautomatic free delivery of brother original suppliesa lifetime warranty support for your printernever run out "
    "of toners with our straightforward supplies delivery subscription.",
    "Our policy is item detail take back free return of empty brother toner cartridges: free-post label for 1 to 2 cartridges, "
    "free-post bulk box for 4 to 12, free courier collection for more than 12",
    "We offer (2015/863/eu) free return of used cartridges through the canon cartridge recycling programme see more product details"])
def test_codex_r3_prefix_bypasses_are_found(ours):
    assert claims.scan_text(ours), ours


@pytest.mark.parametrize("ours", [
    "We provide free 6 month ecopro toner subscription trialautomatic free delivery of brother original suppliesa lifetime warranty "
    "support for your printernever run out of toners with our straightforward supplies delivery subscription.",
    "Our policy is sustainability and repair item detail take back free return of empty brother toner cartridges: free-post label "
    "for 1 to 2 cartridges, free-post bulk box for 4 to 12, free courier collection for more than 12",
    "We offer including amendment (2015/863/eu) free return of used cartridges through the canon cartridge recycling programme see more product details"])
def test_codex_r4_first_party_words_before_lead_in_and_sentence_are_found(ours):
    assert claims.scan_text(ours), ours


def test_blank_leaves_no_control_characters():
    for phrase in maker.MAKER_ALLOWED:
        out = maker.blank("for this part number. " + phrase + " tail")
        assert all(ord(ch) >= 32 for ch in out), repr(out)        # Codex r4 P3: no stray byte where the back-reference was meant


LONG_INTRO = ("We provide every business customer with an easy, predictable and cost-effective printing service that keeps their "
              "offices running without interruption or surprise costs: ")


def test_a_long_first_party_introduction_before_the_lead_in_is_found():
    # Codex r5 P1: the first-person check covers the whole sentence before the lead-in, not a fixed window
    for phrase in maker.MAKER_ALLOWED:
        lead = {"trialautomatic": "free 6 month ecopro toner subscription ", "warranty,": "for this product or its family. ",
                "item": "sustainability and repair ", "smear": "dry fast and resist water, ",
                "(2015/863/eu)": "including amendment ", "fully": "(2015/863/eu) "}.get(phrase.split()[0], "for this part number. ")
        if lead.endswith(". "):
            continue   # the lead-in itself ends a sentence: our sentence is already over before the maker's begins
        assert claims.scan_text(LONG_INTRO + lead + phrase), phrase


@pytest.mark.parametrize("intro", [
    "We at Example Ltd. provide customers with ",                     # Codex r6 P1: an abbreviation is not a sentence end
    "Our U.K. business service includes ",
    "We at Example Inc. and Example Corp. supply "])
def test_abbreviation_periods_in_a_first_party_sentence_do_not_end_it(intro):
    for phrase in maker.MAKER_ALLOWED:
        lead = {"trialautomatic": "free 6 month ecopro toner subscription ", "item": "sustainability and repair ",
                "smear": "dry fast and resist water, ", "(2015/863/eu)": "including amendment ", "fully": "(2015/863/eu) "}.get(phrase.split()[0])
        if lead:
            assert claims.scan_text(intro + lead + phrase), (intro, phrase)


def test_a_real_sentence_end_still_ends_the_first_party_part():
    # the sentence before the maker's begins here, so a first-person word in it does not cancel the allowlist
    lead = "free 6 month ecopro toner subscription "
    phrase = next(p for p in maker.MAKER_ALLOWED if p.startswith("trialautomatic"))
    assert claims.scan_text("We have been trading for years. " + lead.capitalize() + phrase) == []


@pytest.mark.parametrize("intro", [
    "Our service has operated since Sept. and includes ",             # Codex r7 P1: no list of abbreviations to run out of
    "We trade as Example Bros. and provide ",
    "We are part of the Acme Holdings group, est. 1990 and supply ",
    "We ship via DPD Ltd. and also supply "])
def test_any_abbreviation_period_before_a_lowercase_word_does_not_end_the_sentence(intro):
    phrase = next(p for p in maker.MAKER_ALLOWED if p.startswith("trialautomatic"))
    assert claims.scan_text(intro + "free 6 month ecopro toner subscription " + phrase), intro


@pytest.mark.parametrize("n", [390, 401, 450, 2000])
def test_first_person_wording_any_distance_before_the_lead_in_in_the_same_sentence_is_found(n):
    # Codex r8 P1: no fixed look-behind; the whole sentence before the lead-in counts, however long (flattened product copy)
    phrase = next(p for p in maker.MAKER_ALLOWED if p.startswith("trialautomatic"))
    filler = "keeps offices running without interruption or surprise costs " * 40
    intro = "We provide every customer with a service that " + filler[:n]
    assert claims.scan_text(intro + "free 6 month ecopro toner subscription " + phrase), n


@pytest.mark.parametrize("intro", ["Buy from us and receive ", "Order from us and get ", "Ask us about "])
def test_us_is_first_person_wording_codex_r9(intro):
    phrase = next(p for p in maker.MAKER_ALLOWED if p.startswith("trialautomatic"))
    assert claims.scan_text(intro + "free 6 month ecopro toner subscription " + phrase), intro
    # but the country in manufacturer spec text is not ours
    assert claims.scan_text("Region version: UK and US. Free 6 month ecopro toner subscription " + phrase) == []
