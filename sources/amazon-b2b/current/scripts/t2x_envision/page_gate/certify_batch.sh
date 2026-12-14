#!/usr/bin/env bash
# Certifier re-gate of one builder batch: gate (one process) -> certificate + VERDICTS.csv -> GATE_RESULT/CERTIFIED lines in COMMS_LOG.md.
# Usage: certify_batch.sh <batch number>   e.g. 54
set -uo pipefail
case "${1:-}" in ""|*[!0-9]*) echo "usage: certify_batch.sh <batch number>"; exit 2;; esac
N=$1; B=C:/q/wt-m360b1/reports/envision_bestseller_b2b/20261126_t3_b$N; OUT=C:/q/page-qa/gate_b$N.json
rm -f "$OUT"   # never read a previous run's report
# DEFECTS.csv must already have the UPI M10 layout (widened once by migrate_csv_headers.py), checked before anything changes
python -X utf8 -c "import sys; sys.path.insert(0, 'C:/q/page-qa'); import sweep; e = sweep.defects_layout_error(); print(e or ''); sys.exit(1 if e else 0)" || { echo "LAYOUT ERROR: nothing gated"; exit 2; }
# run_gate_locked.py: the certificate and VERDICTS.csv change only after a validated result, under the shared lock.
# Same identity inputs as the hourly sweep (PR 517) and the listing's UPI product_key (UPI M10).
PAGE_GATE_UPI_DIR=S:/q/m360-builder/scripts/upi python -X utf8 C:/q/page-qa/run_gate_locked.py --batch "$B" --out "$OUT"   --upi --icecat-dir C:/q/m360_t0t2/icecat_raw --product-keys | tail -1
rc=${PIPESTATUS[0]}
case "$rc" in 0|1) ;; *) echo "GATE ERROR rc=$rc: nothing logged or certified"; exit 2;; esac
[ -f "$OUT" ] || { echo "NO REPORT rc=$rc"; exit 2; }
PYTHONIOENCODING=utf-8 python - "$OUT" "$N" "$rc" <<'PY'
import json,sys,collections,datetime as dt
r=json.load(open(sys.argv[1],encoding='utf-8')); n=sys.argv[2]; P=r['products']
now=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%d %H:%M')
ok=[p for p in P if p['verdict']=='PASS']; bad=[p for p in P if p['verdict']=='FAIL']
w=collections.Counter(x['check'] for p in P for x in p['warns'])
lines=[f"- {now} GATE_RESULT (certifier -> builder): b{n} ({len(P)} pages), independent re-gate: {len(ok)} PASS, {len(bad)} FAIL, "
       f"{sum(w.values())} warnings ({', '.join(f'{v} {k}' for k,v in w.most_common())}). Report {sys.argv[1]}."]
for p in bad:
    rules=' '.join(sorted({f['check'] for f in p['fails']}))
    if 'D01' in rules.split():
        # already not public: a hide-DEFECT here could later re-hide the page after the builder fixes it (seen on 27 Nov)
        lines.append(f"- {now} NOTE (certifier -> builder): store {p['id']} EAN {p.get('gtin') or '-'} is not public; gate FAIL {rules}: "
                     + '; '.join(f['msg'] for f in p['fails'])[:300] + f". No hide action needed; certificate certified:false. Report {sys.argv[1]}")
        continue
    lines.append(f"- {now} DEFECT (certifier -> builder): store {p['id']} EAN {p.get('gtin') or '-'} FAIL {rules}: "
                 + '; '.join(f['msg'] for f in p['fails'])[:300] + f". Severity FAIL. Deadline: private within 15 min if live (s6). Certificate set certified:false. Report {sys.argv[1]}")
import csv
with open('C:/q/page-qa/DEFECTS.csv','a',encoding='utf-8',newline='') as fh:
    cw=csv.writer(fh)
    for p in bad:
        rules=' '.join(sorted({f['check'] for f in p['fails']}))
        private='D01' in rules.split()
        cw.writerow([p["id"],p.get('gtin') or '',f'envision_bestseller_b2b/20261126_t3_b{n}',rules,
                    '; '.join(f['msg'] for f in p['fails'])[:300],'info' if private else 'high',
                    f'not public ({now})' if private else f'open ({now})', p.get('product_key') or ''])
if ok: lines.append(f"- {now} CERTIFIED (certifier -> builder): b{n}, {len(ok)} pages certified:true in certified_pages.json.")
open('C:/q/page-qa/COMMS_LOG.md','a',encoding='utf-8').write('\n'.join(lines)+'\n')
print(json.dumps({"batch":n,"pass":len(ok),"fail":[(p['id'],sorted({f['check'] for f in p['fails']})) for p in bad],"warns":dict(w)}))
PY
