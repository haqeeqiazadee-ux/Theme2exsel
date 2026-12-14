"""Offline test for the order-attribution check in scripts/envision_launch/reproof.py. Run: python -B qa/envision-connect/test_reproof_attribution.py"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "envision_launch"))
import reproof as R  # noqa: E402

SRC = R.GATE_PLUGIN.read_text(encoding="utf-8")


def nowdoc(fn: str) -> str:
    return re.search(r"function " + fn + r"\(\): string \{\s*return <<<'JS'\r?\n(.*?)\r?\nJS;", SRC, re.S).group(1)


PRE_BODY = nowdoc("envision_attribution_consent_pre_js")
FOOT_BODY = nowdoc("envision_attribution_consent_js")
WC = "https://envision-connect.com/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.min.js?ver=11.3.0"
PARAMS = '<script>var wc_order_attribution = {"params":{"lifetime":0.00001,"allowTracking":false},"fields":{"a":"b"}};\n//# sourceURL=wc-order-attribution-js-extra\n</script>'
PRE = f"<script>\n{PRE_BODY}\n//# sourceURL=wc-order-attribution-js-before\n</script>"
JS = f'<script src="{WC}"></script>'
FOOT = f'<script id="envision-attribution-consent">\n{FOOT_BODY}\n</script>'
EXSEL = "<script id=\"exsel-consent-js\">var C={};function attr(){if(w.wc_order_attribution&&typeof w.wc_order_attribution.setOrderTracking==='function')w.wc_order_attribution.setOrderTracking(!!C.m);}</script>"
PARK = ' type="text/plain" data-xs-consent="marketing"'


def run(html: str) -> str:
    return R.attribution_held(R.parse_page(html))[0]


def park(tag: str) -> str:
    return tag.replace("<script", "<script" + PARK, 1)


cases = {
    "good page": (PARAMS + PRE + JS + FOOT, "PASS"),
    "parked by Exsel Consent (as live)": (park(PARAMS) + park(PRE) + park(JS) + FOOT, "PASS"),
    "no footer gate": (PARAMS + PRE + JS, "FAIL"),
    "no pre-script": (PARAMS + JS + FOOT, "FAIL"),
    "server says true": (PARAMS.replace("false", "true") + PRE + JS + FOOT, "FAIL"),
    "pre-script after WooCommerce": (PARAMS + JS + PRE + FOOT, "FAIL"),
    "pre-script inert in a template": (PARAMS + "<template>" + PRE + "</template>" + JS + FOOT, "FAIL"),
    "no WooCommerce script": (PARAMS + PRE + FOOT, "FAIL"),
    "comment hides params true": (PARAMS.replace("false", "true").replace("</script>", ' /* "allowTracking":false */</script>') + PRE + JS + FOOT, "FAIL"),
    "pre-script fully commented out": (PARAMS + PRE.replace("(function", "/* (function").replace("(window,document);", "(window,document); */") + JS + FOOT, "FAIL"),
    "pre-script marker only in a string": (PARAMS + '<script>var x="o.params.allowTracking= xs_consent=v1 wc_order_attribution";</script>' + JS + FOOT, "FAIL"),
    "pre-script sets tracking unconditionally": (PARAMS + PRE.replace("o.params.allowTracking=!!m&&(m[2]==='1'||m[3]==='1');", "o.params.allowTracking=true;") + JS + FOOT, "FAIL"),
    "pre-script only a regex literal": (PARAMS + "<script>/o.params.allowTracking=xs_consent=v1 wc_order_attribution/;</script>" + JS + FOOT, "FAIL"),
    "footer only a regex literal": (PARAMS + PRE + JS + '<script id="envision-attribution-consent">/o.setOrderTracking(want) xs_consent=v1/;</script>', "FAIL"),
    "footer gate ignores consent": (PARAMS + PRE + JS + FOOT.replace("c.set===true&&(c.a===true||c.m===true)", "true"), "FAIL"),
    "footer script has an inert type": (PARAMS + PRE + JS + FOOT.replace("<script ", '<script type="application/json" '), "FAIL"),
    "params script has an inert type": (PARAMS.replace("<script>", '<script type="application/json">') + PRE + JS + FOOT, "FAIL"),
    "params declaration in a comment": (PARAMS.replace("<script>", "<script>/* ").replace(";\n//# sourceURL", "; */\n//# sourceURL") + PRE + JS + FOOT, "FAIL"),
    "params declaration in a string": (PARAMS.replace("var wc_order_attribution = ", "var x = '").replace(";\n//# sourceURL", "';\n//# sourceURL") + PRE + JS + FOOT, "FAIL"),
    "params script with extra code": (PARAMS.replace("</script>", "window.wc_order_attribution.params.allowTracking = true;</script>") + PRE + JS + FOOT, "FAIL"),
    "params as a module": (PARAMS.replace("<script>", '<script type="module">') + PRE + JS + FOOT, "FAIL"),
    "second params copy with tracking on": (PARAMS + PRE + JS + FOOT + PARAMS.replace("false", "true") + JS, "FAIL"),
    "second order-attribution.js appended": (PARAMS + PRE + JS + FOOT + JS, "FAIL"),
    "another script touches the object": (PARAMS + PRE + JS + FOOT + "<script>window.wc_order_attribution.setOrderTracking(true);</script>", "FAIL"),
    "duplicate footer": (PARAMS + PRE + JS + FOOT + FOOT, "FAIL"),
    "Exsel Consent attr() helper is allowed": (PARAMS + PRE + JS + FOOT + EXSEL, "PASS"),
    "Exsel id with extra attribution code": (PARAMS + PRE + JS + FOOT + EXSEL.replace("</script>", "w.wc_order_attribution.setOrderTracking(true);</script>"), "FAIL"),
    "params script with nomodule": (PARAMS.replace("<script>", "<script nomodule>") + PRE + JS + FOOT, "FAIL"),
    "pre-script with nomodule": (PARAMS + PRE.replace("<script>", "<script nomodule>") + JS + FOOT, "FAIL"),
    "footer parked by Exsel Consent": (PARAMS + PRE + JS + park(FOOT), "PASS"),
    "params with empty src": (PARAMS.replace("<script>", '<script src="">') + PRE + JS + FOOT, "FAIL"),
    "pre-script with empty src": (PARAMS + PRE.replace("<script>", '<script src="">') + JS + FOOT, "FAIL"),
    "footer with empty src": (PARAMS + PRE + JS + FOOT.replace("<script ", '<script src="" '), "FAIL"),
    "inert JSON naming the object is ignored": (PARAMS + PRE + JS + FOOT + '<script type="application/json">{"wc_order_attribution":{}}</script>', "PASS"),
    "inert JSON loading order-attribution is ignored": (PARAMS + PRE + JS + FOOT + '<script type="application/json" src="https://x/assets/js/frontend/order-attribution.min.js"></script>', "PASS"),
    "cookie regex whitespace changed": (PARAMS + PRE.replace("; )xs_consent", ";  )xs_consent") + JS + FOOT, "FAIL"),
    "module script overrides tracking after the gate": (PARAMS + PRE + JS + FOOT + '<script type="module">window.wc_order_attribution.setOrderTracking(true);</script>', "FAIL"),
    "text/ecmascript script overrides tracking": (PARAMS + PRE + JS + FOOT + '<script type="text/ecmascript">window.wc_order_attribution.setOrderTracking(true);</script>', "FAIL"),
    "uppercase type with spaces overrides tracking": (PARAMS + PRE + JS + FOOT + '<script type=" Text/JavaScript ">window.wc_order_attribution.setOrderTracking(true);</script>', "FAIL"),
    "second module loader of order-attribution.js": (PARAMS + PRE + JS + FOOT + '<script type="module" src="https://x/assets/js/frontend/order-attribution.min.js"></script>', "FAIL"),
    "pre-script with language python (inert)": (PARAMS + PRE.replace("<script>", '<script language="python">') + JS + FOOT, "FAIL"),
    "footer with language python (inert)": (PARAMS + PRE + JS + FOOT.replace("<script ", '<script language="python" '), "FAIL"),
    "extra inert language script is ignored": (PARAMS + PRE + JS + FOOT + '<script language="python">window.wc_order_attribution.setOrderTracking(true);</script>', "PASS"),
    "extra language=javascript script conflicts": (PARAMS + PRE + JS + FOOT + '<script language="javascript">window.wc_order_attribution.setOrderTracking(true);</script>', "FAIL"),
    "params as text/ecmascript is fine": (PARAMS.replace("<script>", '<script type="text/ecmascript">') + PRE + JS + FOOT, "PASS"),
    "pre-script as text/ecmascript is fine": (PARAMS + PRE.replace("<script>", '<script type="text/ecmascript">') + JS + FOOT, "PASS"),
    "explicitly empty type is javascript": (PARAMS + PRE.replace("<script>", '<script type="">') + JS + FOOT, "PASS"),
    "whitespace-only type is inert (pre-script)": (PARAMS + PRE.replace("<script>", '<script type=" ">') + JS + FOOT, "FAIL"),
    "whitespace-only type extra script is ignored": (PARAMS + PRE + JS + FOOT + '<script type=" ">window.wc_order_attribution.setOrderTracking(true);</script>', "PASS"),
    "padded module extra script is treated as running (fail-safe)": (PARAMS + PRE + JS + FOOT + '<script type=" module ">window.wc_order_attribution.setOrderTracking(true);</script>', "FAIL"),
    "language with a leading space is not javascript": (PARAMS + PRE.replace("<script>", '<script language=" javascript">') + JS + FOOT, "FAIL"),
    "type with a leading NBSP is inert": (PARAMS + PRE.replace("<script>", '<script type=" text/javascript">') + JS + FOOT, "FAIL"),
    "type padded with ASCII whitespace still runs": (PARAMS + PRE.replace("<script>", '<script type="  text/javascript	">') + JS + FOOT, "PASS"),
    "code after a bare CR in the sourceURL line": (PARAMS + PRE + JS + FOOT.replace("\n</script>", "\n//# sourceURL=cache.js\rwindow.wc_order_attribution.setOrderTracking(true);\n</script>"), "FAIL"),
    "code after U+2028 in the sourceURL line": (PARAMS + PRE + JS + FOOT.replace("\n</script>", "\n//# sourceURL=cache.js\u2028window.wc_order_attribution.setOrderTracking(true);\n</script>"), "FAIL"),
    "code after U+2029 in the sourceURL line": (PARAMS + PRE + JS + FOOT.replace("\n</script>", "\n//# sourceURL=cache.js\u2029window.wc_order_attribution.setOrderTracking(true);\n</script>"), "FAIL"),
    "duplicate type attribute, first inert": (PARAMS + PRE.replace("<script>", '<script type="application/json" type="text/javascript">') + JS + FOOT, "FAIL"),
    "duplicate type attribute, first javascript": (PARAMS + PRE.replace("<script>", '<script type="text/javascript" type="application/json">') + JS + FOOT, "PASS"),
    "duplicate src attribute, first empty": (PARAMS + PRE.replace("<script>", '<script src="" src="">') + JS + FOOT, "FAIL"),
    "stray end tag does not close a template": (PARAMS + "<template></noscript>" + PRE + JS + FOOT + "</template>", "FAIL"),
    "template then real end then scripts": ("<template>x</template>" + PARAMS + PRE + JS + FOOT, "PASS"),
    "nested noscript inside template": ("<template><noscript>x</noscript>" + PARAMS + PRE + JS + FOOT + "</template>", "FAIL"),
    "duplicate __proto__ in params is a SyntaxError": (PARAMS.replace('"fields"', '"__proto__":{},"__proto__":{},"fields"') + PRE + JS + FOOT, "FAIL"),
    "loader as a data URL": (PARAMS + PRE + JS.replace(WC, "data:text/plain,/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.min.js") + FOOT, "FAIL"),
    "loader from another host": (PARAMS + PRE + JS.replace(WC, "https://evil.example/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.min.js") + FOOT, "FAIL"),
    "loader relative path is fine": (PARAMS + PRE + JS.replace(WC, "/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.js?ver=1") + FOOT, "PASS"),
    "loader over explicit http is blocked as mixed content": (PARAMS + PRE + JS.replace(WC, "http://envision-connect.com/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.min.js") + FOOT, "FAIL"),
    "loader protocol-relative on the site host is fine": (PARAMS + PRE + JS.replace(WC, "//envision-connect.com/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution.min.js") + FOOT, "PASS"),
    "lookalike wc script url": (PARAMS + PRE + JS.replace(WC, "https://x/not-order-attribution.css") + FOOT, "FAIL"),
}
bad = [n for n, (h, want) in cases.items() if run(h) != want]
for n in bad:
    print("FAIL", n)
if bad:
    sys.exit(1)
print("OK", len(cases), "cases")
