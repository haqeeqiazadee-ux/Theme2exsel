#!/usr/bin/env bash
# B14 enquiry-record tests: php -l on the touched PHP, the PHP stub harness, the node link/form test.
# No WordPress, database, mail or network. One command, from the repo root (Git Bash on Windows works):
#   bash roadmap/phase2/amazon_own/envision-connect/tests/run.sh
# PHP: $PHP if set, else php on PATH, else the winget PHP 8.3. mbstring is loaded from the PHP's own ext folder.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
PHP="${PHP:-}"
if [ -z "$PHP" ]; then
  if command -v php >/dev/null 2>&1; then PHP="$(command -v php)"; else
    PHP="$(ls -d /c/Users/*/AppData/Local/Microsoft/WinGet/Packages/PHP.PHP.8.3_*/php.exe 2>/dev/null | head -1)"
  fi
fi
[ -n "$PHP" ] || { echo "php not found (set PHP=/path/to/php)"; exit 2; }
PHPX=(-d "extension_dir=$(dirname "$PHP")/ext")
"$PHP" -m | grep -qi '^mbstring$' || PHPX+=(-d extension=mbstring)
for f in "$ROOT/mu-plugins/envision-enquiries.php" "$ROOT/mu-plugins/envision-enquiry-record.php" "$HERE/wp_stubs.php" "$HERE/enquiry_record_test.php" "$ROOT/mu-plugins/envision-vat-invoice.php" "$HERE/vat_invoice_test.php"; do
  "$PHP" -l "$f"
done
"$PHP" "${PHPX[@]}" "$HERE/enquiry_record_test.php"
"$PHP" "${PHPX[@]}" "$HERE/vat_invoice_test.php"
node --check "$ROOT/mu-plugins/envision-enquiries.js"
node "$HERE/enquiry_attr_test.js"
