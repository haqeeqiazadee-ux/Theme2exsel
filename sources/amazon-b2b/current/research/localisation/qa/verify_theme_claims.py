"""Deterministically verify localisation claims against theme2exsel 1.0.4.

Reads the release zip directly and writes a compact JSON evidence record. No
theme files are extracted or modified.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
ZIP_PATH = ROOT / "dist" / "theme2exsel-1.0.4.zip"
OUTPUT_PATH = Path(__file__).with_name("01_theme_claims.json")
PREFIX = "theme2exsel/"


def read_lines(archive: zipfile.ZipFile, relative_path: str) -> list[str]:
    raw = archive.read(PREFIX + relative_path)
    return raw.decode("utf-8-sig").splitlines()


def line_range(lines: list[str], start: int, end: int) -> list[dict[str, object]]:
    return [
        {"line": number, "text": lines[number - 1]}
        for number in range(start, end + 1)
        if number <= len(lines)
    ]


def hits(lines: list[str], pattern: str) -> list[dict[str, object]]:
    rx = re.compile(pattern, re.IGNORECASE)
    return [
        {"line": number, "text": text}
        for number, text in enumerate(lines, 1)
        if rx.search(text)
    ]


def claim(
    claim_id: str,
    description: str,
    status: str,
    evidence: list[dict[str, object]],
    expected: str,
) -> dict[str, object]:
    return {
        "id": claim_id,
        "description": description,
        "expected": expected,
        "status": status,
        "evidence": evidence,
    }


def main() -> None:
    with zipfile.ZipFile(ZIP_PATH) as archive:
        names = archive.namelist()
        files = {
            path: read_lines(archive, path)
            for path in (
                "inc/customizer.php",
                "inc/dmcc.php",
                "inc/checkout-fields.php",
                "inc/seo.php",
                "inc/dmcc-gate.php",
                "inc/assistant.php",
                "inc/setup.php",
                "languages/theme2exsel.pot",
            )
        }

        customizer_price = line_range(files["inc/customizer.php"], 148, 161)
        dmcc_price = line_range(files["inc/dmcc.php"], 187, 187)
        price_text = "\n".join(
            str(item["text"]) for item in customizer_price + dmcc_price
        )
        price_ok = (
            "woocommerce_tax_display_shop" in price_text
            and "incl" in price_text.lower()
            and "woocommerce_tax_display_cart" in price_text
        )

        vat_regex = line_range(files["inc/checkout-fields.php"], 66, 66)
        vat_ok = bool(vat_regex) and "GB" in str(vat_regex[0]["text"])

        area_hits = hits(files["inc/seo.php"], r"areaServed|applicableCountry")
        area_ok = (
            len(area_hits) >= 2
            and all("GB" in str(item["text"]) for item in area_hits)
        )

        gate_lines = line_range(files["inc/dmcc-gate.php"], 278, 290)
        gate_text = "\n".join(str(item["text"]) for item in gate_lines).lower()
        gate_terms = ("discount", "deal", "review", "stars", "no", "not", "never")
        gate_ok = all(term in gate_text for term in gate_terms)

        assistant_lines = line_range(files["inc/assistant.php"], 62, 68)
        assistant_text = "\n".join(
            str(item["text"]) for item in assistant_lines
        ).lower()
        assistant_terms = ("delivery", "return", "warranty", "price")
        assistant_ok = all(term in assistant_text for term in assistant_terms)

        theme_mod_lines = line_range(files["inc/customizer.php"], 126, 129)
        theme_mod_text = "\n".join(
            str(item["text"]) for item in theme_mod_lines
        )
        theme_mod_ok = "get_theme_mod" in theme_mod_text

        pot_lines = files["languages/theme2exsel.pot"]
        msgid_count = sum(1 for text in pot_lines if text.startswith("msgid "))
        pot_evidence = [{"line": 0, "text": f"msgid_count={msgid_count}"}]

        php_hreflang_hits: list[dict[str, object]] = []
        for name in names:
            if not (name.startswith(PREFIX) and name.endswith(".php")):
                continue
            rel = name.removeprefix(PREFIX)
            for item in hits(read_lines(archive, rel), r"hreflang"):
                php_hreflang_hits.append(
                    {"file": rel, "line": item["line"], "text": item["text"]}
                )

        setup_hits = hits(files["inc/setup.php"], r"load_theme_textdomain")
        setup_ok = bool(setup_hits) and any(
            "theme2exsel" in str(item["text"]) for item in setup_hits
        )

        claims = [
            claim(
                "T01",
                "Release zip contains 50 entries",
                "PASS" if len(names) == 50 else "FAIL",
                [{"line": 0, "text": f"zip_entry_count={len(names)}"}],
                "50",
            ),
            claim(
                "T02",
                "Price display is locked to tax-inclusive mode",
                "PASS" if price_ok else "FAIL",
                [
                    {"file": "inc/customizer.php", **item}
                    for item in customizer_price
                ]
                + [{"file": "inc/dmcc.php", **item} for item in dmcc_price],
                "inc/customizer.php:148-161 and inc/dmcc.php:187 enforce inclusive display",
            ),
            claim(
                "T03",
                "Checkout VAT validation is UK-specific",
                "PASS" if vat_ok else "FAIL",
                [{"file": "inc/checkout-fields.php", **item} for item in vat_regex],
                "inc/checkout-fields.php:66 contains a GB VAT-number regex",
            ),
            claim(
                "T04",
                "Structured data hardcodes GB service countries",
                "PASS" if area_ok else "FAIL",
                [{"file": "inc/seo.php", **item} for item in area_hits],
                "Every areaServed/applicableCountry occurrence is GB",
            ),
            claim(
                "T05",
                "DMCC refusal and negation lexicons are English-only",
                "PASS" if gate_ok else "FAIL",
                [{"file": "inc/dmcc-gate.php", **item} for item in gate_lines],
                "inc/dmcc-gate.php:278-290 contains English trigger words",
            ),
            claim(
                "T06",
                "Assistant intent keywords are hardcoded in English",
                "PASS" if assistant_ok else "FAIL",
                [{"file": "inc/assistant.php", **item} for item in assistant_lines],
                "inc/assistant.php:62-68 contains English keyword arrays",
            ),
            claim(
                "T07",
                "Customizer content values are stored in theme_mods",
                "PASS" if theme_mod_ok else "FAIL",
                [{"file": "inc/customizer.php", **item} for item in theme_mod_lines],
                "inc/customizer.php:126-129 calls get_theme_mod",
            ),
            claim(
                "T08",
                "POT contains 424 msgid records including its header",
                "PASS" if msgid_count == 424 else "FAIL",
                [{"file": "languages/theme2exsel.pot", **item} for item in pot_evidence],
                "424",
            ),
            claim(
                "T09",
                "Theme PHP has no hreflang implementation",
                "PASS" if not php_hreflang_hits else "FAIL",
                php_hreflang_hits
                or [{"line": 0, "text": "No case-insensitive 'hreflang' hit in theme PHP"}],
                "zero hreflang hits in PHP",
            ),
            claim(
                "T10",
                "Theme loads the theme2exsel text domain",
                "PASS" if setup_ok else "FAIL",
                [{"file": "inc/setup.php", **item} for item in setup_hits],
                "load_theme_textdomain('theme2exsel', .../languages)",
            ),
        ]

    result = {
        "artifact": str(ZIP_PATH.relative_to(ROOT)).replace("\\", "/"),
        "method": "Python zipfile direct read; one-based line numbering",
        "zip_entries": len(names),
        "summary": {
            "pass": sum(item["status"] == "PASS" for item in claims),
            "fail": sum(item["status"] == "FAIL" for item in claims),
            "total": len(claims),
        },
        "claims": claims,
    }
    OUTPUT_PATH.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(result["summary"], sort_keys=True))


if __name__ == "__main__":
    main()
