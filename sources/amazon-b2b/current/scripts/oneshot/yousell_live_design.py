"""Build/deploy the approved design using real WooCommerce search and account controls.

Build only by default. --apply requires working existing SSH access, saves a private
presentation backup and verifies uploaded hashes. Never changes products, orders,
payment settings, report gates, customer data or database content.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "design/yousell-tikhub-20261030"
THEME = ROOT / "integrations/yousell/theme2exsel-services"
QA = ROOT / "qa/yousell-theme-reinstall-20261101"


def build() -> None:
    html = (SOURCE / "index.html").read_text(encoding="utf8")
    header = html[html.index('<header class="site-header"'):html.index('<main id="main"')]
    header = header.replace('href="#', 'href="/#')
    header = header.replace('<button type="button" id="account-button" class="quiet"><span id="account-label">Log in</span></button>', '<a href="/my-account/" class="quiet">My account</a>')
    header = header.replace('<button type="button" id="mobile-account-button">My account ↗</button>', '<a href="/my-account/">My account →</a>')
    (THEME / "header.php").write_text('''<?php defined('ABSPATH') || exit; ?><!doctype html>
<html <?php language_attributes(); ?>><head><meta charset="<?php bloginfo('charset'); ?>"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#0c0c10"><?php wp_head(); ?></head>
<body <?php body_class('ys-services-edition ys-approved-design'); ?>><?php wp_body_open(); ?><a class="skip" href="#main">Skip to content</a>
''' + header, encoding="utf8")
    body = html[html.index('<section class="hero'):html.index('</main>')]
    start, end = body.index('<div class="search-area"'), body.index('<div class="hero-links"')
    body = body[:start] + '''<div class="search-area" id="search"><span id="product-search"></span><span id="research"></span><div class="slot-label"><span>Which product are you considering?</span><small>No charge for checking your request</small></div><?php echo ys_design_search(); ?></div>
''' + body[end:]
    body = body.replace('This local preview simulates the journey; no live purchase is possible.', '')
    body = body.replace('Opening-soon packages accept availability enquiries.', 'Opening-soon packages accept availability enquiries.')
    # Existing service deep links remain meaningful without preserving duplicate pages.
    for key in ['listing-gap-report', 'profit-passports', 'supplier-analysis', 'research-brief', 'expansion-check', 'route-plan', 'account-audit', 'wholesale-block']:
        body = body.replace(f'<div class="price-row"><div><button type="button" data-service="{key}">', f'<div class="price-row" id="service-{key}"><div><button type="button" data-service="{key}">')
    # Dynamic catalogue prices/gates, never hard-code live availability from a mockup.
    pattern = r'(<div class="price-row" id="service-([a-z-]+)".*?)(<span class="availability .*?</span>)(.*?<div class="table-price"><span>)(£\d+)(</span>)'
    def live_price(m: re.Match) -> str:
        return m[1] + "<?php ys_design_availability('" + m[2] + "'); ?>" + m[4] + "<?php ys_design_price('" + m[2] + "'); ?>" + m[6]
    body, count = re.subn(pattern, live_price, body, flags=re.S)
    assert count == 8, "Expected eight dynamic report rows"
    # Retain historical one-page destinations without duplicate marketing pages.
    aliases = ''.join('<span id="service-'+key+'"></span>' for key in ['account-setup','dropship-setup','management-block','pl-management','ppc-block','listing-aplus','dropship-bundle'])
    body = body.replace('<section class="contact wrap"', aliases + '<span id="launch"></span><section class="contact wrap"')
    (THEME / "home-content.php").write_text("<?php defined('ABSPATH') || exit; ?>\n" + body + "<?php ys_design_forms(); ?>", encoding="utf8")
    (THEME / "front-page.php").write_text("<?php defined('ABSPATH') || exit; get_header(); ?><main id=\"main\"><?php require __DIR__.'/home-content.php'; ?></main><?php get_footer(); ?>\n", encoding="utf8")
    footer = html[html.index('<footer>'):html.index('<dialog id="journey-dialog"')]
    footer = footer.replace('href="#', 'href="/#')
    footer = re.sub(r'href="/#search" data-service="([a-z-]+)"', r'href="/#service-\1" data-service="\1"', footer)
    footer = re.sub(r'<button class="legal-link" type="button" data-legal="Privacy">Privacy</button>', '<a href="/privacy-policy/">Privacy</a>', footer)
    footer = re.sub(r'<button class="legal-link" type="button" data-legal="Terms">Terms</button>', '<a href="/terms-conditions/">Terms &amp; cancellation</a>', footer)
    (THEME / "footer.php").write_text("<?php defined('ABSPATH') || exit; ?>" + footer + "<?php wp_footer(); ?></body></html>\n", encoding="utf8")
    css_header = (THEME / "style.css").read_text(encoding="utf8").split('*/', 1)[0] + '*/\n'
    css = (SOURCE / "styles.css").read_text(encoding="utf8")
    css = css.replace("url('fonts/", "url('assets/fonts/")
    (THEME / "style.css").write_text(css_header + css, encoding="utf8")
    for name in ["Geist.woff2", "GeistMono.woff2", "OFL.txt"]:
        p = SOURCE / "fonts" / name
        if p.exists():
            shutil.copyfile(p, THEME / "assets/fonts" / name)
    js = (SOURCE / "preview.js").read_text(encoding="utf8")
    js = js[:js.index("const menuButton=")]
    js = js.replace('// Display interactions only. This local preview never calls a transactional endpoint.', '// Illustrative report/goal panels only. Real transactions use onepage.js and WooCommerce.')
    js = "function selectService(key, focus) { const b=document.querySelector('.ys-product-search input[name=service][value=\"'+key+'\"]'); if(b){b.click();document.querySelector('#search').scrollIntoView({behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth',block:'start'});if(focus)document.querySelector('#ys-product-id').focus({preventScroll:true});} }\n" + js
    js = js.replace("wireTabs('[data-sample]','sample',setSample);wireTabs('[data-goal]','goal',setGoal,true);setSample('profit');setGoal('buy');", "if(document.querySelector('#sample-panel')){wireTabs('[data-sample]','sample',setSample);wireTabs('[data-goal]','goal',setGoal,true);setSample('profit');setGoal('buy');}")
    js += '''
const menuButton=document.querySelector('#menu-button'),mobileNav=document.querySelector('#mobile-nav');
if(menuButton&&mobileNav){menuButton.addEventListener('click',()=>{const open=menuButton.getAttribute('aria-expanded')==='true';menuButton.setAttribute('aria-expanded',String(!open));menuButton.setAttribute('aria-label',open?'Open navigation':'Close navigation');mobileNav.hidden=open;});mobileNav.querySelectorAll('a').forEach(a=>a.addEventListener('click',()=>{menuButton.setAttribute('aria-expanded','false');menuButton.setAttribute('aria-label','Open navigation');mobileNav.hidden=true;}));document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!mobileNav.hidden){mobileNav.hidden=true;menuButton.setAttribute('aria-expanded','false');menuButton.setAttribute('aria-label','Open navigation');menuButton.focus();}});}
document.querySelectorAll('[data-service]').forEach(b=>b.addEventListener('click',e=>{if(document.querySelector('.ys-product-search')){e.preventDefault();selectService(b.dataset.service,true);}}));
function applyServiceHash(){const hash=location.hash.slice(1);const key=hash==='research'?'research-brief':hash.startsWith('service-')?hash.slice(8):'';if(/^[a-z-]+$/.test(key)&&document.querySelector('.ys-product-search input[name=service][value="'+key+'"]'))selectService(key,true);}
window.addEventListener('hashchange',applyServiceHash);applyServiceHash();
const liveContext=document.querySelector('.ys-live-context');
if(liveContext){let catalog={};try{catalog=JSON.parse(liveContext.dataset.catalog);}catch(_){}function renderContext(){const selected=document.querySelector('.ys-product-search input[name=service]:checked');const item=selected&&catalog[selected.value];if(item){const scope=document.createElement('span'),price=document.createElement('strong'),status=document.createElement('span');scope.textContent=item.scope;price.textContent=item.price+' GBP';status.textContent=item.availability;status.className='availability';liveContext.replaceChildren(scope,price,status);}}document.querySelector('.ys-product-search').addEventListener('change',renderContext);renderContext();}
'''
    (THEME / "design.js").write_text(js, encoding="utf8")


def deploy() -> None:
    import yousell_e5_build as B
    work = 'ys_design_' + dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    c = B.connect()
    try:
        s = c.open_sftp()
        s.mkdir(work)
        s.chmod(work, 0o700)
        def run(command: str) -> str:
            _, out, _ = c.exec_command(command, timeout=120)
            value = out.read().decode('utf8', errors='replace')
            if out.channel.recv_exit_status():
                raise RuntimeError('Remote operation failed; inspect scoped private backup')
            return value
        state_php = "echo wp_json_encode(array('theme'=>get_stylesheet(),'stripe_testmode'=>get_option('woocommerce_stripe_settings')['testmode']??'no','products'=>array_map(function($k){$p=ys_search_product($k);return array($k,$p->get_regular_price(),get_post_meta($p->get_id(),'_ys_on_sale',true));},array_keys(ys_search_catalog()))));"
        import shlex
        before = run(f'cd {B.DOCROOT} && wp eval {shlex.quote(state_php)}')
        assert json.loads(before)['theme'] == 'theme2exsel-services', 'Unexpected active theme'
        run(f'tar -czf ~/{work}/theme-before.tgz -C {B.DOCROOT}/wp-content/themes theme2exsel-services')
        files = [p for p in THEME.rglob('*') if p.is_file()]
        target = f'{B.DOCROOT}/wp-content/themes/theme2exsel-services'
        new_files = []
        for p in files:
            rel = p.relative_to(THEME).as_posix()
            try:
                s.stat(f'{target}/{rel}')
            except FileNotFoundError:
                new_files.append(rel)
        # Stage/lint everything before touching the active presentation.
        for p in files:
            rel = p.relative_to(THEME).as_posix()
            staged = f'{work}/stage/{rel}'
            run(f'mkdir -p ~/{work}/stage/{p.relative_to(THEME).parent.as_posix()}')
            s.put(str(p), staged)
            if p.suffix == '.php':
                run(f'php -l ~/{staged}')
        # A scoped presentation rollback restores files only, never an older database.
        try:
            # Static/support files first; front-page entry point last. Each move is
            # within the same filesystem, avoiding partially written PHP/assets.
            priority = {'functions.php': 1, 'header.php': 2, 'footer.php': 2, 'front-page.php': 3}
            for p in sorted(files, key=lambda p: priority.get(p.name, 0)):
                rel = p.relative_to(THEME).as_posix()
                run(f'mkdir -p {target}/{p.relative_to(THEME).parent.as_posix()} && cp ~/{work}/stage/{rel} {target}/{rel}.ys-new && mv {target}/{rel}.ys-new {target}/{rel}')
            after = run(f'cd {B.DOCROOT} && wp eval {shlex.quote(state_php)}')
            assert json.loads(before) == json.loads(after), 'Commerce settings changed'
            hashes = {}
            for p in files:
                rel = p.relative_to(THEME).as_posix()
                expected = hashlib.sha256(p.read_bytes()).hexdigest()
                with s.open(f'{target}/{rel}', 'rb') as f:
                    assert hashlib.sha256(f.read()).hexdigest() == expected
                hashes[rel] = expected
            run(f'cd {B.DOCROOT} && wp cache flush && wp litespeed-purge all')
        except Exception:
            for rel in new_files:
                # Only exact release paths absent before deployment; no recursive deletion.
                run(f'rm -f {shlex.quote(target + "/" + rel)}')
            run(f'tar -xzf ~/{work}/theme-before.tgz -C {B.DOCROOT}/wp-content/themes')
            run(f'cd {B.DOCROOT} && wp cache flush')
            raise
        QA.mkdir(exist_ok=True)
        (QA / 'deployment.json').write_text(json.dumps({'backup': work, 'before': json.loads(before), 'after': json.loads(after), 'sha256': hashes}, indent=2), encoding='utf8')
        print(json.dumps({'deployed': True, 'files_verified': len(hashes), 'private_backup': work, 'commerce_preserved': True}))
    finally:
        c.close()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    try:
        build()
        if args.apply:
            deploy()
        else:
            print(json.dumps({'built': True, 'deployed': False, 'theme': str(THEME)}))
    except Exception as exc:
        raise SystemExit(f'Live design stopped: {type(exc).__name__}; raw errors withheld')
