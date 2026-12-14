#!/usr/bin/env bash
# Throwaway local proof (WordPress Playground + WooCommerce 11.3.0 on SQLite, synthetic products, never the live store).
# old = origin/main plugins, new = this branch. Run with HOME/USERPROFILE/TMP/TEMP/TMPDIR/npm_config_cache under <W> (nothing on C:).
set -euo pipefail
W=${1:?usage: run.sh <empty work dir> <repo root>}; R=${2:?}
mkdir -p "$W/mu" "$W/envision/old" "$W/envision/new"
P=roadmap/phase2/amazon_own/envision-connect/mu-plugins
for f in envision-pricing-bridge.php envision-nl-price.php envision-cart-price-guard.php envision-shipping.php; do
  git -C "$R" show "origin/main:$P/$f" > "$W/envision/old/$f"; cp "$R/$P/$f" "$W/envision/new/$f"
done
Q="$R/qa/envision-connect/draft_pay_wp_proof"
cp "$Q/draftpay-proof.php" "$W/mu/"; cp "$Q/blueprint.json" "$W/"
mkdir -p "$W/zips" && curl -s -o "$W/zips/woocommerce.11.3.0.zip" https://downloads.wordpress.org/plugin/woocommerce.11.3.0.zip
cd "$W" && npm install --no-audit --no-fund @wp-playground/cli@3
echo "start: MSYS_NO_PATHCONV=1 node_modules/.bin/wp-playground-cli server --port=9481 --workers=1 --wp=7.1.5 --blueprint=blueprint.json \\"
echo "       --mount-dir <W>/zips /zips --mount-dir <W>/mu /wordpress/wp-content/mu-plugins --mount-dir <W>/envision /envision"
echo "one proof at a time (single PHP worker); then:  bash $Q/proof.sh http://127.0.0.1:9481 <W>/out"
