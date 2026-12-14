#!/usr/bin/env bash
# One proof pass against a running throwaway Playground (run.sh): setup, both pay paths for the draft exploit and the legitimate cases on
# both plugin sets, the in-process EU/NL checks, then summarise.py writes the receipt. Re-running with the same out dir resumes: setup and
# cases already recorded are kept. usage: proof.sh <base url> <out dir>
set -euo pipefail
B=${1:?}; O=${2:?}; Q=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$O"
[ -s "$O/setup.json" ] || curl -s -m 900 "$B/?dp=setup" > "$O/setup.json"
touch "$O/cases.jsonl"
for SET in old new; do
  for c in exploit_storeapi exploit_orderpay exploit_orderpay_nonce gb nl gb_coupon retry_storeapi retry_orderpay admin_storeapi admin_orderpay classic_gb classic_nl classic_nl_no_nl_price classic_gb_cart_fault; do
    grep -q "\"set\":\"$SET\",\"case\":\"$c\"" "$O/cases.jsonl" || bash "$Q/pay.sh" "$B" "$SET" "$c" >> "$O/cases.jsonl"
  done
  [ -s "$O/unit_$SET.json" ] || curl -s -m 900 "$B/?dp=unit&set=$SET" > "$O/unit_$SET.json"
done
python "$Q/summarise.py" "$O"
