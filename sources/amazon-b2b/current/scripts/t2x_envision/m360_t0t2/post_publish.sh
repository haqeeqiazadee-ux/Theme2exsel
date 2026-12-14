#!/usr/bin/env bash
# Post-publish steps for one T0-T2 batch (needs <batch>/brand_domains.json). Usage: post_publish.sh <batch folder>
set -uo pipefail
B="$1"; T=C:/q/wt-m360b1/reports/envision_bestseller_b2b/20261124_t0t2_b1/ops; PY=C:/Users/PC/.browser-use-env/Scripts/python.exe
mkdir -p "$B/internal_360"
python -X utf8 C:/q/m360_t0t2/strip_builtin.py "$B" || exit 1
for e in $(python -X utf8 -c "import json;print(' '.join(p['ean'] for p in json.load(open('$B/batch.json',encoding='utf-8'))['products']))"); do
  (cd C:/q/wt-m360b1 && timeout 300 C:/Python314/python.exe -X utf8 scripts/oneshot/media360_internal.py --id $e --kind ean --json --out "$B/internal_360/$e.json" > /dev/null 2> "$B/internal_360/$e.err") || { echo "ABORT internal_360 $e"; exit 1; }
done
(cd C:/q/wt-m360b1/roadmap/phase2/amazon_own/prototype/publish && C:/Python314/python.exe -X utf8 build_m360_sections.py --batch "$B" --internal "$B/internal_360" --live "$B/_no_live" --structure C:/q/wt-m360b1/reports/envision_bestseller_b2b/20261107_m360_build/inputs/build_structure.py --out "$B/m360_data" > "$B/m360_build.log" 2>&1) || { echo "ABORT m360 sections"; exit 1; }
C:/Python314/python.exe -X utf8 $T/gapfill/build_gapfill.py --batch "$B" | tail -1 || exit 1
$PY -X utf8 $T/run_workers.py dry --batch "$B" 2>&1 | tail -1 | cut -c1-200
$PY -X utf8 $T/run_workers.py live --batch "$B" 2>&1 | tail -1 | cut -c1-120 || exit 1
$PY -X utf8 $T/run_docs.py dry --batch "$B" > /dev/null 2>&1 || { echo "ABORT docs dry"; exit 1; }
$PY -X utf8 $T/run_docs.py live --batch "$B" 2>&1 | tail -1 | cut -c1-200 || { echo "ABORT docs live"; exit 1; }
IDS=$(python -X utf8 -c "
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[2])
from batch_runs import latest_live_receipts
_, rows = latest_live_receipts(Path(sys.argv[1]))
ids = ','.join(str(r['post_id']) for r in rows)
if not ids:
    raise SystemExit('ABORT: newest live run yields no ids')
print(ids)" "$B" "$(dirname "${BASH_SOURCE[0]}")")
if [ $? -ne 0 ] || [ -z "$IDS" ]; then
  echo "ABORT post-publish receipt ids"
  exit 1
fi
(cd C:/q/m360_t0t2 && $PY -X utf8 C:/q/envision-hourly-stock/via_uk.py clear_legacy_prices.py "$B" --execute 2>&1 | tail -1)
$PY -X utf8 $T/audit.py "$IDS" "$B/ops/audit_after.json"
python -X utf8 -c "
import json
for r in json.load(open('$B/ops/audit_after.json',encoding='utf-8')):
    m=r['meta']; n=lambda k: len(m.get(k) or [])
    print(r['id'], r['status'], 'price', repr(r['price']), 'specs',n('ff_specs'),'reasons',n('ff_reasons'),'faq',n('ff_faq'),'docs',n('ff_documents'),'box',n('ff_box_contents'),'m360',n('ff_m360'),'staff',n('_t2x_m360_staff'),'gallery',r['gallery'],'weight',repr(r['weight']))
"
# Hold flow (controller 2026-11-30): with M360_PREGATE=1 the pages are still PRIVATE. The guest scan waits until they are
# released and the gate runs in "pre" mode, leaving its report for release_passed.py (see gate_batch.sh)
if [ -n "${M360_PREGATE:-}" ]; then
  bash C:/q/m360_t0t2/gate_batch.sh "$B" "$IDS" pre
  exit $?
fi
(cd C:/q/m360_t0t2 && $PY -X utf8 C:/q/envision-hourly-stock/via_uk.py guest_scan.py "$B" 2>&1 | tail -1)
bash C:/q/m360_t0t2/gate_batch.sh "$B" "$IDS" full
