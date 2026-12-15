#!/usr/bin/env python3
"""Generate the eight thin child themes from config/sites/*.json (deterministic).

Each child holds only: style.css (WordPress header, Template: theme2exsel), functions.php
(declares family support), template stubs that hand over to the parent family layer, the site
profile, readme.txt and LICENSE. Run after editing a profile; validate_variants.py checks the
children are in sync.
"""
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "sites"
VARIANTS = ROOT / "variants"
PARENT_LICENSE = ROOT / "base" / "theme2exsel" / "LICENSE"
VERSION = "1.0.0"

HEADER = "<?php\n/**\n * Header: the parent family header part.\n *\n * @package {slug}\n */\n\ndefined( 'ABSPATH' ) || exit;\n\nget_template_part( 'template-parts/family', 'header' );\n"
FOOTER = "<?php\n/**\n * Footer: the parent family footer part.\n *\n * @package {slug}\n */\n\ndefined( 'ABSPATH' ) || exit;\n\nget_template_part( 'template-parts/family', 'footer' );\n"
FRONT = "<?php\n/**\n * Home: the profile's home sections.\n *\n * @package {slug}\n */\n\ndefined( 'ABSPATH' ) || exit;\n\nget_header();\ntheme2exsel_family_render_home();\nget_footer();\n"
PAGE = "<?php\n/**\n * A page: a profile page when the slug is one, else the parent's page template.\n *\n * @package {slug}\n */\n\ndefined( 'ABSPATH' ) || exit;\n\n$t2x_slug = (string) get_post_field( 'post_name', get_queried_object_id() );\nif ( theme2exsel_family_page( $t2x_slug ) ) {{\n\tget_header();\n\ttheme2exsel_family_render_page( $t2x_slug );\n\tget_footer();\n}} else {{\n\trequire get_template_directory() . '/page.php';\n}}\n"
FUNCTIONS = "<?php\n/**\n * {name} child theme of theme2exsel ({id}).\n *\n * Declares the family layer; everything else is the parent plus site-profile.json.\n *\n * @package {slug}\n */\n\ndefined( 'ABSPATH' ) || exit;\n\nadd_action(\n\t'after_setup_theme',\n\tstatic function () {{\n\t\tadd_theme_support( 'theme2exsel-family' );\n\t}},\n\t1\n);\n"
STYLE = "/*\nTheme Name: {name} (theme2exsel)\nTheme URI: https://{domain}/\nDescription: {name} site theme ({id}, {mode}). A child of theme2exsel 1.2.5-dev: the parent's design, with this site's navigation, pages, modules and business gates from site-profile.json. Requires the theme2exsel parent theme and the theme2exsel Platform Bridge plugin for module data; without the plugin every module shows its unavailable state.\nAuthor: Exsel AI Inc.\nTemplate: theme2exsel\nVersion: {version}\nRequires at least: 6.4\nTested up to: 7.0\nRequires PHP: 8.1\nLicense: GPL-2.0-or-later\nLicense URI: https://www.gnu.org/licenses/gpl-2.0.html\nText Domain: {slug}\n*/\n"
README = "=== {name} (theme2exsel child) ===\nRequires at least: 6.4\nRequires PHP: 8.1\nLicense: GPL-2.0-or-later\n\nChild theme for {name} ({id}). Install the theme2exsel parent first, then this child, then the theme2exsel Platform Bridge plugin. See INSTALL-AND-ROLLBACK.md in the site kit.\n\nAttribution: theme2exsel (C) 2026 Exsel AI Inc., GPL-2.0-or-later. Mulish font: SIL Open Font License (bundled in the parent).\n"


def build(profile, out):
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    fmt = dict(profile, name=profile["brand"]["name"], domain=profile["brand"].get("domain") or "localhost", version=VERSION)
    files = {
        "style.css": STYLE.format(**fmt),
        "functions.php": FUNCTIONS.format(**fmt),
        "page.php": PAGE.format(**fmt),
        "readme.txt": README.format(**fmt),
        "site-profile.json": json.dumps(profile, indent=2, ensure_ascii=False) + "\n",
    }
    if profile["home"]["template"] == "family":
        files["header.php"] = HEADER.format(**fmt)
        files["footer.php"] = FOOTER.format(**fmt)
        files["front-page.php"] = FRONT.format(**fmt)
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    shutil.copyfile(PARENT_LICENSE, out / "LICENSE")


PLUGIN = ROOT / "plugins" / "theme2exsel-platform-bridge"


def plugin_files():
    """Files the bridge plugin carries as copies of the theme-family sources."""
    pairs = []
    for path in sorted(CONFIG.glob("*.json")):
        pairs.append((path, PLUGIN / "config" / "sites" / path.name))
    for path in sorted((ROOT / "fixtures").glob("*.json")):
        pairs.append((path, PLUGIN / "fixtures" / path.name))
    pairs.append((PARENT_LICENSE, PLUGIN / "LICENSE"))
    return pairs


def main():
    check = "--check" in sys.argv
    import tempfile, filecmp
    bad = []
    for path in sorted(CONFIG.glob("*.json")):
        profile = json.loads(path.read_text(encoding="utf-8"))
        target = VARIANTS / profile["slug"]
        if profile["home"]["template"] == "parent_direct":
            # runs the parent itself (no child theme); a stale child folder is an error
            if check and target.exists():
                bad.append(profile["slug"] + " (parent_direct site must have no child)")
            elif not check and target.exists():
                shutil.rmtree(target)
            continue
        if check:
            with tempfile.TemporaryDirectory() as tmp:
                t = pathlib.Path(tmp) / profile["slug"]
                build(profile, t)
                cmp = filecmp.dircmp(t, target) if target.exists() else None
                if cmp is None or cmp.left_only or cmp.right_only or cmp.diff_files:
                    bad.append(profile["slug"])
        else:
            build(profile, target)
            print("wrote", target.relative_to(ROOT))
    for src, dst in plugin_files():
        if check:
            if not dst.exists() or dst.read_bytes() != src.read_bytes():
                bad.append(str(dst.relative_to(ROOT)))
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
    if check:
        print("in sync" if not bad else "OUT OF SYNC: " + ", ".join(bad))
        return 1 if bad else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
