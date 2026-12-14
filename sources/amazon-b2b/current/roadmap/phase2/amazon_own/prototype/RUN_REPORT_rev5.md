> Identity note (2026-12-12): products are now identified by the UPI — see docs/upi-v5/UPI-CONSUMER-CONTRACT.md. IDs below are as recorded at the time.

# theme2exsel PDP — rev 5 run report

Product: HP DeskJet 4220e All-in-One (EAN 0196337379985 / ASIN B0CFG1PB4P)
Date: 2026-09-22. Builder: `build_pdp_v2.py`. Page: `pdp-0196337379985-optimized.html`.

## Plan

Rev 4 had been rejected twice. Two independent reviews ran against it: Codex (round 3b,
`reports/pdp_v2_qa/r4/`) returned REJECT with R4-01…R4-10, and a six-lens adversarial
workflow returned 33 confirmed findings with two refuters each. The plan was to fix every
confirmed finding, then have both reviewers attack the result again, treating a false
removal as equal in weight to a leak.

## Output

**The DMCC defence was rebuilt from a blocklist into three fail-closed gates.** This was
the round's real work. A phrasing blocklist passed four QA rounds and then let 62 unlisted
phrasings through; adding phrases buys one round each time.

1. **Numeric binding** (`_numbers_are_technical`, `value_ok`, `scrub_text`): every digit
   run — and every spelled-out number — must bind to a unit from an allowlist, sit in an
   identifier context (ISO/EN/USB/model/EAN/year/clause), or be a rate phrase whose "per"
   is followed by a real unit. Unbound number → the sentence goes. A spec value that is
   nothing but a measurement is exempt, because its row name carries the unit.
2. **Concept lexicon by collocation**, covering money, ratings, rank, marketplace trade
   dress, commercial superlatives that carry no number at all ("Nobody undersells us"),
   non-English rating vocabulary, and pictographs as a codepoint range.
3. **Spec-name allowlist** (`spec_name_allowlist.json`, 181 reviewed names), fail-closed:
   a missing, empty, malformed or implausibly short list now ABORTS the build. It used to
   mean "allow everything", which is how Codex turned the gate off by deleting one file.

Identity fields (brand, variant MPN/GTIN/localisation/languages, document language) are
shape-checked rather than scrubbed; a brand that fails its shape stops the build.

**Content and accuracy** — breadcrumb corrected to the store's real two-step chain (the
three-step trail did not exist); setup-cartridge yields removed from the spec row and
JSON-LD, not just the box list; variants now show Icecat's own localisation codes instead
of an invented "language kit" claim; "HP 305 Trichromia" normalised to the manufacturer's
"Tri-Color"; a pallet-weight row that contradicted another by 1000× dropped with a
conflict entry; the warranty answer no longer speaks in HP's first person; leadership
claims ("the leader in printing") removed; footnote markers stripped.

**Trade buyer** — a "Buying as a business" block in the buy box: pricing, quantity,
delivery, returns, resold goods, warranty and account, each restating a live store page
with the clause cited. Codex checked all seven against the live pages and found the
delivery term wrong (Terms 5.4 is subject to 5.5: direct-to-end-customer contracts form on
a Reservation Confirmation) and the returns term incomplete (Terms 12 adds written
notification, unused-and-unopened, 28 business days, at your cost, and no return after
resale). Both are now accurate. The comparison table gives every column its EAN and each
alternative its own enquiry link.

**Accessibility** — dialogs make the background `inert` and bind Escape on the document
(focus could previously land behind an open dialog and Escape went dead); the product
video is linked rather than embedded because the MP4 carries an audio track (moov
handlers `vide`+`soun`) and no captions exist, so an embedded player could not meet WCAG
1.2.2; alt text written from the images themselves, with two images excluded because they
render an offer in pixels that no text scrub can reach; contrast fixed for the comparison
placeholder and the search placeholder; in-text links underlined; 44px targets.

**Design** — a "datasheet editorial" direction: hairline-separated bands instead of
bordered cards, a numbers-first key-facts strip with tabular figures, one teal wash behind
the answer block, a jump nav over 17 sections, and a phone header that scrolls away
(permanent chrome went from 233px to 72px of an 812px viewport).

## Validation results

| Check | Result |
|---|---|
| Builder self-test | 212/212 |
| Negative control (own corpus + Codex round 4's 90) | see `negative_control_rev5_receipt.json` |
| Codex round-4 corpus, re-tested | 0 leaks of 90, 0 false removals of 30 |
| Fail-closed probes (allowlist missing/empty/malformed/tiny, hostile brand) | 5/5 abort |
| Lighthouse desktop | 100 / 100 / 100 / 100 |
| Lighthouse mobile | 98–100 performance, 100 accessibility, 100 best-practices, 100 SEO |
| Browser probes | inert background, Escape from a non-focusable node, focus return, 999 cap across duplicate lines, mailto encoded once with buyer fields, no overflow at 375 |

## Corrections applied

Seven of my own fixes were wrong first time and were caught by the harness, not by
inspection: the resource exception let "Save one fifth on ink" through; the yield check
also caught legitimate replacement-cartridge yields; the page-level numeric guard fired on
concatenated table cells; the absence exemption could be abused with "No reviews but
cheapest online"; a doubled-brace regex never matched anything; "at your cost within 28
business days" was read as a price; the pictograph range caught our own close button.

## Lessons captured

`~/.claude/projects/.../memory/blocklist-vs-fail-closed-gate.md` — a phrasing blocklist is
not a compliance control; the absence exemption must be per-match and closed; a control
that disappears with its config is not a control; positive controls carry equal weight.

## Final recommendation

The gate work is done and independently attacked. Remaining judgement calls for the
founder are listed in the handover section of the receipt: whether to keep the video as a
link, whether "5 star hotel grade" should be blocked (it is), and whether the spec-name
allowlist should be per-category before this builder is pointed at the wider catalogue.

---

# Rev 6 — the final review round

A three-lens adversarial review (design vs Amazon, AEO/GEO answerability, accuracy of
everything rev 5 changed), two refuters per finding, ran against the rev-5 build. It found
one thing that mattered more than the rest.

**The page made a false claim about the store.** "We publish no prices" and "no prices are
published" are statements about fairfields.shop, and they are wrong: the live store lists
£245.56 on the very product pages this page links to. I had checked with the wrong CSS
selector, read zero, and believed myself. What is true is narrower and is what the page
now says: *this page* carries no price, and trade terms are quoted per customer.

Also found and fixed: my own metadata shape-gate emptied the variant description and left
the spec table printing `Icecat describes this part as ''` — an attributed quotation of
nothing; the at-a-glance called the MPN the model, and that sentence is the speakable
target; the JSON-LD breadcrumb leaf did not match the visible one; Terms 4 does not say
credit accounts are "available" but that you must register and pass credit checks before
you can order at all; the returns term had lost the store's own 14-day window; the source
contradicts itself on duplex ("Duplex copying: Yes" against "Duplex functions: Print") and
the FAQ asserted the first without the second; the CSS declared an Inter body stack that
never loaded; and the enquiry funnel — the entire purpose of the page — was invisible to a
machine.

**Design work from the same round:** the product is now named above the fold on a phone
(it never was), the H1 spans the full width on desktop instead of being squeezed into the
narrowest column, a 574×639px void below the gallery is gone, the comparison table keeps
its row labels while it scrolls, the department nav sits inside the page gutter, the body
scale moved from 13.5px to 16px, regional-version chips sit under the identifiers so you
can see which part you are on without scrolling two thirds of the page, and a filter over
the 152 spec rows makes them browsable. Icecat's glossary boilerplate — 69 of 152 cells —
is gone: two lenses flagged it, as duplicate content and as retrieval dilution.

**One finding I rejected, with evidence.** The design lens called the amber CTA "the
single strongest clone tell… it appears nowhere in the Fairfields mark". I fetched the
live home page: #F4B942 appears there six times, beside the teal #087A78. It is Fairfields'
own colour from the vibrancy pass, so it stays, and the check is recorded in the receipt
so it is not re-litigated.

## Rev 6 validation

| Check | Result |
|---|---|
| Builder self-test | 227/227 |
| Negative control (own corpus + Codex round 4's 90) | 0 leaks, 0 false removals, 0 dead channels |
| Fail-closed probes | 5/5 abort |
| JSON-LD | graph fully connected; provider + CommunicateAction quote funnel; no offers/aggregateRating/review |
| Lighthouse | desktop 100/100/100/100; mobile 99-100 performance, 100 accessibility/best-practices/SEO |
| Browser | spec filter 152→5 rows and back; variant chips mark the current part; dialogs inert; no overflow at 375 |

## What the design lens still marks down, honestly

Grade C+ overall (Aesthetics B−, Colour B+, Type C+, Layout C, Responsiveness C+,
Usefulness B) — measured *before* the rev-6 layout and type fixes landed, so the layout and
type marks are stale. Its two structural criticisms survive and are worth the founder's
attention: variant switching is still a link to a table rather than a control that swaps
the page, and there is no buyer Q&A, so compatibility questions the FAQ does not anticipate
have no home. Both are product decisions, not defects.

## Frozen artifact

Everything below was measured on ONE build — Codex's R5-13 was that the artifact kept
moving under review, so the last cycle ran with no edits in flight.

```
html     24582778e6eeccd46ead7d1f3a2b4aee5133e16224c1ffe408a3c19ff23cef83
builder  8d15a5b2f3ae3f488223f7e93974e47976dcb6ab8d575454be685bc52e3b4c61
css      625b5c2daa32887dd9cd0b23aa29be7b89b3fc5ff22e568d036d0bf7617996b7
```

The receipt, the Lighthouse summary and the negative-control receipt all carry or bind to
that html hash.

## Last round of fixes

- The warranty term read as a stronger promise than Terms 10.1 makes. It now says what the
  clause does: we assign whatever rights we hold against the manufacturer, and that
  transfers our rights rather than adding to them. The account term picks up 9.8, which is
  where applying for a credit account actually lives.
- At 768 and 1024 the buy box and every trade term started ~1.6–1.8 folds down. The buy box
  now sits beside the gallery from 768: measured 531px at 768, which is 0.52 of a fold. The
  14-item jump nav went from three wrapped rows (185px) to one scrolling line (57px).
- The description fused a source heading into a sentence ("…application. Printer with
  Dynamic Security Some HP printers…"). The heading is split back out as its own subhead,
  by a deliberately narrow rule that changes nothing when it does not match.

## Two review claims rejected, with evidence

- "The amber CTA appears nowhere in the Fairfields mark — the single strongest clone tell."
  #F4B942 appears six times on the live fairfields.shop home page, beside the teal #087A78.
  It is brand, so it stays.
- "4200e is a stray token" and "cartridge yields are promised by a cross-reference and are
  not on the page." 4200e is HP's own series name in the GPSR support URL and the video
  title; the "Ink cartridges" group carries Included cartridge capacity (black) 100 pages
  and (CMY) 65 pages, so the cross-reference resolves.

---

# Rev 7 — founder decisions of 2026-09-22

## Videos now play in the page

Every manufacturer video is embedded with `controls` and `preload="none"`, so the 30 MB
file costs nothing until someone presses play, and the poster frame is what loads.

**WCAG 1.2.2 (Captions, Prerecorded) is not met for it, and that is now a recorded,
accepted exception rather than a silent failure.** The criterion requires captions for any
prerecorded video that has audio; this file has an audio track, HP supplies no caption file
or transcript, there is no captioning tool on this machine, and no paid service is used.
The page says so beside the player and points at the two places the same information exists
in text: the specification table and the questions box. The receipt carries the exception
with the condition that closes it — obtain a caption file or transcript from HP, or have
one made, and add a `<track>` element.

## Buyer Q&A

There is no real buyer Q&A to publish: the Rainforest cache holds product records only, and
republishing a marketplace's user questions would be someone else's content presented as
ours. So the page answers questions itself.

The question box searches everything the page actually knows — all 152 specification rows,
the 13 FAQ answers, the box contents, the regional variants and the compliance entries —
and shows the answer **with its source**, so a buyer can check it. Anything it cannot
answer goes to us by email with the product reference attached.

It only claims an answer on a strong match: at least 60% of the question's meaningful words
must appear, and either the fact's name matches or two independent words do (a one-word
question can be answered by a value). Otherwise it says "Nothing on this page answers that"
and shows the closest facts *labelled as closest, not as answers*. That rule exists because
the first version answered "does it work with zigbee" by matching the word "work".

Measured against fourteen real questions: "how many sheets does the document feeder hold",
"which cartridges does it take", "is it the UK version", "can I print from my phone", "does
it support airprint", "what is the noise level", "does it come with cables", "what paper
sizes", "what warranty", "does it print double sided" all answer correctly with the right
row on top. "does it work with zigbee", "is it energy star" and nonsense return no answer —
correctly, because the page holds no such fact.

A synonym map covers what buyers type against what manufacturers write (noise→sound,
phone→mobile, adf→document feeder, ink→cartridge, dpi→resolution), plus a singular fallback
so "sizes" finds "size".

## One defect caught by the harness, in my own new code

The Q&A index was interpolated into the page raw instead of through `safe_json()`. The
script-breakout regression test failed immediately — 6 `<script>` tags where there should
be 2 — which is exactly what that test is for. Fixed before anything was built.
