"""Consolidate YouSell marketing content into its homepage. Recoverable trash + 301 redirects; commerce records retained."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import yousell_e5_build as B
import yousell_e5_content as C
import yousell_onepage_content as O

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "qa/yousell-onepage-20261028"
RETIRE = {4372: "free-check", 3990: "warehouse", 3976: "service-account-setup", 2619: "about",
          2373: "services", 37: "contact", 29: "services", 3180: "research", 3171: "research", 3150: "launch"}
FILES = ["header.php", "footer.php", "functions.php", "archive-product.php", "onepage.js"]
PHP = r'''<?php
if(home_url()!=='https://yousell.online'){throw new Exception('Wrong site');}
$d=json_decode(file_get_contents($args[0]),true);$before=array('home'=>get_post(1189)->post_content,'retired'=>array(),'products'=>array(),'forms'=>array(),'redirects'=>get_option('ys_e5_redirects',array()),'posts_page'=>get_option('page_for_posts'),'seo'=>array('title'=>get_post_meta(1189,'_yoast_wpseo_title',true),'description'=>get_post_meta(1189,'_yoast_wpseo_metadesc',true)));
$map=(array)$before['redirects'];$ids=array();
foreach($d['retire'] as $id=>$anchor){
 $p=get_post($id);if(!$p || !in_array($p->post_type,array('page','post'),true)){throw new Exception('Unexpected retirement target');}
 $before['retired'][$id]=array('status'=>$p->post_status,'slug'=>$p->post_name,'content'=>$p->post_content,'url'=>get_permalink($id));
 // Allow a later rerun without losing the original URL to the __trashed suffix.
 $path=wp_parse_url(get_permalink($id),PHP_URL_PATH);$path=str_replace('__trashed','',$path);
 $map[trailingslashit($path)]='/#'.$anchor;
}
foreach($d['offers'] as $key=>$offer){
 $found=get_posts(array('post_type'=>'product','post_status'=>'publish','meta_key'=>'_ys_key','meta_value'=>$key,'numberposts'=>1,'fields'=>'ids'));
 if(!$found){throw new Exception('Missing product');}$id=(int)$found[0];$ids[$key]=$id;$p=wc_get_product($id);
 if((float)$p->get_regular_price()!==(float)$offer['price']){throw new Exception('Price differs from catalogue');}
 $before['products'][$id]=array('description'=>$p->get_description(),'short'=>$p->get_short_description(),'price'=>$p->get_regular_price(),'gate'=>get_post_meta($id,'_ys_on_sale',true));
 $map[trailingslashit(wp_parse_url(get_permalink($id),PHP_URL_PATH))]='/#service-'.$key;
}
$html=$d['home'];
foreach(array('passport','warehouse') as $key){
 $found=get_posts(array('post_type'=>'wpcf7_contact_form','meta_key'=>'_ys_form','meta_value'=>$key,'numberposts'=>1,'fields'=>'ids'));
 if(!$found){throw new Exception('Missing form');}$id=(int)$found[0];
 $form=WPCF7_ContactForm::get_instance($id);$before['forms'][$id]=$form->get_properties();
 $html=str_replace('{{form:'.$key.'}}','[contact-form-7 id="'.$id.'"]',$html);
 if($key==='passport'){$passport_id=$id;}
}
if(strpos($html,'{{')!==false){throw new Exception('Unresolved content');}
file_put_contents($args[1],wp_json_encode($before));
kses_remove_filters();$r=wp_update_post(wp_slash(array('ID'=>1189,'post_content'=>$html)),true);if(is_wp_error($r)){throw new Exception('Homepage update failed');}
$form=WPCF7_ContactForm::get_instance($passport_id);$props=$form->get_properties();$props['form']=$d['passport_form'];$form->set_properties($props);$form->save();
foreach($d['offers'] as $key=>$offer){$p=wc_get_product($ids[$key]);$p->set_description($offer['description']);$p->set_short_description($offer['summary']);$p->save();}
// Flatten old redirect targets so retired catalogue URLs do not chain through /price-plans/.
foreach($map as $path=>$target){if(strpos($target,'/price-plans/')===0){$map[$path]='/#services';}}
$map['/shop/']='/#services';$map['/blog/']='/#services';
unset($map['/']);update_option('ys_e5_redirects',$map,false);
foreach($d['retire'] as $id=>$anchor){if(get_post_status($id)!=='trash'){if(!wp_trash_post($id)){throw new Exception('Could not archive page');}}}
if((int)get_option('page_for_posts')===29){update_option('page_for_posts',0);}
update_post_meta(1189,'_yoast_wpseo_title','Global marketplace seller services | YouSell.Online');
update_post_meta(1189,'_yoast_wpseo_metadesc','Product research, listings, account set-up and marketplace support for sellers worldwide. Explore services and prices, or try a free Amazon UK product check.');
foreach($before['products'] as $id=>$b){$p=wc_get_product($id);if($p->get_regular_price()!==$b['price']||get_post_meta($id,'_ys_on_sale',true)!==$b['gate']){throw new Exception('Commerce changed');}}
wp_cache_flush();do_action('litespeed_purge_all');
echo wp_json_encode(array('archived'=>array_keys($d['retire']),'products_preserved'=>count($ids),'redirects'=>$map,'home_bytes'=>strlen($html),'forms'=>count($before['forms'])));
'''

def payload() -> dict:
    offers = {}
    for key, (name, summary, includes, need, timing, limit) in O.OFFERS.items():
        description = (f'<p>{O.e(summary)}</p>' + O.R.checks(includes) + f'<p>Required: {O.e(need)}</p>'
                       f'<p>Timing: {O.e(timing)}.</p><p>{O.e(limit)}</p>')
        offers[key] = {"summary": summary, "description": description, "price": C.BY_KEY[key]["price"]}
    return {"home": O.render_home(), "retire": RETIRE, "offers": offers, "passport_form": O.PASSPORT_FORM}

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    data = payload()
    if not args.apply:
        print(json.dumps({"retire": RETIRE, "offers": len(data["offers"]), "home_bytes": len(data["home"].encode())}))
        return 0
    QA.mkdir(parents=True, exist_ok=True)
    work = "ys_onepage_" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    c = B.connect()
    try:
        s = c.open_sftp();s.mkdir(work);s.chmod(work, 0o700)
        def run(cmd: str) -> str:
            _, out, _ = c.exec_command(cmd, timeout=120)
            text = out.read().decode("utf8", errors="replace")
            if out.channel.recv_exit_status():
                raise RuntimeError("Remote operation failed; inspect the scoped server backup")
            return text
        run(f"tar -czf ~/{work}/presentation-before.tgz -C {B.DOCROOT}/wp-content themes/theme2exsel-services mu-plugins/yousell-e5.css")
        for name, value in [("apply.php", PHP), ("payload.json", json.dumps(data, ensure_ascii=False))]:
            with s.open(f"{work}/{name}", "w") as f:f.write(value)
        run(f"php -l ~/{work}/apply.php")
        for name in FILES:
            s.put(str(ROOT / 'integrations/yousell/theme2exsel-services' / name), f"{work}/{name}")
            if name.endswith('.php'):run(f"php -l ~/{work}/{name}")
        s.put(str(B.CSS_SRC), f"{work}/yousell-e5.css")
        result = run(f"cd {B.DOCROOT} && wp eval-file ~/{work}/apply.php ~/{work}/payload.json ~/{work}/content-before.json")
        for name in FILES:
            run(f"cp ~/{work}/{name} {B.DOCROOT}/wp-content/themes/theme2exsel-services/{name}")
        run(f"cp ~/{work}/yousell-e5.css {B.CSS_DST}")
        run(f"cd {B.DOCROOT} && wp cache flush && wp litespeed-purge all")
        sha = hashlib.sha256(B.CSS_SRC.read_bytes()).hexdigest()
        with s.open(B.CSS_DST, 'rb') as f:assert hashlib.sha256(f.read()).hexdigest() == sha
        (QA / 'deployment.json').write_text(json.dumps({"server_backup": work, "css_sha256": sha, "result": result}, indent=2), encoding='utf8')
        print(result)
        return 0
    finally:
        c.close()

if __name__ == '__main__':
    try:sys.exit(main())
    except Exception as exc:
        print(f"One-page deployment stopped: {type(exc).__name__}; raw server errors withheld.", file=sys.stderr)
        sys.exit(1)
