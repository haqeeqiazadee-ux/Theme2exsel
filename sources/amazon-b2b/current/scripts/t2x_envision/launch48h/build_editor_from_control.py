"""Google Ads Editor CSV from the engine's google_control tab (founder list 2026-11-26 12:02). Offline after one sheet read.
Only include=TRUE rows get ad groups; all PAUSED; the hourly Google Ads Script takes over product on/off and CPC after import.
Usage: python build_editor_from_control.py <out.csv>  -> one receipt line.
Repository copy (2026-11-28): imports and config are relative to this file; the control sheet ID comes from
dynamic/dyn_config.local.json (git-ignored), never from source."""
import csv, sys  # noqa: E401
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "dynamic"))
import ads_engine  # noqa: E402  (adds scripts/t2x_envision and scripts/cloud to sys.path itself)

OUT = Path(sys.argv[1])
cfg = ads_engine.load_cfg()
if not cfg.get("spreadsheet_id"):
    raise SystemExit("spreadsheet_id missing: set it in dynamic/dyn_config.local.json")
ads_engine.moq_sync.moq_load_env()
vals = ads_engine.sheets().spreadsheets().values().get(spreadsheetId=cfg["spreadsheet_id"], range="google_control").execute()["values"]
rows_in = [dict(zip(vals[0], r + [""] * (len(vals[0]) - len(r)))) for r in vals[1:]]
NAMES = {"G1": "G1 Trade IT & print", "G2": "G2 Wholesale beauty & fragrance"}
BUDGET = {"G1 Trade IT & print": 24, "G2 Wholesale beauty & fragrance": 15}
NEG = ["near me", "jobs", "job", "salary", "review", "reviews", "vs", "how to", "manual", "driver", "download", "free",
       "sample", "samples", "tester", "dupe", "refill", "second hand", "used", "refurbished", "ebay", "argos", "currys",
       "boots", "superdrug", "nhs", "course", "apprenticeship", "black friday deal", "voucher", "discount code"]
H = (["Campaign", "Campaign Type", "Networks", "Budget", "Budget type", "Bid Strategy Type", "Languages", "Location",
      "Start Date", "End Date", "Campaign Status", "Ad Group", "Max CPC", "Ad Group Status", "Keyword", "Criterion Type",
      "Final URL", "Path 1", "Path 2"] + [f"Headline {i}" for i in range(1, 16)] + [f"Description {i}" for i in range(1, 5)] + ["Status"])
out = []
def add(**kw): out.append({h: kw.get(h.replace(" ", "_"), "") for h in H})
for camp, b in BUDGET.items():
    add(Campaign=camp, Campaign_Type="Search", Networks="Google search", Budget=b, Budget_type="Daily",
        Bid_Strategy_Type="Manual CPC", Languages="en", Location="United Kingdom", Start_Date="2026-11-26",
        End_Date="2026-11-28", Campaign_Status="Paused")
    for n in NEG:
        add(Campaign=camp, Keyword=n, Criterion_Type="Campaign Negative Phrase")
n = 0
for r in rows_in:
    if r.get("include") != "TRUE" or r.get("campaign") not in NAMES:
        continue
    camp, ag, url = NAMES[r["campaign"]], r["ad_group"], r["final_url"]
    add(Campaign=camp, Ad_Group=ag, Max_CPC=r["max_cpc"], Ad_Group_Status="Paused")
    for k in filter(None, r["keywords"].split("|")):
        t = "Exact" if k.startswith("[") else ("Phrase" if k.startswith('"') else "Broad")
        add(Campaign=camp, Ad_Group=ag, Keyword=k.strip('[]"'), Criterion_Type=t, Final_URL=url, Status="Paused")
    heads, descs = r["headlines"].split("|")[:15], r["descriptions"].split("|")[:4]
    ad = {f"Headline_{i + 1}": h for i, h in enumerate(heads)}
    ad.update({f"Description_{i + 1}": d for i, d in enumerate(descs)})
    add(Campaign=camp, Ad_Group=ag, Final_URL=url, Path_1="trade", Path_2="it" if r["campaign"] == "G1" else "beauty", Status="Paused", **ad)
    n += 1
# The brand campaign is already published and managed by google_ads_script.js, so builders must never emit it.
bad = [(k, v) for r in out for k, v in r.items() if (k.startswith("Headline") and len(v) > 30) or (k.startswith("Description") and len(v) > 90)]
if bad:
    raise SystemExit(f"length check failed: {bad[:3]}")
with OUT.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=H)
    w.writeheader()
    w.writerows(out)
print(f"adgroups={n} rows={len(out)} all_paused=yes out={OUT}")
