#!/usr/bin/env bash
# Page gate for one batch's pages (2026-11-27): catalogue data integrity + Product page structure v2.
# Rules: C:/q/page-qa/QA_CHECKLIST.md. SESSION_PROTOCOL.md v1.0 s4 step 4 (TOOL_CHANGE acked by the certifier 2026-11-27, with
# its amendment): drop the old report first so a gate that cannot run never leaves a stale verdict behind.
#   full: verdicts append to C:/q/page-qa/VERDICTS.csv; FAIL -> every failing page set private, exit 1; ERROR -> nothing
#         hidden, exit 1.
#   pre (hold flow, controller 2026-11-30): the pages are still PRIVATE, so D01 fails by design. Verdicts go to
#         VERDICTS_pregate.csv (the certifier's ledger only sees real release gates); FAIL leaves the report for
#         release_passed.py and exits 0; ERROR exits 1.
# Usage: gate_batch.sh <batch folder> <post ids, comma-separated> [full|pre]
set -uo pipefail
B="$1"; IDS="$2"; MODE="${3:-full}"; PY=C:/Users/PC/.browser-use-env/Scripts/python.exe
case "$MODE" in full) CSV=C:/q/page-qa/VERDICTS.csv ;; pre) CSV=C:/q/page-qa/VERDICTS_pregate.csv ;;
  *) echo "gate_batch.sh: mode must be full or pre"; exit 2 ;; esac
[ -n "$IDS" ] || { echo "gate_batch.sh: no page ids"; exit 2; }
rm -f "$B/ops/page_gate.json"
PAGE_GATE_PUBLISH_DIR=C:/Users/PC/Projects/amazon-dropship-scoring/roadmap/phase2/amazon_own/prototype/publish PAGE_GATE_UPI_DIR=S:/q/m360-builder/scripts/upi   python -X utf8 S:/q/catfix2/gate/page_gate.py --ids "$IDS" --out "$B/ops/page_gate.json"   --verdicts-csv "$CSV" --icecat-dir C:/q/m360_t0t2/icecat_raw --upi | tail -1
rc=${PIPESTATUS[0]}
if [ "$rc" = 1 ] && [ "$MODE" = pre ]; then
  echo "PRE-GATE done for $B: report left for release_passed.py"; exit 0
elif [ "$rc" = 1 ]; then
  (cd C:/q/m360_t0t2 && $PY -X utf8 C:/q/envision-hourly-stock/via_uk.py hide_failed.py "$B" | tail -1)
  echo "PAGE GATE FAILED for $B: failing pages set private, see $B/ops/page_gate.json"; exit 1
elif [ "$rc" != 0 ]; then
  echo "PAGE GATE ERROR for $B: nothing hidden, re-run the gate"; exit 1
fi
