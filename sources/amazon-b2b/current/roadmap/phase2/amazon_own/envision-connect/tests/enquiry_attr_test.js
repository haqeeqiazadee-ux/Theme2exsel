/* B14 link-carrying and form-filling code in mu-plugins/envision-enquiries.js, run in node with a minimal fake page.
   node roadmap/phase2/amazon_own/envision-connect/tests/enquiry_attr_test.js */
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const SRC = fs.readFileSync(path.join(__dirname, '..', 'mu-plugins', 'envision-enquiries.js'), 'utf8');
let failed = 0, passed = 0;
function check(name, ok, detail) {
  if (ok) { passed++; console.log('PASS ' + name); } else { failed++; console.log('FAIL ' + name + (detail === undefined ? '' : '  -> ' + JSON.stringify(detail))); }
}

/* A fake page: anchors and forms with just the DOM surface the script uses. */
function makePage(href, anchors, forms) {
  const listeners = {};
  function input(name, value) { return { name: name, value: value, type: 'hidden' }; }
  const formObjs = (forms || []).map(function (f) {
    const inputs = f.map(function (p) { return input(p[0], p[1]); });
    return {
      inputs: inputs,
      querySelector: function (sel) {
        const m = /^input\[name="([^"]+)"\]$/.exec(sel);
        return m ? inputs.find(function (i) { return i.name === m[1]; }) || null : null;
      },
      appendChild: function (node) { inputs.push(node); }
    };
  });
  const anchorObjs = (anchors || []).map(function (h) {
    return { attrs: { href: h }, getAttribute: function (k) { return this.attrs[k]; }, setAttribute: function (k, v) { this.attrs[k] = v; } };
  });
  const doc = {
    readyState: 'complete',
    body: { className: '' },
    addEventListener: function (type, fn) { (listeners[type] = listeners[type] || []).push(fn); },
    querySelectorAll: function (sel) { return sel === 'a[href]' ? anchorObjs : sel === 'form' ? formObjs : []; },
    querySelector: function () { return null; },
    createElement: function () { return { type: '', name: '', value: '' }; }
  };
  const u = new URL(href);
  const win = { document: doc, location: { href: u.href, search: u.search, origin: u.origin }, URL: URL, URLSearchParams: URLSearchParams };
  win.window = win;
  vm.runInNewContext(SRC, Object.assign(win, { document: doc }));
  return { win: win, anchors: anchorObjs, forms: formObjs, listeners: listeners };
}

const AD = 'https://envision-connect.com/product/sfp/?utm_source=google&utm_medium=cpc&utm_campaign=Black+Friday%2726&gclid=Cj0K_x-1&ttclid=NOPE&utm_id=9&evil=%3Cscript%3E';
const page = makePage(AD, [
  '/trade-enquiry/?intent=quote&product_id=501',
  'https://envision-connect.com/trade-enquiry/',
  'https://envision-connect.com/nl/trade-enquiry/?intent=question',
  'https://evil.example.com/trade-enquiry/',
  '//evil.example.com/trade-enquiry/',
  '/product/other/',
  '/trade-enquiry-old/',
  'mailto:sales@envision-connect.com',
  '/trade-enquiry/?utm_source=newsletter',
  'javascript:alert(1)//trade-enquiry/'
]);
const api = page.win.ENVC_ATTR;
check('api exported', !!api && typeof api.decorate === 'function');
const pairs = api.fromSearch(new URL(AD).search);
check('fromSearch: only allow-listed keys, in key order', JSON.stringify(pairs.map(function (p) { return p[0]; })) === JSON.stringify(['utm_source', 'utm_medium', 'utm_campaign', 'gclid']), pairs);
check('fromSearch: values percent-encoded inside [A-Za-z0-9._~:+%-]', pairs.every(function (p) { return /^[A-Za-z0-9._~:+%-]+$/.test(p[1]); }) && pairs[2][1] === 'Black%20Friday%2726', pairs);

const hrefs = page.anchors.map(function (a) { return a.getAttribute('href'); });
const q = function (h) { return new URL(h, 'https://envision-connect.com/').searchParams; };
check('same-site /trade-enquiry/ link gets the parameters, keeps its own', q(hrefs[0]).get('utm_source') === 'google' && q(hrefs[0]).get('gclid') === 'Cj0K_x-1' && q(hrefs[0]).get('product_id') === '501' && q(hrefs[0]).get('utm_campaign') === "Black Friday'26", hrefs[0]);
check('absolute same-site /trade-enquiry/ link decorated', q(hrefs[1]).get('utm_medium') === 'cpc', hrefs[1]);
check('language-prefixed /nl/trade-enquiry/ decorated', q(hrefs[2]).get('utm_source') === 'google' && q(hrefs[2]).get('intent') === 'question', hrefs[2]);
check('external link untouched', hrefs[3] === 'https://evil.example.com/trade-enquiry/');
check('protocol-relative external link untouched', hrefs[4] === '//evil.example.com/trade-enquiry/');
check('other same-site page untouched', hrefs[5] === '/product/other/');
check('look-alike path untouched', hrefs[6] === '/trade-enquiry-old/');
check('mailto untouched', hrefs[7] === 'mailto:sales@envision-connect.com');
check('link with its own utm_source keeps it (no overwrite), missing ones added', q(hrefs[8]).getAll('utm_source').join() === 'newsletter' && q(hrefs[8]).get('gclid') === 'Cj0K_x-1', hrefs[8]);
check('javascript: link untouched', hrefs[9] === 'javascript:alert(1)//trade-enquiry/');
check('non-allow-listed params never appended', hrefs.every(function (h) { return !/ttclid|utm_id|evil=/.test(h); }));

/* no double append: run again on the decorated hrefs and via the click listener */
api.decorateLinks(page.win.document, pairs, page.win.location.href);
const again = page.anchors.map(function (a) { return a.getAttribute('href'); });
check('second pass changes nothing (no double append)', JSON.stringify(again) === JSON.stringify(hrefs));
check('each parameter appears once', again.every(function (h) { return !/^(?:\/|https:\/\/envision-connect)/.test(h) || ['utm_source', 'utm_medium', 'utm_campaign', 'gclid'].every(function (k) { return q(h).getAll(k).length <= 1; }); }));
const clickTarget = { attrs: { href: '/trade-enquiry/?intent=quote' }, getAttribute: function (k) { return this.attrs[k]; }, setAttribute: function (k, v) { this.attrs[k] = v; } };
clickTarget.closest = function () { return clickTarget; };
(page.listeners.click || []).forEach(function (fn) { try { fn({ target: clickTarget, button: 0 }); } catch (e) { /* the older handlers need a full DOM */ } });
const clicked = clickTarget.getAttribute('href');
(page.listeners.click || []).forEach(function (fn) { try { fn({ target: clickTarget, button: 0 }); } catch (e) { /* idem */ } });
check('link built after load is decorated at click time, once', q(clicked).get('utm_source') === 'google' && clickTarget.getAttribute('href') === clicked, clicked);

/* form page: hidden attr_<name> inputs, only on the enquiry form, never duplicated */
const formPage = makePage('https://envision-connect.com/trade-enquiry/?intent=quote&utm_source=bing&gbraid=0AAA&wbraid=%3Cx%3E', [], [
  [['action', 'envision_enquiry'], ['intent', 'quote']],
  [['action', 'woocommerce_login']],
  [['action', 'envision_enquiry'], ['attr_utm_source', 'kept']]
]);
const f0 = formPage.forms[0].inputs.map(function (i) { return i.name + '=' + i.value; });
check('enquiry form gets attr_ inputs for the present keys only', JSON.stringify(f0) === JSON.stringify(['action=envision_enquiry', 'intent=quote', 'attr_utm_source=bing', 'attr_gbraid=0AAA', 'attr_wbraid=%3Cx%3E']), f0);
check('hidden inputs are type=hidden', formPage.forms[0].inputs.slice(2).every(function (i) { return i.type === 'hidden'; }));
check('other forms untouched', formPage.forms[1].inputs.length === 1);
check('existing attr_ input not duplicated or overwritten', formPage.forms[2].inputs.filter(function (i) { return i.name === 'attr_utm_source'; }).map(function (i) { return i.value; }).join() === 'kept');
formPage.win.ENVC_ATTR.fillForms(formPage.win.document, formPage.win.ENVC_ATTR.fromSearch('?utm_source=bing&gbraid=0AAA&wbraid=%3Cx%3E'));
check('second fill adds nothing', formPage.forms[0].inputs.length === 5);

/* nothing to carry: nothing changes */
const plain = makePage('https://envision-connect.com/product/sfp/?intent=x', ['/trade-enquiry/'], [[['action', 'envision_enquiry']]]);
check('no attribution in URL: links and forms unchanged', plain.anchors[0].getAttribute('href') === '/trade-enquiry/' && plain.forms[0].inputs.length === 1);

/* values are cut to the column length */
const long = api.fromSearch('?utm_source=' + 'a'.repeat(300) + '&gclid=' + 'b'.repeat(400) + '&utm_term=%E2%9C%93' + 'c'.repeat(98));
check('values cut to 100/255 with no broken %XX at the end', long[0][1].length === 100 && long[2][1].length === 255 && !/%[0-9A-F]?$/.test(long[1][1]) && long[1][1].length <= 100, long.map(function (p) { return [p[0], p[1].length, p[1].slice(-4)]; }));

/* fbclid and msclkid are allow-listed click ids now (Master Controller 2 Dec: one generic click_ids set); ttclid is not */
const clicks = api.fromSearch('?fbclid=IwAR_1&msclkid=ms.9&ttclid=NOPE');
check('fbclid and msclkid are carried, ttclid is not', clicks.length === 2 && clicks[0][0] === 'fbclid' && clicks[1][0] === 'msclkid', clicks);

console.log((failed ? 'VERDICT FAIL' : 'VERDICT PASS') + ': ' + passed + '/' + (passed + failed) + ' checks passed');
process.exit(failed ? 1 : 0);
