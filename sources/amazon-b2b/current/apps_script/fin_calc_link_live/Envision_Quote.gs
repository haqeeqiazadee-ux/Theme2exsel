/**
 * Envision_Quote.gs - signed endpoint on the private DHL sheet script, for the envision-connect.com shipping method.
 *
 * Reuses the engine in DHL_Shipping.gs: dhlGetSettings_, dhlGetCredentials_, dhlParseDimensions_, dhlCustomsRegime_, dhlCachedQuote_.
 * Answers only {ok, total, currency, service}. Never duty, VAT, supplier price or any other figure.
 *
 * Signature follows vlPortalSignature_ in VAT_Link.gs. Apps Script gives doPost no request headers, so the signature travels in the JSON
 * envelope {signature, body}. Secret: script property ENVISION_QUOTE_SECRET. Deploying this as a web app is a founder step (consent screen).
 */
var ENV_QUOTE = { SECRET_PROP: 'ENVISION_QUOTE_SECRET', MAX_AGE_S: 300, MAX_LINES: 40, NONCE_TTL_S: 600, FX_MIN: 0.6, FX_MAX: 1.1 };

/** True when "t=<unix>,v1=<hex>" is a fresh HMAC of '<t>.<body>'. Pure: the HMAC is passed in. */
function envQuoteSignatureOk_(signature, body, secret, nowS, hmacHex) {
  var m = /^t=(\d+),v1=([0-9a-f]{64})$/.exec(String(signature || ''));
  if (!m || !secret) return false;
  if (Math.abs(nowS - Number(m[1])) > ENV_QUOTE.MAX_AGE_S) return false;
  var want = hmacHex(m[1] + '.' + body, secret);
  if (want.length !== m[2].length) return false;
  var diff = 0;
  for (var i = 0; i < want.length; i++) diff |= want.charCodeAt(i) ^ m[2].charCodeAt(i);
  return diff === 0;
}

/**
 * The same job DHL_QUOTE builds, one per cart line. Pure, apart from the helpers it shares with DHL_QUOTE.
 * Built field by field on purpose: a line's internal UPI product_key (UPI M15) is never copied into the job, so it never
 * reaches DHL (contract 4.10). partNumber stays the store's product id.
 */
function envQuoteBuildJob_(line, request, settings) {
  var dims = dhlParseDimensions_((line.cm || []).join(' x ')) || dhlParseDimensions_(settings.fallbackDimensionsCm);
  if (!dims && !settings.defaultPackageType) return null;
  if (!(Number(line.kg) > 0) || !(Number(line.qty) > 0)) return null;
  if (line.value !== undefined && line.value !== null && line.value !== '' && envQuoteFromGbp_(dhlParseNumber_(line.value), settings) === null) {
    return null;   // the store's GBP value cannot be stated in the account's currency: by-quote, never a mislabelled value
  }
  var dc = dhlToCountryCode_(request.country, settings.destinationCountryCode);
  var serviceKey = request.service === undefined || request.service === null || request.service === '' ? '' : String(request.service);
  if (serviceKey && !DHL_SERVICE_NAMES[serviceKey]) return null;   // an unknown service is by-quote, never the cheapest one
  return {
    ok: true,
    serviceKey: serviceKey,
    insured: request.insured === true,
    weight: Number(line.kg),
    dims: dims,
    packageType: settings.defaultPackageType || '',
    quantity: Number(line.qty),
    unitValue: envQuoteFromGbp_(dhlParseNumber_(line.value), settings),
    hsCode: line.hs ? String(line.hs).replace(/[\s.]/g, '') : '',
    originCountry: settings.originCountryCode,
    destCountry: dc,
    destPostcode: request.postcode || settings.destinationPostalCode,
    isCustomsDeclarable: dhlCustomsRegime_(settings.originCountryCode, dc) === 'import',
    partNumber: String(line.id || ''),
    productName: 'Envision cart line ' + String(line.id || '')
  };
}

/**
 * One order is one shipment: every line is packed with the engine's own carton code and all the cartons go on one DHL
 * request, so the real sizes and the order's total value reach DHL. A shared HS code is kept; mixed lines send none, so
 * DHL prices the freight only. Null, so by-quote, when a line has no job or the cartons exceed one DHL shipment. Pure.
 */
function envQuoteConsolidate_(lines, request, settings) {
  var packages = [], kg = 0, value = 0, hs = null, first = null;
  for (var i = 0; i < lines.length; i++) {
    var job = envQuoteBuildJob_(lines[i], request, settings);
    if (!job || !job.dims) return null;
    first = first || job;
    kg += job.weight * job.quantity;
    value += (job.unitValue || 0) * job.quantity;
    hs = hs === null ? job.hsCode : (hs === job.hsCode ? hs : '');
    var cartons = dhlPackCartons_(job.weight, job.dims, job.quantity, settings);
    for (var c = 0; c < cartons.length; c++) {
      for (var n = 0; n < cartons[c].count; n++) {
        var pkg = { weight: cartons[c].weight, dimensions: cartons[c].dims };
        if (job.packageType) pkg.typeCode = job.packageType;
        packages.push(pkg);
      }
    }
  }
  if (!packages.length || packages.length > DHL_MAX_PACKAGES) return null;
  first.presetPackages = packages;
  first.weight = Number(kg.toFixed(3));
  first.quantity = 1;
  first.unitValue = Number(value.toFixed(2));
  first.hsCode = hs || '';
  first.partNumber = 'order';
  first.productName = 'Envision order';
  return first;
}

/** Quotes the order as one shipment. Any failure fails the whole quote, so the site shows by-quote. */
function envQuoteTotal_(request, settings, creds, quoteFn) {
  var lines = request.lines || [];
  if (!lines.length || lines.length > ENV_QUOTE.MAX_LINES) return null;
  var job = lines.length === 1 ? envQuoteBuildJob_(lines[0], request, settings) : envQuoteConsolidate_(lines, request, settings);
  if (!job) return null;
  var r = quoteFn(job, settings, creds);
  if (r.total === null || r.total === undefined || !(Number(r.total) > 0)) return null;
  var gbp = envQuoteToGbp_(Number(r.total), settings);
  if (gbp === null) return null;
  var answer = { ok: true, total: Number(gbp.toFixed(2)), currency: 'GBP', service: r.productName || '' };
  if (job.insured === true) {
    // The price DHL returned for insurance, in GBP; null when DHL returned none ("insurance not priced"): never an assumed percentage.
    var ins = r.insurance === null || r.insurance === undefined ? null : envQuoteToGbp_(Number(r.insurance), settings);
    answer.insurance = ins === null ? null : Number(ins.toFixed(2));
  }
  return answer;
}

/**
 * The store sells in GBP and the DHL account answers in EUR, so a EUR total converts at the sheet's moqFxEurToGbp (GBP per EUR).
 * Null when the rate is missing, an error or implausible: the site then shows by-quote, never a guessed price. Pure.
 */
function envQuoteToGbp_(total, settings) {
  var currency = String(settings.currencyCode || 'GBP').toUpperCase();
  if (currency === 'GBP') return total;
  if (currency !== 'EUR') return null;
  var fx = dhlParseNumber_(settings.moqFxEurToGbp);
  return fx >= ENV_QUOTE.FX_MIN && fx <= ENV_QUOTE.FX_MAX ? total * fx : null;
}

/**
 * The store sends values in GBP; DHL reads the declared value in the sheet's currency (settings.currencyCode, EUR for this account),
 * so a GBP value converts at the same moqFxEurToGbp the answer uses (Codex EU punch list #15: GBP was sent labelled as EUR). Null
 * when it cannot be converted. Pure.
 */
function envQuoteFromGbp_(gbp, settings) {
  if (gbp === null || gbp === undefined || !isFinite(gbp)) return gbp;
  var currency = String(settings.currencyCode || 'GBP').toUpperCase();
  if (currency === 'GBP') return gbp;
  if (currency !== 'EUR') return null;
  var fx = dhlParseNumber_(settings.moqFxEurToGbp);
  return fx >= ENV_QUOTE.FX_MIN && fx <= ENV_QUOTE.FX_MAX ? Number((gbp / fx).toFixed(2)) : null;
}

function envQuoteHmacHex_(text, secret) {
  return Utilities.computeHmacSha256Signature(text, secret).map(function (b) { return ('0' + (b & 0xff).toString(16)).slice(-2); }).join('');
}

/** Private signed route. Fixed codes only; every refusal has the same response. */
function envQuoteRefuse_(reason) {
  console.error(reason);
  return clApiOut_({ ok: false });
}

function envQuoteHandle_(envelope) {
  var reason = 'invalid_request';
  try {
    var secret = PropertiesService.getScriptProperties().getProperty(ENV_QUOTE.SECRET_PROP);
    if (!secret) return envQuoteRefuse_('missing_secret');
    if (!envQuoteSignatureOk_(envelope.signature, envelope.body, secret, Math.floor(Date.now() / 1000), envQuoteHmacHex_)) return envQuoteRefuse_('bad_signature');
    var request = JSON.parse(envelope.body);
    if (!request || typeof request !== 'object') return envQuoteRefuse_('invalid_request');
    var cache = CacheService.getScriptCache();
    var nonceKey = 'envq_' + String(request.nonce || '').slice(0, 60);
    if (!request.nonce || cache.get(nonceKey)) return envQuoteRefuse_('replay');
    cache.put(nonceKey, '1', ENV_QUOTE.NONCE_TTL_S);
    reason = 'no_settings_tab';
    var settings = dhlGetSettings_();
    settings.envQuoteTimeZone_ = finSpreadsheet_().getSpreadsheetTimeZone() || 'Etc/UTC';
    reason = 'missing_credentials';
    var creds = dhlGetCredentials_();
    if (envQuoteToGbp_(1, settings) === null) return envQuoteRefuse_('fx_missing');
    reason = 'dhl_error';
    var answer = envQuoteTotal_(request, settings, creds, dhlCachedQuote_);
    return answer ? clApiOut_(answer) : envQuoteRefuse_('dhl_error');
  } catch (err) {
    return envQuoteRefuse_(reason);
  }
}
