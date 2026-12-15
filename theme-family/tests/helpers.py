"""Shared helpers: run the PHP harnesses against the real theme/plugin code."""
import json
import pathlib
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO = ROOT.parent
PHP = "php"
SITES = ["P1", "P10", "P4", "P5", "P6", "P7", "P8", "P9"]


def profile(sid):
    return json.loads((ROOT / "config" / "sites" / (sid + ".json")).read_text(encoding="utf-8"))


def _run(script, opts):
    res = subprocess.run([PHP, "-d", "display_errors=stderr", "-d", "error_reporting=E_ALL", str(ROOT / "tests" / "php" / script), json.dumps(opts)], capture_output=True, text=True, timeout=60)
    return res


def render(sid, page=None, **kw):
    """HTML of the home page (page None) or a profile page, with stderr asserted empty."""
    p = profile(sid)
    opts = {"slug": p["slug"], "site_id": sid, "bridge": True, "pages": [pg["slug"] for pg in p["pages"]]}
    opts.update(direct(p))
    if page is None and "shortcode" not in kw:
        opts["front"] = True
    else:
        opts["post_name"] = page
    opts.update(kw)
    res = _run("render.php", opts)
    if res.returncode != 0 or res.stderr.strip():
        raise AssertionError("render %s %s failed: %s" % (sid, page, (res.stderr or res.stdout)[-2000:]))
    return res.stdout


def direct(p):
    """A parent_direct site (P1) runs the parent itself as the active stylesheet."""
    if p["home"]["template"] == "parent_direct":
        return {"child_dir": str(ROOT / "base" / "theme2exsel")}
    if p["home"]["template"] == "existing_child":
        # the real, unmodified existing child from sources/ (read-only) plus the live mu-plugins
        return {"child_dir": str(REPO / p["home"]["theme_source"]), "ys_orders": []}
    return {}


def probe(sid, what, **kw):
    p = profile(sid)
    opts = {"slug": p["slug"], "site_id": sid, "bridge": True, "probe": what}
    opts.update(direct(p))
    opts.update(kw)
    res = _run("render.php", opts)
    if res.returncode != 0 or res.stderr.strip():
        raise AssertionError(res.stderr[-2000:])
    return json.loads(res.stdout)


def rest(sid, **kw):
    p = profile(sid)
    opts = {"slug": p["slug"], "site_id": sid, "bridge": True}
    opts.update(direct(p))
    opts.update(kw)
    res = _run("rest.php", opts)
    if res.returncode != 0 or res.stderr.strip():
        raise AssertionError(res.stderr[-2000:] or res.stdout[-2000:])
    return json.loads(res.stdout)
