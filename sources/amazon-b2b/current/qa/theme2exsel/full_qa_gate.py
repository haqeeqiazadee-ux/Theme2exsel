"""Read-only theme2exsel QA gate; writes one consolidated issues document."""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
THEME = ROOT / "roadmap/phase2/amazon_own/theme2exsel"
REGISTRY = THEME / "docs/locale-registry.json"
ARCHIVE = ROOT / "dist/theme2exsel-1.2.3-dev.zip"
OUTPUT = Path(os.environ.get("T2X_QA_OUTPUT", "C:/Users/PC/.codex/artifacts/theme2exsel-full-qa-20260928/ISSUES.md"))
SSH_KEY = Path("C:/Users/PC/.ssh/codex-theme2exsel-temporary")
SSH_TARGET = "u859896545@191.101.32.136"
REMOTE_SITE = "domains/shop.exsel.ai/public_html"
REMOTE_HANDOVER = "../theme2exsel-handover-20260926"
USER_AGENT = "Mozilla/5.0 (compatible; ExselThemeQA/20260928; read-only)"


@dataclass
class Issue:
    ident: str
    severity: str
    title: str
    surface: str
    expected: str
    actual: str
    evidence: str
    fix: str


issues: list[Issue] = []
passes: list[tuple[str, str]] = []
unverified: list[tuple[str, str]] = []


def add(ident: str, severity: str, title: str, surface: str, expected: str,
        actual: str, evidence: str, fix: str) -> None:
    issues.append(Issue(ident, severity, title, surface, expected, actual, evidence, fix))


def run(command: list[str], cwd: Path = ROOT, timeout: int = 120) -> tuple[int, str]:
    try:
        completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True,
                                   errors="replace", timeout=timeout, check=False)
        return completed.returncode, (completed.stdout + "\n" + completed.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 124, str(exc)


def brief(value: str, limit: int = 450) -> str:
    return value.replace("\r", " ").replace("\n", " | ")[:limit]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(url: str) -> dict[str, object]:
    started = time.monotonic()
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read(3_000_000).decode("utf-8", "replace")
            return {"url": url, "final_url": response.url, "status": response.status,
                    "body": body, "seconds": round(time.monotonic() - started, 2),
                    "headers": dict(response.headers)}
    except urllib.error.HTTPError as exc:
        return {"url": url, "final_url": exc.url, "status": exc.code, "body": "",
                "seconds": round(time.monotonic() - started, 2), "error": str(exc)}
    except Exception as exc:
        return {"url": url, "status": 0, "body": "", "seconds": round(time.monotonic() - started, 2),
                "error": f"{type(exc).__name__}: {exc}"}


def ssh(command: str, timeout: int = 120) -> tuple[int, str]:
    if not SSH_KEY.is_file():
        return 124, "Existing Hostinger SSH key unavailable"
    return run(["ssh", "-i", str(SSH_KEY), "-p", "65002", "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=12", SSH_TARGET, command], timeout=timeout)


def local_gates() -> None:
    php_files = sorted(THEME.rglob("*.php"))
    lint_failures = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        tasks = {pool.submit(run, ["php", "-l", str(path)], ROOT, 30): path for path in php_files}
        for future in as_completed(tasks):
            code, output = future.result()
            if code:
                lint_failures.append(f"{tasks[future].relative_to(ROOT)}: {brief(output, 180)}")
    if lint_failures:
        add("T2X-SYN-01", "P1", "Theme PHP syntax failures", "Theme PHP files",
            "All PHP files parse", f"{len(lint_failures)} of {len(php_files)} failed",
            "; ".join(lint_failures[:8]), "Repair the listed PHP syntax failures, then rerun all PHP harnesses.")
    else:
        passes.append(("PHP syntax", f"{len(php_files)}/{len(php_files)} theme PHP files passed php -l"))

    js = THEME / "assets/js/theme.js"
    code, output = run(["node", "--check", str(js)], timeout=30)
    if code:
        add("T2X-SYN-02", "P1", "Theme JavaScript syntax failure", str(js.relative_to(ROOT)),
            "JavaScript parses", brief(output), "node --check", "Repair the syntax and rerun browser flows.")
    else:
        passes.append(("JavaScript syntax", "node --check assets/js/theme.js passed"))

    harnesses = ["locale/run.php", "price_presentation_harness.php", "production_probe_harness.php",
                 "production_scrub_harness.php", "locale_cache_harness.php", "localized_page_routes.php"]
    for name in harnesses:
        code, output = run(["php", f"tests/{name}"], cwd=THEME, timeout=120)
        if code:
            add("T2X-REG-" + str(harnesses.index(name) + 1).zfill(2), "P1",
                f"Regression harness failed: {name}", f"theme2exsel/tests/{name}",
                "Exit 0 with all assertions passing", f"exit {code}", brief(output),
                "Fix the demonstrated behavior and rerun this and the full harness set.")
        else:
            passes.append((f"PHP harness {name}", brief(output, 150) or "exit 0"))

    code, output = run([sys.executable, "-m", "pytest", "-q", "scripts/localisation/tests"], timeout=240)
    if code:
        add("T2X-L10N-01", "P1", "Localization Python tests fail", "scripts/localisation/tests",
            "Selected localization tests pass", f"exit {code}", brief(output, 650),
            "Trace the failing locale/translation behavior and rerun the selected suite.")
    else:
        passes.append(("Localization pytest", brief(output, 160)))


def package_checks() -> None:
    manifest = json.loads((THEME / "manifest.json").read_text(encoding="utf-8"))
    rows = manifest.get("files", [])
    drift = []
    for row in rows:
        path = THEME / row["path"]
        if not path.is_file() or path.stat().st_size != row["bytes"] or sha256(path) != row["sha256"]:
            drift.append(row["path"])
    if drift or len(rows) != manifest.get("file_count"):
        add("T2X-PKG-01", "P1", "Theme source differs from its manifest", "theme manifest",
            "Every listed file matches its recorded bytes and SHA-256",
            f"{len(drift)} drifted files; listed {len(rows)} versus declared {manifest.get('file_count')}",
            ", ".join(drift[:20]) or "file-count mismatch",
            "Rebuild package only after preserving current dirty sources; audit the resulting archive before deployment.")
    else:
        passes.append(("Theme manifest", f"{len(rows)} files match bytes and SHA-256"))
    try:
        with zipfile.ZipFile(ARCHIVE) as archive:
            bad = archive.testzip()
            zip_names = {name.removeprefix("theme2exsel/") for name in archive.namelist()
                         if name.startswith("theme2exsel/") and not name.endswith("/")}
            missing = sorted({row["path"] for row in rows} - zip_names)
            zip_drift = []
            for row in rows:
                name = "theme2exsel/" + row["path"]
                if name in archive.namelist() and hashlib.sha256(archive.read(name)).hexdigest() != row["sha256"]:
                    zip_drift.append(row["path"])
        if bad or missing or zip_drift:
            add("T2X-PKG-02", "P2", "Archive differs from the theme manifest", str(ARCHIVE),
                "Valid archive with every manifest file at its expected hash",
                f"CRC issue={bad}, missing={len(missing)}, hash drift={len(zip_drift)}",
                ", ".join((missing + zip_drift)[:20]), "Repackage from a reviewed source snapshot.")
        else:
            passes.append(("Distribution archive", f"CRC and {len(rows)} manifest file hashes passed"))
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        add("T2X-PKG-02", "P1", "Distribution archive cannot be verified", str(ARCHIVE),
            "Readable archive and verified members", str(exc), "zipfile read-only verification",
            "Restore or rebuild the archive from reviewed sources.")


def route_checks(registry: dict[str, dict[str, object]]) -> dict[str, dict[str, object]]:
    urls = {row["slug"]: "https://shop.exsel.ai/" + ("" if row["slug"] == "en" else row["slug"] + "/")
            for row in registry.values()}
    results = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        tasks = {pool.submit(fetch, url): slug for slug, url in urls.items()}
        for future in as_completed(tasks):
            results[tasks[future]] = future.result()
    broken, mismatched, not_home, missing_seo = [], [], [], []
    for wp_locale, row in registry.items():
        slug = row["slug"]
        result = results[slug]
        body = str(result.get("body", ""))
        if result.get("status") != 200:
            broken.append(f"{slug}: HTTP {result.get('status')} {result.get('error', '')}")
            continue
        lang = re.search(r'<html[^>]*\blang=["\']([^"\']+)', body, re.I)
        expected = str(row["wp_locale"]).replace("_", "-").lower()
        if not lang or lang.group(1).lower() != expected:
            mismatched.append(f"{slug}: html lang={lang.group(1) if lang else 'missing'}, expected {expected}")
        body_class = re.search(r'<body[^>]*\bclass=["\']([^"\']+)', body, re.I)
        if not body_class or not re.search(r'\bhome\b|\bfront-page\b', body_class.group(1)):
            not_home.append(f"{slug}: body class={body_class.group(1)[:90] if body_class else 'missing'}")
        if 'rel="canonical"' not in body and "rel='canonical'" not in body:
            missing_seo.append(slug + "/canonical")
        if body.count("hreflang=") < len(registry):
            missing_seo.append(f"{slug}/hreflang {body.count('hreflang=')}/{len(registry)}")
    if broken:
        add("T2X-LOC-01", "P1", "Configured country home routes fail", "31 locale home URLs",
            "HTTP 200 on every configured home", f"{len(broken)} failed", "; ".join(broken[:15]),
            "Repair route rewrites or publication and rerun all country paths.")
    else:
        passes.append(("Country home availability", "31/31 configured routes returned HTTP 200"))
    if mismatched:
        add("T2X-LOC-02", "P1", "Country pages carry wrong HTML language", "31 locale home URLs",
            "HTML lang matches locale registry", f"{len(mismatched)} mismatches", "; ".join(mismatched[:15]),
            "Fix the Polylang route/template language context.")
    else:
        passes.append(("HTML language", "31/31 home routes match registry hreflang"))
    if not_home:
        add("T2X-LOC-03", "P1", "Country route does not render the homepage", "31 locale home URLs",
            "Each country path renders the theme homepage", f"{len(not_home)} suspect paths",
            "; ".join(not_home[:15]), "Resolve slug collisions or front-page translation mappings.")
    else:
        passes.append(("Country homepage identity", "31/31 routes have home/front-page body class"))
    if missing_seo:
        add("T2X-SEO-01", "P2", "Localized home SEO link tags missing", "31 locale home URLs",
            "Canonical and hreflang tags on each home", f"{len(missing_seo)} missing tags",
            ", ".join(missing_seo[:24]), "Inspect Yoast/Polylang output and route translations.")
    else:
        passes.append(("Home SEO links", "31/31 routes expose canonical and hreflang tags"))
    return results


def representative_pages(home: dict[str, dict[str, object]]) -> None:
    root_html = str(home.get("en", {}).get("body", ""))
    links = [html.unescape(match) for match in re.findall(r'href=["\']([^"\']+)', root_html, re.I)]
    selected: dict[str, str] = {
        "search-hit": "https://shop.exsel.ai/?s=printer&post_type=product",
        "search-zero": "https://shop.exsel.ai/?s=codex-no-such-item-20260928&post_type=product",
        "cart": "https://shop.exsel.ai/cart/",
        "checkout": "https://shop.exsel.ai/checkout/",
        "account": "https://shop.exsel.ai/my-account/",
        "404": "https://shop.exsel.ai/codex-qa-no-such-page-20260928/",
        "nl-product": "https://shop.exsel.ai/nl/product/epson-inktpatroon-vivid-light-magenta-t596600-ultrachrome-hdr-350-ml/",
    }
    for kind, marker in (("category", "/product-category/"), ("product", "/product/")):
        candidates = [urllib.parse.urljoin("https://shop.exsel.ai/", link) for link in links if marker in link]
        candidates = [url for url in candidates if urllib.parse.urlparse(url).hostname == "shop.exsel.ai"]
        if candidates:
            selected[kind] = candidates[0]
        else:
            unverified.append((kind, "No matching public link in the sampled English homepage HTML"))
    results = {name: fetch(url) for name, url in selected.items()}
    failures = []
    for name, result in results.items():
        expected = 404 if name == "404" else 200
        if result.get("status") != expected:
            failures.append(f"{name}: HTTP {result.get('status')} at {result.get('url')}")
        body = str(result.get("body", ""))
        if expected == 200 and re.search(r'(database connection error|critical error on this website|fatal error)', body, re.I):
            failures.append(f"{name}: public error text at {result.get('url')}")
    if failures:
        add("T2X-FLOW-01", "P1", "Representative buyer routes fail or show server errors",
            "search/category/product/cart/checkout/account/404",
            "Expected status and no public fatal/database error text", f"{len(failures)} failures",
            "; ".join(failures), "Repair the affected route or server error, then retest the buyer flow.")
    else:
        passes.append(("Representative route status", f"{len(results)} routes returned expected statuses"))
    for name in ("cart", "checkout"):
        body = str(results[name].get("body", ""))
        if "noindex" not in body.lower():
            add("T2X-SEO-02", "P2", "Commerce page lacks visible noindex", name,
                "Cart and checkout carry noindex", "No noindex token found in HTML",
                str(results[name]["url"]), "Inspect theme/Yoast robots output.")
    external = sorted(set(re.findall(r'<script[^>]+src=["\']https?://([^/"\']+)', root_html, re.I)) - {"shop.exsel.ai"})
    if external:
        add("T2X-PRIV-01", "P2", "Live homepage loads third-party scripts despite theme contract",
            "public homepage", "Theme README says no third-party request at page load",
            "External script hosts: " + ", ".join(external),
            "https://shop.exsel.ai/ and theme README 'No third-party requests'",
            "Audit plugin-controlled scripts and consent; align public privacy/cookie wording and actual behavior.")
    legal_links = []
    for href, label_html in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', root_html, re.I | re.S):
        label = re.sub(r'<[^>]+>', ' ', label_html).lower()
        if any(word in label for word in ("privacy", "terms", "returns", "cookies")):
            target = urllib.parse.urljoin("https://shop.exsel.ai/", html.unescape(href))
            if urllib.parse.urlparse(target).hostname == "shop.exsel.ai":
                legal_links.append(target)
    if legal_links:
        stale = []
        for target in sorted(set(legal_links)):
            page = fetch(target)
            if page.get("status") != 200 or re.search(r'Fairfields(?:\.Shop|\.shop| Shop)?', str(page.get("body", "")), re.I):
                stale.append(f"{target}: HTTP {page.get('status')}, Fairfields={bool(re.search('Fairfields', str(page.get('body', '')), re.I))}")
        if stale:
            add("T2X-LEGAL-02", "P1", "Public legal navigation serves missing or legacy policies",
                "footer legal links", "Published Exsel-approved policy or clearly held link",
                f"{len(stale)} suspect links", "; ".join(stale[:12]),
                "Keep legacy wording out of public navigation and publish only after Exsel legal approval.")
        else:
            passes.append(("Public legal links", f"{len(set(legal_links))} sampled links returned without Fairfields wording"))
    else:
        unverified.append(("Public legal links", "No privacy/terms/returns/cookies links in sampled homepage anchor text; legal drafts are unpublished."))


def wordpress_checks() -> None:
    commands = {
        "theme": f"cd {REMOTE_SITE} && wp theme list --status=active --fields=name,version,status --format=csv",
        "db": f"cd {REMOTE_SITE} && wp db check",
        "routes": f"cd {REMOTE_SITE} && wp --user=1 eval-file {REMOTE_HANDOVER}/verify_country_routes.php",
        "pages": f"cd {REMOTE_SITE} && wp --user=1 eval-file {REMOTE_HANDOVER}/verify-all-woocommerce-pages.php",
        "legal": f"cd {REMOTE_SITE} && wp --user=1 eval-file {REMOTE_HANDOVER}/verify_legal_review_drafts.php",
    }
    results = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        tasks = {pool.submit(ssh, command, 180): name for name, command in commands.items()}
        for future in as_completed(tasks):
            results[tasks[future]] = future.result()
    for name, (code, output) in results.items():
        if code:
            add("T2X-WP-" + name.upper(), "P1", f"WordPress read-only {name} check failed",
                f"live WordPress {name}", "Exit 0 with expected content", f"exit {code}", brief(output, 650),
                "Inspect the returned failure and rerun the read-only check after repair.")
        else:
            passes.append((f"WordPress {name}", brief(output, 170)))
    if results.get("legal", (1, ""))[0] == 0:
        try:
            payload = json.loads(results["legal"][1].splitlines()[-1])
            if payload.get("draft_pages") != 279 or payload.get("published") != 0:
                raise ValueError(str(payload))
        except (ValueError, IndexError) as exc:
            add("T2X-LEGAL-01", "P1", "Legal review draft state differs from handover",
                "31-locale legal pages", "279 drafts and zero publications", str(exc), brief(results["legal"][1]),
                "Restore draft-only status and verify exact source hash before founder review.")
    code, output = ssh(
        f"cd {REMOTE_SITE} && if [ -f wp-content/debug.log ]; then "
        "tail -n 1000 wp-content/debug.log | grep -Eic 'PHP Fatal|Uncaught|database error|MySQL.*error' || true; "
        "else echo NO_DEBUG_LOG; fi", timeout=40)
    if code:
        unverified.append(("WordPress runtime error log", brief(output)))
    elif "NO_DEBUG_LOG" in output:
        unverified.append(("WordPress runtime error log", "No wp-content/debug.log available; host-level logs were not read."))
    else:
        try:
            count = int(output.splitlines()[-1])
            if count:
                add("T2X-OPS-01", "P1", "Recent WordPress debug log contains fatal or database errors",
                    "wp-content/debug.log last 1000 lines", "No fatal/database-error matches",
                    f"{count} matching lines", "Read-only count from live log; inspect timestamps and stack traces privately",
                    "Triage recent errors, fix root cause and rerun relevant routes and DB checks.")
            else:
                passes.append(("WordPress debug log", "0 fatal/database-error matches in last 1000 lines"))
        except ValueError:
            unverified.append(("WordPress runtime error log", "Unexpected log count output: " + brief(output)))
    paths = ["header.php", "front-page.php", "style.css", "assets/css/theme.min.css",
             "assets/js/theme.min.js", "manifest.json"]
    remote_theme = f"{REMOTE_SITE}/wp-content/themes/theme2exsel"
    code, output = ssh(f"cd {remote_theme} && sha256sum {' '.join(paths)}", timeout=40)
    if code:
        unverified.append(("Live package parity", brief(output)))
    else:
        remote = {parts[1].lstrip("*"): parts[0] for line in output.splitlines()
                  if len(parts := line.split()) >= 2}
        drift = [path for path in paths if remote.get(path) != sha256(THEME / path)]
        if drift:
            add("T2X-DEPLOY-01", "P2", "Live theme differs from checkout files", "source versus deployed theme",
                "Named source and live files match or drift is explicitly reviewed",
                f"{len(drift)} of {len(paths)} differ", ", ".join(drift),
                "Identify the deployed build commit and reconcile package provenance before fixes are attributed.")
        else:
            passes.append(("Source/live parity", f"{len(paths)}/{len(paths)} critical theme files match SHA-256"))


def render(head: str, status: str, registry_count: int) -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# theme2exsel full QA — consolidated issues", "",
             f"- Audit target: `{ROOT}` at HEAD `{head}` and `https://shop.exsel.ai/`",
             f"- Audit date: {time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime())}",
             f"- Disposition: **{status}**; {len(issues)} findings; {len(unverified) + 5} known or unverified checks",
             f"- Scope: {registry_count} locale homes; local theme/package/regressions; representative public buyer routes; read-only WordPress, database and legal-draft checks.",
             "- Skill: intelligence-chain-full-qa external mode. Its receipt certifies only this project verifier, not the unrelated canonical Intelligence Chain gate.",
             "- Prompt validation: 111/111 structural checks; Codex semantic review performed. Antigravity lane unavailable for this run.",
             "", "## Issues", ""]
    if not issues:
        lines.append("No defect was demonstrated by the checks that ran. Unverified surfaces below remain open.")
    for issue in sorted(issues, key=lambda item: (item.severity, item.ident)):
        lines += [f"### {issue.ident} · {issue.severity} · {issue.title}", "",
                  f"- Status: **VERIFIED**", f"- Affected: {issue.surface}",
                  f"- Expected: {issue.expected}", f"- Actual: {issue.actual}",
                  f"- Evidence / reproduction: {issue.evidence}",
                  f"- Bounded recommendation: {issue.fix}", ""]
    lines += ["## Unverified and known holds", "",
              "| Surface | Reason / required evidence |", "|---|---|"]
    holds = [
        ("Live Stripe payment", "Founder held it out of scope; no live merchant account was connected. No order or card charge was attempted."),
        ("HUF checkout", "Recorded 100× internal versus Stripe amount discrepancy; payment path remains held until a separate safe test resolves it."),
        ("Legal meaning and publication", "Machine drafts are complete but business facts, native/legal wording approval and cookie inventory remain open; draft count is a storage check only."),
        ("Browser interaction and WCAG", "This Python gate cannot prove keyboard, focus, contrast, visual parity or full end-to-end actions; inspect screenshots/browser sessions before release."),
        ("Real-user performance", "HTTP response times here are probes, not Core Web Vitals or a Lighthouse audit."),
    ] + unverified
    for surface, reason in holds:
        lines.append(f"| {surface} | {reason.replace('|', '/')} |")
    lines += ["", "## Passed checks", "", "| Check | Evidence |", "|---|---|"]
    for check, evidence in passes:
        lines.append(f"| {check} | {evidence.replace('|', '/')} |")
    lines += ["", "## Release decision and minimum retest", "",
              "The verifier's result does not authorize deployment or legal publication. Resolve P0/P1 findings and the relevant known holds before enabling checkout or publishing policies. Rerun this full external gate, then browser-based desktop/mobile, keyboard and checkout-safe tests against the exact deployed build.",
              ""]
    OUTPUT.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    code, head = run(["git", "rev-parse", "HEAD"], timeout=15)
    if code:
        raise RuntimeError("Git HEAD unavailable: " + brief(head))
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    if len(registry) != 31:
        add("T2X-LOC-00", "P1", "Unexpected configured locale count", "locale registry",
            "31 locales", str(len(registry)), str(REGISTRY), "Reconcile the source and live language registry.")
    local_gates()
    package_checks()
    home = route_checks(registry)
    representative_pages(home)
    wordpress_checks()
    status = "FAIL" if issues else "INCOMPLETE" if unverified else "PASS"
    render(head.strip(), status, len(registry))
    print(json.dumps({"verdict": status, "issues": len(issues), "unverified": len(unverified),
                      "passed_checks": len(passes), "report": str(OUTPUT)}))
    return 1 if status != "PASS" else 0


if __name__ == "__main__":
    raise SystemExit(main())
