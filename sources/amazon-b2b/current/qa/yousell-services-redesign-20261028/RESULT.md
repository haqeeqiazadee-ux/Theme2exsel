# YouSell Theme2Exsel Services redesign

Agent: codex. Date: 28 October 2026. Task: YS-E5-DESIGN-20261028-01.

Live at https://yousell.online/. Theme2Exsel Services 1.0.0 is active with the existing Theme2Exsel 1.2.5-dev core as its parent. The 25 October segment-editions specification defines editions as child themes; there was no previously implemented services child theme in the inspected source. This implementation extends the existing YouSell E5 service content and fulfilment integration.

## Delivered

- New teal/amber service header, wordmark, mobile menu, footer and page templates.
- Bright homepage led by the free profit passport and a clearly labelled illustrative report.
- Six service landing pages and 15 package descriptions updated, retaining prices.
- Explicit automatic/manual delivery labels. Only passports and supported-category research briefs are automatic. Manual packages retain their original turnaround.
- Published category limits and the free-passport daily allowance. Paid packages remain opening soon.
- Same-origin display font, with the previous Google Fonts enqueue removed.
- Scope, deliverables and prerequisite metadata on service products.

## Evidence

- Four focused regression tests pass, including all six manual-report lanes and supported-category fallback copy.
- PHP lint passes for 11 child-theme files and the E5 plugin.
- Live WordPress read-back: 15/15 packages have `_ys_on_sale=no` and `is_purchasable=false`; no unresolved product placeholders. Ten existing key pages remain published with nonempty content.
- Mobile homepage, mobile menu, services/pricing page and passport package inspected in-browser. No horizontal overflow observed. Desktop homepage inspected at 1440px; exactly one H1.
- Final stylesheet hash on the server matches local source.
- `deployment.json` records theme hashes and server backup directory `ys_services_20261028T113924Z`. `live-checks.json` records the read-back. `home-desktop.png` shows the finished live page.

## Limits and recovery

- Browser security blocked the attempted free-passport navigation during QA. No form submission or report/email end-to-end retest is claimed. Existing fulfilment code was not changed.
- No payment gateways, worker settings, orders, credentials or legal clauses were changed. The CRM password rotation raised in the supplied handover remains outstanding and was not part of this redesign.
- WP-CLI database export was unavailable (exit 255, no diagnostic output); deployment instead used a server-side presentation archive plus a scoped authored-content snapshot before applying. The first failed attempt retained the original active theme and changed no page content.
- The previous Reliable theme remains installed. A theme switch can restore its shell; restoring content requires the saved `content-before.json`. Do not restore an old full database over new orders.
- The services child is newly implemented from the latest E5 specification. This is not an EDMC implementation or a renewed certification of the shared core.
- The checkout and free-passport form should receive a separate end-to-end acceptance test when card payments and the reported credential rotation are complete.

Git branch and unrelated working-tree edits were preserved. Source baselines for the five existing edited files were captured before changes in the local temporary task backup; the change-log baseline commit is a detached Git object only and does not move a branch.
