// Offline test of the form-draft script in envision-templates/page.php (Codex backlog GUEST-FORM-01).
// Run: node qa/envision-connect/test_enquiry_draft.js
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '../../roadmap/phase2/amazon_own/envision-connect/mu-plugins/envision-templates/page.php'), 'utf8');
const m = src.match(/\/\*envision-draft\*\/([\s\S]*?)\/\*end-envision-draft\*\//);
let pass = 0, fail = 0;
function check(n, ok) { if (ok) pass++; else { fail++; console.log('FAIL ' + n); } }
check('script found', !!m);
// "(function(doc,store,status){...})(document,window.sessionStorage,<?php ... ?>);" -> call with our fakes
const fnText = m[1].replace(/\(document,window\.sessionStorage,<\?php[\s\S]*?\?>\);\s*$/, '');
function world(status, stored, fields) {
  const store = { data: Object.assign({}, stored), getItem(k) { return k in this.data ? this.data[k] : null; }, setItem(k, v) { this.data[k] = String(v); }, removeItem(k) { delete this.data[k]; } };
  const handlers = {};
  const form = { elements: fields, addEventListener(t, f) { handlers[t] = f; } };
  const doc = { querySelector() { return form; } };
  const run = new Function('return ' + fnText.replace(/;\s*$/, ''))();
  run(doc, store, status);
  return { store, handlers, fields };
}
const mk = () => [
  { name: 'email', type: 'email', value: '' }, { name: 'company', type: 'text', value: '' },
  { name: 'business', type: 'checkbox', value: '1', checked: false }, { name: 'envision_nonce', type: 'hidden', value: 'abc' },
  { name: 'envision_hp_ref', type: 'text', value: '' }, { name: 'intent', type: 'hidden', value: 'quote' },
];
// 1. submit stores the typed values, not nonce/trap/hidden
let w = world('', {}, mk());
w.fields[0].value = 'a@b.test'; w.fields[1].value = 'Acme Ltd'; w.fields[2].checked = true; w.fields[4].value = 'bot';
w.handlers.submit();
const saved = JSON.parse(w.store.data.envision_enq_draft);
check('typed values saved', saved.email === 'a@b.test' && saved.company === 'Acme Ltd' && saved.business === '1');
check('nonce, trap and hidden fields never saved', !('envision_nonce' in saved) && !('envision_hp_ref' in saved) && !('intent' in saved));
// 2. after a rejection the fields come back
const draft = { envision_enq_draft: JSON.stringify(saved) };
for (const st of ['invalid', 'expired', 'rate', 'error']) {
  const r = world(st, draft, mk());
  check(st + ': fields restored', r.fields[0].value === 'a@b.test' && r.fields[1].value === 'Acme Ltd' && r.fields[2].checked === true);
  check(st + ': nonce untouched', r.fields[3].value === 'abc');
}
// 3. a field the visitor already filled is not overwritten
const f3 = mk(); f3[0].value = 'new@b.test';
check('existing value kept', world('invalid', draft, f3).fields[0].value === 'new@b.test');
// 4. sent clears the draft; a plain visit neither restores nor clears
check('sent removes the draft', !('envision_enq_draft' in world('sent', draft, mk()).store.data));
const plain = world('', draft, mk());
check('no status: nothing restored', plain.fields[0].value === '' && 'envision_enq_draft' in plain.store.data);
// 5. storage that throws never breaks the page
const boom = { getItem() { throw new Error('x'); }, setItem() { throw new Error('x'); }, removeItem() { throw new Error('x'); } };
let threw = false; try { world('invalid', {}, mk()); const f = mk(); const h = {}; new Function('return ' + fnText.replace(/;\s*$/, ''))()({ querySelector: () => ({ elements: f, addEventListener(t, fn) { h[t] = fn; } }) }, boom, 'invalid'); h.submit && h.submit(); } catch (e) { threw = true; }
check('throwing storage is swallowed', !threw);
console.log(fail ? `FAILED (${pass} checks, ${fail} failures)` : `OK (${pass} checks, 0 failures)`);
process.exit(fail ? 1 : 0);
