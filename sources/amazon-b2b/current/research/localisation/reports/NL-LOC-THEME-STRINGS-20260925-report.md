> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# NL-LOC-THEME-STRINGS-20260925: theme-string localisation pipeline and first nl_NL run

Card: `.control-room/cards/NL-LOC-THEME-STRINGS-20260925.md`. Lane 2 (Opus 5.5). Run date 2026-09-25. No git operations. `dist/theme2exsel-1.0.4.zip` and `dist/_build_theme2exsel` were only read.

## Verdict

The pipeline ran end to end for nl_NL and PASSED all 7 stages. The draft is **not native-reviewed**. It goes to the native reviewer (`nl_NL.review.csv` plus brief) and then to Codex for independent QA.

## Receipt (from `research/localisation/theme-strings/receipt-nl_NL.json`)

Command: `C:/Python314/python.exe scripts/localisation/run_theme_strings.py --locale nl_NL --register je`, exit 0.

```
[extract] entries=423 plural=5 placeholders=83 html=0 pot_sha=a44c0ea00327 out=research/localisation/theme-strings/theme2exsel-1.0.4.pot.json
[config] locale=nl_NL termbase_packet=140 termbase_glossary=40 tm_rows=78 tm_provenance_problems=0 termbase_sha=4e4f1dea558d tm_sha=7a8abd3373e8 style_sha=d9e7716f5320
[draft] drafter=static entries=423 tm=19 termbase=182 draft=222 tm_overridden=2 missing=0 po_sha=73c5b2846fab out=research/localisation/theme-strings/nl_NL.draft.po
[check-selftest] cases=15 caught=15 missed=0 clean_control_failures=0
[check] verdict=PASS entries=423 translated=423 failures=0 warnings=19 waived=1 flagged=109 pofilter=on:0 out=research/localisation/theme-strings/nl_NL.check.json
[review] rows=423 flagged=109 csv_sha=01eb2a050c64 out=research/localisation/theme-strings/nl_NL.review.csv brief=research/localisation/theme-strings/nl_NL.review-brief.md
[compile] verdict=PASS translated=423 mo_entries=423 php_messages=423 php=php-ok mo_sha=28686ef6e0f6 php_sha=73266c1a5b70 out=research/localisation/theme-strings
[run] verdict=PASS locale=nl_NL stages=7/7 receipt=research/localisation/theme-strings/receipt-nl_NL.json
```

`py_compile` was run on all 8 scripts in `scripts/localisation/` and exited 0.

Counting note: the .pot has 424 `msgid` lines. One of them is the header, so there are 423 translatable entries, and 5 of those are plurals.

## Check summary (`nl_NL.check.json`)

- **Verdict: PASS.** 423 of 423 entries are translated, with 0 failures.
- **pofilter:** translate-toolkit 3.20.0 ran printf, xmltags and numbers, and reported 0 issues.
- **Own gates** (all 0 failures): placeholder and printf parity, with order enforced for non-positional placeholders; HTML tag parity; newline parity; complete plurals (nplurals=2); coverage against the .pot; the length budget; the register and nl-BE lexicon; English leftovers; exclamation marks; Title Case runs; split compounds derived from the termbase (every split point of every one-word compound head, plus the space form of hyphenated heads); and a missing hyphen after an abbreviation.
- **Negative control:** `check_po.py --selftest` seeds 14 defects and adds a coverage gap, so 15 cases. The gate caught 15 of 15 and raised 0 false positives on the clean control. This shows the gates fire, not just that they ran.
- **Warnings (19):**
  - 13 `termbase-not-used`. These are inflections or false hits, for example "Display prices" matching the termbase entry *display = beeldscherm*.
  - 5 `identical-to-source`: Account, Product %d, in %s, Home, Dropshipping.
  - 1 length waiver.
- **Flagged for the reviewer:** 109 strings. By flag: presentation-bound-vat 15, vat-mention 20, market-bound-uk 8, legal-terms 14, woo-label-verify 3, source-i18n-defect 8, fragment-concatenation 35, plus drafter notes. Some strings carry more than one flag.
- **Draft origin:** 19 exact matches from the TM seeds, 2 of the TM seeds overridden with a written reason, 182 strings drafted using termbase terms, 222 drafted freely.

### Deviations to judge

1. **Length budget.** The budget is `max(ratio x len, len + 6)`, with ratio 1.4 for strings of 40 characters or fewer and 1.6 above that. A pure ratio makes 2-to-6-character labels impossible ("Go" -> "Sorteer", "Next" -> "Volgende"). The +6 floor is set in the style guide's check-config and can be changed there.
2. **Drafter-declared length waivers.** A drafter can declare a waiver per entry. This run uses exactly one: "Ask a person" -> "Vraag een medewerker" (20 characters against a budget of 18). Waived entries are reported as warnings and listed for the reviewer. They are never silent.
3. **TM overrides (2):**
   - "Add to quote list": the seed "Toevoegen aan offertelijst" (26) breaks the budget of 23.8. It became "In offertelijst", which mirrors seed #2 "In winkelwagen".
   - "SKU": the seed "Artikelnummer" (13) breaks the budget of 9. It became "Art.nr.".

## 10 example translations

| Shows | msgid | msgstr (nl_NL) | Origin |
|---|---|---|---|
| CTA (TM seed) | Request a quote | Offerte aanvragen | tm seed=5 |
| CTA (verb first) | Ask for a quote | Vraag een offerte aan | termbase |
| CTA (TM override) | Add to quote list | In offertelijst | draft, tm-override seed 6 |
| CTA | Enquire about this product | Informeer naar dit product | draft |
| Plural | Your basket holds %d item. / ...%d items. | Je winkelwagen bevat %d artikel. / ...%d artikelen. | termbase |
| Plural + 3 placeholders | %1$s result for "%2$s" at %3$s / results | %1$s resultaat voor "%2$s" bij %3$s / %1$s resultaten ... | termbase |
| Positional placeholders | Quantity for %1$s set to %2$d. | Aantal voor %1$s ingesteld op %2$d. | draft |
| Placeholders + register | No products match "%1$s" at %2$s. Try different words or a department below, or ask a person: we reply. | Geen producten gevonden voor "%1$s" bij %2$s. Probeer andere woorden of een categorie hieronder, of vraag het een medewerker: we antwoorden. | termbase |
| VAT (presentation-bound) | Every price here includes VAT, and VAT is shown on our VAT invoice. | Alle prijzen hier zijn inclusief btw, en de btw staat op onze btw-factuur. | termbase; flagged |
| Newlines preserved | Company:(nl)Contact name:(nl)Delivery postcode:(nl)VAT number:(nl)Needed by: | Bedrijf:(nl)Contactpersoon:(nl)Postcode afleveradres:(nl)Btw-nummer:(nl)Gewenste leverdatum: | draft |

(In the source, the quoted query uses curly quotes. In the last row, `(nl)` stands for a line break.)

## What I could not do / open items

1. **No native review.** The translation is mine, following packet C. The gates prove form, not naturalness.
2. **WooCommerce admin labels.** Strings 60, 61 and 78 (`woo-label-verify`) quote WooCommerce nl_NL setting names that I wrote from memory. The installed WooCommerce nl_NL language pack was not available to check them against.
3. **Theme i18n defects that a .po cannot fix.** These need changes in the theme source:
   - The automated helper matches intents on **hard-coded English keywords** (`inc/assistant.php`: 'price', 'quote', 'vat', ...), so Dutch questions will not hit any intent.
   - 8 count strings bypass `_n()`, so "1 artikelen" is possible.
   - 35 strings are concatenated fragments. The product sentence 415-419 (I dropped "The", because Dutch de/het depends on the product noun), the header pairs and the search/home answer lines need a render check on staging.
4. **UK-bound content (8 strings).** Examples: the GB VAT-number format, "UK trade buyers", DMCC. These are translated faithfully but are wrong for NL. The fix belongs in the theme or its content, not the translation.
5. **Presentation-bound VAT (15 strings).** The theme only supports a VAT-inclusive display (plus one "exclusive of VAT" string, 63). This conflicts with the founder's "prices per destination" decision. The strings need destination-aware variants in the theme. Separately, string 63 says "VAT is charged on our VAT invoice", which is wrong under intra-EU B2B reverse charge.
6. **Legal terms (14 strings).** These restate UK trade-term clauses. Dutch counsel must review them against the NL algemene voorwaarden.
7. **Hashes are not byte-stable across runs.** `PO-Revision-Date` is the run time, so the hashes of the .po, .mo and .php change on every run while the content does not.
8. **Weblate hand-off and review import are not built.** Strategy 6.2 and packet B step 11 cover them. For language N+1, `--drafter llm` writes Claude Batch request files: 14 requests covering 402 segments for nl_NL, smoke-tested. Converting the responses back to the static JSONL is still manual.

## Files

- Scripts: `scripts/localisation/{common,extract_pot,extract_playbook,draft_translations,check_po,export_review,compile_po,run_theme_strings}.py`
- Locale config (the only things language N+1 needs): `scripts/localisation/locales/nl_NL/{termbase_nl.tsv, tm_nl-NL.tsv, style_nl-NL.md}`, plus the translator output `drafter_opus_nl_NL.jsonl`
- Outputs in `research/localisation/theme-strings/`: `theme2exsel-1.0.4.pot.json`, `nl_NL.draft.po`, `nl_NL.check.json`, `nl_NL.review.csv`, `nl_NL.review-brief.md`, `nl_NL.mo`, `nl_NL.l10n.php`, `receipt-nl_NL.json`

## Flagged strings for the reviewer (109)

Each string is listed once, under its first flag in this order: presentation-bound-vat, vat-mention, market-bound-uk, legal-terms, woo-label-verify, source-i18n-defect, fragment-concatenation, then reviewer-note-only. The full notes are in `nl_NL.review.csv` and `nl_NL.check.json`.

### presentation-bound-vat (15)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | theme2exsel shows prices only including VAT. Switch on WooCommerce > Settings > General > "Enable ta... | theme2exsel toont prijzen alleen inclusief btw. Schakel WooCommerce > Instellingen > Algemeen > "Bel... | fragment-concatenation,vat-mention,woo-label-verify; The quoted WooCommerce setting names must match the installed nl_NL WooCommerce language pack word for word. They were written from memory of the pack and not c... |
| 2 | theme2exsel: the basket, checkout and account pages are closed to shoppers ("Basket unavailable unti... | theme2exsel: de winkelwagen, het afrekenen en de accountpagina's zijn gesloten voor bezoekers ("Wink... | fragment-concatenation,vat-mention,woo-label-verify; The quoted WooCommerce setting names must match the installed nl_NL WooCommerce pack. The quoted notice must equal 311. |
| 3 | This page carries no price: trade terms are quoted per customer. A quoted price is exclusive of VAT,... | Deze pagina toont geen prijs: zakelijke voorwaarden stellen we per klant op. Een geoffreerde prijs i... | vat-mention; Reverse charge: for an intra-EU B2B sale with a valid VAT id, btw is reverse-charged ("btw verlegd"), not "charged on our VAT invoice". The source sentence is w... |
| 4 | Off (default): every catalogue and product page says "Price on enquiry" and offers the quote list. O... | Uit (standaard): elke catalogus- en productpagina toont "Prijs op aanvraag" en biedt de offertelijst... | vat-mention,woo-label-verify; Setting names must match the nl_NL WooCommerce pack. "Prijzen tonen" must equal 77. |
| 5 | (inc. VAT) | (incl. btw) | vat-mention |
| 6 | Prices include VAT; add to your basket, or build a quote list and we reply with trade terms. | Prijzen zijn inclusief btw. Leg artikelen in je winkelwagen of stel een offertelijst samen, dan stur... | vat-mention |
| 7 | Every price here includes VAT, and VAT is shown on our VAT invoice. | Alle prijzen hier zijn inclusief btw, en de btw staat op onze btw-factuur. | vat-mention |
| 8 | This page shows no prices until they are configured to include VAT. | Deze pagina toont geen prijzen totdat ze inclusief btw zijn ingesteld. | vat-mention |
| 9 | Basket unavailable until pricing is configured for VAT-inclusive display | Winkelwagen niet beschikbaar totdat de prijzen inclusief btw worden weergegeven | vat-mention |
| 10 | Every price includes VAT, and delivery is shown here before checkout. | Alle prijzen zijn inclusief btw; de verzendkosten zie je hier voordat je afrekent. | vat-mention |
| 11 | Your details, delivery and payment on one page. The order total includes VAT and delivery. | Je gegevens, levering en betaling op één pagina. Het totaalbedrag is inclusief btw en verzendkosten. | vat-mention |
| 12 | . Prices include VAT: add to your basket, or build a quote list and we reply with trade terms. | . Prijzen zijn inclusief btw: leg artikelen in je winkelwagen of stel een offertelijst samen, dan st... | fragment-concatenation,vat-mention |
| 13 | A trade-catalogue theme for WordPress and WooCommerce. The proven information architecture of a larg... | Een B2B-catalogusthema voor WordPress en WooCommerce. De beproefde informatiearchitectuur van een gr... | vat-mention |
| 14 | , with VAT-inclusive prices. Browse by department or brand, add to your basket, or build a quote lis... | , met prijzen inclusief btw. Zoek op categorie of merk, leg artikelen in je winkelwagen of stel een ... | fragment-concatenation,vat-mention |
| 15 | is supplied to trade: the price shown includes VAT, and quotes are available for larger quantities. | wordt zakelijk geleverd: de getoonde prijs is inclusief btw, en voor grotere aantallen kun je een of... | fragment-concatenation,vat-mention |

### vat-mention (5)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | VAT number | Btw-nummer |  |
| 2 | Enter a UK VAT number: GB followed by 9 or 12 digits. | Vul een Brits btw-nummer in: GB gevolgd door 9 of 12 cijfers. | market-bound-uk |
| 3 | Company: / Contact name: / Delivery postcode: / VAT number: / Needed by: | Bedrijf: / Contactpersoon: / Postcode afleveradres: / Btw-nummer: / Gewenste leverdatum: | Email form scaffold written by the customer. "Needed by" is rendered "Gewenste leverdatum". Line breaks are preserved (4). |
| 4 | VAT | Btw |  |
| 5 | Prices, VAT and delivery come from the store at the moment this page is shown. | Prijzen, btw en levering komen uit de winkel op het moment dat deze pagina wordt getoond. |  |

### market-bound-uk (7)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | GB followed by 9 or 12 digits. | GB gevolgd door 9 of 12 cijfers. |  |
| 2 | United Kingdom | Verenigd Koninkrijk |  |
| 3 | United Kingdom, English | Verenigd Koninkrijk, Engels |  |
| 4 | Trade supply · UK | Zakelijke levering · VK | UK is rendered "VK". Also the default kicker in the Customizer. |
| 5 | %1$s supplies UK trade buyers: %2$s. %3$s | %1$s levert aan zakelijke klanten in het VK: %2$s. %3$s | The sentence is joined from 160, 161 and the tail 162/163. Check the rendered home page. |
| 6 | UK business supplier | B2B-leverancier in het VK |  |
| 7 | Only you can see this note: the product title is not shown to shoppers because it fails the theme’s ... | Alleen jij ziet deze melding: de producttitel wordt niet aan bezoekers getoond, omdat hij niet door ... | Admin-only note (visible to shop managers). Names the UK DMCC content gate. |

### legal-terms (14)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | Terms 9.3 | Voorwaarden 9.3 |  |
| 2 | To your address, or direct to your end customer. The contract forms when we email a Dispatch Confirm... | Naar je eigen adres of rechtstreeks naar je eindklant. De overeenkomst komt tot stand zodra we een V... | Capitalised as defined contract terms (Verzendbevestiging, Reserveringsbevestiging), mirroring the source. The NL terms must define them. |
| 3 | Terms 5.4, 5.5 and 6.1 | Voorwaarden 5.4, 5.5 en 6.1 |  |
| 4 | Request a return within 14 days of delivery, by email, quoting the invoice number. Authorised hardwa... | Meld een retour binnen 14 dagen na levering per e-mail aan en vermeld het factuurnummer. Goedgekeurd... | Restates UK trade terms (14 days, 28 business days). Counsel must confirm them against the NL algemene voorwaarden. |
| 5 | Returns policy and Terms 12 | Retourbeleid en Voorwaarden 12 |  |
| 6 | An order cancelled after dispatch carries a restocking fee; the amount is set out in the terms. | Voor een bestelling die na verzending wordt geannuleerd, rekenen we herinslagkosten; het bedrag staa... | "herinslagkosten" (restocking fee) is a proposed term (termbase G28). The reviewer must confirm it against the NL terms. |
| 7 | Terms 6 | Voorwaarden 6 |  |
| 8 | Once you have resold an item you cannot return it, unless it is found defective within 7 days of del... | Heb je een artikel doorverkocht, dan kun je het niet meer retourneren, tenzij het binnen 7 dagen na ... |  |
| 9 | Terms 12 | Voorwaarden 12 |  |
| 10 | Report faulty, damaged or wrong items within 3 working days of receipt. | Meld defecte, beschadigde of verkeerde artikelen binnen 3 werkdagen na ontvangst. |  |
| 11 | We assign to you whatever guarantee or warranty rights we hold against the manufacturer. That transf... | We dragen alle garantierechten die we tegenover de fabrikant hebben aan je over. Zo gaan onze rechte... | Assignment of manufacturer warranty rights. Counsel must confirm the Dutch legal wording (cessie van garantierechten). |
| 12 | Terms 10.1 | Voorwaarden 10.1 |  |
| 13 | You must register an account and pass our credit checks before you can place an order; a credit acco... | Om te bestellen moet je een account registreren en onze kredietcontrole doorstaan. Kopen op rekening... | "kopen op rekening" renders "credit account". Counsel must confirm. |
| 14 | Terms 4.1 and 9.8 | Voorwaarden 4.1 en 9.8 |  |

### woo-label-verify (0)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|

### source-i18n-defect (8)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | Getting a price | Prijs aanvragen | Intent label. The helper's intent keywords are hard-coded English in inc/assistant.php ('price', 'quote', 'vat', ...). Dutch questions will not match any intent... |
| 2 | %s items for trade buyers | %s artikelen voor zakelijke klanten | The count is not passed through _n(). "1 artikelen" is possible, as it is in English. |
| 3 | %d items left. | Nog %d artikelen. | The count is not passed through _n(). "Nog 1 artikelen." is possible. |
| 4 | Quote request (%d items) | Offerteaanvraag (%d artikelen) | The count is not passed through _n(). |
| 5 | %d answers on this page | %d antwoorden op deze pagina | The count is not passed through _n(). |
| 6 | Open your quote list (%d) | Open je offertelijst (%d) | The count in brackets is fine in both forms. |
| 7 | %1$s items in %2$s | %1$s artikelen in %2$s | The count is not passed through _n(). This is part of the home sentence built by 164. |
| 8 | %s items | %s artikelen | The count is not passed through _n(). |

### fragment-concatenation (30)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | our contact page | onze contactpagina |  |
| 2 | Your quote list holds | Je offertelijst bevat | The JavaScript appends the item count ("Je offertelijst bevat 3 artikelen"). |
| 3 | Returns | Retourneren | The TM seed "Retourneren" is also rendered in the header as the small line above "& bestellingen" (236). Check the header pair on the rendered page. |
| 4 | theme2exsel | theme2exsel |  |
| 5 | and | en |  |
| 6 | slide | dia |  |
| 7 | carousel | carrousel |  |
| 8 | See more | Bekijk meer | A visually hidden " in %s" (191) follows it: "Bekijk meer in Servers". |
| 9 | in %s | in %s |  |
| 10 | Account & Lists | Account en lijsten | Header pair with 232/233 (small line) above this bold line. |
| 11 | & Orders | & bestellingen | Header bold line under 42 "Retourneren". Renders "Retourneren / & bestellingen". |
| 12 | Your | Jouw | Header small line above 238 "Offertelijst". Renders "Jouw / Offertelijst". |
| 13 | %1$s of %2$s %3$s | %1$s van %2$s %3$s | Rendered as "<b>1–24</b> van <b>109</b> resultaten". |
| 14 | Sort by | Sorteer op |  |
| 15 | results | resultaten | Visually hidden suffix of "Laad meer" (267). |
| 16 | items | artikelen | Visually hidden suffix after a count in the footer. |
| 17 | this product | dit product |  |
| 18 | results for “%s” | resultaten voor “%s” |  |
| 19 | , led by %s | , vooral van %s | Appended to 352: "12 resultaten voor “ssd” bij X, vooral van Samsung, Kingston". |
| 20 | . Pricing is on enquiry: add items to a quote list and we reply with trade pricing. | . Prijs op aanvraag: zet artikelen op een offertelijst, dan sturen we je zakelijke prijzen. |  |
| 21 | , supplied to trade with pricing on enquiry. Browse by department or brand, add what you need to a q... | , voor zakelijke klanten met prijs op aanvraag. Zoek op categorie of merk, zet wat je nodig hebt op ... |  |
| 22 | results in %s | resultaten in %s |  |
| 23 | e.g. weight, colour, warranty | bijv. gewicht, kleur, garantie |  |
| 24 | opens the manufacturer’s site | opent de website van de fabrikant |  |
| 25 | e.g. which interfaces, can you deliver to my customer | bijv. welke aansluitingen, kunnen jullie aan mijn klant leveren | Placeholder example in the buyer's voice ("jullie"). |
| 26 | by | van | Byline before the brand link: "van Samsung". |
| 27 | The %1$s | %1$s | The English article "The" is dropped: the Dutch article (de/het) depends on the product noun, and a brand-led product name reads correctly without one. The full... |
| 28 | (part number %s) | (fabrikantnummer %s) | The PHP passes the SKU into this "part number" slot. It is rendered with the termbase "fabrikantnummer" as in the source. The reviewer should decide whether it ... |
| 29 | is made by %s and | is gemaakt door %s en | See 415. |
| 30 | is supplied to trade with pricing on enquiry. | wordt zakelijk geleverd, met prijs op aanvraag. |  |

### reviewer-note-only (30)

| # | msgid | nl draft | other flags / note |
|---|---|---|---|
| 1 | Ask a person | Vraag een medewerker | Verb-first CTA that keeps "a person" (the human route beside the automated helper). Shorter options lose the meaning ("Vraag het ons") or the verb ("Medewerker ... LENGTH WAIVER: Label is 20 chars against an 18-char budget; every verb-first form that keeps "medewerker" is longer. |
| 2 | Skip to product | Ga naar het product | Skip link. Uses the same "Ga naar ..." pattern as 13. |
| 3 | Skip to main content | Ga naar de inhoud | Skip link. Uses the WordPress core nl_NL convention "Ga naar de inhoud". |
| 4 | This is an automated helper; it answers from this page and our published terms. A person replies to ... | Dit is een automatische assistent: hij antwoordt op basis van deze pagina en onze gepubliceerde voor... | "hij" refers to "de assistent". The sentence ends in a colon because the PHP appends the contact link. |
| 5 | Your quote list is empty. Use Add to quote list on any product. | Je offertelijst is leeg. Gebruik "In offertelijst" bij elk product. | Quotes the button label of 221/211 ("In offertelijst"). |
| 6 | Printed on our invoice so your accounts team can match it. | We vermelden het op onze factuur, zodat je administratie de factuur kan koppelen. | The source says "so your accounts team can match it". Rendered as: we print it on our invoice so your administration can match the invoice. |
| 7 | Single units welcome; any quantity quoted. | Losse stuks welkom; we offreren elk aantal. | "offreren" is standard Dutch B2B usage. |
| 8 | Deliver-to label (header) | Label 'Leveren aan' (header) | Admin label. The quoted value is the front-end string 234. |
| 9 | Trade terms (nine rows) | Voorwaarden (negen rijen) | "Trade" dropped to fit the budget. Admin-only section title. |
| 10 | Resold goods | Doorverkoop | Short row label "Doorverkoop" (resale). "Doorverkochte goederen" breaks the label budget. |
| 11 | Kicker | Bovenkop | Customizer label for the small line above the H1 ("kicker"). "Bovenkop" is the Dutch editorial term. |
| 12 | Lime (ink type) | Lime (donkere tekst) | Colour-swatch name. "Lime" is kept because Dutch uses it for this colour ("limegroen"). |
| 13 | Ink (white type) | Inkt (witte tekst) | "Ink" is the theme's dark navy colour name, rendered literally as "Inkt". |
| 14 | Could not save in this browser (storage blocked). Use "Ask a question" instead. | Opslaan in deze browser is niet gelukt (opslag geblokkeerd). Gebruik in plaats daarvan "Stel een vra... | Quotes the button label 205 ("Stel een vraag"). |
| 15 | Please quote trade pricing, availability and lead time. | Graag ontvang ik een offerte met zakelijke prijzen, beschikbaarheid en levertijd. | Email body written by the customer to the shop (first person "ik"). |
| 16 | %1$d of %2$d loaded results contain those words. Press Refine to search the whole catalogue. | %1$d van %2$d geladen resultaten bevatten die woorden. Druk op Verfijnen om de hele catalogus te doo... | "Verfijnen" quotes the button label 336. |
| 17 | See all new in | Bekijk nieuwkomers | "nieuwkomers" is used to stay within the label budget. The alternative "Alle nieuwe producten" is 1 char over. |
| 18 | Shop now | Bekijk nu | Hero-tile CTA. The shop is price-on-enquiry by default, so "Bekijk nu" is used instead of a buy verb. |
| 19 | Enquire about this product | Informeer naar dit product | "Informeer naar" is the natural Dutch CTA for "Enquire about". |
| 20 | Minimum order: %s | Minimumafname: %s | "Minimumafname" is Dutch B2B usage for minimum order quantity. |
| 21 | Add to quote | In offertelijst | Same label as 221, so the two quote buttons read the same. |
| 22 | Hello, sign in | Hallo, log in | Amazon.nl uses "Hallo, inloggen". The imperative "log in" follows the verb-first CTA rule. |
| 23 | MPN / SKU | MPN / art.nr. | MPN is kept (international). "art.nr." is lowercase after the slash to fit the code row. |
| 24 | Go | Sorteer | No-JS submit button of the sort form, so "Sorteer" is used instead of a literal "Ga". |
| 25 | Footer | Voettekst | ARIA landmark label for the footer. "Voettekst" is used instead of the English "Footer". |
| 26 | How do I get a price for %s? | Hoe krijg ik een prijs voor %s? | FAQ question in the buyer's voice ("ik"). The shop's answers use "je". |
| 27 | Can you deliver direct to my customer? | Kunnen jullie rechtstreeks aan mijn klant leveren? | The buyer's voice addresses the shop as "jullie". This is correct in the je register. |
| 28 | Your trade account | Je zakelijke account | Uses "je zakelijke account" (possessive with inflected adjective). 176 uses "Zakelijk account" (het-word, no article). |
| 29 | %d fact | %d kenmerk // %d kenmerken | "facts" (spec rows) is counted as kenmerk/kenmerken. The heading 356 uses "Kerngegevens". |
| 30 | In %s’s words | Volgens %s | "Volgens %s" (according to Brand) is used because "In de woorden van %s" breaks the budget. |