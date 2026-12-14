"""P0 hosting probes for the dynamic merchandising connector (founder-approved D6, 2026-10-25).

Writes two throwaway probe directories on dev.fairfields.shop ONLY and runs:
  P1 ESI      does LiteSpeed on this host assemble <esi:include> blocks inside a cached page,
              and can one block be purged by tag while the page around it stays cached?
  P2 tags     public caching of an HTML slot and a JSON manifest, selective purge by tag,
              stale purge
  P3 latency  p50/p95 from the Hostinger server to Supabase (DM CRM is ap-northeast-1)
Then it purges every probe tag, deletes both probe directories and checks they are gone.

Strategy: research/merchandising/Dynamic-Merchandising-Connector-Strategy-2026-10-25.md section 13.

USAGE
    python research/merchandising/probes/hosting_probes.py --target dev

CREDENTIALS (.env.local; never echoed): WP_SSH_HOST / WP_SSH_PORT / WP_SSH_USER /
WP_SSH_PASSWORD_ENVISION, WP_DEV_DOCROOT, WP_DEV_URL (+ the WP_DEV_DB_* keys the reused
dev-clone Target guard checks). No key or token is written to the host.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

import paramiko
import requests

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "integrations" / "wp_theme"))
from devclone_provision import Target, load_env_local, need  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
DEV_URL = "https://dev.fairfields.shop"
DEV_DOCROOT_SUFFIX = "/domains/dev.fairfields.shop/public_html"
TAGS = ("t2xprobe_slot_a", "t2xprobe_manifest", "t2xprobe_outer", "t2xprobe_frag")
HEADERS_KEPT = (
    "x-litespeed-cache", "x-litespeed-cache-control", "x-litespeed-tag", "x-hcdn-cache-status",
    "x-hcdn-upstream-rt", "age", "content-type", "cache-control",
)
LATENCY_SAMPLES = 30

PHP_NOCACHE = "header('X-LiteSpeed-Cache-Control: no-cache');\n"


def php_cached(tag: str, extra: str = "") -> str:
    return (
        f"header('X-LiteSpeed-Cache-Control: public,max-age=600{extra}');\n"
        f"header('X-LiteSpeed-Tag: {tag}');\n"
    )


def web_files(base: str) -> dict[str, str]:
    """Probe pages served from the dev docroot. `base` is the URL path of the probe dir."""
    stamp = "sprintf('%.6f', microtime(true))"
    purge_all = ", ".join(f"tag={t}" for t in TAGS)
    return {
        "info.php": (
            "<?php\n" + PHP_NOCACHE + "header('Content-Type: application/json');\n"
            "$out = array('php' => PHP_VERSION);\n"
            "foreach (array('SERVER_SOFTWARE', 'X-LSCACHE', 'LSWS_EDITION') as $k) {\n"
            "    $out[$k] = isset($_SERVER[$k]) ? $_SERVER[$k] : null;\n"
            "}\n"
            "echo json_encode($out);\n"
        ),
        "slot.php": (
            "<?php\n" + php_cached("t2xprobe_slot_a")
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo 'slot_a rendered=' . {stamp};\n"
        ),
        "manifest.php": (
            "<?php\n" + php_cached("t2xprobe_manifest")
            + "header('Content-Type: application/json');\n"
            f"echo json_encode(array('rendered' => {stamp}));\n"
        ),
        "purge_slot.php": (
            "<?php\n" + PHP_NOCACHE + "header('X-LiteSpeed-Purge: tag=t2xprobe_slot_a');\n"
            "echo 'purged slot_a';\n"
        ),
        "purge_slot_stale.php": (
            "<?php\n" + PHP_NOCACHE + "header('X-LiteSpeed-Purge: stale,tag=t2xprobe_slot_a');\n"
            "echo 'stale-purged slot_a';\n"
        ),
        "outer.php": (
            "<?php\n" + php_cached("t2xprobe_outer", ",esi=on")
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo '<p>outer=' . {stamp} . '</p>';\n"
            f"echo '<p><esi:include src=\"{base}/frag_live.php\" /></p>';\n"
            f"echo '<p><esi:include src=\"{base}/frag_slot.php\" /></p>';\n"
        ),
        "frag_live.php": "<?php\n" + PHP_NOCACHE + f"echo 'live=' . {stamp};\n",
        "frag_slot.php": "<?php\n" + php_cached("t2xprobe_frag") + f"echo 'fragslot=' . {stamp};\n",
        "purge_frag.php": (
            "<?php\n" + PHP_NOCACHE + "header('X-LiteSpeed-Purge: tag=t2xprobe_frag');\n"
            "echo 'purged frag';\n"
        ),
        "purge_all.php": (
            "<?php\n" + PHP_NOCACHE + f"header('X-LiteSpeed-Purge: {purge_all}');\n"
            "echo 'purged all probe tags';\n"
        ),
        # P1b: the LSCache plugin's own include markup (single quotes, cache-control attr), and
        # ESI on a page the cache does not store (the plugin's DONOTCACHEPAGE form).
        "outer_plugin_form.php": (
            "<?php\n" + php_cached("t2xprobe_outer", ",esi=on")
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo '<p>outer=' . {stamp} . '</p>';\n"
            f"echo \"<p><esi:include src='{base}/frag_live.php' cache-control='private,no-vary' /></p>\";\n"
        ),
        "outer_nocache.php": (
            "<?php\nheader('X-LiteSpeed-Cache-Control: no-cache,esi=on');\n"
            "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo '<p>outer=' . {stamp} . '</p>';\n"
            f"echo '<p><esi:include src=\"{base}/frag_live.php\" /></p>';\n"
        ),
        "ini.php": (
            "<?php\n" + PHP_NOCACHE + "header('Content-Type: application/json');\n"
            "echo json_encode(array('zlib.output_compression' => ini_get('zlib.output_compression'),\n"
            "    'output_buffering' => ini_get('output_buffering')));\n"
        ),
        # P1c: a cached ESI page that only ever sees origin requests, and the request headers the
        # origin receives (names, plus the values of the three that announce a proxy or ESI support).
        "outer_origin.php": (
            "<?php\n" + php_cached("t2xprobe_outer", ",esi=on")
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo '<p>outer=' . {stamp} . '</p>';\n"
            f"echo '<p><esi:include src=\"{base}/frag_live.php\" /></p>';\n"
        ),
        "hdrs.php": (
            "<?php\n" + PHP_NOCACHE + "header('Content-Type: application/json');\n"
            "$names = array();\n"
            "foreach ($_SERVER as $k => $v) { if (strpos($k, 'HTTP_') === 0) { $names[] = $k; } }\n"
            "sort($names);\n"
            "$shown = array();\n"
            "foreach (array('HTTP_SURROGATE_CAPABILITY', 'HTTP_VIA', 'HTTP_CDN_LOOP') as $k) {\n"
            "    $shown[$k] = isset($_SERVER[$k]) ? $_SERVER[$k] : null;\n"
            "}\n"
            "echo json_encode(array('header_names' => $names, 'values' => $shown));\n"
        ),
        # P2c: origin cache on, Hostinger CDN told not to keep a copy. If the CDN never HITs while
        # LiteSpeed does, a purge (veto) takes effect at once instead of after the CDN's own hold.
        "origin_only.php": (
            "<?php\n" + php_cached("t2xprobe_slot_a")
            + "header('Cache-Control: no-cache, private');\n"
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo 'origin_only rendered=' . {stamp};\n"
        ),
        # P2b: is a Hostinger CDN (hcdn) copy dropped when LiteSpeed purges the tag?
        "cdn_slot.php": (
            "<?php\n" + php_cached("t2xprobe_slot_a")
            + "header('Content-Type: text/html; charset=UTF-8');\n"
            f"echo 'cdn_slot rendered=' . {stamp};\n"
        ),
    }


LATENCY_PHP = r"""<?php
$n = isset($argv[1]) ? (int) $argv[1] : 30;
$base = 'https://xatuihgeerszhybqlzyn.supabase.co';
$http = array(
    'edge_fn_health_default_region' => array($base . '/functions/v1/crm-api/health', array()),
    'edge_fn_health_forced_tokyo' => array($base . '/functions/v1/crm-api/health', array('x-region: ap-northeast-1')),
    'rest_gateway_no_key' => array($base . '/rest/v1/', array()),
);
$tcp = array(
    'pooler_tcp_tokyo_dm_crm' => array('aws-0-ap-northeast-1.pooler.supabase.com', 5432),
    'pooler_tcp_us_east_1' => array('aws-1-us-east-1.pooler.supabase.com', 5432),
);
function stats($a) {
    sort($a);
    $c = count($a);
    $p = function ($q) use ($a, $c) { return $a[max(0, (int) ceil($q * $c) - 1)]; };
    return array('n' => $c, 'p50_ms' => round($p(0.50) * 1000, 1), 'p95_ms' => round($p(0.95) * 1000, 1),
        'max_ms' => round($a[$c - 1] * 1000, 1), 'min_ms' => round($a[0] * 1000, 1));
}
$out = array('samples' => $n);
foreach ($http as $name => $t) {
    foreach (array('cold', 'warm') as $mode) {
        $total = array(); $tls = array(); $codes = array(); $hdrs = null; $h = null;
        for ($i = 0; $i < $n; $i++) {
            if ($mode === 'cold' || $h === null) { $h = curl_init(); }
            curl_setopt_array($h, array(CURLOPT_URL => $t[0], CURLOPT_HTTPHEADER => $t[1],
                CURLOPT_RETURNTRANSFER => true, CURLOPT_HEADER => true, CURLOPT_TIMEOUT => 20));
            $resp = curl_exec($h);
            $total[] = curl_getinfo($h, CURLINFO_TOTAL_TIME);
            $tls[] = curl_getinfo($h, CURLINFO_APPCONNECT_TIME);
            $code = (string) curl_getinfo($h, CURLINFO_HTTP_CODE);
            $codes[$code] = isset($codes[$code]) ? $codes[$code] + 1 : 1;
            if ($hdrs === null && is_string($resp)) {
                $hs = substr($resp, 0, curl_getinfo($h, CURLINFO_HEADER_SIZE));
                $hdrs = array();
                foreach (preg_split('/\r?\n/', $hs) as $line) {
                    if (preg_match('/^(x-sb-[^:]*|sb-[^:]*|x-served-by|x-region|server|cf-ray|x-deno[^:]*):\s*(.*)$/i', $line, $m)) {
                        $hdrs[strtolower($m[1])] = trim($m[2]);
                    }
                }
            }
        }
        $s = stats($total);
        $s['tls_handshake_p50_ms'] = stats($tls)['p50_ms'];
        $s['status_codes'] = $codes;
        $s['response_headers'] = $hdrs;
        $out[$name . '__' . $mode] = $s;
    }
}
foreach ($tcp as $name => $t) {
    $ip = gethostbyname($t[0]);
    $times = array(); $fail = 0;
    for ($i = 0; $i < $n; $i++) {
        $t0 = microtime(true);
        $sock = @fsockopen($ip, $t[1], $errno, $errstr, 10);
        $times[] = microtime(true) - $t0;
        if ($sock) { fclose($sock); } else { $fail++; }
    }
    $s = stats($times);
    $s['connect_failures'] = $fail;
    $out[$name] = $s;
}
echo json_encode($out);
"""


def remote_read_only(client: paramiko.SSHClient, cmd: str) -> str:
    _i, o, e = client.exec_command(cmd, timeout=180)
    out = o.read().decode("utf-8", errors="replace").strip()
    err = e.read().decode("utf-8", errors="replace").strip()
    return out if out else err


def fetch(url: str) -> dict[str, object]:
    t0 = time.perf_counter()
    r = requests.get(url, timeout=30, allow_redirects=False)
    return {
        "status": r.status_code,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "headers": {k: r.headers[k] for k in HEADERS_KEPT if k in r.headers},
        "body": r.text[:400],
    }


def value(body: str, key: str) -> str | None:
    m = re.search(rf"{key}=([0-9.]+)", body)
    return m.group(1) if m else None


def run_p2(url: str, log: list[dict[str, object]]) -> dict[str, object]:
    def step(name: str, path: str) -> dict[str, object]:
        rec = {"step": name, **fetch(url + path)}
        log.append(rec)
        return rec

    s1, s2, s3 = (step(f"slot#{i}", "/slot.php") for i in (1, 2, 3))
    m1, m2 = step("manifest#1", "/manifest.php"), step("manifest#2", "/manifest.php")
    step("purge_slot", "/purge_slot.php")
    s4, m3 = step("slot#4 after tag purge", "/slot.php"), step("manifest#3 after slot purge", "/manifest.php")
    s5 = step("slot#5", "/slot.php")
    step("purge_slot_stale", "/purge_slot_stale.php")
    s6 = step("slot#6 after stale purge", "/slot.php")
    time.sleep(1.5)
    s7 = step("slot#7", "/slot.php")
    s8 = step("slot#8", "/slot.php")
    return {
        "html_cached": s2["body"] == s1["body"] == s3["body"],
        "json_cached": m1["body"] == m2["body"],
        "tag_purge_refreshed_slot": s4["body"] != s3["body"],
        "tag_purge_left_manifest_cached": m3["body"] == m2["body"],
        "slot_recached_after_purge": s5["body"] == s4["body"],
        "stale_purge_first_request_served": "stale copy" if s6["body"] == s5["body"] else "fresh copy",
        "stale_purge_refreshed_by_second_request": s7["body"] != s5["body"] or s8["body"] != s5["body"],
    }


def run_p1(url: str, log: list[dict[str, object]]) -> dict[str, object]:
    recs = []
    for i in (1, 2, 3):
        rec = {"step": f"outer#{i}", **fetch(url + "/outer.php")}
        log.append(rec)
        recs.append(rec)
        time.sleep(1.1)
    log.append({"step": "purge_frag", **fetch(url + "/purge_frag.php")})
    for i in (4, 5):
        rec = {"step": f"outer#{i} after frag purge", **fetch(url + "/outer.php")}
        log.append(rec)
        recs.append(rec)
        time.sleep(1.1)
    bodies = [str(r["body"]) for r in recs]
    outer = [value(b, "outer") for b in bodies]
    live = [value(b, "live") for b in bodies]
    frag = [value(b, "fragslot") for b in bodies]
    return {
        "esi_tag_left_raw_in_html": any("<esi:include" in b for b in bodies),
        "outer_values": outer,
        "live_block_values": live,
        "cached_block_values": frag,
        "outer_stayed_cached": len(set(outer)) == 1 and outer[0] is not None,
        "live_block_rendered_per_request": None not in live and len(set(live)) == len(live),
        "cached_block_held_before_purge": None not in frag[:3] and len(set(frag[:3])) == 1,
        "cached_block_refreshed_alone_by_tag_purge": (
            None not in frag and frag[3] != frag[2] and outer[3] == outer[2]
        ),
    }


def fetch_origin(url: str, origin_ip: str) -> dict[str, object]:
    """Same request sent straight to the origin server, bypassing the Hostinger CDN."""
    host = url.split("//")[1].split("/")[0]
    t0 = time.perf_counter()
    proc = subprocess.run(
        ["curl", "-sS", "-i", "--max-time", "30", "--resolve", f"{host}:443:{origin_ip}", url],
        capture_output=True, timeout=40,
    )
    raw = proc.stdout.decode("utf-8", errors="replace")
    head, _, body = raw.partition("\r\n\r\n")
    status = re.search(r"^HTTP/\S+ (\d+)", head)
    headers = {
        k.lower(): v.strip() for k, v in re.findall(r"^([A-Za-z0-9-]+):(.*)$", head, re.M)
        if k.lower() in HEADERS_KEPT or k.lower() == "server"
    }
    return {
        "status": int(status.group(1)) if status else None,
        "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
        "headers": headers,
        "body": body[:400] if body else proc.stderr.decode("utf-8", errors="replace")[:400],
    }


def run_p1b(url: str, origin_ip: str, log: list[dict[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {"php_ini": fetch(url + "/ini.php")["body"]}
    for page in ("outer_plugin_form.php", "outer_nocache.php"):
        for via, getter in (("cdn", lambda u: fetch(u)), ("origin", lambda u: fetch_origin(u, origin_ip))):
            recs = []
            for i in (1, 2):
                rec = {"step": f"p1b {page} via {via} #{i}", **getter(f"{url}/{page}")}
                log.append(rec)
                recs.append(rec)
                time.sleep(1.1)
            out[f"{page} via {via}"] = {
                "status": [r["status"] for r in recs],
                "esi_tag_left_raw": any("<esi:include" in str(r["body"]) for r in recs),
                "live_values": [value(str(r["body"]), "live") for r in recs],
            }
    return out


def run_p1c(url: str, origin_ip: str, log: list[dict[str, object]]) -> dict[str, object]:
    recs = []
    for i in (1, 2, 3):
        rec = {"step": f"p1c outer_origin via origin #{i}", **fetch_origin(f"{url}/outer_origin.php", origin_ip)}
        log.append(rec)
        recs.append(rec)
        time.sleep(1.1)
    outer = [value(str(r["body"]), "outer") for r in recs]
    live = [value(str(r["body"]), "live") for r in recs]
    return {
        "origin_cache_status": [r["headers"].get("x-litespeed-cache") for r in recs],
        "esi_tag_left_raw": any("<esi:include" in str(r["body"]) for r in recs),
        "outer_stayed_cached": len(set(outer)) == 1 and outer[0] is not None,
        "live_block_rendered_per_request": None not in live and len(set(live)) == len(live),
        "request_headers_via_cdn": fetch(url + "/hdrs.php")["body"],
        "request_headers_via_origin": fetch_origin(url + "/hdrs.php", origin_ip)["body"],
    }


def run_p2b(url: str, log: list[dict[str, object]]) -> dict[str, object]:
    def step(name: str) -> dict[str, object]:
        rec = {"step": name, **fetch(url + "/cdn_slot.php")}
        log.append(rec)
        return rec

    warm, cdn_hits = [], 0
    for i in range(12):
        rec = step(f"p2b warm#{i + 1}")
        warm.append(rec)
        cdn_hits += rec["headers"].get("x-hcdn-cache-status") == "HIT"
        if cdn_hits >= 2:
            break
    before = warm[-1]["body"]
    log.append({"step": "p2b purge_slot", **fetch(url + "/purge_slot.php")})
    after = [step(f"p2b after purge#{i + 1}") for i in range(6)]
    return {
        "cdn_hits_while_warming": cdn_hits,
        "cdn_cached_html": cdn_hits > 0,
        "stale_copies_served_after_purge": sum(r["body"] == before for r in after),
        "after_purge_cdn_status": [r["headers"].get("x-hcdn-cache-status") for r in after],
    }


def run_p2c(url: str, log: list[dict[str, object]]) -> dict[str, object]:
    recs = []
    for i in range(8):
        rec = {"step": f"p2c origin_only #{i + 1}", **fetch(url + "/origin_only.php")}
        log.append(rec)
        recs.append(rec)
    log.append({"step": "p2c purge_slot", **fetch(url + "/purge_slot.php")})
    after = {"step": "p2c origin_only after purge", **fetch(url + "/origin_only.php")}
    log.append(after)
    return {
        "litespeed_hits": sum(r["headers"].get("x-litespeed-cache") == "hit" for r in recs),
        "cdn_hits": sum(r["headers"].get("x-hcdn-cache-status") == "HIT" for r in recs),
        "cdn_status": [r["headers"].get("x-hcdn-cache-status") for r in recs],
        "client_cache_control": recs[-1]["headers"].get("cache-control"),
        "purge_refreshed_at_once": after["body"] != recs[-1]["body"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--target", required=True, choices=["dev"])
    ap.parse_args()

    env = load_env_local()
    target = Target(env)
    if target.url != DEV_URL or not target.docroot.endswith(DEV_DOCROOT_SUFFIX):
        raise SystemExit(f"REFUSED: target is not dev.fairfields.shop ({target.url}, {target.docroot})")
    home = target.docroot.split("/domains/")[0]
    token = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    web_dir = f"{target.docroot}/xp-{token}"
    cli_dir = f"{home}/xp-cli-{token}"
    base_path = f"/xp-{token}"
    url = target.url + base_path

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(
        need(env, "WP_SSH_HOST"), port=int(env.get("WP_SSH_PORT", "22")),
        username=need(env, "WP_SSH_USER"), password=need(env, "WP_SSH_PASSWORD_ENVISION"),
        timeout=40, look_for_keys=False, allow_agent=False, banner_timeout=40, auth_timeout=40,
    )
    sftp = client.open_sftp()
    result: dict[str, object] = {"run": token, "target": target.url, "probe_url": url}
    log: list[dict[str, object]] = []
    written: dict[str, list[str]] = {web_dir: [], cli_dir: []}
    try:
        cd = f"cd '{target.docroot}'"
        result["context"] = {
            "active_plugins": remote_read_only(client, f"{cd} && wp plugin list --status=active --fields=name,version --format=csv"),
            "lscache_esi_option": remote_read_only(client, f"{cd} && wp option get litespeed.conf.esi"),
            "lscache_cache_rest_option": remote_read_only(client, f"{cd} && wp option get litespeed.conf.cache-rest"),
            "htaccess_litespeed_lines": remote_read_only(client, f"{cd} && grep -n -i 'CacheLookup\\|LSCACHE\\|LiteSpeed' .htaccess | head -12"),
        }
        for d, files in ((web_dir, web_files(base_path)), (cli_dir, {"latency.php": LATENCY_PHP})):
            sftp.mkdir(d, 0o755)
            for name, body in files.items():
                with sftp.open(f"{d}/{name}", "w") as fh:
                    fh.write(body)
                sftp.chmod(f"{d}/{name}", 0o644)
                written[d].append(name)

        result["info"] = fetch(url + "/info.php")
        result["p2"] = run_p2(url, log)
        result["p1"] = run_p1(url, log)
        result["p1b"] = run_p1b(url, need(env, "WP_SSH_HOST"), log)
        result["p1c"] = run_p1c(url, need(env, "WP_SSH_HOST"), log)
        result["p2b"] = run_p2b(url, log)
        result["p2c"] = run_p2c(url, log)
        raw =remote_read_only(client, f"php '{cli_dir}/latency.php' {LATENCY_SAMPLES}")
        try:
            result["p3"] = json.loads(raw)
        except json.JSONDecodeError:
            result["p3"] = {"error": raw[:2000]}
    finally:
        cleanup: dict[str, object] = {"purge_all": fetch(url + "/purge_all.php") if written[web_dir] else None}
        for d, names in written.items():
            for name in names:
                sftp.remove(f"{d}/{name}")
            if names or d in (web_dir, cli_dir):
                try:
                    sftp.rmdir(d)
                except OSError:
                    pass
        cleanup["dirs_left"] = remote_read_only(client, f"ls -d '{web_dir}' '{cli_dir}' 2>/dev/null; echo done")
        cleanup["after_delete"] = {
            p: fetch(url + p)["status"]
            for p in ("/slot.php", "/manifest.php", "/outer.php", "/outer_plugin_form.php", "/cdn_slot.php",
                      "/origin_only.php")
        }
        result["cleanup"] = cleanup
        sftp.close()
        client.close()

    result["fetch_log"] = log
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out = RESULTS_DIR / f"{token}.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"[probes] results -> {out.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
