// Offline test of the two browser scripts printed by envision-order-attribution-consent.php (run as printed, in a fake page
// that models WooCommerce's order-attribution.js: init once with params.allowTracking, setOrderTracking(allow)).
// Run: node qa/envision-connect/test_order_attribution_consent.js   (exit 0 = all pass)
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const src = fs.readFileSync(path.join(__dirname, '..', '..', 'roadmap', 'phase2', 'amazon_own', 'envision-connect', 'mu-plugins', 'envision-order-attribution-consent.php'), 'utf8');
function nowdoc(fn) {
  const m = src.match(new RegExp('function ' + fn + "\\(\\): string \\{\\s*return <<<'JS'\\r?\\n([\\s\\S]*?)\\r?\\nJS;"));
  if (!m) { console.log('FAIL cannot extract ' + fn); process.exit(1); }
  return m[1];
}
const PRE = nowdoc('envision_attribution_consent_pre_js');
const FOOT = nowdoc('envision_attribution_consent_js');

let fails = 0;
function check(name, ok) { if (!ok) { fails++; console.log('FAIL ' + name); } }

const regexOf = (c) => c.match(/RE=(\/.*?\/),/)[1];
check('both scripts use the same cookie regex', regexOf(PRE) === regexOf(FOOT));

// One page load, in order: WooCommerce params printed (server value false) -> PRE -> WooCommerce init -> FOOT.
// `wc: 'present' | 'late' | 'missing'` controls when the order-attribution object exists for FOOT.
function load({ cookie = '', wc = 'present', serverAllow = false } = {}) {
  const log = { init: null, set: [], cookiesSet: 0, cookiesRemoved: 0 };
  const listeners = {};
  const timers = [];
  const doc = { cookie, addEventListener(t, fn) { listeners[t] = fn; } };
  const win = {};
  function makeWc() {
    const o = { params: { allowTracking: serverAllow } };
    o.setOrderTracking = (allow) => {
      o.params.allowTracking = allow;
      if (allow) { log.cookiesSet++; } else { log.cookiesRemoved++; }
      log.set.push(allow);
    };
    return o;
  }
  const ctx = vm.createContext({
    window: win, document: doc,
    setInterval(fn) { timers.push(fn); return timers.length; },
    clearInterval(id) { timers[id - 1] = null; },
  });
  const makeLate = () => { win.wc_order_attribution = makeWc(); };
  if (wc !== 'missing') {
    makeLate();
    vm.runInContext(PRE, ctx); // printed just before order-attribution.js
    // WooCommerce init: setOrderTracking(params.allowTracking) (skipped for 'delayed': the script has not executed yet)
    if (wc !== 'delayed') { win.wc_order_attribution.setOrderTracking(win.wc_order_attribution.params.allowTracking); }
    log.init = win.wc_order_attribution.params.allowTracking;
    log.set = []; log.cookiesSet = log.cookiesRemoved = 0; // count only what our footer script does from here
    if (wc === 'late') { delete win.wc_order_attribution; }
    if (wc === 'delayed') { delete win.wc_order_attribution.setOrderTracking; } // params printed, script not executed yet
  } else {
    vm.runInContext(PRE, ctx);
  }
  vm.runInContext(FOOT, ctx);
  return {
    log, win,
    fire(detail) { listeners['xs:consent']({ detail }); },
    tick(n = 1) { for (let i = 0; i < n; i++) { timers.forEach((t) => t && t()); } },
    live() { return timers.filter(Boolean).length; },
    runWc() { // delayed WooCommerce script executes: attach setOrderTracking and run its synchronous init
      const o = win.wc_order_attribution;
      o.setOrderTracking = (allow) => { o.params.allowTracking = allow; log.set.push(allow); if (allow) { log.cookiesSet++; } else { log.cookiesRemoved++; } };
      log.initAtRun = o.params.allowTracking;
      if (o.params.allowTracking) { log.cookiesSet++; }
    },
    appear(allow) { win.wc_order_attribution = makeWc(); win.wc_order_attribution.params.allowTracking = allow; },
  };
}
const ts = '1764669000';

// --- PRE script: what WooCommerce starts with ---
let p = load();
check('fresh visit: init false (no sbjs cookie)', p.log.init === false);
p = load({ cookie: `a=1; xs_consent=v1.001.${ts}; b=2`, serverAllow: false });
check('stored marketing: init true', p.log.init === true);
p = load({ cookie: `xs_consent=v1.010.${ts}` });
check('stored analytics: init true', p.log.init === true);
p = load({ cookie: `xs_consent=v1.100.${ts}` });
check('functional only: init false', p.log.init === false);
p = load({ cookie: `xs_consent=v1.000.${ts}` });
check('rejected all: init false', p.log.init === false);
for (const bad of ['xs_consent=v1.011', `xs_consent=v2.011.${ts}`, 'xs_consent=v1.011.12', `xxs_consent=v1.011.${ts}`, `xs_consent=v1.021.${ts}`, 'xs_consent=']) {
  p = load({ cookie: bad });
  check('malformed fails closed: ' + bad, p.log.init === false);
}
// Even if the server said yes, no consent means no.
p = load({ serverAllow: true });
check('server true but no consent: init false', p.log.init === false);

// --- Cross-page: a visitor who accepted keeps tracking; nothing is deleted or restarted by our scripts ---
p = load({ cookie: `xs_consent=v1.001.${ts}` });
check('accepted visitor, next page: no cookie removed, no restart', p.log.cookiesRemoved === 0 && p.log.cookiesSet === 0 && p.log.set.length === 0);

// --- Fresh visit stays untouched ---
p = load();
check('fresh visit: footer makes no call', p.log.set.length === 0);

// --- Consent changes on this page ---
p = load();
p.fire({ f: false, a: false, m: true, set: true });
check('opt-in event: tracking on once', JSON.stringify(p.log.set) === '[true]' && p.win.wc_order_attribution.params.allowTracking === true);
p.fire({ f: false, a: false, m: true, set: true });
check('same state again: not repeated', JSON.stringify(p.log.set) === '[true]');
p.fire({ f: false, a: false, m: false, set: true });
check('withdrawal: tracking off', JSON.stringify(p.log.set) === '[true,false]');
p = load();
p.fire({ f: false, a: false, m: false, set: true });
check('reject on a fresh visit: nothing to do', p.log.set.length === 0);
p = load();
p.fire({ m: true });
check('event without set flag: not trusted', p.log.set.length === 0);
p = load({ cookie: `xs_consent=v1.001.${ts}` });
p.fire(undefined);
check('event without detail: off', JSON.stringify(p.log.set) === '[false]');

// --- Late or missing WooCommerce script ---
p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'late' });
check('late wc: waiting with one timer, no call', p.log.set.length === 0 && p.live() === 1);
p.tick(3);
p.appear(true); // its own init already used the consent state
p.tick(1);
check('late wc already in the right state: no call', p.log.set.length === 0);

// P1 regression: opt-in stored, WooCommerce late, consent withdrawn before it appears -> never a "true" call.
p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'late' });
p.fire({ f: false, a: false, m: false, set: true });
check('one pending timer after a second request', p.live() === 1);
p.tick(2);
p.appear(true);
p.tick(1);
check('withdrawal before wc appears: only false is ever applied', JSON.stringify(p.log.set) === '[false]');
p.tick(5);
check('no replay afterwards', JSON.stringify(p.log.set) === '[false]' && p.live() === 0);

// P1 round 2: PRE saw consent, consent withdrawn, THEN the delayed WooCommerce script runs: its init must start with false.
p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'delayed' });
p.fire({ f: false, a: false, m: false, set: true });
p.runWc();
check('withdrawn before delayed wc init: init false, no tracking cookie ever set', p.log.initAtRun === false && p.log.cookiesSet === 0);
p.tick(1);
check('then nothing left to do, timer cleared', p.log.set.length === 0 && p.live() === 0);
p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'delayed' });
p.runWc();
check('accepted and delayed wc: init true, no extra call', p.log.initAtRun === true && p.log.set.length === 0);
p = load({ wc: 'delayed' });
p.fire({ a: true, m: false, set: true });
p.runWc();
check('opt-in before delayed wc init: init true', p.log.initAtRun === true);

// Opposite order: withdrawn, then opted in again while waiting -> latest wins, once.
p = load({ wc: 'late' });
p.fire({ m: false, set: true });
p.fire({ a: true, m: false, set: true });
p.appear(false);
p.tick(1);
check('latest consent state wins', JSON.stringify(p.log.set) === '[true]' && p.live() === 0);

p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'missing' });
p.tick(60);
check('wc missing: gives up, no throw, timer cleared', p.log.set.length === 0 && p.live() === 0);
p = load({ cookie: `xs_consent=v1.001.${ts}`, wc: 'missing' });
p.win.wc_order_attribution = {};
p.tick(60);
check('wc object without params/setOrderTracking: no throw, no call', p.log.set.length === 0);

if (fails) { console.log(fails + ' FAILED'); process.exit(1); }
console.log('OK');
