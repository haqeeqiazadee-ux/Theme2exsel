/**
 * Envision 48h test: dynamic product control for Google Search (G1, G2).
 * Paste into Google Ads > Tools > Bulk actions > Scripts, authorise, schedule HOURLY.
 *
 * Every run:
 *  - reads the engine's google_control tab (one row per product, rebuilt hourly by ads_engine.py on the PC);
 *  - include=TRUE: builds the ad group if missing (keywords + a responsive search ad), sets its max CPC to the product's
 *    affordable CPC and enables it. R45 (founder, 3 Dec 2026: "No prices in search ads"): ad text carries NO price, so it is static
 *    per group and a price change never rebuilds an ad. An existing ad is replaced only when the engine's copy changed (for
 *    example the first run after R45 replaces pre-R45 ads that still show a price); a row whose text would carry a price pauses
 *    its group instead (PRICE_RE below mirrors live_price.PRICE_IN_TEXT; a test pins them together);
 *  - include=FALSE, or a product no longer listed in that campaign: pauses its ad group;
 *  - writes each product's cost, clicks, conversions and average CPC over the test into google_perf, which the engine
 *    reads back to drop products whose clicks cost more than their margin allows;
 *  - pauses a whole campaign when its spend reaches its allocation (backstop; the budgets already cap it).
 * Managed ad groups are named "... [store_id]" and keyed by campaign + store id, so the same product in G1 and G2 is two
 * separate groups. It never enables a campaign and never touches campaigns outside G1/G2 and the one brand campaign.
 *
 * Brand campaign (R22, founder 2 Dec 2026: the ONLY paid search that may run is Google brand exact-match; R47, 3 Dec 2026: its limit is a
 * campaign TOTAL budget equal to its ledger reservation, EUR 15 at the start; EUR 8.93 was billed before the pilot): brandRun() controls the one campaign named BRAND.name (exactly one must carry the name; zero or several -> nothing is changed).
 * ONE currency: the account bills in EUR and every limit below is EUR compared with the EUR cost Google reports; the script pauses the
 * campaign when the account currency is not EUR. It never enables the campaign (the founder's start does). Each run it
 *  - refuses (pauses) a campaign without a total budget, or with one above the engine's ledger reservation (control_meta brand_total_eur);
 *  - pauses any enabled keyword that is not exact match of a brand term;
 *  - pauses the campaign when its spend reaches the reservation, at the S0 stop of the seed (account-wide, committed included),
 *    at twice the daily cap, and whenever a cost cannot be read.
 * It also pauses the campaign when its settings are not Search-only (Google Search on; Search Partners and Display off; channel type SEARCH).
 * The 'no order' pause (EUR 13.50) is the ENGINE's: it reads the order ledger and publishes brand_stop in control_meta; enquiries and
 * Google's own conversion count are reporting only. A missing brand_stop column, or any text in it, pauses the campaign.
 * Any engine halt (not armed, stale or missing heartbeat, an engine stop) pauses it through haltAll().
 * Its spend is reported to the engine as google_perf store_id 0, so the engine's totals, S0 and the 10-to-1 stops count it.
 *
 * Repository copy (2026-11-28): the control sheet ID is NOT stored here. Google Ads scripts have no Script Properties, so
 * paste the ID (dyn_config.local.json "spreadsheet_id") into SHEET_ID in the Google Ads editor only; the script refuses
 * to run while the placeholder is still in place.
 */
var SHEET_ID = 'PASTE_CONTROL_SHEET_ID_HERE';
var CAMPAIGNS = {G1: 'G1 Trade IT & print', G2: 'G2 Wholesale beauty & fragrance'};
var ALLOCATION = {G1: 0, G2: 0};   // R47: no ledger reservation channel exists for the returning/Shopping campaigns yet, so a zero allocation keeps them paused (fail closed); EUR (the account currency), compared with the EUR cost Google reports; G1/G2 stay inert while the engine clears no product search
var BRAND = {name: 'G3 Brand exact', id: '24601366510',   // the published campaign id (PPC, 4 Dec 2026); brandIdentity() halts on a campaign of this name with any other id
             terms: ['envision connect', 'envision-connect', 'envisionconnect'], currency: 'EUR',
             dailyCapEur: 5, seedEur: 500, committedEur: 8.93, haltFraction: 0.9};   // committedEur = billed before the pilot (Ads billing); the campaign's EUR limit is the engine's ledger reservation (control_meta brand_total_eur)
var TEST_START = '20261202';   // PILOT: set to the pilot start date (yyyymmdd) when it launches; the stats, backstop and the engine's S0/S1 count from it
var MAX_CONTROL_AGE_H = 3;     // the engine republishes hourly; older than this the whole pilot is halted (B19, Codex P1)
var MAX_CLOCK_SKEW_MS = 600000;   // a heartbeat dated more than 10 minutes ahead is a wrong clock, not a fresh engine (Codex B19P-02)

function main() {
  if (!SHEET_ID || SHEET_ID.indexOf('PASTE_') === 0) {
    throw new Error('SHEET_ID is still the placeholder: paste the ads control sheet ID before scheduling this script');
  }
  var today = Utilities.formatDate(new Date(), 'Europe/London', 'yyyyMMdd');
  var ss = null, rows = null, halt = '';
  try {   // Codex B19-R2-01: opening, the heartbeat and the control read are ALL inside the guard; any failure pauses everything
    ss = SpreadsheetApp.openById(SHEET_ID);
    var before = engineBeat(ss);
    halt = before.halt;
    if (!halt) {
      rows = readControl(ss.getSheetByName('google_control'));
      // Codex B19P-01: the engine invalidates the heartbeat before it touches any control tab and rewrites it (new generation) after the
      // last one, so an unchanged, clear heartbeat before AND after the read proves the rows belong to one complete publish
      var after = engineBeat(ss);
      if (after.halt) halt = after.halt;
      else if (after.key !== before.key) halt = 'engine republished while the control rows were being read';
      // Codex B19P-R2-01: every row carries the generation of the publish that wrote it; a row from another publish (two overlapping
      // publishers, a failed one) is never acted on, whatever the heartbeat says
      else if (rows.trailer !== before.gen) halt = 'control snapshot is incomplete or belongs to a different engine publish';
      else if (rows.some(function (r) { return r.generation !== before.gen; })) halt = 'control rows belong to a different engine publish';
    }
  } catch (e) {
    halt = 'control sheet unreadable: ' + e;
  }
  if (halt) { haltAll(ss, halt, today); return; }
  try {
    normalRun(ss, rows, today, before.brandStop || '', before.brandTotalEur);
  } catch (e) {   // Codex B19P-R4-01: any failure on the normal path (one pause throwing, a quota error) pauses everything instead of aborting half way
    haltAll(ss, 'processing failed: ' + e, today);
  }
}

function normalRun(ss, rows, today, brandStop, brandTotalEur) {
  var dups = [];
  var existing = indexAdGroups(dups);
  var seen = {}, log = [];
  // Codex R3-F3: a second managed group with the same [id] in one campaign is never managed: pause it and say so
  dups.forEach(function (ag) { if (ag.isEnabled()) ag.pause(); log.push(ag.getName() + ' paused: duplicate of a managed group'); });
  rows.forEach(function (r) {
    var key = r.campaign + ':' + r.store_id;
    seen[key] = true;
    var ag = existing[key];
    if (r.include && !(isFinite(r.max_cpc) && r.max_cpc > 0)) {
      if (ag && ag.isEnabled()) ag.pause();
      log.push(r.store_id + ' paused: max_cpc must be a finite positive value (no bid)');
      return;
    }
    if (r.include && carriesPrice(r.headlines.concat(r.descriptions).join(' | '))) {
      // R45: never build or keep serving an ad whose text states a price
      if (ag && ag.isEnabled()) ag.pause();
      log.push(r.store_id + ' paused: ad text would carry a price (R45)');
      return;
    }
    if (r.include) {
      var fresh = false;
      if (!ag) {
        ag = buildAdGroup(r, log); fresh = true;
        if (!ag) { log.push(r.store_id + ' build failed'); return; }
        existing[key] = ag;   // a repeated row must not build the same group twice
      }
      ag.bidding().setCpc(r.max_cpc);
      // a new ad group already got its ad in buildAdGroup; an existing one must carry the current (price-free) copy
      if (!fresh && !syncAd(ag, r)) {
        if (ag.isEnabled()) ag.pause();
        log.push(r.store_id + ' paused: current ad could not be built');
        return;
      }
      enableParts(ag, r);   // Codex R3-F2: keywords and the current ad imported paused (Ads Editor) must serve too
      if (ag.isPaused()) { ag.enable(); log.push(r.store_id + ' enabled'); }
    } else if (ag && ag.isEnabled()) {
      ag.pause(); log.push(r.store_id + ' paused: ' + r.reason);
    }
  });
  Object.keys(existing).forEach(function (key) {
    if (!seen[key] && existing[key].isEnabled()) { existing[key].pause(); log.push(key + ' paused: no longer listed'); }
  });
  var perfDups = [];
  // re-read, so groups built this run are reported too; Codex R4-F1: paused duplicates keep reporting their spend
  writePerf(ss, indexAdGroups(perfDups), today, perfDups);
  backstop(today, log);
  auditPriceInventory(log);   // R45: a throw here halts everything (normalRun's caller), exactly like any other processing failure
  brandRun(today, log, brandStop, brandTotalEur);
  Logger.log(log.length ? log.join('\n') : 'no changes');
}

function haltAll(ss, halt, today) {
  // Independent of the PC and of the control sheet: pauses every managed ad group, every duplicate and both campaigns first,
  // then tries to keep the spend visible. Each step is guarded so one failure cannot stop the next pause.
  var log = [];
  function step(label, fn) { try { fn(); } catch (e) { log.push(label + ' failed: ' + e); } }
  step('ad groups', function () {
    var dups = [], existing = indexAdGroups(dups);
    // Codex B19-R3-01: every group has its OWN guard, so one failed pause never skips the rest
    function pauseOne(label, ag) {
      try { if (ag.isEnabled()) { ag.pause(); log.push(label + ' paused: ' + halt); } } catch (e) { log.push(label + ' pause failed: ' + e); }
    }
    Object.keys(existing).forEach(function (key) { pauseOne(key, existing[key]); });
    dups.forEach(function (ag) { pauseOne('duplicate', ag); });
  });
  Object.keys(CAMPAIGNS).forEach(function (k) {
    step(k + ' campaign', function () {
      var it = AdsApp.campaigns().withCondition("Name = '" + CAMPAIGNS[k] + "'").get();
      if (it.hasNext()) { var c = it.next(); if (c.isEnabled()) { c.pause(); log.push(k + ' campaign paused: ' + halt); } }
    });
  });
  step('brand campaign', function () {
    var it = AdsApp.campaigns().withCondition("Name = '" + BRAND.name + "'").get();
    while (it.hasNext()) { var c = it.next(); if (c.isEnabled()) { c.pause(); log.push('brand campaign paused: ' + halt); } }   // pausing is always allowed, also for duplicates
  });
  if (ss) {
    step('performance tab', function () {
      var perfDups = [];   // Codex B19-R2-02: duplicate groups keep reporting their spend, exactly as on the normal path
      writePerf(ss, indexAdGroups(perfDups), today, perfDups);
    });
  }
  Logger.log('HALT: ' + halt + (log.length ? '\n' + log.join('\n') : ''));
}

function engineHalt(ss) { return engineBeat(ss).halt; }

function engineBeat(ss) {
  var sh = ss.getSheetByName('control_meta');
  if (!sh) return {halt: 'engine control_meta tab missing', key: ''};
  var v = sh.getDataRange().getValues();
  if (v.length < 2) return {halt: 'engine control_meta is empty', key: ''};
  var raw = v[1][0], at;
  if (raw instanceof Date) at = raw;
  else {
    var t = String(raw).trim();   // the engine writes exactly yyyy-MM-ddTHH:mm:ssZ (UTC); anything else is not its stamp
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(t)) return {halt: 'engine control_meta timestamp unreadable', key: ''};
    at = new Date(t);
  }
  if (isNaN(at.getTime())) return {halt: 'engine control_meta timestamp unreadable', key: ''};
  var age = Date.now() - at.getTime();
  if (age > MAX_CONTROL_AGE_H * 3600000) return {halt: 'engine control is stale (' + raw + ')', key: ''};
  if (age < -MAX_CLOCK_SKEW_MS) return {halt: 'engine control is dated in the future (' + raw + ')', key: ''};
  if (String(v[1][1]).replace(/\s/g, '') !== '') return {halt: 'engine stop: ' + v[1][1], key: ''};
  // brand_stop: the engine's brand-only stop (no qualified CRM enquiry at the pause spend). A missing column is unknown, so it stops the brand campaign.
  var bi = (v[0] || []).indexOf('brand_stop');
  var brandStop = bi < 0 ? 'engine control_meta has no brand_stop column: qualified enquiries unknown' : String(v[1][bi]).trim();
  // brand_total_eur: the engine's euro-ledger reservation for the own-name campaign (R47). A missing column or an unreadable figure is unknown: NaN stops the brand campaign.
  var ti = (v[0] || []).indexOf('brand_total_eur');
  var brandTotalEur = ti < 0 ? NaN : Number(String(v[1][ti]).trim() === '' ? NaN : v[1][ti]);
  return {halt: '', key: String(raw) + '|' + String(v[1][3]), gen: String(v[1][3]), brandStop: brandStop, brandTotalEur: brandTotalEur};
}

function readControl(sheet) {
  var v = sheet.getDataRange().getValues(), h = v[0] || [], out = [];
  out.trailer = '';   // the generation of the '#end' closing row; empty when the snapshot is not complete
  for (var i = 1; i < v.length; i++) {
    var o = {};
    for (var j = 0; j < h.length; j++) o[h[j]] = v[i][j];
    if (String(o.store_id) === '#end') { out.trailer = String(o.generation); continue; }
    if (!CAMPAIGNS[o.campaign]) continue;
    out.push({generation: String(o.generation), store_id: String(o.store_id), campaign: o.campaign, include: String(o.include).toUpperCase() === 'TRUE',
              max_cpc: (typeof o.max_cpc === 'number' || typeof o.max_cpc === 'string') ? Number(o.max_cpc) : NaN, ad_group: String(o.ad_group), url: String(o.final_url),
              keywords: String(o.keywords).split('|').filter(String), headlines: String(o.headlines).split('|').filter(String),
              descriptions: String(o.descriptions).split('|').filter(String), reason: String(o.reason)});
  }
  return out;
}

function campaignKey(name) {
  return Object.keys(CAMPAIGNS).filter(function (k) { return CAMPAIGNS[k] === name; })[0];
}

function indexAdGroups(dups) {
  // key "G1:52792" -> ad group; groups without a trailing [store_id], removed groups and other campaigns are not managed
  // the campaign filter is campaignKey(): a group whose campaign is not G1/G2 gets no key and is never touched.
  // A later group with an already-seen key is a duplicate: it goes to dups (when given) and is not managed.
  var map = {};
  var it = AdsApp.adGroups().withCondition('Status IN [ENABLED, PAUSED]').get();
  while (it.hasNext()) {
    var ag = it.next(), m = ag.getName().match(/\[(\d+)\]$/), k = campaignKey(ag.getCampaign().getName());
    if (m && k) {
      if (map[k + ':' + m[1]]) { if (dups) dups.push(ag); } else map[k + ':' + m[1]] = ag;
    }
  }
  return map;
}

function buildAdGroup(r, log) {
  if (!(isFinite(r.max_cpc) && r.max_cpc > 0)) return null;
  var c = AdsApp.campaigns().withCondition("Name = '" + CAMPAIGNS[r.campaign] + "'").get();
  if (!c.hasNext()) return null;
  var op = c.next().newAdGroupBuilder().withName(r.ad_group).withCpc(r.max_cpc).withStatus('PAUSED').build();
  if (!op.isSuccessful()) return null;
  var ag = op.getResult();
  var made = 0;
  r.keywords.forEach(function (k) { if (ag.newKeywordBuilder().withText(k).withFinalUrl(r.url).build().isSuccessful()) made++; });
  if (made < r.keywords.length) log.push(r.store_id + ' keywords built ' + made + '/' + r.keywords.length);
  // no keyword -> the group could never serve: remove it so the next run rebuilds it whole
  if (!made) { ag.remove(); return null; }
  if (!buildAd(ag, r).isSuccessful()) return null;   // no ad -> the group stays PAUSED and is never enabled
  return ag;
}

// R45: search ad text carries no price. Mirror of live_price.PRICE_IN_TEXT (ads_engine side); keep the two identical.
var PRICE_RE = /[£$€¥₹]|\d[.,]\d{2}(?!\d)|\b(?:gbp|eur|usd)\b|\b(?:gbp|eur|usd)\d|\d(?:gbp|eur|usd)\b|\b(?:pounds?|euros?|dollars?|quid|bucks|cents?|pence|penny)\b|\b\d{1,3}\s?p\b|\d\s*%|\bper\s*cent\b|\bpercent\b|\bfrom\s+\d|\b(?:below|cheap\w*|lowest|discount\w*|save|saving\w*|sale|off|bargain\w*|deals?|offers?|clearance|half[- ]price)\b|\b(?:pric(?:e|es|ed|ing)|costs?|total)\b|\b(?:ex|exc|excl|excluding|inc|incl|including)[.\s-]*vat\b|\b(?:lot|order)\s+(?:total|value)\b|\bper\s+unit\b/i;
function carriesPrice(text) { return PRICE_RE.test(String(text || '')); }

// R47 (founder, 3 Dec 2026): a product search ad carries ONLY line 1 (the product name) plus the approved lines below; line 2 is pinned.
// Mirror of ad_copy.py (a test pins the two together). No ad, in any campaign, may carry a forbidden claim.
var LINE2 = "Bulk Lots Only, Not Singles";
var APPROVED_HEADLINES = ["Bulk Lots Only, Not Singles", "Minimum Order Applies", "Live Stock On The Page", "UK VAT Invoice On Every Order", "Buy Online, No Account Needed", "Ask For One Written Quote"];
var APPROVED_DESCRIPTIONS = ["Sold in trade lots with a minimum order. Stock, order details and delivery are on the page", "Check out online, or ask our trade desk for one written quote."];
var FORBIDDEN_RE = /official|authori[sz]ed|\bpartner|\bbest\b|cheap|trade\s+prices?|lot\s+total|whatsapp|sign\s+in\s+with\s+google|guarantee|\bfrom\b|\bbelow\b|\b(?:deliver\w*|shipping|postage|carriage)\b(?:\W+\w+){0,4}?\W+includ\w*|\binclud\w*\b(?:\W+\w+){0,4}?\W+(?:deliver\w*|shipping|postage|carriage)\b|\bfree\s+(?:uk\s+)?(?:deliver\w*|shipping|postage|carriage)/i;
function ruleProblem(t, product) {
  // t = {heads, descs, paths}; product = true for the G1/G2 product ads (approved lists apply), false for the brand ad (price and claims only)
  var all = t.heads.concat(t.descs, t.paths).join(' | ');
  if (carriesPrice(all)) return 'its text carries a price';
  if (FORBIDDEN_RE.test(all)) return 'its text carries a forbidden claim';
  if (!product) return '';
  if (t.descs.some(function (d) { return APPROVED_DESCRIPTIONS.indexOf(d) < 0; })) return 'a description is not on the approved list';
  if (t.heads.filter(function (h) { return APPROVED_HEADLINES.indexOf(h) < 0; }).length > 1) return 'a headline is not on the approved list';
  // the fixed line 2 must be there AND pinned to HEADLINE_2 (AdTextAsset.pinning is null when unpinned, so null/undefined fail too:
  // an unpinned copy of the line could be served in any position)
  var i2 = t.heads.indexOf(LINE2);
  if (i2 < 0) return 'the fixed line 2 is missing';
  if (!t.pins || t.pins[i2] !== 'HEADLINE_2') return 'the fixed line 2 is not pinned to headline position 2';
  return '';
}

function buildAd(ag, r) {
  // R47: the fixed line 2 is pinned to headline position 2 (Google Ads Scripts: {text, pinning: 'HEADLINE_2'})
  var heads = r.headlines.slice(0, 15).map(function (h) { return h === LINE2 ? {text: h, pinning: 'HEADLINE_2'} : h; });
  return ag.newAd().responsiveSearchAdBuilder().withHeadlines(heads)
    .withDescriptions(r.descriptions.slice(0, 4)).withFinalUrl(r.url).withPath1('trade').build();
}

function syncAd(ag, r) {
  // R45: the ad copy is static and price-free (the first description is a fixed marker line), so this never runs because of a price
  // change. Ads whose first description differs are from an older copy (or pre-R45 and still carry a price): they are removed once a
  // current ad exists. Returns false when no current ad could be built, so the caller pauses the group.
  var it = ag.ads().withCondition("Type = RESPONSIVE_SEARCH_AD").withCondition('Status IN [ENABLED, PAUSED]').get(), current = false, old = [];
  while (it.hasNext()) {
    var ad = it.next();
    if (adIsCurrent(ad, r)) current = true; else old.push(ad);
  }
  if (!current) current = buildAd(ag, r).isSuccessful();
  if (current) {
    old.forEach(function (a) { a.remove(); });
    // Codex R4-F2: other ad types (expanded text ads) cannot carry the current copy; pause them, never remove them
    var others = ag.ads().withCondition('Status = ENABLED').get();
    while (others.hasNext()) { var o = others.next(); if (o.getType() !== 'RESPONSIVE_SEARCH_AD') o.pause(); }
  }
  return current;
}

// R45: every text an RSA can show (headlines, descriptions, both paths).
function rsaTexts(ad) {
  var a = ad.asType().responsiveSearchAd();
  return {
    heads: a.getHeadlines().map(function (x) { return x.text; }),
    pins: a.getHeadlines().map(function (x) { return x.pinning; }),
    descs: a.getDescriptions().map(function (x) { return x.text; }),
    paths: [a.getPath1() || '', a.getPath2() || '']
  };
}
function rsaPriceText(t) { return t.heads.concat(t.descs, t.paths).join(' | '); }

// R45/R47: an ad is "current" when it carries the engine's first description AND nothing in it breaks a rule: no price, no forbidden claim,
// every description and all but one headline (the product name) on the approved lists. Anything else is replaced.
function adIsCurrent(ad, r) {
  var t = rsaTexts(ad);
  return t.descs.indexOf(r.descriptions[0]) >= 0 && !ruleProblem(t, true);
}

var PRICE_ONLY_FIELD_TYPES = {PRICE: true, PROMOTION: true};   // asset types that ARE a price / promotion: never allowed in search ads (R45)
function managedCampaignNames() {
  return Object.keys(CAMPAIGNS).map(function (k) { return CAMPAIGNS[k]; }).concat([BRAND.name]);
}
function gaqlList(names) { return names.map(function (n) { return "'" + String(n).replace(/'/g, "\\'") + "'"; }).join(', '); }

// R45 (founder, 3 Dec 2026: "No prices in search ads"): every normal run audits what is ACTUALLY in the account for the managed campaigns
// (G1, G2 and the brand campaign): enabled RSAs, and enabled sitelink / callout / structured snippet / price / promotion assets at campaign,
// ad group and customer level. Anything that states a price is paused (PRICE and PROMOTION assets always). Any failure to read or to pause
// throws, and the caller halts everything (fail closed). Returns counts for the log.
function auditPriceInventory(log) {
  var names = gaqlList(managedCampaignNames()), ads = 0, assets = 0, paused = 0;
  [[gaqlList(Object.keys(CAMPAIGNS).map(function (k) { return CAMPAIGNS[k]; })), true], [gaqlList([BRAND.name]), false]].forEach(function (grp) {
    var it = AdsApp.ads().withCondition('Status = ENABLED').withCondition('CampaignName IN [' + grp[0] + ']').get();
    while (it.hasNext()) {
      var ad = it.next(); ads++;
      if (ad.getType() !== 'RESPONSIVE_SEARCH_AD') {
        // an ad type this script cannot read (legacy expanded text, call-only...) could state a price: fail closed, pause it (reversible)
        ad.pause(); paused++; log.push('ad paused: ' + ad.getType() + ' text cannot be checked (R45)');
      } else {
        var why = ruleProblem(rsaTexts(ad), grp[1]);
        if (why) { ad.pause(); paused++; log.push('ad paused: ' + why + ' (R45/R47)'); }
      }
    }
  });
  [['campaign_asset', 'campaignAsset', 'campaignAssetOperation', ' AND campaign.name IN (' + names + ')'],
   ['ad_group_asset', 'adGroupAsset', 'adGroupAssetOperation', ' AND campaign.name IN (' + names + ')'],
   ['customer_asset', 'customerAsset', 'customerAssetOperation', '']].forEach(function (lv) {
    var q = 'SELECT ' + lv[0] + '.resource_name, ' + lv[0] + '.field_type, asset.sitelink_asset.link_text, asset.sitelink_asset.description1, ' +
      'asset.sitelink_asset.description2, asset.callout_asset.callout_text, asset.structured_snippet_asset.header, ' +
      'asset.structured_snippet_asset.values, asset.promotion_asset.promotion_target, asset.price_asset.type, ' + lv[0] + '.status' + (lv[3] ? ', campaign.name' : '') + ' FROM ' + lv[0] +
      " WHERE " + lv[0] + ".status = 'ENABLED'" + lv[3];
    var rows = AdsApp.search(q);
    while (rows.hasNext()) {
      var row = rows.next(), link = row[lv[1]] || {}, a = row.asset || {}; assets++;
      var text = [(a.sitelinkAsset || {}).linkText, (a.sitelinkAsset || {}).description1, (a.sitelinkAsset || {}).description2,
        (a.calloutAsset || {}).calloutText, (a.structuredSnippetAsset || {}).header, ((a.structuredSnippetAsset || {}).values || []).join(' | '),
        (a.promotionAsset || {}).promotionTarget].filter(String).join(' | ');
      if (PRICE_ONLY_FIELD_TYPES[String(link.fieldType)] || carriesPrice(text)) {
        var op = {}; op[lv[2]] = {update: {resourceName: link.resourceName, status: 'PAUSED'}, updateMask: 'status'};
        var res = AdsApp.mutate(op);
        if (!res.isSuccessful()) throw new Error('could not pause a price-bearing ' + lv[0] + ': ' + res.getErrorMessages());
        paused++; log.push(lv[0] + ' paused: ' + String(link.fieldType) + ' asset states a price (R45)');
      }
    }
  });
  log.push('price inventory (R45): ads checked ' + ads + ', assets checked ' + assets + ', paused ' + paused);
  return {ads: ads, assets: assets, paused: paused};
}

function enableParts(ag, r) {
  // the group's paused keywords and its paused current RSA are switched on; stale ads were already removed
  var kw = ag.keywords().withCondition('Status = PAUSED').get();
  while (kw.hasNext()) kw.next().enable();
  var ads = ag.ads().withCondition("Type = RESPONSIVE_SEARCH_AD").withCondition('Status = PAUSED').get();
  while (ads.hasNext()) { var ad = ads.next(); if (adIsCurrent(ad, r)) ad.enable(); }   // R45: never re-enable an ad that states a price
}

function writePerf(ss, existing, today, dups) {
  var rows = [['store_id', 'clicks', 'cost', 'conversions', 'avg_cpc', 'impressions', 'status', 'updated', 'campaign', 'window_start', 'cost_today']];
  var stamp = Utilities.formatDate(new Date(), 'Europe/London', 'yyyy-MM-dd HH:mm');
  function add(id, campaign, ag) {
    var s = ag.getStatsFor(TEST_START, today);
    rows.push([id, s.getClicks(), s.getCost(), s.getConversions(), s.getAverageCpc(), s.getImpressions(),
               ag.isEnabled() ? 'ENABLED' : 'PAUSED', stamp, campaign, TEST_START, ag.getStatsFor('TODAY').getCost()]);   // cost_today: Google's own cost today, the engine's daily-cap figure
  }
  Object.keys(existing).forEach(function (key) { var parts = key.split(':'); add(parts[1], parts[0], existing[key]); });
  // the engine sums rows per store id, so a duplicate group's spend still counts against its product
  (dups || []).forEach(function (ag) { add(ag.getName().match(/\[(\d+)\]$/)[1], campaignKey(ag.getCampaign().getName()), ag); });
  rows.push(brandPerfRow(today, stamp));
  var sh = ss.getSheetByName('google_perf');
  sh.clearContents();
  sh.getRange(1, 1, rows.length, rows[0].length).setValues(rows);
}

function backstop(today, log) {
  Object.keys(CAMPAIGNS).forEach(function (k) {
    var it = AdsApp.campaigns().withCondition("Name = '" + CAMPAIGNS[k] + "'").get();
    if (!it.hasNext()) return;
    var c = it.next(), cost = c.getStatsFor(TEST_START, today).getCost();
    if (c.isEnabled() && cost >= ALLOCATION[k]) { c.pause(); log.push(k + ' paused: spend ' + cost + ' reached allocation'); }
  });
}

function brandPerfRow(today, stamp) {
  // store_id 0 = the brand campaign: the engine sums every row's cost, so brand spend counts in S0 and the 10-to-1 totals. A campaign
  // that is missing reports 0; a cost that cannot be read is written as text, which the engine treats as unknown spend (fail closed).
  try {
    var f = brandIdentity();
    if (f.none) return ['0', 0, 0, 0, 0, 0, 'PAUSED', stamp, 'BRAND', TEST_START, 0];
    if (f.why) throw new Error(f.why);   // ambiguous or wrong campaign: its spend is unknown
    var c = f.c, s = c.getStatsFor(TEST_START, today);
    var td = c.getStatsFor('TODAY').getCost();
    if (isNaN(brandNum(s.getCost())) || isNaN(brandNum(s.getConversions())) || isNaN(brandNum(td))) throw new Error('brand cost unreadable');
    return ['0', s.getClicks(), s.getCost(), s.getConversions(), s.getAverageCpc(), s.getImpressions(),
            c.isEnabled() ? 'ENABLED' : 'PAUSED', stamp, 'BRAND', TEST_START, td];
  } catch (e) {
    return ['0', 'unreadable', 'unreadable', 'unreadable', 'unreadable', 'unreadable', 'UNKNOWN', stamp, 'BRAND', TEST_START, 'unreadable'];
  }
}

// Codex FINAL P1: Number(null) and Number('') are 0, which would bypass every stop. Only a real finite number counts; anything else is NaN (unreadable).
function brandNum(v) {
  return (typeof v === 'number' && isFinite(v)) ? v : NaN;
}

// Exactly one campaign must carry BRAND.name (and BRAND.id when set). {none:true} = not there; {why} = ambiguous or wrong: change nothing.
function brandIdentity() {
  var it = AdsApp.campaigns().withCondition("Name = '" + BRAND.name + "'").get(), found = [];
  while (it.hasNext()) found.push(it.next());
  if (found.length === 0) return {none: true};
  if (found.length > 1) return {why: found.length + ' campaigns are named "' + BRAND.name + '": which one is meant is unknown', all: found};
  if (BRAND.id && String(found[0].getId()) !== String(BRAND.id)) return {why: 'campaign "' + BRAND.name + '" has id ' + found[0].getId() + ', not the expected ' + BRAND.id, all: found};
  return {c: found[0]};
}

// '' when the campaign is Search-only (channel SEARCH, Search network on, Search Partners and Display off); otherwise the reason it is not.
function brandNotSearchOnly() {
  var r = AdsApp.search("SELECT campaign.advertising_channel_type, campaign.network_settings.target_search_network, " +
    "campaign.network_settings.target_google_search, campaign.network_settings.target_content_network, campaign.network_settings.target_partner_search_network" + ", campaign.name, campaign.status FROM campaign " +
    "WHERE campaign.name = '" + BRAND.name + "' AND campaign.status != 'REMOVED'");
  if (!r.hasNext()) return 'campaign settings could not be read';
  var cp = r.next().campaign, ns = cp.networkSettings || {};
  if (cp.advertisingChannelType !== 'SEARCH') return 'channel type is ' + cp.advertisingChannelType + ', not SEARCH';
  // Google's field names: target_google_search = Google Search; target_search_network = Search Partners; target_content_network = Display (Codex round 3 P1)
  if (ns.targetGoogleSearch !== true || ns.targetSearchNetwork !== false || ns.targetContentNetwork !== false || ns.targetPartnerSearchNetwork === true) {
    return 'network settings are not Google-Search-only (google search ' + ns.targetGoogleSearch + ', search partners ' + ns.targetSearchNetwork + ', display ' + ns.targetContentNetwork + ', partner network ' + ns.targetPartnerSearchNetwork + ')';
  }
  return '';
}

// {why, totalEur}: the brand campaign's total budget in EUR. A budget that is not a custom-period (total) budget, or has no positive total, is refused.
function brandTotalBudget() {
  var r = AdsApp.search("SELECT campaign_budget.period, campaign_budget.total_amount_micros, campaign.name, campaign.status FROM campaign " +
    "WHERE campaign.name = '" + BRAND.name + "' AND campaign.status != 'REMOVED'");
  if (!r.hasNext()) return {why: 'could not be read'};
  var b = r.next().campaignBudget || {};
  var total = Number(b.totalAmountMicros) / 1000000;
  if (b.period !== 'CUSTOM_PERIOD' || !isFinite(total) || total <= 0) return {why: 'the campaign has no total budget (period ' + b.period + '): Google would not cap what it can spend'};
  return {totalEur: total};
}

// PP-6 (final QA): read-only invariants of the managed brand campaign; '' when all hold, else the first drift. A query that cannot be read is a drift
// (fail closed). Auto-created assets are NOT checked here: the R45 asset inventory (campaign/ad group/customer level) already covers assets.
var BRAND_MAX_CPC_EUR = 0.20, BRAND_MAX_CPC_MICROS = 200000, BRAND_UK_GEO = 'geoTargetConstants/2826', BRAND_URL = 'https://envision-connect.com/', BRAND_SUFFIX = 'utm_source=google&utm_medium=cpc&utm_campaign=g3-brand-exact';
// PP-8: the approved G3 definition (G3-REBUILD-VALUES.md, R47/R54): Manual CPC, three exact keywords, one pinned RSA with exactly these lines; no delivery-included claim
var BRAND_HEADLINES = ['Envision Connect', 'Bulk Lots Only, Not Singles', 'Minimum Order Applies', 'Live Stock On The Page', 'IT Hardware & Print Supplies', 'UK VAT Invoice On Every Order', 'Buy Online, No Account Needed', 'Ask For One Written Quote'];
var BRAND_DESCRIPTIONS = ['Sold in trade lots with a minimum order. Stock, order details and delivery are on the page', 'Check out online, or ask our trade desk for one written quote.'];
function sameSet(a, b) { if (a.length !== b.length) return false; var x = a.slice().sort(), y = b.slice().sort(); for (var i = 0; i < x.length; i++) if (x[i] !== y[i]) return false; return true; }
function brandRows(gaql) { var r = AdsApp.search(gaql), out = []; while (r.hasNext()) out.push(r.next()); return out; }
function brandInvariants() {
  var w = "campaign.name = '" + BRAND.name + "' AND campaign.status != 'REMOVED'";
  var micros = function (v) { return Number(v); };   // micros (integers), compared against BRAND_MAX_CPC_MICROS
  // geography: people PRESENT in the UK only (not interest), and the one location is the UK
  var g = brandRows("SELECT campaign.geo_target_type_setting.positive_geo_target_type, campaign.name, campaign.status FROM campaign WHERE " + w);
  if (g.length !== 1 || ((g[0].campaign || {}).geoTargetTypeSetting || {}).positiveGeoTargetType !== 'PRESENCE') return 'geo targeting is not presence-only';
  var bs = brandRows("SELECT campaign.bidding_strategy_type, campaign.name, campaign.status FROM campaign WHERE " + w);
  if (bs.length !== 1 || (bs[0].campaign || {}).biddingStrategyType !== 'MANUAL_CPC') return 'bidding is not Manual CPC';
  var locs = brandRows("SELECT campaign_criterion.location.geo_target_constant, campaign_criterion.type, campaign_criterion.negative, campaign_criterion.status, campaign.name, campaign.status FROM campaign_criterion WHERE " + w + " AND campaign_criterion.type = 'LOCATION' AND campaign_criterion.negative = false AND campaign_criterion.status != 'REMOVED'");
  if (locs.length !== 1 || ((locs[0].campaignCriterion || {}).location || {}).geoTargetConstant !== BRAND_UK_GEO) return 'the targeted locations are not exactly the United Kingdom';
  // max CPC: no ad group or keyword bid above EUR 0.20
  var bids = brandRows("SELECT ad_group.id, ad_group.cpc_bid_micros, ad_group.final_url_suffix, ad_group.status, campaign.name, campaign.status FROM ad_group WHERE " + w + " AND ad_group.status != 'REMOVED'"), agSuffix = {};
  for (var i = 0; i < bids.length; i++) {
    var ag = bids[i].adGroup || {}, b = micros(ag.cpcBidMicros); if (!isFinite(b) || b > BRAND_MAX_CPC_MICROS) return 'an ad group max CPC is above EUR ' + BRAND_MAX_CPC_EUR;
    agSuffix[String(ag.id)] = String(ag.finalUrlSuffix || '').replace(/^\?/, '');
    if (agSuffix[String(ag.id)] && agSuffix[String(ag.id)] !== BRAND_SUFFIX) return 'an ad group overrides the UTM suffix';
  }
  var kb = brandRows("SELECT ad_group_criterion.cpc_bid_micros, ad_group_criterion.final_url_suffix, ad_group_criterion.keyword.text, ad_group_criterion.keyword.match_type, ad_group_criterion.type, ad_group_criterion.status, campaign.name, campaign.status FROM ad_group_criterion WHERE " + w + " AND ad_group_criterion.type = 'KEYWORD' AND ad_group_criterion.status = 'ENABLED'");
  // PP-8: exactly the three approved exact-match keywords are enabled, each once
  var kwTexts = kb.map(function (r) { var k = (r.adGroupCriterion || {}).keyword || {}; return k.matchType === 'EXACT' ? brandKeywordText(k.text) : '(not exact) ' + k.text; });
  if (!sameSet(kwTexts, BRAND.terms)) return 'the enabled keywords are not exactly the three approved exact keywords';
  for (var j = 0; j < kb.length; j++) { var ks = String((kb[j].adGroupCriterion || {}).finalUrlSuffix || '').replace(/^\?/, ''); if (ks && ks !== BRAND_SUFFIX) return 'a keyword overrides the UTM suffix'; }
  for (var j2 = 0; j2 < kb.length; j2++) { var kv = (kb[j2].adGroupCriterion || {}).cpcBidMicros; if (kv !== undefined && kv !== null && kv !== '' && (!isFinite(micros(kv)) || micros(kv) > BRAND_MAX_CPC_MICROS)) return 'a keyword max CPC is above EUR ' + BRAND_MAX_CPC_EUR; }
  // destination: final URL and the UTM suffix on every enabled ad (the campaign-level suffix is accepted when the ad carries none)
  var cs = brandRows("SELECT campaign.final_url_suffix, campaign.name, campaign.status FROM campaign WHERE " + w), campSuffix = cs.length ? ((cs[0].campaign || {}).finalUrlSuffix || '') : '';
  var ads = brandRows("SELECT ad_group.id, ad_group_ad.ad.type, ad_group_ad.ad.final_urls, ad_group_ad.ad.final_url_suffix, ad_group_ad.ad.responsive_search_ad.headlines, ad_group_ad.ad.responsive_search_ad.descriptions, ad_group_ad.status, campaign.name, campaign.status FROM ad_group_ad WHERE " + w + " AND ad_group_ad.status = 'ENABLED'");
  if (ads.length < 1) return 'no enabled ad to check the destination of';
  // PP-8: exactly one enabled ad, a responsive search ad with exactly the approved lines, line 2 pinned to headline position 2 and no other pin
  if (ads.length !== 1) return 'more than one ad is enabled (exactly one approved ad may run)';
  var rsa = ((ads[0].adGroupAd || {}).ad || {}), rs = rsa.responsiveSearchAd || {}, hl = rs.headlines || [], ds = rs.descriptions || [];
  if (rsa.type !== 'RESPONSIVE_SEARCH_AD') return 'the enabled ad is not a responsive search ad';
  if (!sameSet(hl.map(function (x) { return x.text; }), BRAND_HEADLINES)) return 'the ad headlines are not exactly the approved headlines';
  if (!sameSet(ds.map(function (x) { return x.text; }), BRAND_DESCRIPTIONS)) return 'the ad descriptions are not exactly the approved descriptions';
  for (var h = 0; h < hl.length; h++) { var pin = hl[h].pinnedField; if ((hl[h].text === 'Bulk Lots Only, Not Singles') !== (pin === 'HEADLINE_2')) return 'headline 2 is not pinned to position 2, or another line is pinned'; if (hl[h].text !== 'Bulk Lots Only, Not Singles' && pin && pin !== 'UNSPECIFIED') return 'another headline is pinned'; }
  for (var k = 0; k < ads.length; k++) {
    var ad = (ads[k].adGroupAd || {}).ad || {}, urls = ad.finalUrls || [], suffix = ad.finalUrlSuffix || agSuffix[String((ads[k].adGroup || {}).id)] || campSuffix;   // ad, then its ad group, then the campaign
    if (urls.length !== 1 || urls[0] !== BRAND_URL) return 'an enabled ad does not point at ' + BRAND_URL;
    if (String(suffix).replace(/^\?/, '') !== BRAND_SUFFIX) return 'the UTM suffix is not ' + BRAND_SUFFIX;
  }
  // assets (sitelinks and the like, including automatically created ones) add click surfaces: none may be auto-created and any final URL must be ours
  var as = brandRows("SELECT asset.source, asset.final_urls, asset.final_url_suffix, campaign_asset.status, campaign.name, campaign.status FROM campaign_asset WHERE " + w + " AND campaign_asset.status = 'ENABLED'")
    .concat(brandRows("SELECT asset.source, asset.final_urls, asset.final_url_suffix, ad_group_asset.status, campaign.name, campaign.status FROM ad_group_asset WHERE " + w + " AND ad_group_asset.status = 'ENABLED'"));
  for (var m = 0; m < as.length; m++) {
    var a = as[m].asset || {}, au = a.finalUrls || [];
    if (a.source && a.source !== 'ADVERTISER') return 'an automatically created asset is attached';
    for (var n = 0; n < au.length; n++) if (String(au[n]).indexOf(BRAND_URL) !== 0) return 'an asset points away from ' + BRAND_URL;
    if (au.length && String(a.finalUrlSuffix || '').replace(/^\?/, '') !== BRAND_SUFFIX) return 'an asset lacks the UTM suffix';
  }
  // the shared negative-keyword list must be attached
  var sn = brandRows("SELECT campaign_shared_set.shared_set, shared_set.type, campaign_shared_set.status, campaign.name, campaign.status FROM campaign_shared_set WHERE " + w + " AND shared_set.type = 'NEGATIVE_KEYWORDS' AND campaign_shared_set.status = 'ENABLED'");
  if (sn.length < 1) return 'no shared negative keyword list is attached';
  return '';
}

function brandKeywordText(text) {
  return String(text).toLowerCase().replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim();
}

function brandRun(today, log, brandStop, reservation) {
  var f = brandIdentity();
  if (f.none) { log.push('brand campaign "' + BRAND.name + '" not found: nothing to control'); return; }
  if (f.why) {
    // PP-2 (final QA): an ambiguous identity fails CLOSED. Every campaign carrying the managed name is paused (each one could spend its own total budget, so
    // leaving them running could multiply the ledger reservation); nothing else is touched. The engine still reads the brand spend as unknown.
    var ids = [];
    (f.all || []).forEach(function (cc) {
      try { ids.push(String(cc.getId())); if (cc.isEnabled()) cc.pause(); } catch (e) { log.push('HALT could not pause campaign ' + ids[ids.length - 1] + ': ' + e); }
    });
    log.push('HALT brand control, every campaign named "' + BRAND.name + '" paused (ids ' + ids.join(', ') + '), nothing else changed: ' + f.why);
    return;
  }
  var c = f.c;
  function stop(why) { if (c.isEnabled()) c.pause(); log.push('brand campaign paused: ' + why); }
  try {
    // 1. one currency: every limit is EUR against the EUR Google reports; any other account currency pauses it
    var cur = AdsApp.currentAccount().getCurrencyCode();
    if (cur !== BRAND.currency) { stop('account currency is ' + cur + ', not ' + BRAND.currency + ': the EUR limits cannot be compared'); return; }
    // 1b. Search-only: any other channel or network setting pauses it (never enables anything)
    var notSearch = brandNotSearchOnly();
    if (notSearch) { stop('not Search-only: ' + notSearch); return; }
    // 1b2. PP-6 invariants: geography, max CPC, destination, negative list; any drift or unreadable query pauses it
    var drift;
    try { drift = brandInvariants(); } catch (ei) { drift = 'invariants could not be read: ' + ei; }
    if (drift) { stop('invariant drift: ' + drift); return; }
    // 1c. the engine's own brand stop: no qualified CRM enquiry at the pause spend (Google 'conversions' are reporting only and never keep it running)
    if (brandStop) { stop('engine brand stop: ' + brandStop); return; }
    // 2. campaign TOTAL budget (R47): Google never exceeds a total budget, so the campaign must carry one, equal to or under the engine's ledger
    //    reservation for it. A daily-only budget, an unreadable total, a missing or unreadable reservation, or a total above it pauses the campaign.
    var tb = brandTotalBudget();
    if (tb.why) { stop('campaign total budget: ' + tb.why); return; }
    if (!isFinite(reservation) || reservation <= 0) { stop('no readable ledger reservation for the own-name campaign (control_meta brand_total_eur): nothing may run without one'); return; }
    if (tb.totalEur > reservation + 0.005) { stop('campaign total budget EUR ' + tb.totalEur.toFixed(2) + ' is above its ledger reservation EUR ' + reservation.toFixed(2)); return; }
    // 3. brand exact-match only (R22): any other enabled keyword is paused
    var kws = c.keywords().withCondition('Status = ENABLED').get();
    while (kws.hasNext()) {
      var k = kws.next();
      if (k.getMatchType() !== 'EXACT' || BRAND.terms.indexOf(brandKeywordText(k.getText())) < 0) {
        k.pause(); log.push('brand keyword paused (not exact match of a brand term): ' + k.getText());
      }
    }
    // 4. spend, all EUR; an unreadable figure pauses it
    var st = c.getStatsFor(TEST_START, today), cost = brandNum(st.getCost()), conv = brandNum(st.getConversions());
    var acct = brandNum(AdsApp.currentAccount().getStatsFor(TEST_START, today).getCost());
    var day = brandNum(c.getStatsFor('TODAY').getCost());
    if (!isFinite(cost) || !isFinite(conv) || !isFinite(acct) || !isFinite(day)) { stop('spend could not be read'); return; }
    if (cost >= reservation - 0.005) { stop('ledger reservation: EUR ' + cost.toFixed(2) + ' reached its EUR ' + reservation.toFixed(2) + ' (backstop: the campaign total budget is the hard limit)'); return; }
    var seedStop = Math.floor(BRAND.seedEur / 1.1);
    if (acct + BRAND.committedEur >= seedStop) { stop('seed: account EUR ' + (acct + BRAND.committedEur).toFixed(2) + ' reached the S0 stop EUR ' + seedStop); return; }
    // the no-order pause (EUR 13.50) is the engine's (brandStop above): it reads the order ledger; enquiries and Google's conversion count never keep it running
    if (day >= BRAND.dailyCapEur * 2) { stop('today EUR ' + day.toFixed(2) + ' is twice the EUR ' + BRAND.dailyCapEur + ' daily cap'); return; }
  } catch (e) {
    try { stop('brand control failed: ' + e); } catch (e2) { log.push('brand campaign could not be paused: ' + e2); }
  }
}
