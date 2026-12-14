"""Production presentation must retain the real report/commerce contract."""
import re
import shutil
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / 'integrations/yousell/theme2exsel-services'


class Fields(HTMLParser):
    def __init__(self):
        super().__init__(); self.names=[]; self.ids=[]; self.links=[]
    def handle_starttag(self, tag, attrs):
        d=dict(attrs)
        if d.get('name'): self.names.append(d['name'])
        if d.get('id'): self.ids.append(d['id'])
        if tag=='a': self.links.append(d.get('href',''))


class LiveDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        php=shutil.which('php')
        if not php: raise unittest.SkipTest('PHP runtime required for real shortcode rendering')
        cls.html=subprocess.check_output([php,str(ROOT/'qa/yousell-live-design-20261030/render-local.php')],text=True,encoding='utf8')
        cls.fields=Fields();cls.fields.feed(cls.html)

    def test_real_shortcode_fields_are_retained(self):
        for name in ['service','identifier','market','buy','additional','targets','expansion_products','tiktok_links','fee_profile','period_start','period_end','establishment','ys_supplier','ys_supplier2','ys_business','ys_fees','ys_inventory','ys_health','ys_quotes']:
            self.assertIn(name,self.fields.names)
        self.assertEqual(self.fields.names.count('service'),8)
        self.assertLess(self.html.index('ys-search-pill'),self.html.index('<fieldset class="ys-search-tools"'))

    def test_no_simulated_transaction_controls_in_production(self):
        home=(THEME/'home-content.php').read_text(encoding='utf8')
        script=(THEME/'design.js').read_text(encoding='utf8')
        for fake in ['journey.js','journey-dialog','checkout-button','paid-panel','showDialog(','Simulated payment','No real payment is possible']:
            self.assertNotIn(fake,home+script)
        self.assertIn('ys_search_prepare',(THEME/'onepage.js').read_text(encoding='utf8'))
        self.assertIn('ys_search_checkout',(THEME/'onepage.js').read_text(encoding='utf8'))

    def test_real_prices_gates_legal_and_account_destinations(self):
        home=(THEME/'home-content.php').read_text(encoding='utf8')
        self.assertEqual(home.count('ys_design_price('),8)
        self.assertEqual(home.count('ys_design_availability('),8)
        self.assertIn('/my-account/',self.fields.links)
        for path in ['/privacy-policy/','/terms-conditions/','/#service-account-audit']:
            self.assertIn(path,self.fields.links)

    def test_unique_ids_and_all_existing_service_destinations(self):
        self.assertEqual(len(self.fields.ids),len(set(self.fields.ids)))
        for key in ['expansion-check','research-brief','profit-passports','listing-gap-report','route-plan','wholesale-block','account-audit','account-setup','dropship-setup','management-block','pl-management','ppc-block','supplier-analysis','listing-aplus','dropship-bundle']:
            self.assertIn('service-'+key,self.fields.ids)
        for key in ['product-search','research','launch','search','sample','reports','services','grow','questions','contact']:
            self.assertIn(key,self.fields.ids)

    def test_prices_stay_visible_without_simulated_checkout(self):
        self.assertEqual(len(re.findall('class="price-row"',self.html)),8)
        for price in ['£39','£49','£79','£99','£179']:
            self.assertIn(price,self.html)
        self.assertIn('ys-search-checkout',self.html)
        self.assertNotIn('id="review-button"',self.html)


if __name__=='__main__': unittest.main()
