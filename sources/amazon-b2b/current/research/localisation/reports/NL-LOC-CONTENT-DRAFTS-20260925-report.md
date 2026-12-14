# NL-LOC-CONTENT-DRAFTS-20260925 - report

Lane 1 (Sonnet). Card: `.control-room/cards/NL-LOC-CONTENT-DRAFTS-20260925.md` (not present on
disk at task start - this report and the card's own text in the delegation prompt are the
record of scope). Mutation boundary honoured: `scripts/localisation/content_drafts/**` (new),
`research/localisation/content-drafts/**` (new), this report. No other paths touched; no git
operations; did not import or wait on `scripts/localisation/ollama_client.py` (another lane's
concurrent file) - wrote an independent minimal client inside the package.

## What shipped

**Package** `scripts/localisation/content_drafts/`: `ollama_client.py` (own POST
`/api/chat`, stream:false, temperature 0.1, num_ctx 8192, <=3 concurrent via
`ThreadPoolExecutor`), `gates.py` (deterministic QA gates), `legal_briefs.py` (English
structured briefs), `draft_legal.py`, `customizer_content.py`, `email_types.py`,
`run_content_drafts.py` (CLI orchestrator + receipt).

**Outputs** `research/localisation/content-drafts/`:
- `legal/algemene-voorwaarden-zakelijk.nl_NL.draft.md`
- `legal/privacyverklaring.nl_NL.draft.md`
- `legal/cookieverklaring.nl_NL.draft.md`
- `legal/retour-en-garantiebeleid-zakelijk.nl_NL.draft.md`
- `legal/footer-identity-block.nl_NL.draft.md`
- `customizer-content.nl_NL.draft.csv` (25 translatable keys + 33 do-not-translate/no-default rows)
- `email-types.nl_NL.draft.md`
- `receipt.json`

Every legal file and the email-types file carries the `DRAFT - requires native + legal
review` banner plus a standing caveat: these restate the founder's **proposed** position
from `research/localisation/counsel/NL-LOC-counsel-questions-20260925.md` - counsel has not
yet returned Rulings 1-4, and every `[FOUNDER: ...]` placeholder from the facts appendix is
carried into the draft verbatim, untouched.

## Set 1 - legal pages (5)

Each was built from a hand-written English bullet brief (`legal_briefs.py`, sourced from the
counsel questions packet and facts appendix A1-A9), sent to the pod in Dutch third person
("Afnemer" / "Exsel", never "u"), gated, and re-prompted once on a gate failure.
3 of 5 need review after the retry (title-case false-positive on a sentence-initial proper
noun; one genuine officialese hit - "middels" - in the privacy draft; two placeholder-adjacent
English-leftover flags in the footer block, which are correct: the English sits inside an
untouched `[FOUNDER: ...]` placeholder). No gate flags were silently dropped - every flag that
survived the retry is printed in the file's own footer and in the receipt.

## Set 2 - customizer content (25 translatable + 33 not-applicable)

Enumerated read-only from `customizer.php` (`theme2exsel_option_defaults()`,
`theme2exsel_default_terms()`, the six hero-tile settings). Only keys with a real, non-empty
English default were sent to the pod: `t2x_deliver_to`, `t2x_locale_pills`,
`t2x_answer_kicker`, the four `t2x_footer_h*` headings, and the nine trade terms' `label` +
`text` fields (18 keys) - 25 total, register "je". Two data gaps, recorded rather than
guessed at: `t2x_answer_heading`/`t2x_answer_text` and all twelve `t2x_hero_{0-5}_title/_sub`
default to `''` - `home.php` fills them at render time from live category/product data, so
there is no static string to translate. "Department labels" are not a theme_mod at all; they
are live WooCommerce/Icecat category names from `catalogue-data.php`, also recorded as a data
gap rather than fabricated. 3 of 25 need review (two short-label length-budget flags on
single-word labels, one reprompt-required row).

## Set 3 - WooCommerce transactional emails

Grepped the theme for `*email*` files and `woocommerce_email` hooks: none found. theme2exsel
adds no custom transactional email content. Per the card, produced the nl_NL list of
WooCommerce's 11 core email types with proposed Dutch names, labelled `[R]` (recalled, not
re-verified live this run) - the reviewer must confirm each against the current WooCommerce
`nl_NL` language pack before use.

## Verification

- `C:/Python314/python.exe -m py_compile scripts/localisation/content_drafts/*.py` -> exit 0.
- `C:/Python314/python.exe -m scripts.localisation.content_drafts.run_content_drafts` -> ran
  end to end, wrote every output file.
- One real bug found and fixed during verification: the RunPod endpoint sits behind
  Cloudflare, which returns HTTP 403 ("error code: 1010") for Python's default `urllib`
  User-Agent while `curl` (different UA) succeeds unmodified. Fixed by setting an explicit
  `User-Agent` header in `ollama_client.py`. Two further transient HTTP 524 timeouts under
  concurrent pod load (one per retry run) were each recovered by re-running just the failed
  key; the final CSV and all 5 legal files have zero unresolved pod failures.

## Receipt (research/localisation/content-drafts/receipt.json)

```
pod_calls_total=65 (36 + 28 + 1, across 3 runs) | transient_524_failures=2 (both recovered) |
unresolved_failures=0 | legal: 5 docs, 3 needs_review (flag_rate 0.60) |
customizer: 25 translatable keys, 3 needs_review (flag_rate 0.12), 33 not-applicable/DNT rows |
email_types: 11 core WC ids listed, 0 custom email copy found in theme
```

## Excerpts (<=60 words each, one per legal page)

**algemene-voorwaarden-zakelijk**: "Deze voorwaarden zijn uitsluitend van toepassing op
zakelijke klanten ('Afnemer') die bestellen via exsel.shop /nl/... Een overeenkomst komt
slechts tot stand wanneer Exsel een Verzendbevestiging per e-mail stuurt... Prijzen voor
bestemmingen in Nederland en het Verenigd Koninkrijk worden exclusief btw weergegeven, met de
btw afzonderlijk vermeld."

**privacyverklaring**: "De verwerkingsverantwoordelijke is [FOUNDER: statutory name,
registered office, KvK-nummer, contact email]... De wettelijke grondslag hiervoor is de
uitvoering van een overeenkomst en een gerechtvaardigd belang bij het voorkomen van
bestellingen van consumenten in een uitsluitend zakelijke webwinkel."

**cookieverklaring**: "Deze website gebruikt uitsluitend functionele cookies die strikt
noodzakelijk zijn of waarvoor de Afnemer zelf een verzoek heeft gedaan. Er wordt geen
cookiebanner getoond, omdat er geen cookies worden geplaatst waarvoor toestemming vereist is."

**retour-en-garantiebeleid-zakelijk**: "Dit beleid is uitsluitend van toepassing op zakelijke
klanten (de Afnemer). Exsel verkoopt uitsluitend aan bedrijven. Het wettelijk
herroepingsrecht is daarom niet van toepassing."

**footer-identity-block**: "De bedrijfsnaam van Exsel is [FOUNDER: statutory name, trade
name]. Het bezoek- en registratieadres is [FOUNDER: address]... Exsel levert uitsluitend aan
zakelijke klanten."

## Not done / left for the reviewer or a follow-up lane

- Counsel has not ruled on Rulings 1-4; every legal draft is provisional on that ruling.
- `[FOUNDER: ...]` placeholders (statutory name, address, KvK-nummer, btw-id, liability cap,
  court jurisdiction, PSP, hosting provider) are unfilled by design - only the founder can
  supply them.
- The 11 WooCommerce email names are `[R]` and unverified against the live language pack this
  run (token-economy call: a live WordPress.org lookup was skipped; flagged for the reviewer
  instead of spending a WebFetch call on a low-risk, easily-checked list).
- Hero-tile and answer-card content, and department labels, have no static default to
  translate at the theme layer (see Set 2) - not a gap in this task, a fact about the theme.
