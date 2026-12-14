# PDP Prototype — Product Payload Contract

The page is driven by one JSON object per product. Every section renders **iff
its key is present and non-empty**; a missing key removes the section from the
DOM entirely (verified: rich = 10 sections, thin = 3, LG generic = 5). The
render engine guards every access (`if(!has(...)) return ""`), so a missing
*key* can never break the layout — a **malformed shape inside a present key**
is what breaks pages. This contract exists to prevent that.

Generator: `build_prototype.py --ean <EAN>` emits a compliant payload from
`icecat_content.sqlite` alone. Hand-built payloads must follow the same rules.

## Required — page is meaningless without these

| Key | Type | Rules |
|---|---|---|
| `title` | string | Non-empty. Plain text, no HTML. |
| `ff_gallery_all` | string[] | ≥1 image as URL or data URI. Index 0 is the hero. Without it the entire left column is absent — technically renders, commercially pointless. |

## Strongly recommended — buy-box and identity

| Key | Type | Default when absent |
|---|---|---|
| `ff_brand` | string | "Visit the X Store" line omitted |
| `ff_ean` | string (digits) | enquiry reference line omitted |
| `sku` | string | omitted (Icecat store has no MPN column — generic builds skip it) |
| `stock` | boolean | **defaults to true** (`stock!==false`); set `false` explicitly to show unavailable |
| `ff_crumbs` | string[] | breadcrumb bar omitted |

## Optional — each key = one section, skipped cleanly when absent

| Key | Shape | Section |
|---|---|---|
| `ff_bullets` | string[] | About this item |
| `ff_specs` | `[{group: str, specs: [{name: str, value: str}]}]` | key-specs preview (first group) + Product information accordion |
| `ff_description` | HTML string | Product description |
| `ff_variations` | `{“<axis>”: {selected: str, options: [{label: str}]}}` | variation swatch matrix |
| `ff_aplus` | array of typed modules: `{type:"hero", img, alt, video?}` \| `{type:"banner", img, kicker, heading, text}` \| `{type:"columns", cols:[{img, heading, text}]}` \| `{type:"quote", text, cite}` | From the manufacturer |
| `ff_comparison` | `{title, columns:[{name, thumb, current}], rows:[{label, cells: str[]}]}` | Compare with similar items |
| `ff_box_contents` | string[] | What's in the box |
| `ff_videos` | `[{poster, src, title, byline}]` (src = mp4 URI) | Videos + gallery video thumbs |
| `ff_docs` | `[{label, meta}]` | Guides & documents |
| `ff_related` | `[{brand, title, thumb}]` | Related products rail |
| `ff_compliance` | `[{title, note}]` | certification badges |
| `ff_moq` | `{note: str}` | trade quantity note in buy-box |

## Shape hazards — the ways a present key breaks the page

1. **`ff_specs` must be the grouped shape.** A flat `[{name,value}]` list (no
   `group` wrapper) renders an empty spec section — same contract as the live
   theme (`ff-specs-theme-shape-contract`). This is the #1 historical failure.
2. **Arrays of objects must carry the exact field names above.** `{label:…}`
   where `{name:…}` is expected fails silently (guarded access → blank cell),
   which *looks* like missing data and wastes a debugging session.
3. **`ff_description` is injected as HTML.** Sanitize upstream; never pass
   provider HTML unreviewed. All other strings are escaped by the engine.
4. **`stock` false-y trap:** omitting it means IN STOCK. Only literal `false`
   shows unavailable.
5. **Empty array ≠ absent, but is treated as absent** by the `has()` guard —
   `[]`/`""` skip the section, same as a missing key. Never emit
   `[{}]`-style stubs to "reserve" a section.

## Compliance (UK DMCC/Omnibus — absolute)

No payload may carry star ratings, review counts, reference/was-prices, or
discount language **anywhere, including inside spec values, bullets, and
description text**. `build_prototype.py` scrubs values on emit (`_DMCC_RE`,
tested: 8/8 forbidden strings dropped, 5/5 legitimate kept — incl. "5 star
hotel grade" and "Reviewed by our team" traps); the WordPress import path
scrubs again server-side. Hand-built payloads get no such safety net until
import — scrub them yourself. Prices never appear in payloads at all: the
buy-box is hardcoded to "Price on enquiry".

## Known encoding trap (build tooling, not payload)

Regex patterns written into these files via shell heredocs have twice been
corrupted in transit (`\b` → literal backspace bytes 0x08; `£€` → mojibake) —
the file *looks* correct in an editor and silently fails to match. After any
edit to `_DMCC_RE` or the PHP scrubber, re-run the behavioural test
(must-block/must-keep lists), never trust inspection.
