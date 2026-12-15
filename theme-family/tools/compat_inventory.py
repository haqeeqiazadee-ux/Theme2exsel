#!/usr/bin/env python3
"""Map the existing site code in this repository (read-only sources/) against each variation and
check it statically. Writes docs/COMPATIBILITY-MATRIX.md and docs/compatibility.json.

Per site: which theme stays active, which existing code applies, and for every PHP file:
functions defined (must not collide with the parent, family layer or bridge), theme2exsel_*
calls (must exist in the shipped parent, or be function_exists-guarded), stylesheet/template
guards (must hold for the theme the kit keeps active), hooks shared with the bridge, routes
(must not collide with the bridge's), and the meta/contract keys the bridge reads from it.
Python jobs that write the store are listed with the fields they write and how the bridge uses
them. Exit 1 on any collision, missing dependency or guard that the kit would break.
Runtime behaviour of the same code is exercised in tests/test_compat.py."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SRC = REPO / "sources/amazon-b2b/current"
BASE = ROOT / "base/theme2exsel"
BRIDGE = ROOT / "plugins/theme2exsel-platform-bridge"

SITES = {
    "P1": {"active": ("theme2exsel", "theme2exsel"), "php": [SRC / "roadmap/phase2/amazon_own/envision-connect/mu-plugins"],
           "jobs": ["scripts/t2x_envision/set_prices.py", "scripts/t2x_envision/set_prices_hourly.py", "scripts/t2x_envision/moq_daily.py", "scripts/t2x_envision/identity_stamp/apply_stamp.php", "scripts/seo/envision_upi_gtin/php/upi_gtin_meta.php"],
           "kept": "parent theme2exsel (no child)"},
    "P4": {"active": ("theme2exsel-services", "theme2exsel"), "php": [SRC / "integrations/yousell/mu-plugins", SRC / "integrations/yousell/theme2exsel-services/functions.php", SRC / "integrations/yousell/e5_orders.php"],
           "jobs": ["integrations/yousell/e5_orders.php", "integrations/yousell/e5_build.php"],
           "kept": "existing child theme2exsel-services"},
    "P10": {"active": ("theme2exsel-exsel-shop", "theme2exsel"), "php": [SRC / "roadmap/phase2/amazon_own/exsel-payment-bridge/exsel-payment-bridge.php"],
            "jobs": ["scripts/t2x_envision/set_prices.py"], "kept": "new family child (live site ran the parent)"},
    "P9": {"active": ("theme2exsel-exsel-trade", "theme2exsel"), "php": [], "jobs": [], "kept": "new family child (live site ran the parent)"},
}
NO_CODE_NOTE = "No site-specific code for this site exists in this repository; its live mu-plugins/plugins (if any) are unverified."
BRIDGE_READS = {"_exsel_upi": "identity (format-checked, never output)", "exsel_upi_gtin_state": "identity", "exsel_upi_gtin14": "identity + public GTIN",
                "envision_gtin14": "public GTIN attribute only", "envision_asin": "public ASIN attribute only", "_tiered_price_rules_type": "tiers",
                "_percentage_price_rules": "tiers", "_wcmmq_min_qty": "MOQ", "ff_moq": "MOQ", "minimum_allowed_quantity": "MOQ", "min_max_rules": "MOQ",
                "_ys_key": "package/service key", "_ys_class": "Class C block", "_ys_on_sale": "live release gate", "_ys_reports": "reports list (via ys_order_reports)",
                "_ys_intake_ref": "intake attach (write, same contract)", "_ys_intake_owner": "intake attach (write, same contract)", "_ys_fulfil_": "intake refused once fulfilment starts"}

# PHP function definitions; lines of inline JavaScript ("function x(){var ...") are not PHP.
DEF = re.compile(r"^\s*function\s+&?\s*([A-Za-z0-9_]+)\s*\((?![^\n]*\{\s*var\s)", re.M)
CALL = re.compile(r"(?<![>:$\w])(theme2exsel_[a-z0-9_]+)\s*\(")
GUARD = re.compile(r"function_exists\(\s*'([a-z0-9_]+)'")
HOOK = re.compile(r"add_(?:action|filter)\(\s*'([^']+)'")
STYLE = re.compile(r"'([a-z0-9-]+)'\s*[!=]==\s*get_(stylesheet|template)\(\)|get_(stylesheet|template)\(\)\s*[!=]==\s*'([a-z0-9-]+)'")
ROUTE = re.compile(r"register_rest_route\(\s*'([^']+)'|add_action\(\s*'(admin_post(?:_nopriv)?_[a-z0-9_]+|wp_ajax(?:_nopriv)?_[a-z0-9_]+)'")


def php_files(paths):
    out = []
    for p in paths:
        out += sorted(p.glob("*.php")) if p.is_dir() else ([p] if p.is_file() else [])
    return out


def defs(paths):
    s = set()
    for f in paths:
        s |= set(DEF.findall(f.read_text(encoding="utf-8", errors="replace")))
    return s


def main():
    ours = defs(list(BRIDGE.rglob("*.php")) + [BASE / "inc/family.php"])
    parent = defs(p for p in BASE.rglob("*.php") if "/tests/" not in p.as_posix())
    bridge_hooks = set()
    bridge_routes = {"t2xb/v1"}
    for f in BRIDGE.rglob("*.php"):
        bridge_hooks |= set(HOOK.findall(f.read_text(encoding="utf-8", errors="replace")))
    report, problems = {}, []
    for sid, cfg in SITES.items():
        rows = []
        files = php_files(cfg["php"])
        site_defs = defs(files)
        for f in files:
            t = f.read_text(encoding="utf-8", errors="replace")
            fdefs = set(DEF.findall(t))
            guarded = set(GUARD.findall(t))
            row = {"file": f.relative_to(REPO).as_posix(), "functions": len(fdefs)}
            row["collisions"] = sorted(fdefs & (ours | (parent if "theme2exsel-services" not in str(f) else set())))
            calls = set(CALL.findall(t))
            row["theme_calls"] = len(calls)
            row["missing_theme_functions"] = sorted(c for c in calls if c not in parent and c not in site_defs and c not in guarded)
            guards = []
            for m in STYLE.finditer(t):
                want = m.group(1) or m.group(4)
                kind = m.group(2) or m.group(3)
                have = cfg["active"][0] if kind == "stylesheet" else cfg["active"][1]
                guards.append({"expects": "%s == %s" % (kind, want), "kit_active": have, "holds": want == have})
            row["guards"] = guards
            row["shared_hooks"] = sorted(set(HOOK.findall(t)) & bridge_hooks)
            routes = {a or b for a, b in ROUTE.findall(t)}
            row["routes"] = sorted(routes)
            row["route_collisions"] = sorted(r for r in routes if r.split("/")[0] in {x.split("/")[0] for x in bridge_routes} or "t2xb" in r)
            row["bridge_reads"] = sorted(k for k in BRIDGE_READS if k in t)
            for c in row["collisions"]:
                problems.append("%s %s: function collision %s" % (sid, row["file"], c))
            for c in row["missing_theme_functions"]:
                problems.append("%s %s: needs %s(), absent from the shipped parent" % (sid, row["file"], c))
            for g in guards:
                if not g["holds"] and g["expects"].split(" == ")[1].startswith("theme2exsel"):
                    problems.append("%s %s: guard %s fails with %s" % (sid, row["file"], g["expects"], g["kit_active"]))
            for r in row["route_collisions"]:
                problems.append("%s %s: route collision %s" % (sid, row["file"], r))
            rows.append(row)
        jobs = []
        for j in cfg["jobs"]:
            p = SRC / j
            t = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
            jobs.append({"job": "sources/amazon-b2b/current/" + j, "exists": p.is_file(), "writes_read_by_bridge": sorted(k for k in BRIDGE_READS if k in t)})
        report[sid] = {"kept_theme": cfg["kept"], "active": list(cfg["active"]), "files": rows, "jobs": jobs, "note": "" if files else NO_CODE_NOTE}
    (ROOT / "docs/compatibility.json").write_text(json.dumps({"problems": problems, "sites": report}, indent=1) + "\n")
    md = ["# Compatibility matrix (existing code in this repository vs the kit)", "",
          "Generated by ^^tools/compat_inventory.py^^ (static) and exercised at runtime by ^^tests/test_compat.py^^ (the real mu-plugins/child loaded with the kit under the CLI harness). Sites P5, P6, P7 and P8 have no existing site code in this repository. A live site's plugins or mu-plugins that are not in this repository are **not verified**.", "",
          "Static problems found: **%d**" % len(problems), ""]
    md += ["- " + p for p in problems]
    for sid, r in report.items():
        md += ["", "## %s: keeps %s" % (sid, r["kept_theme"]), ""]
        if r["note"]:
            md += [r["note"], ""]
        if r["files"]:
            md += ["| File | Functions | Collisions | Theme calls (missing) | Theme guards | Hooks shared with bridge | Routes | Keys the bridge reads |", "|---|---|---|---|---|---|---|---|"]
            for f in r["files"]:
                g = "; ".join("%s: %s" % (x["expects"], "holds" if x["holds"] else "FAILS") for x in f["guards"]) or "-"
                md.append("| %s | %d | %s | %d (%s) | %s | %s | %s | %s |" % (f["file"].replace("sources/amazon-b2b/current/", ""), f["functions"], ", ".join(f["collisions"]) or "none", f["theme_calls"], ", ".join(f["missing_theme_functions"]) or "none", g, ", ".join(f["shared_hooks"]) or "-", ", ".join(f["routes"]) or "-", ", ".join(f["bridge_reads"]) or "-"))
        if r["jobs"]:
            md += ["", "| Job / script that writes the store | In repo | Fields it writes that the bridge reads |", "|---|---|---|"]
            for j in r["jobs"]:
                md.append("| %s | %s | %s |" % (j["job"].replace("sources/amazon-b2b/current/", ""), "yes" if j["exists"] else "NO", ", ".join(j["writes_read_by_bridge"]) or "-"))
    md += ["", "## How the bridge relates to shared hooks", "",
           "- ^^woocommerce_checkout_create_order^^ / ^^woocommerce_store_api_checkout_update_order_from_request^^: the bridge's purchase guard runs at priority 1 and only throws for products its site profile closes; YouSell's ^^ys_search_require_owner^^ (priority 20) still runs for every allowed order. P1 commerce is ^^unchanged^^, so no envision-connect checkout rule is affected.",
           "- ^^woocommerce_is_purchasable^^ / add-to-cart validation: the bridge only ever narrows (never widens) purchasability; on P4 it defers to the live ^^_ys_on_sale^^ release switch and always blocks Class C.",
           "- ^^template_redirect^^: the bridge acts only when ^^t2xb_download^^ is in the query string.",
           "- Python jobs write through the WooCommerce REST API; the bridge adds no REST restriction and writes no product data (the legacy adapter is read-only)."]
    (ROOT / "docs/COMPATIBILITY-MATRIX.md").write_text("\n".join(md).replace("^^", chr(96)) + "\n")
    print("compatibility: %d static problems" % len(problems))
    for p in problems:
        print("FAIL", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
