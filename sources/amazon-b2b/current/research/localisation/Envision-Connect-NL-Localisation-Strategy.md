> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

> **SUPERSEDED 2026-09-25.** This file is R&D history only. The authoritative execution plan is `Exsel-Shop-EU-Localisation-Strategy-v2.md`. Codex verdict on this version: REJECT (`qa/NL-LOC-QA-20260925-verdict.md`).

# Envision Connect → native Dutch on theme2exsel: R&D findings and strategy

**Date:** 2026-09-25 · **Status:** PROPOSAL (nothing built, nothing changed on the live site) · **Scope:** nl-NL first, every other EU language as a config change.
**Evidence:** `research/localisation/evidence/` (site probe, product sample, sitemap counts) and three R&D packets in `research/localisation/packets/` (A architecture, B translation stack, C Dutch playbook). Claims below marked [V] were read from the source on 2026-09-25; [R] reported/secondary; [E] estimate; [T] read from the theme zip.

---

## 1. Verdict in one paragraph

Translation cost is not the problem: the whole site translates for under €200 with any engine, and a RunPod GPU run costs €10–35 per language. The problems are (1) the source content itself, which is 11,750 near-identical templated product pages with data-quality flaws, and (2) quality control, which is what separates "native Dutch" from "Google Translate". So the strategy is: **translate structure once, render many, gate hard.** Re-platform to theme2exsel in English first, then add Dutch through Polylang Pro at `/nl/`, generate Dutch from a decomposed template + termbase (not from 11,750 free texts), use Claude Sonnet 5 for the residual free text with the GPU doing quality estimation and a second draft, and ship only after an automatic gate plus a native reviewer sign-off. Four founder decisions block the start (§9).

---

## 2. What the site actually is (probe, 2026-09-25)

| Fact | Value | Consequence |
|---|---|---|
| Platform | WordPress 6.8.10, WooCommerce 10.7.0, Electro theme, Elementor 4.1, Slider Revolution, `lang="en-GB"`, no hreflang [V] | Same stack family as theme2exsel; Elementor home (8.5k words of markup) does not carry over. |
| Catalogue | 11,750 products, 174 categories, 192 brands, 15 pages, 0 posts [V Store API + sitemap] | Volume is products, not pages. Pages + legal ≈ 13k words. |
| Product text | Names ~10 words; short descriptions ~30 words; 63% of products have **no** long description, the rest ~90 words. All templated: "The {brand} {model} is a {category} featuring {specs}, supplied in bulk to EU businesses by Envision Connect at ex-VAT B2B pricing … fast delivery from the Netherlands" [V sample n=260] | Translate the template and the slot vocabulary once. Unique free text collapses from ~890k words to an estimated 20–60k [E]. |
| Source defects | Some short descriptions are raw feed dumps ("Name Ricoh … SKU … GTIN/EAN 4.8E+12 Price $…"); brand missing in some templates ("The Synology is a server memory") [V] | Translating verbatim would ship the defects in Dutch. Clean at extraction, never in translation. |
| Specs | No WooCommerce attribute table on product pages; specs live only inside the template sentence [V] | Extract specs to structured attributes during decomposition; this is also the SEO thin-content defence. |
| Public APIs | Store API open; `wp/v2/pages` open; `wc/v3` needs keys | Extraction is Lane 0 (Python), read-only. |

## 3. What theme2exsel already gives us, and what it lacks [T]

**Ready:** `load_theme_textdomain('theme2exsel')`, `languages/theme2exsel.pot` with 424 msgids, gettext on nearly every string (assistant, customizer, home rows, checkout fields), `language_attributes()` in the html tag, `number_format_i18n` for counts, JSON-LD `inLanguage` from `get_bloginfo('language')`, a deploy/verify manifest, and the region contract `config/exsel_region_contract.json` whose `launch_locales` rule already says: *"No machine-translated locale may launch. Non-English catalogs require native review before becoming launchable."* That rule becomes the launch gate for `nl`.

**Gaps to close (language-independent unless stated):**

| # | Gap | Where | Fix |
|---|---|---|---|
| G1 | **Prices render only in tax-inclusive mode**; otherwise price-on-enquiry. Envision's proposition is ex-VAT B2B. On theme2exsel it would show no prices in any language. | `inc/customizer.php:148-161`, `inc/dmcc.php:187` | Founder decision: add an explicit B2B ex-VAT display mode ("€ 123,45 excl. btw") gated on a B2B-only declaration, or accept price-on-enquiry + quote list. |
| G2 | UK VAT-number regex on checkout | `inc/checkout-fields.php:66` | Per-country validators from the locale registry (NL: `NL` + 9 digits + `B` + 2 digits; VIES check optional). |
| G3 | `areaServed` / `applicableCountry` hardcoded `GB` | `inc/seo.php:207,216` | Read from locale registry / market. |
| G4 | DMCC gate word lists are English; Dutch "korting", "beoordelingen", "gratis" pass unchecked | `inc/dmcc-gate.php:278-290` | Per-locale lexicon + a Dutch adversarial corpus (`docs/dmcc-corpus.json` pattern), after a legal ruling on which NL/EU consumer rules apply to a B2B-only shop. |
| G5 | Assistant intent keywords hardcoded English | `inc/assistant.php:62-68` | Translatable `_x()` lists or per-locale arrays. |
| G6 | Customizer content (hero tiles, answer rows) stored as `theme_mods`, not gettext | `inc/customizer.php:126-129`, `inc/home.php:176-208` | Ship `wpml-config.xml` (`admin-texts` → `theme_mods_theme2exsel`); Polylang and WPML both read it. Hero links must point to `/nl/` categories. |
| G7 | Price separators are one global WooCommerce setting; Dutch wants `€ 1.234,56` | WooCommerce options | Filter `wc_get_price_*_separator` / `woocommerce_price_format` keyed on `determine_locale()`. |
| G8 | Dates hardcoded `Y-m-d` | `inc/template-tags.php:538`, `woocommerce/content-single-product.php:250` | `wp_date( get_option('date_format') )`. |
| G9 | No hreflang / x-default | theme | Polylang emits hreflang; add x-default → en filter. |

---

## 4. Platform architecture (packet A)

- **Multilingual plugin: Polylang Pro + Polylang for WooCommerce** (bundle from €139/yr [V polylang.pro]). Translations are real posts in core tables; bulk load through WooCommerce's own CSV importer with two extra columns (`Language`, `Translation group` = SKU) or REST/PHP (`pll_set_post_language`, `pll_save_post_translations`) [V]. **Fallback: WPML** (€99/yr, 3 sites) with its Export/Import tool. **Rejected:** TranslatePress (string-table storage, no content import path), Weglot (~$329/mo for 1M words for Dutch alone, translations vanish on cancel) [V].
- **URL: `envision-connect.com/nl/`**, English stays at the root, hreflang `en`/`nl`, x-default en. `envision-connect.nl` is unregistered at SIDN [V]: register it and 301 to `/nl/` (trust + typed traffic), do not split the domain authority. Escape hatch for a future per-country domain: one single-language shop per language fed from the same product database.
- **Theme layer:** ship `languages/nl_NL.po/.mo/.l10n.php` inside theme2exsel; install WordPress + WooCommerce Dutch packs (WooCommerce is 100% translated for both `nl_NL` (je) and `nl_NL_formal` (u) [V translate.wordpress.org]). Plugins with no formal pack fall back to **English**, not informal Dutch, so choosing "u" needs a small formal→informal fallback mu-plugin.
- **Two migrations, not one:** Phase 1 re-platform English onto theme2exsel with Polylang installed but English-only and every product/category/brand URL preserved; 2–4 weeks of Search Console / 404 / conversion stability. Phase 2 add `nl`. A combined cutover makes any SEO dip unattributable and doubles the rollback surface. Translating on Electro/Elementor first would be thrown away at the theme swap.
- **Staging acceptance tests before committing to Polylang** (packet A §7): REST `lang` parameter honoured in `/products/batch`; CSV importer language columns applied when driven by `wp eval-file`; brand taxonomy shared across languages; self-canonical per language; one WebSite JSON-LD node per language; per-language sitemaps reachable.

---

## 5. Content model: translate structure once, render many (packets A+B)

1. **Extract** (Lane 0, read-only): products, categories, brands, pages via REST into a SQLite/Supabase source of truth keyed on SKU. Clean feed-dump descriptions and scientific-notation EANs here.
2. **Decompose**: tokenise descriptions into a skeleton with `{brand} {model} {category} {specs}` slots; cluster skeletons (expect a handful); anything that does not re-render byte-identically in English is marked *residual*. This honesty gate keeps the decomposition true.
3. **Structured specs**: promote the extracted spec tokens (capacity, memory type, form factor, colour…) to WooCommerce global attributes. This is what makes the Dutch pages more than boilerplate and is the defence against Google's scaled-content spam policy, which names automated translation explicitly [V].
4. **Glossary, translated once with native review**: 174 category names (singular, plural, de/het), attribute names and value vocabularies, the template sentences (rewritten natively, not literally), the 424 theme strings, the customizer strings. 192 brands are do-not-translate and the brand taxonomy is shared across languages. Schema carries gender/case columns from day one for DE/PL.
5. **Render** Dutch names/short/long descriptions deterministically from the Dutch template + glossary (de/het agreement, decimal comma, length checks, slug rules).
6. **LLM only for the residual** free text: pages, legal (localised by counsel, not translated), category descriptions, non-template long descriptions.
7. **Import** terms first, then products via CSV/REST keyed on SKU + language; idempotent; receipt per run.

## 6. Translation engine (packet B)

| Role | Choice | Why | Cost per language [E] |
|---|---|---|---|
| Primary translator (residual text) | **Claude Sonnet 5, Message Batches API, cached system prompt** (style guide + few-shot native examples + matched termbase entries + JSON schema) | Follows a style guide, a termbase and one register; batch pricing $1/$5 per M tokens [V] | $17–45 for all 1.1M words; $10–25 for the 600k free-text words |
| Revision of low-scoring segments | **Claude Opus 5.5** ($2/$10 batch [V]) | Highest-quality rewrite where QE or judge flags | included above |
| Quality estimation, reference-free | **MetricX-24-hybrid-XXL** (Apache-2.0 [V]) on the RunPod GPU | Free unlimited scoring on every re-run; ≤2.0 pass, 2–5 Opus revision, >5 human | GPU time |
| Independent second draft | **TranslateGemma-27B** via vLLM (in the Ollama library; best measured open-weight en→nl: MetricX 1.67 vs 2.48 for Gemma-3-27B on WMT24++ [V arXiv 2601.09012]) | Disagreement between two drafts flags risky segments; 2K-token input, no system prompt/glossary slot [V], so it is a checker not the primary | GPU time |
| GPU | **RunPod H100 PCIe 80 GB** $1.99/hr community, $2.89 secure; or A100 80 GB $1.19–1.59 [V runpod.io] running **vLLM** (Ollama underuses the GPU for batch work) | Whole run incl. QE 6–12 GPU-hours | $10–35 |
| Paid fallback | **DeepL API** with nl glossary + style rules [V]; `formality=prefer_more`; `custom_instructions` does **not** support Dutch [V] | If Anthropic access is unavailable | ~$170–190 per 1.1M words [R] |
| Rejected | Qwen3, Mistral Small, Llama 3.3 (weaker Dutch); Tower+, Aya Expanse, CometKiwi, xCOMET (**non-commercial licences** [V]) | | |

Honest note: no human en→nl evaluation exists in WMT24/25, so model ranking rests on automatic metrics. That is one more reason the human gate is non-negotiable.

The reusable pipeline (`envision-i18n/` layout, 13 stages, translation memory keyed on `sha256(source|context|lang|style_ver|termbase_ver)`, one receipt line per stage, library versions pinned) is specified in packet B §5. Language N+1 changes only `config/style_<lang>.md`, `termbase.tsv` columns, `fewshot_<lang>.jsonl` and `qe_thresholds.yaml`.

## 7. Quality gates: how it will not read like machine translation (packets B+C)

Four layers, all must pass; results live in the run receipt, and `/nl/` stays `noindex` until layer 4 signs off.

1. **Mechanical**: placeholder/HTML/printf round-trip (translate-toolkit pofilter), numeric multiset check (no unit or number mutation), DNT mask for brands/models/SKUs/EANs, length budgets (title ≤60, meta ≤155, UI labels ≤1.3× source; Dutch runs 10–30% longer [R]), language-ID check, nl-NL vs nl-BE lexicon check ("u kan", "gsm", "gelieve" fail).
2. **Automatic QE**: MetricX-24 score on every segment + two-draft disagreement.
3. **LLM judge** (Opus 5.5) on flagged segments plus a 5% random sample, using the 35-item anti-MT checklist from packet C §5: one register everywhere, compounds written as one word ("servergeheugen", never "server geheugen"), hyphen after abbreviations ("USB-stick", "PoE-switch"), de/het, verb-final word order, no "u kunt…" chains, no literal "Please"/"Klik hier", no Title Case, decimal comma, "€ 1.234,56 excl. btw" with a space. Max 2 revision cycles then human queue.
4. **Native human review**: one nl-NL freelancer with IT-hardware webshop experience (ProZ/LinkedIn; agency option Textwerk). 100% of UI strings, categories, templates, pages; stratified sample of ~300 product segments (±5.7% at 95% [E]) plus everything escalated. Reviewed in Weblate (PO-native; hosted €114/mo or self-hosted free [V]) or Crowdin. Budget: 4–8 h paid style-guide/termbase session at €45–65/h, review at €0,03–0,05/word (published revision rate €0,035 [V]); ≈ €1.750–4.500 total.

## 8. Dutch native playbook (packet C, decisions to lock)

- **Register: "je/jouw"**, professional-informal, one register everywhere. Bechtle, Alternate and Coolblue Zakelijk use it [V read live]; Dustin mixes "u" and "je", which is exactly the tell to avoid. "u" only if the target is public sector/enterprise tenders, and then everywhere. Legal pages in the third person ("Afnemer", "Envision Connect").
- **Terminology**: English nouns stay English but written the Dutch way (switch, router, access point, NAS, UPS, SSD's, CPU's); Dutch wins where it is the norm (geheugen, harde schijf, voeding, moederbord, toetsenbord, videokaart). Category names in sentence case: "Interne harde schijven (HDD)", "Servergeheugen (ECC)", "All-in-one-printers", "Barcodescanners". Product titles keep the manufacturer's model string; only the tail translates. A 120+-entry starter termbase with de/het and keep-English flags is in packet C §2.
- **Formatting**: `€ 1.234,56 excl. btw` (Onze Taal), `16.00 uur`, `j F Y` dates, units unchanged (GB, TB), no exclamation marks, CTAs start with a verb ("Vraag offerte aan", "In winkelwagen").
- **Legal must-haves** (Ondernemersplein/ACM [V]): identity block with KvK-nummer and btw-id on every page footer; ex-VAT prices only if the shop sells **exclusively** to businesses and says so ("Wij leveren uitsluitend aan zakelijke klanten") with KvK/btw-id at signup; otherwise incl. btw + 14-day herroepingsrecht + withdrawal button (NL date 25 June 2026 per Ondernemersplein, directive says 19 June [R], counsel to confirm); AVG privacyverklaring; cookie refusal as easy as acceptance (AP enforcing since April 2025); no unqualified delivery promises (RCC v. Coolblue); "was"-prices = lowest of last 30 days.
- **Trust signals**: iDEAL | Wero co-branded logo (required since 29 Jan 2026 [V]); Thuiswinkel Zakelijk seal (€75 + €390/yr + membership from €518/yr [V]); ICTWaarborg (Alternate shows it); Billink pay-on-invoice for B2B up to €100.000 via Mollie [V]; PostNL/DHL track & trace; `.nl` domain.

## 9. Founder decisions required before build (DECISION REQUIRED)

| # | Decision | Recommendation |
|---|---|---|
| D1 | Register "je" or "u" | **je** (market norm 2026; strongest anti-MT lever). |
| D2 | B2B-only or mixed audience | **B2B-only**, declared in the footer with KvK/btw-id gate at signup. It legitimises ex-VAT prices and removes the withdrawal-button obligation. |
| D3 | theme2exsel price display for ex-VAT B2B (gap G1) | Add a **B2B ex-VAT display mode** to the theme, gated on D2. Without it the re-platformed site shows no prices. |
| D4 | Domain | `/nl/` subfolder, register envision-connect.nl and redirect. |
| D5 | Translation engine | Claude Sonnet 5 batch primary + Opus revision; GPU for QE + second draft; DeepL fallback. (Choose "GPU-primary with TranslateGemma" only if API access is a constraint.) |

## 10. Phased plan

| Phase | What | Exit gate | Effort [E] |
|---|---|---|---|
| 0 Decisions + legal ruling | D1–D5; counsel rules on NL consumer-law scope for B2B-only and on the DMCC gate for non-GB locales | Signed decisions in `.control-room/cards/` | 1 week elapsed |
| 1 English re-platform | theme2exsel + Polylang (en only, hidden in URL); URL map + 301s; home rebuilt in Customizer; theme gaps G1–G3, G7–G8; Electro/Elementor meta audit | 2–4 weeks stable Search Console coverage, 404 rate, enquiry rate, CWV | 2–3 weeks build |
| 2 Content model | Extract → decompose → structured attributes → glossary (native-reviewed) → renderer proves English round-trip | Round-trip 100% on template products; residual list sized | 1–2 weeks |
| 3 Translation run | Pipeline on staging: theme .po, customizer strings, pages, categories, templates, residual; QE + judge + termcheck | Layer 1–3 gates green; receipts filed | 1 week (GPU 6–12 h) |
| 4 Native review | Weblate project; reviewer session; 100% core + 300-segment sample | Defect rate below the pre-registered bar; reviewer sign-off | 1–2 weeks |
| 5 NL launch | Import to production, `/nl/` noindex → index, sitemaps, hreflang, `launch_locales.nl = reviewed_native` in the region contract, Thuiswinkel Zakelijk / iDEAL Wero / Billink live | Codex independent QA PASS on the five criteria; founder go | 1 week |
| 6 Language N+1 | New registry row + packs + glossary columns + templates + legal pages + gate lexicon; same pipeline | Same gates | Config + review only |

## 11. Budget per language [E]

| Item | One-off | Recurring |
|---|---|---|
| Polylang Pro + WooCommerce bundle | | from €139/yr |
| Claude API (batch) | $20–50 | re-runs pennies (TM) |
| RunPod H100 (vLLM, QE, second draft) | $10–35 | per run |
| DeepL (fallback only) | $0–190 | |
| Native reviewer + style session | €1.750–4.500 | spot checks |
| Weblate hosted (or self-host free) | | €114/mo during review |
| Thuiswinkel Zakelijk + membership | €75 | €390 + €518/yr |
| envision-connect.nl | ~€10/yr | |
| Legal localisation of terms/privacy (counsel) | quote | |

## 12. Top risks and the avoid list

1. **No prices after re-platform** (G1). Decide D3 before Phase 1.
2. **Scaled thin content**: 11,750 templated pages × N languages matches Google's automated-translation spam pattern. Mitigate with structured attributes, noindex for boilerplate-only SKUs, and staged indexing.
3. **DMCC gate fails open in Dutch** (G4). Legal ruling + per-locale lexicon before NL indexes.
4. **Register mixing** across theme strings, WooCommerce packs, plugin packs, emails and product text. One decision (D1), judge enforces, formal fallback plugin if "u".
5. **Non-commercial licences** slipping into production (Tower+, CometKiwi, xCOMET, Aya). Apache-2.0 alternatives chosen.
6. Avoid: translating brand/model/SKU tokens; unit or number mutation; HTML/shortcode/Gutenberg comment corruption; `%s`/plural breakage in .po (Dutch `nplurals=2`); UI strings breaking layout; hallucinated specs; nl-BE lexicon; per-instance translation instead of per-template; re-translating unchanged text (TM keys include style + termbase versions); Ollama for bulk batch (use vLLM); idle GPU (~$48/day); DeepL `custom_instructions` for Dutch.

## 13. Not verified this session

Azerty, Informatique, Megekko, Coolblue, Copaco, Insight and Tweakers blocked bot access, so register evidence rests on Bechtle, Alternate and Dustin. Dutch search-keyword claims need a keyword tool. Polylang REST `lang` in batch calls, CSV importer under `wp eval-file`, and brand-taxonomy sharing need a staging test. DeepL Dutch formality and current price page were not readable. The Dutch withdrawal-button date needs counsel.

---

## 14. Addendum 2026-09-25 (founder reframe)

Founder direction after reading §1–13:
1. **Sequence:** translate the theme content first (424 gettext strings in `languages/theme2exsel.pot`, the customizer `theme_mods` content, the assistant strings, the legal pages). Product copy is **not** translated: it is sourced natively per language from Icecat (locale feeds keyed on GTIN/MPN) or from amazon.nl via Keepa/Apify (pricing and ranking signals only; Amazon product copy must not be republished).
2. **Domain:** the storefront is the founder's own project, not Envision Connect: a new domain related to exsel.ai, probably `exsel.shop`. §4's `/nl/` recommendation transfers as-is: `exsel.shop/nl/`, `/de/`, … with English at the root.
3. **Backend:** the amazon-b2b project feeds prices and VAT per EU destination. Consequence: country/destination (VAT, price, shipping) is an axis of the region cookie/selector (`ff-amz-region.php`, `config/exsel_region_contract.json`), language is an axis of the URL. They are never conflated.
4. **Domain model advice:** one domain, language subfolders, hreflang per language + x-default, IP/Accept-Language used only for a suggestion banner (never an automatic redirect, per Google's guidance and the region contract's display-only authority). Register the ccTLDs defensively (exsel.nl, exsel.de …) and 301 them into the subfolder. Separate domains per country only if a country becomes its own legal entity/brand.

Envision-specific sections (§2, §5 steps 1–3, §10 phases 1–2 as written) are superseded by this addendum; the plugin choice, theme gaps G1–G9, translation engine, quality gates, Dutch playbook and language-N+1 registry stand.
