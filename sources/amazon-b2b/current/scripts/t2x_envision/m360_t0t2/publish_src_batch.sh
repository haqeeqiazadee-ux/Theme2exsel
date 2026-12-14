#!/usr/bin/env bash
# One T3 source batch onto envision-connect.com. Hold flow (controller 2026-11-30): no page is public before the page gate.
#   dry -> legacy SKU hold -> dry -> live --hold (new pages created PRIVATE) -> UPI link check -> post_publish with the
#   pre-gate on the private pages -> release_passed (gate PASS, or a FAIL on D01 "not publish" alone) -> full gate on the
#   released pages (FAIL -> private again) -> guest scan -> tier pricing.
# New pages the UPI has not linked yet stop the batch at AWAITING_UPI_LINK (exit 3, pages stay private, filed for the UPI
# lead). Re-run with "resume" once they are registered: it starts at the link check and never creates again.
# Usage: publish_src_batch.sh <batch number> [resume]
b=$1; STAGE=${2:-all}; PY=C:/Users/PC/.browser-use-env/Scripts/python.exe; B=C:/q/wt-m360b1/reports/envision_bestseller_b2b/20261126_t3_b$b
OPS=C:/q/m360_t0t2
[ -d "$B" ] || { echo "b$b: no batch folder $B"; exit 1; }
if [ "$STAGE" != resume ]; then
  cd C:/q/wt-m360b1/roadmap/phase2/amazon_own/prototype || exit 1
  timeout 1200 $PY -X utf8 publish/publish_envision_batch.py dry $B > $OPS/b${b}_dry.log 2>&1; echo "b$b dry $?"
  grep -q '"errors": \[\]' $OPS/b${b}_dry.log || { echo "b$b dry errors"; grep -o '"errors": \[[^]]*' $OPS/b${b}_dry.log | cut -c1-600; exit 1; }
  # 2026-11-30 controller: before any create, hold legacy SKU collisions (a legacy page whose SKU is this product's MPN with a
  # different GTIN, or an EAN-less legacy page matched by SKU that looks like another product); then dry-run again without them
  H=$(C:/Python314/python.exe -X utf8 $OPS/legacy_sku_hold.py $B) || { echo "b$b legacy SKU check failed: $H"; exit 1; }; echo "b$b $H"
  if ! echo "$H" | grep -q '"held": \[\]'; then
    timeout 1200 $PY -X utf8 publish/publish_envision_batch.py dry $B > $OPS/b${b}_dry.log 2>&1; echo "b$b dry after hold $?"
    grep -q '"errors": \[\]' $OPS/b${b}_dry.log || { echo "b$b dry errors after hold"; exit 1; }
  fi
  timeout 2400 $PY -X utf8 publish/publish_envision_batch.py live $B --hold > $OPS/b${b}_live.log 2>&1; rc=$?
  echo "b$b live (held private) $rc"; tail -1 $OPS/b${b}_live.log | cut -c1-200
  [ "$rc" = 0 ] || { echo "b$b live errors: created pages stay private; fix, then: publish_src_batch.sh $b resume"; exit 1; }
fi
cd $OPS || exit 1
L=$($PY -X utf8 upi_link_check.py $B); rc=$?; echo "b$b $L"
if [ "$rc" = 3 ]; then echo "b$b AWAITING_UPI_LINK: pages stay private; after the UPI lead registers them run: publish_src_batch.sh $b resume"; exit 3; fi
[ "$rc" = 0 ] || { echo "b$b UPI link check failed ($rc): pages stay private"; exit 1; }
M360_PREGATE=1 bash post_publish.sh $B > $OPS/b${b}_post.log 2>&1; rc=$?; echo "b$b post + pre-gate $rc"; tail -2 $OPS/b${b}_post.log | cut -c1-300
[ "$rc" = 0 ] || { echo "b$b post_publish or pre-gate stopped: pages stay private"; exit 1; }
PLAN=$B/ops/release_plan_$(date -u +%Y%m%dT%H%M%SZ)_$$.json
# a resume run only UPDATES the pages the hold run created, so it must release the pages it updated (R43, 3 Dec 2026)
RFLAGS=""; [ "$STAGE" = resume ] && RFLAGS="--include-updated"
R=$($PY -X utf8 C:/q/envision-hourly-stock/via_uk.py release_passed.py $B --plan $PLAN --allow D01 $RFLAGS 2>>$OPS/b${b}_release.err); rrc=$?
echo "b$b release $rrc $(echo "$R" | tail -1)"
# the full gate runs on every page this release run planned to publish (written before any PUT), whatever release
# returned: a page published just before a crash is gated too (Codex hold r1 P1, r2 P1/P2). No plan = nothing touched.
[ -f "$PLAN" ] || { echo "b$b release made no plan ($rrc): nothing published, pages stay private"; exit 1; }
IDS=$(python -X utf8 -c "
import json
print(','.join(str(i) for i in json.load(open(r'$PLAN',encoding='utf-8'))['candidates']))")
if [ -n "$IDS" ]; then
  bash $OPS/gate_batch.sh "$B" "$IDS" full; rc=$?; echo "b$b full gate $rc"
  [ "$rc" = 0 ] && [ "$rrc" = 0 ] || exit 1
  G=$(cd $OPS && $PY -X utf8 C:/q/envision-hourly-stock/via_uk.py guest_scan.py "$B" 2>&1); grc=$?; echo "b$b guest scan $grc $(echo "$G" | tail -1 | cut -c1-200)"
  [ "$grc" = 0 ] || exit 1
else
  echo "b$b nothing released (release $rrc)"; exit 1
fi
cd C:/q/envision-tier-pricing && C:/Python314/python.exe -X utf8 lanes.py | tail -1 | cut -c1-200 && C:/Python314/python.exe -X utf8 assign_scopes.py | tail -1 | cut -c1-200
