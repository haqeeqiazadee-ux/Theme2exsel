"""Deploy the Theme2Exsel E5 child theme and existing service content. Dry run unless --apply.

Public-content updates only: no orders, payment settings, credentials or worker state changes.
Server-side backups precede changes; a failed activation returns to the previous theme.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import yousell_e5_build as B
import yousell_e5_content as C
import yousell_e5_render as R

ROOT = Path(__file__).resolve().parents[2]
CHILD = ROOT / "integrations/yousell/theme2exsel-services"
PARENT = ROOT / "roadmap/phase2/amazon_own/theme2exsel"
QA = ROOT / "qa/yousell-services-redesign-20261028"

PHP = r'''<?php
$d = json_decode(file_get_contents($args[0]), true);
if (home_url() !== 'https://yousell.online') { throw new Exception('Site mismatch'); }
$before = array('theme' => get_stylesheet(), 'pages' => array(), 'products' => array(), 'seo' => array());
kses_remove_filters();
$links = array();
foreach ($d['products'] as $p) {
 $ids = get_posts(array('post_type'=>'product','post_status'=>'publish','meta_key'=>'_ys_key','meta_value'=>$p['key'],'numberposts'=>1,'fields'=>'ids'));
 if (!$ids) { throw new Exception('Missing service'); }
 $id = (int)$ids[0]; $links[$p['key']] = get_permalink($id);
 $prod = wc_get_product($id);
 if ((float)$prod->get_regular_price() !== (float)$p['price']) { throw new Exception('Price changed since source snapshot'); }
 $before['products'][$id] = array('description'=>$prod->get_description(),'short'=>$prod->get_short_description(),'gate'=>get_post_meta($id,'_ys_on_sale',true));
}
$resolve = function($html) use ($links) {
 return preg_replace_callback('/\{\{product:([a-z0-9-]+)\}\}/',function($m) use($links){return $links[$m[1]] ?? $m[0];},$html);
};
foreach ($d['pages'] as $pg) {
 $post = isset($pg['id']) ? get_post($pg['id']) : get_page_by_path($pg['slug']);
 if (!$post) { throw new Exception('Missing page'); }
 $before['pages'][$post->ID] = array('content'=>$post->post_content,'template'=>get_post_meta($post->ID,'_wp_page_template',true));
}
// Back up authored public content before any mutation, outside the public docroot.
file_put_contents($args[1], wp_json_encode($before));
foreach ($d['pages'] as $pg) {
 $post = isset($pg['id']) ? get_post($pg['id']) : get_page_by_path($pg['slug']);
 $html = $resolve($pg['content']);
 $html = preg_replace_callback('/\{\{form:([a-z0-9-]+)\}\}/',function($m){
  $ids=get_posts(array('post_type'=>'wpcf7_contact_form','meta_key'=>'_ys_form','meta_value'=>$m[1],'numberposts'=>1,'fields'=>'ids'));
  if (!$ids) { throw new Exception('Missing form'); }
  return '[contact-form-7 id="'.(int)$ids[0].'"]';
 },$html);
 if (strpos($html,'{{')!==false) { throw new Exception('Unresolved content'); }
 $result=wp_update_post(wp_slash(array('ID'=>$post->ID,'post_content'=>$html)),true);
 if(is_wp_error($result)){throw new Exception('Page update failed');}
 update_post_meta($post->ID,'_wp_page_template','default');
}
foreach ($d['products'] as $p) {
 $id=url_to_postid($links[$p['key']]);$prod=wc_get_product($id);
 $prod->set_description($resolve($p['description']));$prod->set_short_description($p['short']);$prod->save();
 // Scope metadata exposes the same service anatomy as the visible page.
 update_post_meta($id,'ff_service_scope',$p['summary']);
 update_post_meta($id,'ff_deliverables',$p['delivers']);
 update_post_meta($id,'ff_prerequisites',$p['gives']);
 if(get_post_meta($id,'_ys_on_sale',true)!==$before['products'][$id]['gate']){throw new Exception('Sale gate changed');}
}
foreach ($d['seo'] as $s) {
 $id=is_int($s['page'])?$s['page']:0;
 if(!$id && strpos($s['page'],'product:')===0){$id=url_to_postid($links[substr($s['page'],8)]??'');}
 if(!$id){$pg=get_page_by_path($s['page']);$id=$pg?$pg->ID:0;}
 if($id){$before['seo'][$id]=array('title'=>get_post_meta($id,'_yoast_wpseo_title',true),'desc'=>get_post_meta($id,'_yoast_wpseo_metadesc',true));
 update_post_meta($id,'_yoast_wpseo_title',$s['title']);update_post_meta($id,'_yoast_wpseo_metadesc',$s['desc']);}
}
file_put_contents($args[1],wp_json_encode($before));
switch_theme('theme2exsel-services');
if(get_stylesheet()!=='theme2exsel-services'){throw new Exception('Activation failed');}
wp_cache_flush();do_action('litespeed_purge_all');
echo wp_json_encode(array('theme'=>get_stylesheet(),'parent'=>get_template(),'pages'=>count($before['pages']),'products'=>count($before['products']),'gates_preserved'=>true));
'''


def payload() -> dict:
    pages = B.payload("dry-run", None)["pages"]
    # Privacy, terms, checkout and the contact page retain their existing content.
    pages = [p for p in pages if p.get("slug") != "privacy-policy"]
    return {"pages": pages, "products": [dict(p, description=R.product_html(p), short=R.short_html(p)) for p in C.PACKAGES], "seo": B.SEO}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    data = payload()
    if not args.apply:
        print(json.dumps({"pages": len(data["pages"]), "packages": len(data["products"]), "child": str(CHILD), "mode": "dry-run"}))
        return 0
    QA.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = QA / "themes.zip"
    files = []
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for source, name in [(PARENT, "theme2exsel"), (CHILD, "theme2exsel-services")]:
            for p in sorted(source.rglob("*")):
                if p.is_file() and p.suffix in {".php", ".css", ".js", ".woff2", ".json", ".mo", ".po", ".png", ".txt"}:
                    rel = f"{name}/{p.relative_to(source).as_posix()}"
                    z.write(p, rel)
                    files.append({"path": rel, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
    c = B.connect()
    work = f"ys_services_{stamp}"
    old_theme = "reliable"

    def run(cmd: str, timeout: int = 90) -> str:
        _, out, err = c.exec_command(cmd, timeout=timeout)
        value = out.read().decode("utf8", errors="replace")
        code = out.channel.recv_exit_status()
        if code:
            # Do not print arbitrary WP/DB error output: it can contain connection credentials.
            raise RuntimeError(f"Remote command failed (exit {code}); inspect the private server log")
        return value.strip()

    try:
        sftp = c.open_sftp()
        sftp.mkdir(work)
        sftp.chmod(work, 0o700)
        old_theme = run(f"cd {B.DOCROOT} && wp option get stylesheet --skip-plugins --skip-themes")
        if old_theme not in {"reliable", "theme2exsel-services"}:
            raise RuntimeError("Unexpected active theme; refusing to replace it")
        # Preserve the presentation files and authored content; this task never writes order data.
        run(f"cd {B.DOCROOT}/wp-content && tar -czf ~/{work}/presentation.tgz themes mu-plugins", 180)
        sftp.put(str(archive), f"{work}/themes.zip")
        for name, content in [("apply.php", PHP), ("payload.json", json.dumps(data, ensure_ascii=False))]:
            with sftp.open(f"{work}/{name}", "w") as f:
                f.write(content)
        run(f"mkdir ~/{work}/unpacked && unzip -q ~/{work}/themes.zip -d ~/{work}/unpacked")
        run(f"find ~/{work}/unpacked -name '*.php' -exec php -l {{}} \\; > ~/{work}/lint.txt && ! grep -q 'Errors parsing' ~/{work}/lint.txt")
        run(f"cp -R ~/{work}/unpacked/theme2exsel ~/{work}/unpacked/theme2exsel-services {B.DOCROOT}/wp-content/themes/")
        for suffix in ["php", "css"]:
            src = ROOT / f"integrations/yousell/mu-plugins/yousell-e5.{suffix}"
            sftp.put(str(src), f"{work}/yousell-e5.{suffix}")
        run(f"php -l ~/{work}/yousell-e5.php")
        run(f"cp ~/{work}/yousell-e5.php ~/{work}/yousell-e5.css {B.DOCROOT}/wp-content/mu-plugins/")
        result = run(f"cd {B.DOCROOT} && wp eval-file ~/{work}/apply.php ~/{work}/payload.json ~/{work}/content-before.json --skip-themes", 180)
        receipt = {"utc": stamp, "server_backup": work, "previous_theme": old_theme, "result": result, "files": files}
        (QA / "deployment.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
        print(result)
        return 0
    except Exception:
        # Restore the prior rendering theme if activation or page evaluation failed; retain backups for repair.
        run(f"cd {B.DOCROOT} && wp theme activate {old_theme} --skip-plugins --skip-themes")
        raise
    finally:
        c.close()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"Design deployment stopped: {type(exc).__name__}. Credentials and raw server errors withheld.", file=sys.stderr)
        sys.exit(1)
