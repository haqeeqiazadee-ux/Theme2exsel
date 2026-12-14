> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# Native review brief: theme2exsel theme strings, nl_NL

Files: `nl_NL.review.csv` (444 rows, one per .po entry) and `nl_NL.draft.po`.
Draft origin: 18 from the translation memory (packet C seed strings), 195 drafted with termbase terms, 231 drafted freely. Automated gate: **PASS** (0 failures, 31 warnings, 2 length waiver). The gate proves form (placeholders, tags, plurals, length, lexicon, compounds, Title Case). It does not prove that the Dutch is natural. That judgement is yours.

## Decisions already made (do not re-open without the founder)
- **Register: je / jouw everywhere.** Professional-informal. Never u or uw, never mixed. CTAs start with a verb. No exclamation marks. Customer-voice strings (email bodies, FAQ questions) use "ik" and address the shop as "jullie".
- **B2B only.** "trade" becomes zakelijk (zakelijke klanten, zakelijke prijzen, zakelijke voorwaarden, zakelijk account).
- **Prices per destination.** A string that is not about VAT never mentions btw. A string that mentions VAT must work for both an "excl. btw" and an all-inclusive shopper. Strings flagged `presentation-bound-vat` bake in one presentation: note it, and do not rewrite the meaning.
- Style guide: `scripts/localisation/locales/nl_NL/style_nl-NL.md` (style version nl-NL-theme-1).

## How to fill the CSV
- `reviewer_decision`: **accept** / **edit** (put the full corrected Dutch in `reviewer_text`) / **query** (put your question in `reviewer_text`).
- Keep every placeholder (`%s`, `%d`, `%1$s`), every quote mark and every line break exactly. Plural rows (`||`) need both forms.
- Rows flagged `fragment-concatenation` are pieces of one sentence. Review them on the staging page (product page "In het kort", search results line, home answer card, header).
- Length: labels must stay within about 1.4 times the English (1.6 for sentences). Suggest a shorter form if a label feels cramped on staging.

## What to check first (flag counts)
| Flag | Strings | Meaning |
|---|---|---|
| `fragment-concatenation` | 39 | PHP joins this fragment with others. Review the rendered page, not the cell. |
| `legal-terms` | 14 | Restates a trade-terms clause. Counsel must confirm it against the Dutch algemene voorwaarden; the reviewer checks only the language. |
| `market-bound-uk` | 7 | Names the UK, GB VAT formats or UK law. Translated faithfully, but NL needs a content or code change. |
| `presentation-bound-vat` | 11 | The source bakes in one VAT presentation (incl. or excl.). Prices are per destination, so the theme owner must make the string destination-aware. Check that the Dutch is faithful, and do not rewrite the meaning. |
| `source-i18n-defect` | 8 | The source string has an i18n defect (a count without _n(), or hard-coded English logic). Report it to the theme owner. |
| `vat-mention` | 28 | Mentions VAT. Check it reads correctly for both 'excl. btw' and all-inclusive shoppers. |

## Theme glossary (proposed, lock or change)
Hardware terms P001-P140 come from packet C section 2 (`termbase_nl.tsv`). The TM seeds are in `tm_nl-NL.tsv`.

| EN | NL | de/het | Note |
|---|---|---|---|
| basket | winkelwagen | de | TM seed 1; en-GB Basket = Cart |
| quote list | offertelijst | de | TM seed 6; one word |
| quote request | offerteaanvraag | de | one word |
| quote | offerte | de | TM seed 7; also for quotation |
| department | categorie | de | TM seed 33 maps departments to categorieën |
| trade buyer | zakelijke klant | de | B2B-only |
| trade pricing | zakelijke prijzen | de |  |
| trade terms | zakelijke voorwaarden | de |  |
| trade account | zakelijk account / zakelijke account | het |  |
| price on enquiry | prijs op aanvraag | de | TM seed 8 |
| enquiry | aanvraag | de |  |
| VAT | btw | de | lowercase in running text; Btw at sentence start |
| VAT invoice | btw-factuur | de |  |
| lead time | levertijd | de | TM seed 17 |
| availability | beschikbaarheid | de |  |
| working days | werkdagen | de | TM seed 19; also business days |
| sign in | inloggen / log in |  | TM seed 38 |
| automated helper | automatische assistent / automatische hulp | de | disclosed bot; never 'chatbot' in UI |
| a person | een medewerker | de | human reply route next to the automated helper |
| catalogue | catalogus | de |  |
| part number | fabrikantnummer | het | TM seed 22 |
| SKU | artikelnummer / art.nr. | het | TM seed 21 |
| purchase order number | inkoopordernummer | het | TM seed 53 |
| delivery | levering | de |  |
| dispatch | verzending | de |  |
| checkout | afrekenen / afrekent |  | TM seed 3 |
| invoice | factuur | de | TM seed 51 |
| restocking fee | herinslagkosten | de | reviewer to confirm against the NL terms |
| dropshipping | dropshipping | de |  |
| returns policy | retourbeleid | het |  |
| key facts | kerngegevens | de |  |
| item | artikel | het | count noun in listings: artikelen |
| result | resultaat / resultaten | het | plural resultaten |
| manufacturer | fabrikant | de |  |
| quantity | aantal | het | TM seed 66 |
| VAT number | btw-nummer | het | TM seed 48; Btw-nummer at label start |
| slideshow | diashow | de | Van Dale diashow; shorter than diavoorstelling for button labels |
| reference | referentie | de | product reference (EAN or SKU) |
| structured data | gestructureerde gegevens | de | admin-only |
| restock / resold goods | doorverkochte goederen | de | legal terms row |

## Anti-machine-translation checklist
Score every row against the 35 tells in packet C section 5 (`research/localisation/packets/C-dutch-native-playbook.md`). A tell on #1 (split compounds), #4 (mixed register), #8 (English number punctuation), #11 (de/het) or #22 (untranslated leftovers) means the row must change. Also watch for "je kunt" chains (#5), literal "please" (#6), "zullen" future (#35), false friends "eventueel" and "actueel" (#16, #17), and nl-BE vocabulary (#26).

## Not yours to judge
Legal wording in rows flagged `legal-terms` goes to Dutch counsel. The UK-bound rows (`market-bound-uk`) and VAT-presentation rows need theme or content changes. Translate them faithfully and leave the rest to the theme owner.
