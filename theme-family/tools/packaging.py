"""Shared deterministic ZIP construction for build_packages.py and verify_packages.py."""
import hashlib
import io
import json
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
FIXED_TIME = (2026, 12, 14, 0, 0, 0)
PARENT_VERSION = "1.2.5-dev-family1"
CHILD_VERSION = "1.0.0"
PLUGIN_VERSION = "1.0.0"
SITES = ["P1", "P10", "P4", "P5", "P6", "P7", "P8", "P9"]
EXCLUDE = {".gitattributes", ".DS_Store"}


def profiles():
    return {s: json.loads((ROOT / "config" / "sites" / (s + ".json")).read_text(encoding="utf-8")) for s in SITES}


def zip_tree(src, root_name):
    """Bytes of a deterministic zip of src under root_name/ (sorted, fixed time and modes)."""
    buf = io.BytesIO()
    files = sorted(p for p in src.rglob("*") if p.is_file() and p.name not in EXCLUDE)
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            info = zipfile.ZipInfo(root_name + "/" + p.relative_to(src).as_posix(), date_time=FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100644 & 0xFFFF) << 16
            info.create_system = 3
            z.writestr(info, p.read_bytes())
    return buf.getvalue()


def packages():
    """name -> (source dir, root folder)."""
    out = {
        "theme2exsel-parent-%s.zip" % PARENT_VERSION: (ROOT / "base" / "theme2exsel", "theme2exsel"),
        "theme2exsel-platform-bridge-%s.zip" % PLUGIN_VERSION: (ROOT / "plugins" / "theme2exsel-platform-bridge", "theme2exsel-platform-bridge"),
    }
    for sid, p in profiles().items():
        if p["home"]["template"] != "family":
            continue
        out["%s-%s.zip" % (p["slug"], CHILD_VERSION)] = (ROOT / "variants" / p["slug"], p["slug"])
    return out


def sha256(b):
    return hashlib.sha256(b).hexdigest()


WP_CONFIG = """<?php
// {name} ({id}) site kit: add to wp-config.php ABOVE "That's all, stop editing!".
// Server-side only. Never commit real secrets; this file holds placeholders.
define( 'T2XB_SITE_ID', '{id}' );          // selects config/sites/{id}.json in the bridge plugin
define( 'T2XB_MODE', 'production' );        // 'preview' only on a non-production staging site (labelled example data)
// define( 'T2XB_SECRET_{id}', '<64 random hex characters>' );  // signs download links; defaults to a value derived from the auth salt
// Backend contracts are PROPOSED_NOT_BACKEND_VERIFIED and unconfigured. Set an endpoint only after its
// owner publishes and verifies the contract (theme-family/plugins/theme2exsel-platform-bridge/config/module-contracts.json):
// define( 'T2XB_ENDPOINT_IDENTITY_RESOLVE', 'https://<owner-provided>' );
"""


def kit(sid, p, sums):
    direct = p["home"]["template"] != "family"
    child = None if direct else "%s-%s.zip" % (p["slug"], CHILD_VERSION)
    parent = "theme2exsel-parent-%s.zip" % PARENT_VERSION
    plugin = "theme2exsel-platform-bridge-%s.zip" % PLUGIN_VERSION
    manifest = {
        "site": sid, "name": p["brand"]["name"], "brief": p["brief"],
        "install_order": [f for f in (parent, child, plugin) if f],
        "files": {f: sums[f] for f in (parent, child, plugin) if f},
        "active_theme": {"parent_direct": "theme2exsel (parent, no child: existing mu-plugins require get_stylesheet() === 'theme2exsel')", "existing_child": "%s (existing child, kept active and not shipped here)" % p["home"].get("theme", "")}.get(p["home"]["template"], p["slug"]),
        "config_example": "wp-config-example.php",
        "instructions": "theme-family/docs/INSTALL-AND-ROLLBACK.md",
        "closed_gates": sorted(k for k, v in p["gates"].items() if not v["open"]),
        "open_gates": sorted(k for k, v in p["gates"].items() if v["open"]),
        "not_bundled": "theme2exsel Core 2.0.0 (plugin/theme2exsel-core) is not part of this kit: see docs/IMPLEMENTATION-REPORT.md, Core compatibility audit.",
    }
    return {
        "KIT.json": (json.dumps(manifest, indent=2) + "\n").encode(),
        "wp-config-example.php": WP_CONFIG.format(name=p["brand"]["name"], id=sid).encode(),
    }
