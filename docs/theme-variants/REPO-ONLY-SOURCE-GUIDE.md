# Repo-only source guide

Prepared for the Claude Console execution prompt in `START-CLAUDE.md`. Every path below is relative to this repository. No external repository, Windows directory or live service is required to read these files.

## The reference to use

`references/envision-connect/theme2exsel/` contains 176 files copied as raw Git blobs from source commit `870203585c704a6f8f2f3c59d0ff311a0163723e`, theme subtree `801be6ec847bfbdae8d0272d49c3fb261ff90a9d`. The version header is `1.2.5-dev`.

P1's section 4 reports this source as production-matched on 2026-12-02. That statement is historical evidence from the brief. Preparing this packet did not perform a new production-server hash audit, and the snapshot alone does not include production database contents, live plugin configuration or every production mu-plugin.

`references/envision-connect/PROVENANCE.json` and `references/envision-connect/THEME-FILE-HASHES.json` record exact bytes, SHA-256, original Git blob IDs and file modes. Keep the reference immutable. Python raw-blob copying avoided Windows archive/text-conversion changes. The `.gitattributes` in its parent folder preserves those bytes when staged.

### Design tokens verified in this reference

| Element | Existing value |
|---|---|
| Display typography | Locally bundled Mulish, including weights 400 and 800 |
| Body typography | Actual system stack: system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif |
| Main ink/header belt | `#0F172A`; secondary dark `#1E293B` |
| Teal links | `#087A78`; hover `#065F5D` |
| Amber CTA | `#F4B942`; hover `#E9AB2E`; dark text |
| Surfaces | White; secondary `#F8FAFB`; tint `#E7F4F3` |
| Spacing | 4, 8, 12, 16, 24, 32, 48 px token rhythm |
| Radius/touch | 12 px main radius, 8 px small radius, 44 px tap token |

The CSS and components are authoritative; the table is a quick orientation, not a new design specification. Theme strings and product-content translation are separate systems. Source fonts do not by themselves prove Urdu glyph coverage.

## Other available source code

| Repository-local path | What it supplies | Caution |
|---|---|---|
| `plugin/theme2exsel-core/` | Existing companion plugin, reusable platform/SEO/commerce capabilities | Audit compatibility with the pinned 1.2.5 parent before use |
| `child/`, `build/`, `docs/`, `licensing/`, `theme-overrides/` | Existing suite patterns, packaging and licence references | Read-only; do not assume a build path matches the chosen parent |
| `sources/amazon-b2b/current/roadmap/phase2/amazon_own/theme2exsel/` | Broader copied source and tests | Header declares 2.0.0; P1 says the rewrite is held; not the baseline |
| `sources/amazon-b2b/current/roadmap/phase2/amazon_own/envision-connect/` | Site integration/mu-plugin examples | Source presence does not prove runtime, approvals or deploy state |
| `sources/amazon-b2b/current/roadmap/phase2/amazon_own/envisionconnect-shop/` | Other store variation patterns | Not a ninth variation requested by this task |
| `sources/amazon-b2b/current/roadmap/phase2/amazon_own/exsel-payment-bridge/` | Payment bridge source | Never activate payment providers from this task |
| `sources/amazon-b2b/current/roadmap/phase2/amazon_own/` | Theme, print-on-demand, policy and integration helpers | Reuse contracts, not hardcoded store/market assumptions |
| `sources/amazon-b2b/current/integrations/yousell/` | Services theme and integration patterns | Not proof of P4's current production services/approval state |
| `sources/amazon-b2b/current/scripts/t2x_envision/` | Pricing/MOQ/UPI and guarded deployment examples | Do not execute live_ops, pricing apply or production jobs |
| `sources/amazon-b2b/current/tests/t2x_envision/` | Existing tests/fixtures | Select applicable tests; distinguish local fixtures from live proof |
| `sources/amazon-b2b/current/research/localisation/` | Localisation examples and evidence | Respect per-project public-language gates |
| `sources/amazon-b2b/current/research/merchandising/` | Edition and merchandising research | Research/proposals are not approved scope |
| `sources/yousell-admin/current/services/envision-assistant/` | Assistant contract, guards, tests and service examples | No provider key or deployed backend is supplied |
| `sources/README.md`, `sources/ARCHIVE-INVENTORY.tsv`, `sources/VERIFICATION.json` | Collection scope, archive recovery and earlier hash checks | Avoid loading large history bundles unnecessarily |

The eight briefs were read from Theme2exsel commit `369062e6f61c637ba37737d7e7e52a37c4742fce`. At execution, record the actual checkout commit and any brief changes; do not silently overwrite them with this packet's older assumptions.

## Translating inaccessible references

- A path such as `C:\...`, `E:\...` or `S:\...` inside a brief is a provenance pointer, not a reachable file. Search the copied paths in this repo for the named artifact. If absent, record it as unavailable.
- A service described as live in a dated brief is a reported dependency, not a connection you can verify here.
- Reuse actual modules when source and a compatible contract are available. Otherwise implement the theme-facing boundary, label any proposed contract, keep it disabled and document the required backend owner/configuration.
- Do not invent a replacement identity registry, source licence, payment approval, US tax/fee model or production endpoint to fill a gap.
- Governance modules may require private administration or documentation only. “Support all modules” does not mean exposing the second brain, supplier feeds or internal control-room details to customers.

## What this packet authorises

It supplies a source and design baseline for building candidates in `theme-family/`. It does not authorise production access, backend operation, live-data publication, cross-business portfolio approval, marketing or payment activation. The individual project briefs retain their business gates. The standalone prompt validator is included at `scripts/oneshot/validate_prompt_contract.py`; it checks prompt structure, not implementation correctness.
