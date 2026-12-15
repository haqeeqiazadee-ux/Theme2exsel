/* theme2exsel family layer script: gated forms, saved lists, filters, copy. No third-party
   requests; posts only to the same-origin bridge REST route printed in #t2x-family-data. */
(function () {
  'use strict';
  var island = document.getElementById('t2x-family-data');
  var D = {};
  try { D = island ? JSON.parse(island.textContent) : {}; } catch (e) { D = {}; }
  var T = D.i18n || {};
  function fmt(s) { var a = Array.prototype.slice.call(arguments, 1), i = 0; return String(s || '').replace(/%(\d\$)?[sd]/g, function () { return a[i++]; }); }
  function key() { return 't2x_saved_' + (D.site || 'x'); }
  function load() { try { return JSON.parse(localStorage.getItem(key()) || '[]'); } catch (e) { return []; } }
  function store(v) { try { localStorage.setItem(key(), JSON.stringify(v)); return true; } catch (e) { return false; } }
  function toast(msg) { var t = document.getElementById('toast'); if (t) { t.textContent = msg; t.classList.add('is-on'); setTimeout(function () { t.classList.remove('is-on'); }, 3000); } }
  function uid() { var a = new Uint8Array(16); (window.crypto || {}).getRandomValues ? window.crypto.getRandomValues(a) : a.forEach(function (_, i) { a[i] = Math.random() * 256; }); return Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2); }).join(''); }

  // Saved items (saved research, saved lists): this browser only, never sent.
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-fam-action]');
    if (!b) return;
    var act = b.getAttribute('data-fam-action'), ref = b.getAttribute('data-ref') || '', title = b.getAttribute('data-title') || '';
    if (act === 'save') {
      var list = load().filter(function (x) { return x.ref !== ref; });
      list.push({ ref: ref, title: title, moq: parseInt(b.getAttribute('data-moq') || '0', 10) || 0 });
      toast(store(list.slice(-200)) ? T.saved : T.failed);
      renderSaved();
    } else if (act === 'unsave') {
      store(load().filter(function (x) { return x.ref !== ref; }));
      toast(T.removed); renderSaved();
    }
  });
  function renderSaved() {
    var host = document.querySelector('[data-module="saved_research"],[data-module="saved_lists"]');
    if (!host) return;
    var ul = host.querySelector('.fam-saved'), items = load();
    if (!ul) { ul = document.createElement('ul'); ul.className = 'fam-list fam-saved'; host.appendChild(ul); }
    ul.textContent = '';
    var st = host.querySelector('.fam-state');
    if (st) st.textContent = items.length ? '' : T.empty;
    items.forEach(function (x) {
      var li = document.createElement('li'); li.className = 'fam-row';
      var h = document.createElement('h3'); h.textContent = x.title || x.ref; li.appendChild(h);
      if (x.moq) { var p = document.createElement('p'); p.className = 'fam-row__sub'; p.textContent = 'MOQ ' + x.moq; li.appendChild(p); }
      var rm = document.createElement('button'); rm.type = 'button'; rm.className = 'btn btn--secondary'; rm.textContent = 'Remove';
      rm.setAttribute('data-fam-action', 'unsave'); rm.setAttribute('data-ref', x.ref); li.appendChild(rm);
      ul.appendChild(li);
    });
  }
  renderSaved();

  // Client-side filter over a rendered list (server already paginated and allowlisted it).
  Array.prototype.forEach.call(document.querySelectorAll('[data-fam-filter]'), function (inp) {
    var list = document.getElementById(inp.getAttribute('data-fam-filter')), out = document.getElementById(inp.id.replace(/-q$/, '-count'));
    if (!list) return;
    inp.addEventListener('input', function () {
      var q = inp.value.trim().toLowerCase(), rows = list.children, shown = 0;
      Array.prototype.forEach.call(rows, function (r) { var hit = !q || r.textContent.toLowerCase().indexOf(q) > -1; r.hidden = !hit; if (hit) shown++; });
      if (out) out.textContent = fmt(T.shown, shown, rows.length);
    });
  });

  // Copy buttons on API samples.
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest('.fam-copy'); if (!b) return;
    var pre = document.getElementById(b.getAttribute('data-copy')); if (!pre) return;
    if (navigator.clipboard) { navigator.clipboard.writeText(pre.textContent).then(function () { toast(T.copied); }); }
    else { var r = document.createRange(); r.selectNodeContents(pre); var s = getSelection(); s.removeAllRanges(); s.addRange(r); }
  });

  // Gated forms: validate, then post once with an idempotency key; the server decides.
  Array.prototype.forEach.call(document.querySelectorAll('form[data-fam-form]'), function (form) {
    var idem = uid(), busy = false;
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var fs = form.querySelector('fieldset'), status = form.querySelector('.fam-status');
      if (!fs || fs.disabled || !D.rest || busy) return;
      var ok = true, first = null;
      Array.prototype.forEach.call(form.querySelectorAll('input,textarea,select'), function (el) {
        var err = document.getElementById(el.id + '-err'), msg = '';
        if (el.required && ((el.type === 'checkbox' && !el.checked) || (el.type !== 'checkbox' && !el.value.trim()))) msg = el.validationMessage || 'Required';
        else if (el.type === 'email' && el.value && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(el.value)) msg = el.validationMessage || 'Enter a valid email address';
        else if (el.type === 'file' && el.files && el.files[0] && (!/\.(csv|xlsx)$/i.test(el.files[0].name) || el.files[0].size > 5242880)) msg = T.fileType;
        el.setAttribute('aria-invalid', msg ? 'true' : 'false');
        if (err) { err.textContent = msg; err.hidden = !msg; if (msg) el.setAttribute('aria-describedby', err.id); }
        if (msg) { ok = false; first = first || el; }
      });
      if (!ok) { first.focus(); return; }
      var fd = new FormData(form);
      if (form.getAttribute('data-fam-form') === 'quote') {
        try { fd.append('items', localStorage.getItem('ff_quote_list') || '[]'); } catch (e) { fd.append('items', '[]'); }
      }
      busy = true; status.textContent = T.sending;
      fetch(D.rest + 'submit/' + encodeURIComponent(form.getAttribute('data-fam-form')), { method: 'POST', credentials: 'same-origin', headers: { 'X-WP-Nonce': D.nonce, 'Idempotency-Key': idem }, body: fd })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) {
          busy = false;
          if (res.ok && res.j && res.j.reference) { status.textContent = fmt(T.sent, res.j.reference); form.reset(); idem = uid(); }
          else { status.textContent = (res.j && res.j.message) || T.failed; }
        })
        .catch(function () { busy = false; status.textContent = T.failed; });
    });
  });
})();
