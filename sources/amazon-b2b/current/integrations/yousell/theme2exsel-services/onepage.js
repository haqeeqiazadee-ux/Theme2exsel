/* Presentation only: close the mobile menu and reveal offers reached through legacy deep links. */
document.querySelectorAll('.ys-mobile-nav a').forEach(function (link) {
    link.addEventListener('click', function () {
        const menu = link.closest('details');
        if (menu) menu.open = false;
    });
});
function revealOffer() {
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch (_) { return; }
    const target = document.getElementById(id);
    if (!target) return;
    let expanded = false;
    for (let node = target; node; node = node.parentElement) {
        if (node.tagName === 'DETAILS' && !node.open) { node.open = true; expanded = true; }
    }
    if (expanded) target.scrollIntoView({ block: 'start' });
}
window.addEventListener('hashchange', revealOffer);
revealOffer();

/* Search only prepares validated inputs; paid orders are the fulfilment trigger. */
(function () {
    const app = document.querySelector('.ys-search-app');
    if (!app) return;
    const form = app.querySelector('form');
    const response = app.querySelector('.ys-search-response');
    const checkout = app.querySelector('.ys-search-checkout');
    const enquiry = app.querySelector('.ys-search-enquiry');
    try {
        const gates = JSON.parse(app.dataset.saleGates || '{}');
        Object.entries(gates).forEach(function ([key, open]) {
            const card = document.getElementById('service-' + key);
            const badge = card && card.querySelector('.ys-availability');
            if (badge) badge.textContent = open ? 'Available now' : 'Enquire first';
        });
    } catch (_) { /* Server-side checkout validation remains authoritative. */ }
    let nonce;
    let busy = false;
    let revision = 0;
    form.addEventListener('input', function () { revision++; response.hidden = true; checkout.hidden = true; });
    async function request(action, data) {
        const body = data instanceof FormData ? data : new URLSearchParams(data || {});
        body.set('action', action);
        const res = await fetch(app.dataset.endpoint, {method: 'POST', credentials: 'same-origin', body, cache: 'no-store'});
        const result = await res.json();
        if (!res.ok || !result.success) throw new Error(result.data && result.data.message || 'We could not check this request. Please refresh and try again.');
        return result.data;
    }
    async function token() {
        if (!nonce) nonce = (await request('ys_search_config')).nonce;
        return nonce;
    }
    function message(text) {
        response.hidden = false;
        response.querySelector('.ys-search-message').textContent = text;
    }
    form.addEventListener('change', function (event) {
        if (event.target.name !== 'service') return;
        const service = event.target.value;
        const marketLabel = form.querySelector('.ys-market-label');
        if (marketLabel) marketLabel.textContent = service === 'expansion-check' ? 'Current Amazon marketplace' : 'Target marketplace country';
        const files = ['supplier-analysis', 'account-audit', 'wholesale-block', 'route-plan'].includes(service);
        form.elements.identifier.placeholder = files ? 'Add your report files below' : service === 'listing-gap-report' ? 'ASIN of your listing' : service === 'expansion-check' ? 'ASIN, EAN, UPC or GTIN' : event.target.dataset.placeholder;
        form.elements.identifier.disabled = files;
        form.querySelector('.ys-extra-products').hidden = service !== 'profit-passports';
        form.querySelector('.ys-buy-label').hidden = !['profit-passports', 'research-brief'].includes(service);
        form.querySelector('.ys-buy-label span').textContent = service === 'research-brief' ? 'Budget per unit (GBP)' : 'Buy price per unit (GBP)';
        const advanced = app.querySelector('.ys-workflow-fields');
        if (advanced) {
            const workflow = !['profit-passports', 'research-brief'].includes(service);
            advanced.hidden = !workflow;
            advanced.querySelectorAll('.ys-workflow-field').forEach(function (field) {
                const visible = workflow && field.dataset.services.split(' ').includes(service);
                field.hidden = !visible;
                field.querySelectorAll('input,textarea,select').forEach(function (input) { input.disabled = !visible; });
            });
        }
        if (service === 'route-plan') form.elements.identifier.disabled = true;
        response.hidden = true;
        checkout.hidden = true;
    });
    form.addEventListener('submit', async function (event) {
        event.preventDefault();
        if (busy) return;
        busy = true;
        const submittedRevision = revision;
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        checkout.hidden = true;
        enquiry.hidden = true;
        response.querySelector('h3').textContent = '';
        response.querySelector('.ys-search-selection').textContent = '';
        message('Checking your request…');
        try {
            const data = new FormData(form);
            const targets = form.elements.targets;
            if (targets && !targets.disabled) data.set('targets', Array.from(targets.selectedOptions, option => option.value).join(','));
            data.set('nonce', await token());
            const result = await request('ys_search_prepare', data);
            if (submittedRevision !== revision) return;
            response.querySelector('h3').textContent = result.title;
            response.querySelector('.ys-search-selection').textContent = [result.identifier, result.scope, result.price].join(' · ');
            message(result.message);
            checkout.hidden = !result.open;
            enquiry.href = result.enquiry;
            enquiry.hidden = result.open;
            enquiry.textContent = result.signup_required ? 'Sign in or create your free account ↗' : 'Ask about this report ↗';
            response.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'nearest'});
        } catch (error) { nonce = null; message(error.message); }
        finally { busy = false; button.disabled = false; }
    });
    document.querySelectorAll('.ys-select-report').forEach(function (button) {
        button.addEventListener('click', function () {
            const radio = form.querySelector('input[value="' + button.dataset.service + '"]');
            if (radio) radio.click();
            form.elements.identifier.focus({preventScroll: true});
            app.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'center'});
        });
    });
    checkout.addEventListener('click', async function () {
        if (busy) return;
        busy = true;
        checkout.disabled = true;
        try {
            const result = await request('ys_search_checkout', {nonce: await token()});
            const target = new URL(result.url, location.origin);
            if (target.origin !== location.origin) throw new Error('Checkout is unavailable. Please refresh and try again.');
            location.assign(target.href);
        } catch (error) { message(error.message); busy = false; checkout.disabled = false; }
    });
    try {
        const resume = JSON.parse(app.dataset.resume || '{}');
        const radio = Array.from(form.querySelectorAll('input[name="service"]')).find(input => input.value === resume.service);
        if (radio) {
            radio.click();
            form.elements.market.value = resume.market;
            form.elements.identifier.value = resume.identifier || '';
            app.scrollIntoView({block: 'start'});
        }
    } catch (_) { /* An invalid resume hint never submits a request. */ }
}());
