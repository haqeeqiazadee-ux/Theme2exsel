"""WP-O Lane-0: BEHAVIOURAL must-block / must-keep suite for the render-time
spec compliance gate (`ffo_spec_row_blocked`, wpo-001).

Why this exists
---------------
PAYLOAD_CONTRACT.md records that regex patterns written into these files have
TWICE been corrupted in transit (`\\b` -> literal 0x08, `£€` -> mojibake) while
still *looking* correct in an editor. Inspection therefore proves nothing. This
harness extracts the bytes between the `wpo-001:GATE-BEGIN/END` sentinels in
single-product.php, ships them to the dev clone, and executes them on the same
PHP runtime that serves the storefront, against fixed must-block/must-keep
lists.

MUST-BLOCK strings are drawn from REAL dev-clone `ff_specs` values.
MUST-KEEP strings include the PAYLOAD_CONTRACT traps ("5 star hotel grade",
"Reviewed by our team") plus legitimate specs that a naive scrubber would eat
(a thousands-separated number in parentheses; a spec name containing the
substring "asin" inside "Casing").

Dev clone only: every remote path goes through DevSSH's dev-docroot guard.
The temp harness is removed in a finally block whether or not the run passes.

Usage:  python spec_gate_test.py            # exits non-zero on any failure
"""
from __future__ import annotations

import json
import pathlib
import posixpath
import shlex
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from devssh import DevSSH  # noqa: E402

REPO = pathlib.Path(__file__).resolve().parents[4]
TEMPLATE = REPO / "roadmap/phase2/amazon_own/single-product.php"
BEGIN = "/* wpo-001:GATE-BEGIN"
END = "/* wpo-001:GATE-END */"
REMOTE_REL = "wp-content/themes/electro-child/.wpo-spec-gate-test.php"

# (name, value, expected_blocked)
CASES: list[tuple[str, str, bool]] = [
    # ---- MUST BLOCK: measured verbatim from dev-clone ff_specs -------------
    ("Customer Reviews", "4.5    4.5 out of 5 stars         (82,089)           4.5 out of 5 stars", True),
    ("Customer Reviews", "4.7    4.7 out of 5 stars         (24,242)           4.7 out of 5 stars", True),
    ("Best Sellers Rank", "5 in Computers & Accessories (See Top 100 in Computers & Accessories) 1 in Inkjet Printer Ink Cartridges", True),
    ("ASIN", "B08T1HR5CS", True),
    ("Amazon Best Sellers Rank", "398 in Computers & Accessories", True),
    # ---- MUST BLOCK: synthesised variants of the same prohibitions ---------
    ("Rating", "4.2 out of 5 stars", True),
    ("Feedback", "★★★☆☆", True),
    ("Score", "4.8/5 stars", True),
    ("Price note", "Was £19.99", True),
    ("Offer", "RRP €24.00", True),
    ("Promotion", "25% off this week", True),
    ("Reviews", "Reviews: 412", True),
    ("Star rating", "n/a", True),
    ("Popularity", "Best Seller Rank 12", True),
    ("Buyer sentiment", "3.9 out of 5 stars (1,204)", True),
    # ---- MUST KEEP: PAYLOAD_CONTRACT traps --------------------------------
    ("Finish", "5 star hotel grade cotton", False),
    ("Editorial", "Reviewed by our team", False),
    # ---- MUST KEEP: legitimate specs a naive scrubber would eat -----------
    ("Casing", "Aluminium", False),
    ("Paper capacity", "Input tray (1,000 sheets)", False),
    ("Print volume", "Up to 30,000 pages (1,500 per month)", False),
    ("Brand", "Amazon Basics", False),
    ("Certificates", "CE, UKCA, RoHS", False),
    ("Product Warranty", "2 year manufacturer warranty", False),
    ("Item Weight", "5 stars pattern free", False),
    ("Resolution", "4800 x 1200 dpi", False),
    ("Bundle", "Save space with the compact tray", False),
    ("Dimensions", "5 x 5 x 5 cm", False),
]


def extract_gate(src: str) -> str:
    i = src.index(BEGIN)
    j = src.index(END, i)
    return src[i : j + len(END)]


def build_harness(gate_php: str) -> str:
    cases_json = json.dumps([[n, v, b] for n, v, b in CASES], ensure_ascii=False)
    # The gate body is embedded verbatim; the shims cover the only WP function
    # the extracted block can reach (none today, but ffo_filter_spec_html's
    # dependency is documented here so a future extraction stays runnable).
    return (
        "<?php\n"
        "if ( ! function_exists( 'wp_strip_all_tags' ) ) { function wp_strip_all_tags( $s ) { return strip_tags( (string) $s ); } }\n"
        f"{gate_php}\n"
        f"$cases = json_decode(<<<'WPOJSON'\n{cases_json}\nWPOJSON\n, true);\n"
        "$fails = array(); $pass = 0;\n"
        "foreach ( $cases as $c ) {\n"
        "    list( $name, $value, $want ) = $c;\n"
        "    $got = ffo_spec_row_blocked( $name, $value ) ? true : false;\n"
        "    if ( $got === (bool) $want ) { $pass++; }\n"
        "    else { $fails[] = array( 'name' => $name, 'value' => mb_substr( $value, 0, 80 ), 'want_blocked' => (bool) $want, 'got_blocked' => $got ); }\n"
        "}\n"
        "echo json_encode( array( 'total' => count( $cases ), 'pass' => $pass, 'fail' => count( $fails ), 'failures' => $fails ), JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT );\n"
    )


def main() -> int:
    src = TEMPLATE.read_text(encoding="utf-8")
    gate = extract_gate(src)
    if "\x08" in gate or "�" in gate:
        print("RECEIPT spec_gate_test FAIL byte-corruption detected in extracted gate")
        return 2

    local_tmp = pathlib.Path(__file__).with_name(".wpo-spec-gate-test.php")
    local_tmp.write_text(build_harness(gate), encoding="utf-8")

    try:
        with DevSSH() as d:
            d.put(local_tmp, REMOTE_REL)
            remote = d.rpath(REMOTE_REL)
            try:
                rc, out, err = d.sh(f"php -l {shlex.quote(remote)}")
                if rc != 0:
                    print(f"RECEIPT spec_gate_test FAIL php -l rc={rc} {err.strip()[:200]}")
                    return 3
                rc, out, err = d.sh(f"php {shlex.quote(remote)}", timeout=120)
            finally:
                d.sh(f"rm -f {shlex.quote(remote)}", write=True)
    finally:
        local_tmp.unlink(missing_ok=True)

    if rc != 0:
        print(f"RECEIPT spec_gate_test FAIL php rc={rc} {err.strip()[:300]}")
        return 4

    try:
        res = json.loads(out.strip())
    except json.JSONDecodeError:
        print(f"RECEIPT spec_gate_test FAIL unparseable output: {out.strip()[:300]}")
        return 5

    art = REPO / "qa/wave0-env/artifacts/parity/spec-gate-test.json"
    art.parent.mkdir(parents=True, exist_ok=True)
    art.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    verdict = "PASS" if res["fail"] == 0 else "FAIL"
    print(f"RECEIPT spec_gate_test {verdict} {res['pass']}/{res['total']} cases, {res['fail']} failures -> {art}")
    if res["fail"]:
        for f in res["failures"]:
            print(f"   FAIL [{f['name']}] want_blocked={f['want_blocked']} got={f['got_blocked']} :: {f['value']}")
    return 0 if res["fail"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
