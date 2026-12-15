#!/usr/bin/env python3
"""Validate all eight site profiles, their child themes and the plugin copies.

Checks: JSON Schema (built-in subset validator, no third-party package), required pages and nav
targets, gate policy per brief (required-closed, permanent, allowed-open with approval records),
market/language/currency rules, cross-brand leakage, distinctness, module surfaces backed by
bridge view providers, coverage ledger completeness and repo paths, references to unavailable
drives, child/plugin sync. Usage: validate_variants.py --all | --site P9
"""
import csv
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
SITES = ["P1", "P10", "P4", "P5", "P6", "P7", "P8", "P9"]

BRAND_TERMS = {
    "P1": ["Envision Connect", "envision-connect.com"],
    "P10": ["exsel.shop"],
    "P4": ["YouSell", "yousell.online"],
    "P5": ["exsel.ai"],
    "P6": ["Roshni", "Pinova"],
    "P7": ["Digital Mindset", "digitalmindset.co"],
    "P8": ["exsel.io"],
    "P9": ["exsel.trade"],
}
ALLOWED_FOREIGN = {"P7": {"P5"}}  # founder positioning rule: "Exsel.ai iPaaS is its flagship product" (P7 §1)
ENTITY_ALLOWED = {"Ejobber LLC": {"P9", "P10"}, "Envision Connect B.V.": {"P1"}}

MUST_CLOSE = {
    "P1": ["eu_routes", "card_payments", "assistant_handoff", "marketing", "trackers"],
    "P10": ["checkout", "card_payments", "us_pricing", "us_tax_matrix", "returns_policy", "ambition_features", "marketing", "trackers"],
    "P4": ["other_packages", "class_c", "crm", "marketing", "trackers", "naming_other_businesses"],
    "P5": ["tenant_signup", "billing", "merchant_mutation", "oauth_attach", "own_store_writes", "marketing", "trackers"],
    "P6": ["trend_feed_accepted", "pin_generation", "pin_publishing", "public_launch", "subscriptions", "social_sharing", "affiliate_publishing", "trackers"],
    "P7": ["portfolio_public", "enquiry_intake", "trackers", "prime_links", "agency_pricing", "marketing"],
    "P8": ["feed_enquiry", "signup", "billing", "prices_final", "watch", "webhooks", "external_product_id", "marketing", "trackers"],
    "P9": ["trading_open", "payments", "prices_public", "resale_margin", "other_languages", "marketing", "trackers"],
}
PERMANENT = {"P4": ["class_c", "naming_other_businesses"], "P5": ["merchant_mutation", "oauth_attach", "own_store_writes"], "P7": ["prime_links"], "P9": ["payments"]}
COMMERCE = {"P1": "unchanged", "P10": "gated", "P4": "allowlist", "P5": "closed", "P6": "closed", "P7": "closed", "P8": "closed", "P9": "closed"}
MAY_OPEN = {"P1": [], "P4": ["two_package_exception", "intake_upload"], "P6": ["urdu_interface"], "P8": ["profit_sheet_upload"], "P9": ["quote_intake"]}
CURRENCY = {"P1": "GBP", "P10": "USD", "P4": "GBP", "P5": "USD", "P6": "PKR", "P7": None, "P8": "USD", "P9": "USD"}
LANGS = {"P6": ["en", "ur"]}
STATUSES = {"IMPLEMENTED_LOCAL", "ADAPTER_READY", "BLOCKED_EXTERNAL", "NOT_APPLICABLE"}


def check_schema(value, schema, path, errors):
    t = schema.get("type")
    if "const" in schema and value != schema["const"]:
        errors.append("%s: must be %r" % (path, schema["const"]))
    if "enum" in schema and value not in schema["enum"]:
        errors.append("%s: %r not in enum" % (path, value))
    if t:
        types = t if isinstance(t, list) else [t]
        pymap = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
        if not any(isinstance(value, pymap[x]) and not (x != "boolean" and isinstance(value, bool)) for x in types):
            errors.append("%s: type %s expected" % (path, t))
            return
    if isinstance(value, str) and "pattern" in schema and not re.search(schema["pattern"], value):
        errors.append("%s: %r does not match %s" % (path, value, schema["pattern"]))
    if isinstance(value, dict):
        for req in schema.get("required", []):
            if req not in value:
                errors.append("%s: missing %s" % (path, req))
        for k, sub in schema.get("properties", {}).items():
            if k in value:
                check_schema(value[k], sub, path + "." + k, errors)
        if isinstance(schema.get("additionalProperties"), dict):
            for k, v in value.items():
                if k not in schema.get("properties", {}):
                    check_schema(v, schema["additionalProperties"], path + "." + k, errors)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0) or len(value) > schema.get("maxItems", 10 ** 9):
            errors.append("%s: item count out of range" % path)
        for i, item in enumerate(value):
            if "items" in schema:
                check_schema(item, schema["items"], "%s[%d]" % (path, i), errors)


def strings(obj, skip=()):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in skip:
                continue
            yield from strings(v, skip)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v, skip)
    elif isinstance(obj, str):
        yield obj


def validate_site(sid, profiles, schema, views_src, coverage, errors):
    p = profiles[sid]
    e = []
    check_schema(p, schema, sid, e)
    if p["id"] != sid:
        e.append("id mismatch")
    if not (REPO / p["brief"]).is_file():
        e.append("brief not found: " + p["brief"])
    tmpl = p["home"]["template"]
    direct = tmpl != "family"
    if direct and p["pages"]:
        e.append("%s site must not add pages (existing workflows own them)" % tmpl)
    if tmpl == "parent_direct" and p["forms"]:
        e.append("parent_direct site must not add forms")
    if tmpl == "existing_child":
        src = REPO / p["home"].get("theme_source", "-") / "style.css"
        if not src.is_file() or "Template: theme2exsel" not in src.read_text(encoding="utf-8", errors="replace") or ("Text Domain: " + p["home"].get("theme", "?")) not in src.read_text(encoding="utf-8", errors="replace"):
            e.append("existing child theme not evidenced in the repository: " + str(src))
    if not direct and len(p["pages"]) < 3:
        e.append("family site needs at least 3 pages")
    expect = COMMERCE[sid]
    if p["commerce"]["mode"] != expect:
        e.append("commerce mode %r, expected %r" % (p["commerce"]["mode"], expect))
    if sid == "P4" and sorted(p["commerce"].get("product_ids", [])) != [4352, 4353]:
        e.append("P4 commerce allowlist must be exactly 4352, 4353")
    if sid == "P10" and not {"checkout", "card_payments"} <= set(p["commerce"].get("gates", [])):
        e.append("P10 purchases must require checkout and card_payments gates")
    slugs = {pg["slug"] for pg in p["pages"]}
    for r in p["required_pages"]:
        if r not in slugs:
            e.append("required page missing: " + r)
    for n in p["nav"]:
        if "page" in n and n["page"] not in slugs:
            e.append("nav target not a page: " + n["page"])
        if "page" not in n and "route" not in n and "url_path" not in n:
            e.append("nav item without target: " + n["label"])
    sections = list(p.get("home", {}).get("sections", []))
    for pg in p["pages"]:
        sections += pg["sections"]
    for s in sections:
        if s["type"] == "module":
            if s["module"] not in p["modules"]:
                e.append("section module not declared: " + s["module"])
            if "function m_%s(" % s["module"] not in views_src:
                e.append("no bridge view provider for module " + s["module"])
        if s["type"] == "form" and s["form"] not in p["forms"]:
            e.append("form not declared: " + s["form"])
        if s.get("gate") and s["gate"] not in p["gates"]:
            e.append("notice gate not declared: " + s["gate"])
    for name, f in p["forms"].items():
        for g in [f["gate"]] + f.get("requires", []):
            if g not in p["gates"]:
                e.append("form %s gate %s not declared" % (name, g))
    gates = p["gates"]
    for g in MUST_CLOSE[sid]:
        if g not in gates:
            e.append("required gate missing: " + g)
        elif gates[g]["open"]:
            e.append("gate must be closed: " + g)
    for g in PERMANENT.get(sid, []):
        if not gates.get(g, {}).get("permanent"):
            e.append("gate must be permanent: " + g)
    for g, v in gates.items():
        if v["open"]:
            if g not in MAY_OPEN.get(sid, []):
                e.append("gate open without brief basis: " + g)
            a = v.get("approval") or {}
            if not all(a.get(k) for k in ("ref", "approved_by", "date")):
                e.append("open gate lacks approval record: " + g)
    if p["market"]["currency"] != CURRENCY[sid]:
        e.append("currency %r, expected %r" % (p["market"]["currency"], CURRENCY[sid]))
    if p["market"]["public_languages"] != LANGS.get(sid, ["en"]):
        e.append("public languages differ from brief")
    if sid == "P6" and p["market"]["rtl_languages"] != ["ur"]:
        e.append("P6 must mark Urdu RTL")
    if sid == "P9" and (p["seller"]["contact_email"] != "buy@exsel.trade" or p["seller"]["entity"] != "Ejobber LLC" or not p["market"]["noindex"]):
        e.append("P9 seller/contact/noindex rule")
    if sid == "P10" and p["seller"]["entity"] != "Ejobber LLC":
        e.append("P10 seller must be Ejobber LLC")
    if sid == "P4":
        on = sorted((x["product_id"] or 0) for x in p["packages"] if x["state"] == "on_sale")
        if on != [4352, 4353]:
            e.append("P4 on-sale packages must be exactly 4352 and 4353")
        if any(x["class"] == "C" and x["state"] != "closed" for x in p["packages"]):
            e.append("P4 class C must be closed")
        if any("licen" in x["basis"].lower() and "not a licence" not in x["basis"].lower() for x in p["packages"] if x["state"] == "on_sale"):
            e.append("P4 exception must not be described as a licence")
    if sid == "P7" and (p["portfolio"]["public_allowlist"] or gates["portfolio_public"]["open"]):
        e.append("P7 public portfolio must be empty/closed")
    if sid == "P8" and p.get("fee_models_accepted"):
        e.append("P8 fee models accepted without evidence")
    # cross-brand leakage
    text = "\n".join(strings(p, skip=("private_preview", "brief", "slug")))
    for other, terms in BRAND_TERMS.items():
        if other == sid or other in ALLOWED_FOREIGN.get(sid, set()):
            continue
        for t in terms:
            if t.lower() in text.lower():
                e.append("cross-brand leakage: %r (brand of %s)" % (t, other))
    for ent, allowed in ENTITY_ALLOWED.items():
        if ent in text and sid not in allowed:
            e.append("entity leakage: " + ent)
    if re.search(r"\b[A-Z]:\\\\", text):
        e.append("profile references an unavailable drive path")
    # coverage
    rows = [r for r in coverage if r["site"] == sid]
    if len(rows) < 12:
        e.append("module coverage too thin (%d rows)" % len(rows))
    for r in rows:
        if r["status"] not in STATUSES:
            e.append("bad coverage status " + r["status"])
        if not r["brief_citation"].startswith(sid + " ") and not r["brief_citation"].startswith("START"):
            e.append("coverage citation not from own brief: %s %s" % (r["module"], r["brief_citation"]))
        if r["status"] != "NOT_APPLICABLE" and not r["test_evidence"].strip():
            e.append("coverage row lacks evidence: " + r["module"])
        for part in r["repo_evidence"].split(";"):
            part = part.strip().split(" ")[0]
            if part and not part.startswith("ABSENT") and not (REPO / part).exists():
                e.append("coverage path does not exist: " + part)
    errors.extend(sid + ": " + x for x in e)


def main():
    want = SITES if "--all" in sys.argv or len(sys.argv) == 1 else [sys.argv[sys.argv.index("--site") + 1]]
    schema = json.loads((ROOT / "schemas" / "site-profile.schema.json").read_text(encoding="utf-8"))
    profiles = {s: json.loads((ROOT / "config" / "sites" / (s + ".json")).read_text(encoding="utf-8")) for s in SITES}
    views_src = (ROOT / "plugins" / "theme2exsel-platform-bridge" / "includes" / "class-t2xb-views.php").read_text(encoding="utf-8")
    with open(ROOT / "docs" / "MODULE-COVERAGE.csv", encoding="utf-8") as fh:
        coverage = list(csv.DictReader(fh))
    errors = []
    for sid in want:
        validate_site(sid, profiles, schema, views_src, coverage, errors)
    # distinctness across the family
    seen = {}
    for sid in SITES:
        p = profiles[sid]
        key = (p["mode"], tuple(sorted(n["label"] for n in p["nav"])), tuple(sorted(p["required_pages"])))
        for other, okey in seen.items():
            if okey[0] == key[0] or okey[1] == key[1] or (key[2] and okey[2] == key[2]):
                errors.append("%s and %s are not distinct (mode/nav/pages)" % (sid, other))
        seen[sid] = key
    slugs = [profiles[s]["slug"] for s in SITES]
    if len(set(slugs)) != len(slugs):
        errors.append("duplicate slugs")
    sync = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_variants.py"), "--check"], capture_output=True, text=True)
    if sync.returncode != 0:
        errors.append("children/plugin out of sync: " + sync.stdout.strip())
    # children must not redeclare parent functions
    parent_funcs = set()
    for f in (ROOT / "base" / "theme2exsel").rglob("*.php"):
        parent_funcs |= set(re.findall(r"^function\s+([a-z0-9_]+)\s*\(", f.read_text(encoding="utf-8", errors="replace"), re.M))
    for s in SITES:
        for f in (ROOT / "variants" / profiles[s]["slug"]).glob("*.php"):
            for fn in re.findall(r"^function\s+([a-z0-9_]+)\s*\(", f.read_text(encoding="utf-8"), re.M):
                if fn in parent_funcs:
                    errors.append("%s redeclares parent function %s" % (f.name, fn))
    for e in errors:
        print("FAIL", e)
    print("validated %d profiles: %s" % (len(want), "PASS" if not errors else "FAIL (%d)" % len(errors)))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
