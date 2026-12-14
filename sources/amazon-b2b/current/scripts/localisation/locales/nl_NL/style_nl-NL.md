# Style guide nl-NL: theme strings (theme2exsel)

Style version: nl-NL-theme-1 (2026-09-25). Source: research/localisation/packets/C-dutch-native-playbook.md sections 1, 2, 3 and 5. Founder decisions of 2026-09-25 are binding. The fenced `check-config` block at the end drives `check_po.py`. Change it here, never in code.

## 1. Register and tone (founder decision)

- **je / jouw everywhere**, professional-informal. One register across UI, emails and help text. Never write u or uw, and never mix the two registers (anti-MT #4).
- Legal clause restatements may use the third person ("de klant") where "je" reads oddly. They never use "u".
- CTAs start with a verb, in the imperative ("Vraag offerte aan", "Zoek", "Bekijk") or the infinitive ("Inloggen", "Verfijnen"). "In winkelwagen" is the market-standard exception (TM seed 2).
- No exclamation marks. No "Wij zijn blij om...". No superlatives without proof. No "Klik hier" (anti-MT #7).
- Use short sentences. Use the present tense for the future ("Je ontvangt", not "Je zult ontvangen", anti-MT #35).
- Avoid "u kunt / je kunt" chains. Rewrite to an imperative ("Volg je bestelling").
- Audience is B2B only: "trade" becomes **zakelijk** (zakelijke klanten, zakelijke prijzen, zakelijke voorwaarden, zakelijk account).

## 2. VAT and price presentation (founder decision)

- Prices are shown per destination. A string that is not about VAT never mentions btw.
- A string that mentions VAT must read correctly in both an "excl. btw" (B2B, reverse charge) and an all-inclusive context. If the source bakes in one presentation ("Prices include VAT", "(inc. VAT)", "exclusive of VAT"), translate it faithfully and **flag it `presentation-bound-vat`** for the reviewer and the theme owner. Do not silently rewrite the meaning.
- Labels: "excl. btw", "incl. btw", "btw" lowercase in running text, "Btw" at the start of a sentence or label, "btw-factuur", "Btw-nummer" (form label).

## 3. Market-bound source strings

theme2exsel 1.0.4 was written for a UK trade store. Strings that name the UK, GB VAT-number formats, UK law (DMCC) or UK trade-term clauses are translated faithfully and flagged `market-bound-uk`. They need a code or content change for NL, for example the btw-id format NL + 9 digits + B + 2 digits. The translator does not invent NL facts.

## 4. Terminology

- Use the termbase (`termbase_nl.tsv`). Packet rows P001-P140 are IT hardware terms; theme-glossary rows G01-G40 carry the theme vocabulary. Key choices: basket = winkelwagen, quote list = offertelijst, quote request = offerteaanvraag, department = categorie, SKU = artikelnummer, part number = fabrikantnummer, enquiry = aanvraag, price on enquiry = prijs op aanvraag, automated helper = automatische assistent, a person = een medewerker.
- TM seeds (`tm_nl-NL.tsv`) win on an exact source match. The drafter may override a seed only with a written reason, for example a length budget.
- Keep brand, product and standard names unchanged: WooCommerce, WordPress, JSON-LD, EAN, MPN, DMCC, theme2exsel.

## 5. Typography (packet C section 3)

- Sentence case for every heading and label, never Title Case.
- Compounds are one word (offertelijst, inkoopordernummer, servergeheugen). Put a hyphen after an abbreviation (EAN-code, btw-nummer, USB-stick).
- Currency is "€ 1.234,56". Percent has no space ("21%"). Time in running text is "16.00 uur".
- Quotes: “...” around a quoted query (as in the source) or '...' in admin text. Never „...".
- Keep clause numbers as in the source ("Voorwaarden 9.3"). They are references, not decimals.

## 6. Anti-machine-translation checklist

Reviewers and the LLM judge use the 35-item checklist in packet C section 5. A 0 on #1 (split compounds), #4 (mixed register), #8 (English number punctuation), #11 (de/het) or #22 (untranslated leftovers) rejects the string automatically. `check_po.py` automates #1, #2 (partly), #3, #4, #5, #6, #7, #10, #22, #25, #26 and #27.

## 7. Fragments

Some source strings are sentence fragments that PHP concatenates ("The %1$s" + "(part number %s)" + "is made by %s and" + "is supplied to trade..."). Dutch word order does not always survive concatenation. Translate each fragment so that the joined sentence reads grammatically. Flag the fragment `fragment-concatenation` so the reviewer checks the rendered page, not the cell.

```check-config
{
  "locale": "nl_NL",
  "language": "nl",
  "style_version": "nl-NL-theme-1",
  "register": "je",
  "plural_forms": "nplurals=2; plural=(n != 1);",
  "nplurals": 2,
  "length": {"short_max_chars": 40, "short_ratio": 1.4, "long_ratio": 1.6, "min_slack_chars": 6},
  "forbidden": [
    {"id": "register-u", "pattern": "\\bu\\b", "why": "formal register u (founder locked je)"},
    {"id": "register-uw", "pattern": "\\buw\\b", "why": "formal possessive uw"},
    {"id": "register-u-kunt", "pattern": "\\bu kunt\\b", "why": "formal register chain"},
    {"id": "register-u-kan", "pattern": "\\bu kan\\b", "why": "nl-BE formal"},
    {"id": "gelieve", "pattern": "\\bgelieve\\b", "why": "officialese / nl-BE (anti-MT #25)"},
    {"id": "nl-BE-gsm", "pattern": "\\bgsm\\b", "why": "nl-BE vocabulary (anti-MT #26)"},
    {"id": "nl-BE-winkelmandje", "pattern": "winkelmandje", "why": "nl-BE vocabulary; use winkelwagen"},
    {"id": "nl-BE-bestek", "pattern": "\\bbestek\\b", "why": "nl-BE for quote; use offerte"},
    {"id": "nl-BE-ondernemingsnummer", "pattern": "ondernemingsnummer", "why": "nl-BE; use KvK-nummer"},
    {"id": "nl-BE-time", "pattern": "\\b\\d{1,2}[uh]\\d{2}\\b", "why": "Belgian/foreign time notation (anti-MT #27)"},
    {"id": "officialese", "pattern": "\\b(middels|teneinde|dienen te)\\b", "why": "stiff officialese (anti-MT #31)"},
    {"id": "klik-hier", "pattern": "\\bklik hier\\b", "why": "anti-MT #7"},
    {"id": "alstublieft", "pattern": "\\b(alstublieft|alsjeblieft)\\b", "why": "literal please (anti-MT #6)"},
    {"id": "future-zullen", "pattern": "\\b(zal|zullen) (je|jij|we|wij)\\b", "why": "zullen-future (anti-MT #35)"},
    {"id": "maken-bestelling", "pattern": "\\been bestelling maken\\b", "why": "anglicised maken (anti-MT #33)"}
  ],
  "english_leftovers": ["\\bthe\\b", "\\band\\b", "\\bplease\\b", "\\bclick here\\b", "\\byour\\b", "\\byou\\b", "\\bwith\\b", "\\bfor\\b", "\\bthis\\b"],
  "no_exclamation": true,
  "title_case_max_run": 2,
  "dnt_tokens": ["theme2exsel", "WooCommerce", "WordPress", "JSON-LD", "EAN", "SKU", "MPN", "DMCC", "Fairfields", "Exsel", "Ctrl", "Cmd", "Mac", "H1", "GB", "UK", "KvK", "Verenigd", "Koninkrijk", "Engels", "Nederland", "Nederlands", "robots.txt", "AI"],
  "abbrev_hyphen_pattern": "\\b(?:[A-Z]{2,}|KvK|NVMe|PoE)\\s(?:stick|switch|koeler|module|kabel|printer|nummer|code|poort|poorten|geheugen|behuizing|injector|telefoon|controller|factuur|id)\\b",
  "compound_min_part": 3,
  "compound_min_len": 8,
  "source_flags": {
    "presentation-bound-vat": "(?i)\\bincl?\\.? (VAT|tax)\\b|\\bex(cl)?\\.? (VAT|tax)\\b|(includ\\w*|inclusive|exclusive|exclud\\w*) (of )?(VAT|tax)|VAT[- ]inclusive|(prices?|total)\\b[^.]*\\b(includes?|including) (VAT|tax)|Including tax",
    "vat-mention": "\\b(VAT|tax|Tax)\\b",
    "market-bound-uk": "\\b(UK|GB|United Kingdom|DMCC)\\b",
    "legal-terms": "\\bTerms? \\d|\\bwithin \\d+ (working |business )?days\\b|restocking fee|Dispatch Confirmation|credit checks",
    "fragment-concatenation": "^(?:[a-z,.;&]|The %1\\$s$)|\\b(and|by)$"
  },
  "cta": {
    "trigger_pattern": "^(Add|Request|Ask|Enquire|Send|Show|Browse|Compare|Remove|Clear|Apply|Continue|Go|Search|Close)\\b",
    "verb_prefixes": ["Zet", "Vraag", "Voeg", "Verstuur", "Toon", "Bekijk", "Vergelijk", "Verwijder", "Wis", "Pas", "Ga", "Zoek", "Doorzoek", "Vind", "Informeer", "Bestel", "Download", "Open", "Sluit", "Kies", "Meld", "Log", "Neem", "Stuur", "Stel"],
    "hard_fail_msgids": ["Add to quote list", "Add to quote"],
    "why": "CTA style rule (section 1): CTAs start with a verb, imperative or infinitive. trigger_pattern flags a likely button/link msgid by its English lead verb; a msgstr not starting with a verb_prefixes entry warns (the heuristic also catches non-CTA labels like the WooCommerce \"Show prices\" setting, so it is advisory) except for hard_fail_msgids, the known Codex NL-LOC-M1-QA-20260925 B-HIGH-001 quote-button family, which fails the gate to stop the noun-first \"In offertelijst\" regression from being reintroduced."
  }
}
```
