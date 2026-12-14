# CRM P2P passport pages (2026-10-04)

Founder order: "Finish the crm dashboard gui based on theme2exsel and the sales/gp/commission figures and the p2p passport
including all its detailed results per passport".

## What exists
- `/passports` (portfolio: KPI band, filters, sortable table) and `/passports/[id]` (every passport section: gate verdict,
  blockers, M01 unit economics + fee provenance, tax route, Chronos-2 / AutoGluon forecasts with horizon table and band chart,
  PSS / RFM / TabFM, prescriptive, Keepa, Media360 receipts, coverage ledger, stages, provenance, raw JSON).
- Home control room: commission band (pool, entitlement, payable now, events; `surface:commissions`) under the sales / GP KPIs,
  and a self-gated passports band (`components/PassportsPanel.tsx`).
- One API route, `GET /api/p2p-passports[?id=]`, reading `app/data/p2p-passports.json`, which
  `scripts/export_p2p_passports_for_crm.py` projects from `reports/p2p_passports/full-2026-10-03/`. Re-run the exporter after any
  passport re-run (`--check` fails when stale; tests/test_export_p2p_passports_for_crm.py guards it).

## Rules baked in
- Visibility key `surface:p2p-passports`, default HIDDEN for normal users: the passports carry supplier identity and cost (PS-05
  founder-only). Whole-surface gate only; partial field redaction was rejected (cost leaks through profit/spend fields).
- Dataset is bound to the workspace it was produced for (`workspace_id`); any other workspace gets 404 not_found. No dev bypass.
- Money never summed across currencies; missing values render as an em dash; as-of chip uses the run's `generated_at_utc`
  (48h threshold, so it reads STALE two days after the run; that is the honest behaviour, re-run the exporter after a new run).
- Honesty panels: strict gate verdict (priority_hold, relaxed by founder ruling 2026-10-03), blocked tax routes, partial passports,
  and the prescriptive/M01 conflict (every passport's prescriptive action is `create_po_packet`, even where M01 says skip/reprice;
  the engine is gated on the RFM snapshot, not profit: flagged as not actionable).
- Raw Chronos-2 p10 units can be negative; shown as stored with a note, plotted clipped at 0.
- INDEX.json `off_mode_source` still said "GPU bridges (RunPod A40)" (label reworded to "hosted bridges" on 2026-10-04); the dataset instead counts per-passport `model_service`
  (10 RunPod 2026-10-03, 14 Railway CPU 2026-10-04).

## Governance touched (all re-pinned deliberately)
Route inventory 29 -> 30 (round6 inventory, round9 baseline + spec + regenerated matrix), `app/page.tsx` content hash,
golden user-visibility addition, visibility counts (surface 7), surface registry (passports.page.1-7, passports.id.page.1-18,
components.PassportsPanel.1, page.90, p2p.passports.run).

## Verified against live data (2026-10-04, read-only on DM CRM `xatuihgeerszhybqlzyn`, workspace e74758de)
- All 24 passports' sell price, cost, currency and market equal the live `app.ranked_product` rows (checked by result_id).
- Ledger (underlying tables; `sales_transactions_projection` is a session-bound view and reads empty outside a bound session):
  40 lines / 33 deals, revenue GBP 150,954.04, GP 23,233.08 (ex VAT 25,145.47), collected 146,851.04, refunded 713.17,
  outstanding 4,103.00, recognised 2026-07-02..2026-09-14.
- Commission runs: Jul pool 2,025.65 (gate met); Aug and Sep pool 0 (expense gate NOT met: Sep collected GP 4,900 vs expenses 9,476).
  The latest run by period is Sep, so the home band reads GBP 0.00; its hint now says "expense gate not met" and the month.
- Docs: GPU wording replaced with CPU / "RunPod A40 pod" across the P2P docs; verbatim founder quotes kept. NOT touched (different
  workload, CPU not verified): infra/runpod/README_CRM_ENGINE_GPU.md, docs/architecture/SUPABASE_RAILWAY_REDIS_DATA_POLICY (RunPod/GPU policy),
  deploy/huggingface-tabfm-space.

## Local browser check 2026-10-05 (founder ran prompts/qa/CRM_DASHBOARD_LIVE_FIGURES_CHECK_2026-10-05.md with claude --chrome)
- Every figure on the control room, /passports and two detail pages matched the live-DB expectations.
- Real finding: "Paid-line event coverage" read CHECK because the one sale refunded in full (2026-08-12, £713.17) had no
  commission event. Correct behaviour (nothing owed); the route now excepts refunded >= revenue. Fixed in 6f0b1aa72.
- Known, not defects: KPI/commission/spine chips read UNKNOWN by registry design; first signed-in load takes 15-20 s
  (sequential ledger paging + edge cold start); Claude in Chrome cannot attach to a cloud session, so browser checks run locally.
