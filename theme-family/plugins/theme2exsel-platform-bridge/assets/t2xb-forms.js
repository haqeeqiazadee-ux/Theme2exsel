/* theme2exsel Platform Bridge: order-upload shortcode form. Same-origin POST only. */
(function () {
  'use strict';
  function key() { var a = new Uint8Array(16); window.crypto.getRandomValues(a); return Array.prototype.map.call(a, function (b) { return ('0' + b.toString(16)).slice(-2); }).join(''); }
  Array.prototype.forEach.call(document.querySelectorAll('form[data-t2xb-form]'), function (form) {
    var idem = key(), busy = false, status = form.querySelector('.t2xb-status');
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      if (busy) return;
      var file = form.querySelector('input[type=file]'), order = form.querySelector('[name=order_number]');
      if (!order.value.trim() || !file.files.length) { status.textContent = 'Enter the order number and choose a file.'; (order.value.trim() ? file : order).focus(); return; }
      busy = true; status.textContent = 'Uploading...';
      fetch(form.getAttribute('data-endpoint'), { method: 'POST', credentials: 'same-origin', headers: { 'X-WP-Nonce': form.getAttribute('data-nonce'), 'Idempotency-Key': idem }, body: new FormData(form) })
        .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
        .then(function (res) { busy = false; if (res.ok && res.j.reference) { status.textContent = 'Received. Reference: ' + res.j.reference; form.reset(); idem = key(); } else { status.textContent = (res.j && res.j.message) || 'Could not upload. Nothing was saved.'; } })
        .catch(function () { busy = false; status.textContent = 'Could not upload. Nothing was saved.'; });
    });
  });
})();
