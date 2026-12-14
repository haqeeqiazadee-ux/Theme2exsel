"""Launch-day re-proof for envision-connect.com (board item S17). Read-only: HTTP GETs, DNS-over-HTTPS lookups,
the Shield and Consent status commands, and one WP-CLI read. It sends no mail and submits no form.

Run from an Amazon-B2B checkout that has .env.local (the store blocks this PC's IP, so go through the UK route):
    python -B C:/q/envision-hourly-stock/via_uk.py scripts/envision_launch/reproof.py [--skip-ssh]
Prints one line per check, then one summary line. Writes reports/envision_launch/reproof_<stamp>.json.
Exit 0 only when no check FAILs. MANUAL steps are printed at the end and never counted as pass.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import urllib.parse
import uuid
from html.parser import HTMLParser
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://envision-connect.com"
DOMAIN = "envision-connect.com"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130 Safari/537.36"}
ALLOWED_EXTERNAL_HOSTS_BEFORE_CONSENT = {"challenges.cloudflare.com"}
DARK_PATHS = ("/nl/", "/fr/", "/nl/shop/", "/fr/shop/")
LIVE_PAGES = ("/", "/contact-us/")

RESULTS: list[dict] = []


SECRET = re.compile(
    r"(?i)([\"']?[\w-]*(?:pass(?:word|wd)?|secret|token|api[_-]?key|dsn|authorization|credential)[\w-]*[\"']?\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|(?:bearer\s+)?\S+)"
    r"|(://[^/\s:@]+:)([^@\s]+)(@)|(\bbearer\s+)(\S+)"
)


def redact(text: str) -> str:
    """Never print or save a credential: key=value pairs (quoted, JSON, Authorization/Bearer) and user:password@host URLs are masked."""
    def sub(m):
        if m.group(1):
            return m.group(1) + "[redacted]"
        if m.group(3):
            return m.group(3) + "[redacted]" + m.group(5)
        return m.group(6) + "[redacted]"
    return SECRET.sub(sub, text)


def record(name: str, state: str, detail: str) -> None:
    """state: PASS, FAIL or WARN."""
    detail = redact(detail)
    RESULTS.append({"check": name, "state": state, "detail": detail})
    print(f"{state:4} | {name} | {detail}")


def doh(name: str, rtype: str) -> list[str]:
    r = requests.get("https://dns.google/resolve", params={"name": name, "type": rtype}, headers={"accept": "application/dns-json"}, timeout=30)
    return [a.get("data", "").strip('"') for a in r.json().get("Answer", [])]


def check_dns() -> None:
    txt = [t for t in doh(DOMAIN, "TXT") if t.startswith("v=spf1")]
    spf = txt[0] if txt else ""
    record("dns.spf", "PASS" if spf and "secureserver.net" in spf else "FAIL", spf or "no SPF record")
    dmarc = [t for t in doh("_dmarc." + DOMAIN, "TXT") if t.startswith("v=DMARC1")]
    pol = re.search(r"(?:^|;)\s*p=(\w+)", dmarc[0]) if dmarc else None
    record("dns.dmarc", "PASS" if pol and pol.group(1) in ("quarantine", "reject") else "FAIL", dmarc[0][:120] if dmarc else "no DMARC record")
    mx = doh(DOMAIN, "MX")
    record("dns.mx", "PASS" if mx else "FAIL", "; ".join(mx)[:120] or "no MX")
    found = []
    for sel in ("secureserver1", "secureserver2", "selector1", "selector2", "titan1", "titan2", "default", "google", "resend", "k1", "s1", "s2", "mail"):
        if doh(f"{sel}._domainkey.{DOMAIN}", "TXT") or doh(f"{sel}._domainkey.{DOMAIN}", "CNAME"):
            found.append(sel)
    record("dns.dkim", "PASS" if found else "WARN", ("selectors: " + ",".join(found)) if found else "no DKIM selector found (mail passes DMARC on SPF alignment only; add DKIM before bulk sending)")


def run_json(args: list[str]) -> dict:
    p = subprocess.run([sys.executable, "-B", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    if p.returncode != 0:  # a failed command never passes, whatever it printed
        return {"error": f"exit {p.returncode} (tool output not shown)"}
    for line in reversed(p.stdout.strip().splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    return {"error": "no JSON result (tool output not shown)"}


def check_deploy_tools() -> None:
    s = run_json(["security/exsel-shield/deploy.py", "status", "--sites", "all"])
    record("shield.status", "PASS" if s.get("problems") == [] and s.get("sites") else "FAIL", f"sites={s.get('sites')} problems={s.get('problems', s.get('error'))}")
    c = run_json(["security/exsel-consent/deploy.py", "verify", "--sites", "stores"])
    record("consent.verify", "PASS" if c.get("problems") == [] and c.get("sites") else "FAIL", f"sites={c.get('sites')} problems={c.get('problems', c.get('error'))}")


INERT = ("template", "noscript")
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class _Scripts(HTMLParser):
    """Parses a page: every <script> (attributes and inline body), every element id, and the visible text.
    Comments are dropped by the parser, so commented-out markup can never satisfy a check."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.items: list[tuple[dict, str]] = []
        self.ids: set[str] = set()
        self.text: list[str] = []
        self._cur: tuple[dict, list[str]] | None = None
        self._skip = 0
        self.has_xsc = False
        self.xsc_buttons: list[str] = []
        self._btn: list[str] | None = None
        self.script_ids: set[str] = set()
        self.xsc_text: list[str] = []
        self._xsc_depth = 0
        self._inert: list[str] = []  # open template/noscript containers, innermost last

    def handle_starttag(self, tag, attrs):
        if tag in INERT:  # template and noscript content is not active page content
            self._inert.append(tag)
            return
        if self._inert:
            return
        d: dict[str, str] = {}
        for k, v in attrs:  # browsers keep the FIRST of a repeated attribute; a dict comprehension would keep the last
            d.setdefault(k, v or "")
        if d.get("id"):
            self.ids.add(d["id"])
        if self._xsc_depth and tag not in VOID:
            self._xsc_depth += 1
        elif d.get("id") == "xsc" and tag == "section":
            self.has_xsc, self._xsc_depth = True, 1
        if self._xsc_depth and tag == "button":
            self._btn = []
        if tag == "script" and d.get("id") and is_executable(d):  # an inert type=text/plain script is not the consent script
            self.script_ids.add(d["id"])
        if tag == "script":
            self._cur = (d, [])
        if tag in ("script", "style"):
            self._skip += 1

    def handle_data(self, data):
        if self._inert:
            return
        if self._cur:
            self._cur[1].append(data)
        elif not self._skip:
            self.text.append(data)
            if self._xsc_depth:
                self.xsc_text.append(data)
                if self._btn is not None:
                    self._btn.append(data)

    def handle_endtag(self, tag):
        if tag in INERT and tag in self._inert:  # only the matching container closes; a stray end tag of the other kind is ignored
            del self._inert[len(self._inert) - 1 - self._inert[::-1].index(tag):]
            return
        if self._inert:
            return
        if tag == "script" and self._cur:
            self.items.append((self._cur[0], "".join(self._cur[1])))
            self._cur = None
        if tag in ("script", "style") and self._skip:
            self._skip -= 1
        if tag == "button" and self._btn is not None:
            self.xsc_buttons.append(" ".join(self._btn).strip())
            self._btn = None
        if self._xsc_depth and tag not in VOID:
            self._xsc_depth -= 1


def is_executable(attrs: dict) -> bool:
    """A script the browser runs: no type, or a JavaScript type. type=text/plain and friends are inert data."""
    return attrs.get("type", "").strip().lower() in ("", "text/javascript", "application/javascript", "module")


def code_mask(body: str) -> list[bool]:
    """One flag per character: True when it is JavaScript code, False inside a comment or the content of a string or template literal."""
    mask = [True] * len(body)
    i, n = 0, len(body)
    while i < n:
        c = body[i]
        if c == "/" and body[i : i + 2] == "//":
            j = body.find("\n", i)
            j = n if j < 0 else j
            mask[i:j] = [False] * (j - i)
            i = j
        elif c == "/" and body[i : i + 2] == "/*":
            j = body.find("*/", i + 2)
            j = n if j < 0 else j + 2
            mask[i:j] = [False] * (j - i)
            i = j
        elif c in "'\"`":
            j = i + 1
            while j < n and body[j] != c:
                j += 2 if body[j] == "\\" else 1
            mask[i + 1 : min(j, n)] = [False] * (min(j, n) - i - 1)
            i = j + 1
        else:
            i += 1
    return mask


def code_find(pattern: str, body: str, mask: list[bool]):
    """First regex match whose first character is real code, else None."""
    for m in re.finditer(pattern, body):
        if mask[m.start()]:
            return m
    return None


def parse_page(html: str) -> _Scripts:
    parser = _Scripts()
    parser.feed(html)
    parser.close()
    return parser


def parse_scripts(html: str) -> list[tuple[dict, str]]:
    return parse_page(html).items


def script_hosts(scripts: list[tuple[dict, str]]) -> set[str]:
    hosts = set()
    for attrs, _ in scripts:
        src = attrs.get("src", "").strip()
        if src:
            u = urllib.parse.urlparse(urllib.parse.urljoin(BASE + "/", src))  # handles //host/x, /x and https://host/x
            hosts.add((u.hostname or "").lower())
    return hosts


PIXEL = re.compile(r"oaiq\(|connect\.facebook\.net|googletagmanager|gtag\(|fbevents|bzrcdn\.openai", re.I)


ASCII_WS = " \t\n\f\r"  # HTML ASCII whitespace; str.strip() alone would also drop NBSP and other Unicode spaces
JS_MIME_TYPES = frozenset({
    "application/ecmascript", "application/javascript", "application/x-ecmascript", "application/x-javascript", "text/ecmascript",
    "text/javascript", "text/javascript1.0", "text/javascript1.1", "text/javascript1.2", "text/javascript1.3", "text/javascript1.4",
    "text/javascript1.5", "text/jscript", "text/livescript", "text/x-ecmascript", "text/x-javascript",
})
GATE_PLUGIN = ROOT / "roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-order-attribution-consent.php"


def _norm_js(body: str) -> str:
    """The script text with line endings unified (CRLF to LF), ONE trailing //# sourceURL comment line WordPress adds removed, and
    the outer blank space trimmed. The comment is removed only when it is the last line and holds no JavaScript line terminator
    (CR, LS, PS); anything after such a terminator is code and stays. Whitespace inside the script is kept (literals)."""
    body = body.replace("\r\n", "\n").rstrip()
    body = re.sub(r"(?:^|\n)[ \t]*//# sourceURL=[^\r\n\u2028\u2029]*\Z", "", body)
    return body.strip()


def gate_scripts() -> tuple[str, str]:
    """(pre-script, footer script) exactly as the mu-plugin prints them, read from its source in this repo."""
    src = GATE_PLUGIN.read_text(encoding="utf-8")
    out = []
    for fn in ("envision_attribution_consent_pre_js", "envision_attribution_consent_js"):
        m = re.search(r"function " + fn + r"\(\): string \{\s*return <<<'JS'\r?\n(.*?)\r?\nJS;", src, re.S)
        if not m:
            raise RuntimeError("cannot read " + fn + " from " + GATE_PLUGIN.name)
        out.append(_norm_js(m.group(1)))
    return out[0], out[1]


def is_wc_attribution_url(src: str) -> bool:
    """WooCommerce's order-attribution script as served by this site: https or relative, host envision-connect.com (or none),
    and the plugin's own assets path. A data: or other-host URL that merely contains the path does not count, and neither does
    an explicit http:// URL: the pages are https, so a browser blocks it as mixed active content and the gate would not run."""
    u = urllib.parse.urlparse(src.strip())
    return (
        u.scheme in ("", "https")
        and (u.hostname or DOMAIN) in (DOMAIN, "www." + DOMAIN)
        and re.fullmatch(r"/wp-content/plugins/woocommerce/assets/js/frontend/order-attribution(\.min)?\.js", u.path) is not None
    )


def attribution_held(page: "_Scripts") -> tuple[str, str]:
    """WooCommerce Order Attribution must not set sbjs_* cookies before consent (ruling R2).
    The page HTML must show, in this order: the WooCommerce params printed with allowTracking=false, the consent pre-script
    that sets params.allowTracking from the xs_consent cookie, order-attribution.js, then the consent footer script.
    Cookies are set in the browser, so the fresh-browser check stays in MANUAL; this proves the gate is in the HTML."""
    items = list(page.items)
    expected = gate_scripts()

    def parked(a: dict) -> bool:
        """Exsel Consent's own parking: type=text/plain with data-xs-consent (released on consent)."""
        return a.get("type", "").strip().lower() == "text/plain" and "data-xs-consent" in a

    def kind(a: dict) -> str:
        """The script's type as a browser decides it (HTML spec, 'prepare the script element'): an explicitly empty type is
        JavaScript; with no type the language attribute gives text/<language>; otherwise the type string. Returns
        'classic', 'module' or 'inert' (a data block that never runs)."""
        if "type" in a:
            # Literally empty = JavaScript; whitespace only is NOT empty (it strips to "", which matches no script type: inert).
            t = "text/javascript" if a["type"] == "" else a["type"].strip(ASCII_WS).lower()
        elif a.get("language", "") != "":
            t = "text/" + a["language"].lower()  # no trimming: " javascript" is not a JavaScript language
        else:
            t = "text/javascript"
        if t in JS_MIME_TYPES:
            return "classic"
        return "module" if t == "module" else "inert"

    def classic(a: dict) -> bool:
        """A classic script browsers that support modules still run (a module's var would not reach window; nomodule is skipped)."""
        return "nomodule" not in a and kind(a) == "classic"

    def runs_or_parked(a: dict) -> bool:
        return classic(a) or parked(a)

    def may_run(a: dict) -> bool:
        """Any script the browser could execute or Exsel Consent could release: classic (even nomodule, to be safe), module,
        or parked. Only real data blocks (application/json, importmap, ...) are ignored."""
        return kind(a) in ("classic", "module") or parked(a)

    def matching(pred) -> list[int]:
        return [i for i, (a, body) in enumerate(items) if pred(a, body)]

    def params_false(body: str) -> bool:
        """The whole script is exactly WooCommerce's params declaration (nothing else, a trailing sourceURL comment aside)
        and its allowTracking is the boolean false."""
        m = re.fullmatch(r"var wc_order_attribution = (\{.*\});", _norm_js(body), re.S)

        def no_dup_proto(pairs):
            if [k for k, _ in pairs].count("__proto__") > 1:  # a SyntaxError in a JavaScript object literal
                raise ValueError("duplicate __proto__")
            return dict(pairs)

        try:
            return m is not None and json.loads(m.group(1), object_pairs_hook=no_dup_proto)["params"]["allowTracking"] is False
        except (ValueError, KeyError, TypeError):
            return False

    # The two gate scripts are pinned to the exact text in the mu-plugin source, so a comment, a string, a regex literal or a
    # changed line can never pass for the real thing; any edit to them fails here until this check is reviewed with it.
    data_i = matching(lambda a, b: runs_or_parked(a) and "src" not in a and params_false(b))
    pre_i = matching(lambda a, b: runs_or_parked(a) and "src" not in a and _norm_js(b) == expected[0])
    js_i = matching(lambda a, b: runs_or_parked(a) and is_wc_attribution_url(a.get("src", "")))
    foot_i = matching(lambda a, b: runs_or_parked(a) and "src" not in a and a.get("id") == "envision-attribution-consent" and _norm_js(b) == expected[1])
    i_data, i_pre, i_js, i_foot = (x[0] if x else -1 for x in (data_i, pre_i, js_i, foot_i))
    # Exactly one of each, and nothing else may touch the WooCommerce attribution object or load its script: a second params
    # declaration, a second order-attribution.js or any other script naming wc_order_attribution could re-enable tracking.
    # Exsel Consent's own script may name the object only in its attr() helper, which hands the marketing choice to WooCommerce.
    exsel_attr = "function attr(){if(w.wc_order_attribution&&typeof w.wc_order_attribution.setOrderTracking==='function')w.wc_order_attribution.setOrderTracking(!!C.m);}"
    named = matching(lambda a, b: may_run(a) and "wc_order_attribution" in b and not (a.get("id") == "exsel-consent-js" and classic(a) and "src" not in a and "wc_order_attribution" not in b.replace(exsel_attr, "")))
    loaders = matching(lambda a, b: may_run(a) and "order-attribution" in a.get("src", ""))
    if -1 not in (i_data, i_pre, i_js, i_foot):
        if [len(data_i), len(pre_i), len(js_i), len(foot_i)] != [1, 1, 1, 1] or sorted(named) != sorted([i_data, i_pre, i_foot]) or loaders != [i_js]:
            return "FAIL", f"extra or conflicting attribution scripts (params {data_i}, pre-script {pre_i}, order-attribution.js {js_i}, footer {foot_i}, naming wc_order_attribution {named}, loading order-attribution {loaders})"
    if -1 in (i_data, i_pre, i_js, i_foot):
        return "FAIL", f"missing piece (params false {i_data}, pre-script {i_pre}, order-attribution.js {i_js}, footer script {i_foot}); -1 = absent"
    if not i_data < i_pre < i_js < i_foot:
        return "FAIL", f"wrong order (params {i_data}, pre-script {i_pre}, order-attribution.js {i_js}, footer script {i_foot})"
    return "PASS", "params allowTracking=false, then consent pre-script, then order-attribution.js" + (" (parked by Exsel Consent until marketing consent)" if parked(items[i_js][0]) else " (not parked: held by the pre-script alone)") + ", then the footer gate"


def check_pages() -> None:
    for path in LIVE_PAGES:
        r = requests.get(BASE + path, headers=UA, timeout=90)
        record(f"page.{path}", "PASS" if r.status_code == 200 else "FAIL", f"HTTP {r.status_code}")
        if r.status_code != 200:
            continue
        html = r.text
        page = parse_page(html)
        default, b0, mask = None, "", []
        for a, body in page.items:
            if not is_executable(a) or a.get("src"):
                continue
            mk = code_mask(body)
            found = code_find(r"g\('consent','default',\{[^}]*\}", body, mk)
            if found:
                default, b0, mask = found, body, mk
                break
        mapping_ok = bool(default) and all(k in default.group(0) for k in ("ad_storage:y(c.m)", "ad_user_data:y(c.m)", "ad_personalization:y(c.m)", "analytics_storage:y(c.a)"))
        semantics_ok = bool(default) and all(code_find(pt, b0, mask) for pt in (r"y=function\(b\)\{return b\?'granted':'denied';?\}", r"a:!!m&&m\[2\]==='1'", r"m:!!m&&m\[3\]==='1'", r"/\(\?:\^\|; \)xs_consent=v1"))
        denied_ok = mapping_ok and semantics_ok
        record(f"consent.default_denied.{path}", "PASS" if denied_ok else "FAIL", "defaults come from the xs_consent cookie, absent cookie = denied" if denied_ok else "consent default block missing or changed")
        scripts = page.items
        loaders = [a for a, body in scripts if a.get("id") != "exsel-consent-head" and (PIXEL.search(body) or PIXEL.search(a.get("src", "")))]  # the consent bootstrap itself is not a pixel
        bad = [(a.get("src") or a.get("id") or "inline")[:60] for a in loaders if a.get("type", "").lower() != "text/plain" or "data-xs-consent" not in a]
        record(f"consent.pixels_inert.{path}", "PASS" if loaders and not bad else ("WARN" if not loaders else "FAIL"), f"{len(loaders)} pixel loaders, ungated: {bad}" if loaders else "no pixel loaders found (fine if tracking is off on purpose)")
        extra = sorted(script_hosts(scripts) - {"envision-connect.com"} - ALLOWED_EXTERNAL_HOSTS_BEFORE_CONSENT)
        record(f"consent.no_third_party_scripts.{path}", "PASS" if not extra else "FAIL", f"external script hosts in the HTML: {extra or 'none'}")
        record(f"consent.order_attribution_held.{path}", *attribution_held(page))
        record(f"consent.banner_markup.{path}", "PASS" if page.has_xsc and any("essential cookies" in b.lower() for b in page.xsc_buttons) and "exsel-consent-js" in page.script_ids else "FAIL", "cookie bar <section id=xsc> with an Essential cookies button, and the consent script tag, in the parsed page" if page.has_xsc else "banner markup (<section id=xsc>) missing")


def check_dark_languages() -> None:
    for path in DARK_PATHS:
        r = requests.get(BASE + path, headers=UA, timeout=90, allow_redirects=False)
        loc = r.headers.get("location", "")
        ok = r.status_code in (404, 410) or (r.status_code in (301, 302) and bool(loc) and "/nl" not in loc and "/fr" not in loc)
        record(f"lang_dark.{path}", "PASS" if ok else "FAIL", f"HTTP {r.status_code} {r.headers.get('location', '')}".strip())


def check_mail_path() -> None:
    sys.path.insert(0, str(ROOT / "roadmap/phase2/amazon_own/prototype/publish"))
    import live_theme_sync as L  # noqa: PLC0415

    c = L.client()
    remote_name = f"envc_mailpath_{uuid.uuid4().hex}.php"  # unique, so no existing file can be overwritten
    cleanup_error = ""
    try:
        s = c.open_sftp()
        try:
            s.put(str(Path(__file__).with_name("mailpath.php")), remote_name)
            _, o, e = c.exec_command("cd domains/xtreme-sols.com/public_html && wp --skip-plugins=one-click-demo-import eval-file ~/" + remote_name, timeout=300)
            out = o.read().decode("utf-8", "replace")
            err = e.read().decode("utf-8", "replace")
            rc = o.channel.recv_exit_status()
        finally:  # the uploaded file is removed even when the upload or wp fails; a failed removal is reported
            try:
                s.remove(remote_name)
            except FileNotFoundError:
                pass
            except OSError as exc:
                cleanup_error = f"remote probe file not removed: {type(exc).__name__}"
            s.close()
    finally:
        c.close()
    if rc != 0:
        record("mail.path", "FAIL", f"wp exit {rc} (output not shown)")
        return
    if cleanup_error:
        record("mail.path", "FAIL", cleanup_error)
        return
    m = re.search(r"effective_mailer=(\w+) host=(\S+) port=(\d+) smtpauth=(\d) .*?from=(\S+)", out)
    good = bool(m) and m.group(1) == "smtp" and (m.group(2) == "secureserver.net" or m.group(2).endswith(".secureserver.net")) and m.group(4) == "1" and m.group(5).endswith("@" + DOMAIN)
    record("mail.path", "PASS" if good else "FAIL", f"mailer={m.group(1)} host={m.group(2)}:{m.group(3)} auth={m.group(4)} from={m.group(5)}" if m else "probe output did not match the expected shape (not shown)")


MANUAL = [
    "Enquiry: submit the contact/quote form from a real mobile browser (Turnstile needs one). Pass = ENQ id on screen, mail in sales@, CRM row with the same ENQ id.",
    "Mail headers: open one store mail in Gmail, Show original: SPF, DKIM, DMARC lines. Pass = SPF pass and DMARC pass (DKIM pass once added).",
    "Meta id parity (406 items): run the Meta session's parity check; not part of this script.",
    "Banner click-through in a fresh browser: Essential only loads no tracking and sets no sbjs_* cookie (Application > Cookies); Accept loads each tracker separately and sbjs_* appear, then follow a link and check they are still there.",
]


def main() -> int:
    skip_ssh = "--skip-ssh" in sys.argv
    if skip_ssh:
        for name in ("shield.status", "consent.verify", "mail.path"):
            record(name, "FAIL", "NOT RUN (--skip-ssh); a launch-day proof needs this check")
    for fn in (check_dns, check_pages, check_dark_languages) + (() if skip_ssh else (check_deploy_tools, check_mail_path)):
        try:
            fn()
        except Exception as exc:  # a check that cannot run is a FAIL, never a silent pass
            record(fn.__name__, "FAIL", f"{type(exc).__name__} (message not shown)")
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "reports" / "envision_launch"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"reproof_{stamp}.json"
    path.write_text(json.dumps({"stamp": stamp, "results": RESULTS, "manual": MANUAL}, indent=1), encoding="utf-8")
    n = {k: sum(1 for r in RESULTS if r["state"] == k) for k in ("PASS", "WARN", "FAIL")}
    print("MANUAL steps (not counted):")
    for i, step in enumerate(MANUAL, 1):
        print(f"  {i}. {step}")
    print(f"SUMMARY pass={n['PASS']} warn={n['WARN']} fail={n['FAIL']} receipt={path}")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
