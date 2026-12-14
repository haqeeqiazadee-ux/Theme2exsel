<?php
/**
 * The certified DMCC content gate, ported from build_pdp_v2.py (the Python gate that certifies
 * the authored pages): the same normalisation, the same hard patterns (_DMCC_PATTERNS), the
 * same collocation lexicon (_CONCEPT_PATTERNS) with its per-match absence exemption, the same
 * price-near-number rule and the same numeric binder (_numbers_are_technical: every number in
 * free text binds to a unit, a count noun or an identifier lead, or the sentence is dropped).
 *
 * THEME-STRICTER LAYER (not in the Python gate, which is left unchanged): an urgency lexicon
 * ("hurry", "limited time", "only N left") and a deadline / endorsement / social-proof lexicon
 * ("ends tomorrow", "offer expires", "while stocks last", "customers love", "trusted by",
 * "join N buyers", "people are viewing", "award-winning"). It can only make the gate stricter.
 *
 * ABSENCE EXEMPTION (theme): a match is exempt when it is a word-only claim (no digit, currency
 * or pictograph) about ratings, reviews, stars, prices, rank, offers or similar, and a negator
 * governs it - within the Python gate's two-word window, or at the head of a list of such words
 * ("No star ratings or customer reviews are displayed."). Each match is judged on its own, so
 * one exempt match never excuses another; numbers, currency and endorsements are never exempt.
 * This exemption is wider than the Python gate's, which exempts only its concept lexicon and
 * never a hard pattern - see docs/DMCC-compliance.md.
 *
 * inc/dmcc-tests.php holds the regression suite (cases taken from the Python self-test and its
 * negative-control corpora); the packager runs it with PHP and fails the build on any miss.
 *
 * @package theme2exsel
 */

defined( 'ABSPATH' ) || exit;

/**
 * Build one PCRE from a Python-syntax body: Unicode-aware \b \d \w \s (Python 3 str patterns
 * are Unicode by default), case-insensitive unless $ci is false.
 *
 * @param string $body Pattern body.
 * @param bool   $ci   Case-insensitive.
 * @return string
 */
function theme2exsel_gate_re( $body, $ci = true ) {
	return '~(*UCP)' . str_replace( '~', '\~', $body ) . '~u' . ( $ci ? 'i' : '' );
}

/**
 * The compiled gate (built once per request).
 *
 * @return array
 */
function theme2exsel_gate_res() {
	static $r = null;
	if ( null !== $r ) {
		return $r;
	}
	$sym   = '[\x{00a3}\x{20ac}$]';
	$code  = '(?-i:GBP|EUR|USD|CHF|PLN)s?(?![A-Za-z])';
	$word  = '(?:pounds?|euros?|dollars?|quid)';
	$nw    = '(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|'
		. 'seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million)';
	$nws   = '(?:' . $nw . '(?:[\s-]+(?:and[\s-]+)?' . $nw . ')*)';
	$res   = '(?:paper|energy|power|ink|toner|space|time|water|electricity|co2|carbon|emissions?|waste|consumption)';
	$frac  = '(?:half|third|quarter|fifth|tenth)';
	$hard  = array(
		// ---- ratings / reviews ----
		'\b\d(?:[.,]\d{1,2})?[\s-]*(?:out[\s-]*of|/)[\s-]*(?:5|five|10|ten)\b',
		'\b\d+(?:[.,]\d+)?\s*[kKmM]?\+?\s*(?:ratings?|reviews?)\b',
		'\b(?:customer|user|product|review|star)\s+(?:reviews?|ratings?|scores?)\b',
		'\brat(?:ed|ing)s?\b:?\s*(?:excellent|great|good|poor|average|\d|five|four|three|two|one)\b',
		'\b\d[.,]\d+\s*stars?\b',
		'\b\d\s*stars?\b(?!\s+(?:hotel|energy)\b)',
		'\b(?:one|two|three|four|five)\s+stars?\b',
		'\b' . $nw . '(?:\s+point\s+' . $nw . ')?\s+out\s+of\s+(?:five|ten|5|10)\b',
		'\bfeedback\s+scores?\b|\bpositive\s+feedback\b|\b\d{1,3}\s*%\s*(?:positive|of\s+(?:customers|buyers|users|reviewers))\b',
		'\brecommended\s+by\s+\d{1,3}\s*%|\btestimonials?\b|\bverified\s+(?:buyer|purchaser|purchase)s?\b',
		'\b(?:customer|buyer|user|reviewer|purchaser)s?\s+(?:wrote|says|said|say|write)\b',
		'\bamazon[\'\x{2019}]?s?\s+choice\b|\bclimate\s+pledge\b|\bprime\s+(?:day|deal|exclusive)\b',
		'\bstars?\b[^.;]{0,30}\b(?:reviews?|ratings?)\b',
		'\b(?:top|highest|best|well)[\s-]*rated\b',
		// ---- rank / social proof ----
		'\bbest[\s-]*sell(?:er|ing)s?\b|\brank(?:ed)?\s*#?\s*\d',
		'#\s*\d[\d,]*\s+in\s+[A-Z]|\b\d{1,3}(?:,\d{3})+\s+in\s+[A-Z]',
		'\bno\.?\s*1\b|\bnumber\s+one\b|\b#\s*1\b',
		'\bunits?\s+sold\b|\bsold\s+(?:this|last|per)\s+(?:month|week|day|year)\b|\bmonthly sold\b|\bbought in past month\b|\b\d[\d,]*\+?\s*bought\b',
		'\b\d[\d,]*\+?\s*purchased\b|\b' . $nws . '\s+(?:bought|purchased)\b|\b(?:bought|purchased)\s+(?:this|last|in\s+the\s+past)\s+(?:month|week|day|year)\b',
		'\bcustomers?\s+(?:also|who)\b',
		// ---- price ----
		$sym . '\s*\d',
		'\d\s*' . $sym . '(?!\w)',
		'\b' . $code . '\s*\d|\d\s*' . $code . '\b|\b(?-i:GBP|EUR|USD)s\b',
		'\d\s*' . $word . '\b',
		'\b' . $nws . '\s+' . $word . '\b',
		'\b(?:msrp|rrp|price|prices|cost)\b\s*:?\s*(?:' . $sym . '\s*)?(?:\d|' . $nw . ')',
		'\bstarting\s+(?:at|from)\s+(?:' . $sym . '\s*\d|\d+(?:[.,]\d+)?\s*(?:' . $code . '|' . $sym . '|' . $word . ')|' . $nws . '\s+' . $word . ')\b',
		'\bprice\b\s*(?:[A-Z]{3})?\s*:?\s*\d',
		'\b(?:was|now|only|just)\s+' . $sym . '?\s*\d+(?:[.,]\d+)?\s*(?:' . $code . '|' . $sym . '|' . $word . ')?(?=[\s.,;)]|$)',
		'\bfrom\s+(?:' . $sym . '\s*\d|\d+(?:[.,]\d+)?\s*(?:' . $code . '|' . $sym . '|' . $word . ')\b)',
		'\b(?:rrp|msrp|list price|previous price|our price|sale price|was price|half[\s-]*price|usual\s+(?:price|cost)|regular\s+price)\b',
		// ---- discount ----
		'\bsave\b[^.;]{0,40}?(?:\d+\s*%|per\s?cent|percent|' . $nw . '\s+per\s?cent)(?!\s+(?:of|in)\s+(?:the\s+)?' . $res . '\b)',
		'\bsave\b[^.;]{0,40}?\b(?:one|a)\s+' . $frac . '\b(?!\s+(?:of|in)\s+(?:the\s+)?' . $res . '\b)',
		'\bsave\b[^.;]{0,40}?(?:' . $sym . '|' . $code . '|' . $word . ')',
		'\b\d{1,3}\s*(?:%|percent|per\s?cent)\s*(?:off|saving|discount|cheaper)\b',
		'\b' . $nws . '\s*(?:%|percent|per\s?cent)\s*(?:off|saving|discount|cheaper)\b',
		'\b(?:a|one)\s+' . $frac . '\s+off\b|\boff\s+the\s+(?:usual|normal|regular|list|full)\s+(?:price|cost)\b',
		'\bup to \d{1,3}\s*%\s*(?:off|saving|discount|cheaper)\b',
		'\bdiscount(?:ed|s)?\b|\bpromo(?:tion|tional)?\s+(?:price|code)\b|\bcoupon\b|\bbuy\s+one\s+get\s+one\b|\bbogof\b',
		// ---- glyphs: any pictograph; U+2713-2715 are UI ticks / close ----
		'[\x{2600}-\x{2712}\x{2716}-\x{27bf}\x{2b00}-\x{2bff}\x{1f300}-\x{1faff}]',
	);
	$concept = array(
		// money as a concept, not as a phrasing
		'\b(?:msrp|rrp)\b',
		'\b(?:list|sale|deal|lowest|best|usual|normal|regular|previous|introductory|promotional)\s+pric\w+\b',
		'\bprice\s+(?:match|promise|guarantee|drop|cut)\b|\blowest\s+price\b|\bcheapest\b|\bhalf\s+the\s+price\b',
		'\b(?:retails?|sells?)\s+(?:at|for)\b|\bstarting\s+(?:at|from)\b|\bas\s+(?:little|low)\s+as\b|\bfrom\s+only\b',
		'\bclearance\b|\breduced\s+to\s+clear\b|\bspecial\s+offers?\b|\blimited\s+time\s+offer\b|\bdeal\s+of\s+the\s+day\b|\blightning\s+deal\b',
		'\bmulti-?buy\b|\b\d\s+for\s+\d\b|\btwo\s+for\s+one\b|\bvoucher\b|\bpromo\s*code\b|\bbargain\b|\bvalue\s+for\s+money\b',
		'\b(?:less|cheaper|lower)\s+than\s+(?:last|previous|the\s+usual|the\s+normal)\b',
		'\b(?!(?:240|360|480|576|720|1080|1440|2160|4320)p\b)\d{3,}p\b',
		'\d\s*(?:ea\.|p/u|per\s+unit)\b|\d[^.;]{0,6}(?:inc\.?|incl\.?|excl\.?|ex\.?|\+)\s*vat\b',
		'\d\s*/\s*(?:mo|mth|month|yr|year)\b',
		'\b(?:certified|accredited|approved|guaranteed)\s+\w+[\s-]grade\b|\b\w+[\s-]grade\s+(?:certified|accredited|approved|guaranteed)\b',
		// commercial superlatives and comparatives
		'\b(?:world|market|global|industry|category)[\s-]*(?:leader|leading|number\s*one)\b|\bthe\s+leader\s+in\b|\bbest[-\s]in[-\s]class\b|\bworld[\'\x{2019}]?s\s+(?:best|finest|favourite)\b',
		'\b(?:nobody|no\s+one|none)\s+(?:undersells|under-?cuts|beats|matches)\b',
		'\b(?:beat|match|better\s+than)\s+any\s+(?:price|quote|quotation|offer|deal|competitor)\b',
		'\bunbeat(?:able|en)\b|\bkeenest\b|\bmost\s+(?:affordable|competitive|economical)\b|\bbest\s+value\b',
		'\bpay\s+less\b|\bbulk\s+savings?\b|\bvolume\s+(?:discount|savings?)\b|\bseasonal\s+(?:markdown|sale)\b|\bmarkdowns?\b',
		'\bcomplimentary\b[^.;]{0,40}\bwith\s+(?:purchase|order|every)\b|\bfree\b[^.;]{0,25}\bwith\s+(?:purchase|every\s+order)\b',
		'\b(?:\d+|two|three|four|five)\s+for\s+the\s+(?:cost|price)\s+of\b',
		'\bmost\s+popular\b|\bfavourite\s+of\b|\bfavorite\s+of\b|\bfirst\s+choice\b|\bbest[-\s]?sell\w+\b|\boutsell\w+\b',
		'\brunaway\s+(?:success|seller)\b|\bflying\s+off\b|\borders?\s+(?:are\s+)?(?:flooding|pouring)\b',
		'\bsatisfied\s+(?:customers|owners|buyers|users)\b|\b\w+\s+most\s+(?:purchased|bought|sold|popular)\b',
		'\bper\s+unit\b|\bnet\s+each\b|\bgross\s+per\b|\bex(?:cluding)?\.?\s+vat\b|\bin(?:cluding|c)?\.?\s+vat\b|\bvat\s+extra\b',
		'\b(?:credits?|tokens?|reward\s+points?|points?)\s+(?:payable|due|each|per)\b|\bredeem\s+for\b|\bpay\s+with\s+\w+\s+(?:points?|credits?|tokens?)\b',
		// money that is not a currency, and rental pricing
		'\b(?:\d+|' . $nws . ')\s*(?:coins?|credits?|tokens?|reward\s+points?|loyalty\s+points?)\b|\b\d+\s*credits?\b',
		'\b(?:cash\s*back|cashback)\b|\bback\s+on\s+every\s+(?:purchase|order)\b|\bmember\s+savings?\b|\bexclusive\s+savings?\b',
		'\brent(?:al|s)?\b[^.;]{0,30}\bfor\s+(?:\d+|' . $nws . ')\b|\bfor\s+(?:\d+|' . $nws . ')\s+a\s+(?:day|week|month|year)\b',
		'\byour\s+wallet\b|\bbetter\s+deal\b|\bsaves?\s+you\s+money\b',
		// superlatives and percent social proof
		'\brunaway\s+(?:\w+\s+)?(?:success|seller)\b|\bfavourites?\b|\bfavorites?\b|\bhighest[-\s]?scoring\b',
		'\b(?:nation|country|world|market)[\'\x{2019}]?s?\s+(?:favourite|favorite|choice|number)\b',
		'\b(?:one|two|three|four|five|' . $nws . ')[-\s]star\b',
		'\b(?:\d{1,3}|' . $nws . ')\s*(?:%|percent|per\s?cent)\s*(?:of\s+)?(?:satisfaction|approval|satisfied|positive\s+(?:responses|feedback|reviews)|'
			. 'recommend(?:ed|s)?\s+(?:this|it|us|by|the)|of\s+(?:owners|customers|buyers|users|reviewers))\b',
		'\b(?:satisfaction|approval)\s+rat(?:e|ing)\b',
		// ratings and social proof in the other languages the feeds carry
		'\b(?:etoiles?|\x{00e9}toiles?|sterne[n]?|estrellas?|stelle|sterren|gwiazdk\w+)\b',
		'\b(?:sur|von|de|su|van)\s+(?:cinq|f\x{00fc}nf|fuenf|cinco|cinque|vijf)\b',
		'\bnote\s+moyenne\b|\bbien\s+not\w+\b|\bavis\s+clients?\b|\bkundenbewertung\w*\b|\bbewertung\w*\b|'
			. '\bvalutazion\w+\b|\bopinion[ie]\b|\bbeoordeling\w*\b|\brecensi\w+\b|\bavalia\w+\b|\bcalificaci\w+\b',
		// ratings, reviews, feedback, endorsement
		'\breviews?\b(?!\s+(?:of\s+)?(?:the\s+)?(?:literature|process)\b)|\btestimonials?\b|\btrustpilot\b|\btrustscore\b',
		'\breviewed\s+[\d,]+|\b[\d,]+\s+times\s+reviewed\b',
		'\bfeedback\s*(?:score|rating|%|\d)|\b(?:positive|negative|customer|buyer|seller)\s+feedback\b',
		'\b\d(?:[.,]\d+)?\s*-\s*star\b|\bstar\s+rating\b|\baverage\s+(?:rating|score)\b|\bavg\.?\s*\d',
		'\brecommended\s+by\b|\bloved\s+by\b|\b\d+\s+in\s+\d+\s+(?:users|customers|buyers|people)\b',
		'\b\d{1,3}\s*%\s*(?:positive|would\s+recommend|of\s+(?:customers|buyers|users|reviewers))\b',
		// rank and volume
		'\btop\s+\d+\s+in\b|\brank\w*\s*:?\s*(?:#?\d+(?:st|nd|rd|th)?|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|last)\b',
		'\b(?:over|about|almost|nearly|more\s+than)?\s*[\d,.]+\s*[km]?\+?\s+(?:sold|purchased|bought)\b',
		'\b(?:sold|purchased|bought)\s+(?:this|last|in|per|every)\b',
		'\bselling\s+fast\b|\bsells?\s+out\b|\bin\s+demand\b',
		// marketplace trade dress
		'\bamazon[\'\x{2019}]?s?\s+choice\b|\boverall\s+pick\b|\bclimate\s+pledge\b|\bprime\s+(?:eligible|delivery|day|member)\b|\bsubscribe\s*&\s*save\b',
	);
	// Theme addition (SITE-G-R1): urgency on store-entered text. Never exempt by negation.
	$urgency = array(
		'\bhurry\b|\blimited[\s-]+(?:time|stocks?|suppl(?:y|ies)|quantities|availability)\b|\bselling\s+fast\b|\bgoing\s+fast\b|\balmost\s+gone\b',
		'\bends\s+(?:soon|today|tonight)\b|\bwhile\s+stocks?\s+lasts?\b|\blast\s+chance\b|\blow\s+stock\b|\btrending\b',
		'\bonly\s+(?:\d+|' . $nws . ')\s+(?:\w+\s+){0,2}?(?:left|remaining)\b',
		'\b(?:\d+|' . $nws . ')\s+(?:people|others|shoppers|customers|buyers|users|visitors)\s+(?:are\s+)?(?:viewing|looking|watching)\b',
	);
	// Theme-stricter layer (1.0.2+, T2X-003): deadlines, endorsement, social proof, fees, scarcity.
	$day    = '(?:mon|tues|wednes|thurs|fri|satur|sun)day';
	$month  = '(?:jan(?:uary)?|feb(?:ruary)?|march|april|may|june|july|aug(?:ust)?|sept?(?:ember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)';
	$strict = array(
		'\bends\s+(?:tomorrow|today|tonight|soon|midnight|this\s+week(?:end)?|on\s+(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b',
		'\boffers?\s+(?:expires?|ends?|closes?)\b|\bexpires?\s+(?:soon|today|tomorrow|tonight|at\s+midnight|on\s+\w+)\b|\bdeal\s+ends\b',
		'\bwhile\s+(?:stocks?|supplies)\s+lasts?\b',
		'\b(?:customers|clients|buyers|users|shoppers|owners|people|businesses|everyone|reviewers|professionals)\s+(?:love|loves|trust|trusts|rate|rates|adore|adores|swear\s+by|recommend|recommends|choose|prefer|rave)\b',
		'\btrusted\s+by\b|\bloved\s+by\b|\bfavou?red\s+by\b|\bchosen\s+by\s+(?:\d|thousands|hundreds|millions|over|more)',
		'\brecommended\s+by\s+(?:\d[\d,.]*\s*[km]?\+?|' . $nws . '|over|more\s+than|thousands|hundreds|millions)',
		'\bjoin\s+(?:over\s+|more\s+than\s+|the\s+)?(?:\d[\d,.]*\s*[km]?\+?|' . $nws . '|thousands|hundreds|millions)\s+(?:of\s+)?(?:\w+\s+)?(?:buyers|customers|users|businesses|shoppers|companies|people|owners|professionals)\b',
		'\b(?:people|others|shoppers|customers|buyers|users|visitors)\s+(?:are\s+)?(?:viewing|looking\s+at|watching)\b',
		'\bmost\s+popular\b|\btop[\s-]+rated\b|\b(?:award|prize)[\s-]*winning\b',
		// 1.0.3 (T2X-003): price wording without a currency
		'\bcosts?\s+(?:only\s+|just\s+|from\s+)?(?:\d|' . $nw . ')|\bpriced\s+(?:at|from)\b|\bfor\s+(?:only|just)\b|\bfrom\s+(?:just|only)\b',
		'\b(?:\d[\d,.]*|' . $nws . ')\s+(?:per|a|an|each)\s+(?:item|unit|seat)s?\b',
		// deadlines
		'\bavailable\s+until\b|\buntil\s+(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\bfinal\s+(?:day|days|hours?|chance)\b|\blast\s+chance\b',
		'\bbuy\s+(?:before|by)\b|\bbefore\s+midnight\b|\b(?:today|tonight|this\s+week(?:end)?|this\s+month)\s+only\b',
		// endorsement
		'\bpraised\s+by\b|\b(?:widely\s+|critically\s+)?acclaimed\b|\brated\s+by\b|\bfavou?rite\s+of\b|\bchosen\s+by\b|\bpreferred\s+by\b',
		'\bindustry[\s-]+leading\b|\b(?:award|prize)[\s-]*winning\b|\bfive[\s-]?star\b',
		// 1.0.4 (T2X-003): fees and subscriptions
		'\b(?:\d[\d,.]*|' . $nws . ')\s+(?:per|a|an|each)\s+(?:user|seat|licen[cs]e|month|year|annum|device|week|day)s?\b',
		'\bannual\s+fee\s+is\b|\b(?:annual\s+fee|monthly\s+fee|subscription|membership|renewal|licen[cs]e\s+fee|fee)\s+(?:is|costs?|of|at)\s+(?:only\s+|just\s+|from\s+)?(?:\d|' . $nw . ')',
		// deadlines
		'\bplaced\s+by\s+(?:' . $day . '|tomorrow|today|tonight|midnight)\b|\b(?:order|orders|ordered|buy|place|purchase|book)\s+(?:\w+\s+)?by\s+' . $day . '\b',
		'\bvalid\s+(?:through|until|till|to)\s+(?:' . $day . '|the\s+end\s+of|(?:\d{1,2}(?:st|nd|rd|th)?\s+)?' . $month . '|' . $month . '\s+\d{1,2})',
		// scarcity
		'\bact\s+now\b|\bbefore\s+(?:the\s+)?(?:stock|stocks|supplies)\s+(?:runs?|run|sells?|sell)\s+out\b|\bstocks?\s+(?:is|are)\s+(?:nearly|almost|virtually)\s+(?:exhausted|gone|out|sold\s+out)\b',
		'\b(?:stock|stocks|supplies|availability)\s+(?:is\s+|are\s+)?running\s+low\b|\blow\s+stock\b|\blast\s+few\b(?!\s+(?:jobs?|pages?|prints?|scans?|copies|documents?|files?|seconds?|minutes?|hours?|lines?|characters?|entries|records|settings|sheets?))',
		// endorsements and scores
		'\bendorsed\s+by\b|\bapplaud(?:s|ed|ing)?\b|\bacclaim(?:ed)?\s+by\b|\b(?:the\s+)?(?:preferred|first)\s+choice\s+(?:of|for|among)\b',
		'\bscor(?:e|es|ed|ing)\s+(?:it|them|this)?\s*(?:a\s+)?(?:\d[\d.,]*|' . $nw . ')[\s-]*(?:out[\s-]*of|/)[\s-]*(?:\d+|' . $nw . ')|\brated\s+(?:\d[\d.,]*|' . $nw . ')\s*(?:/|out\s+of)\s*(?:\d+|' . $nw . ')',
	);
	$units = 'ppm|ipm|ppi|dpi|dpi\.|mm|cm|m|km|nm|kg|g|mg|t|lbs?|oz|ml|l|w|kw|mw|v|kv|ma|a|ah|wh|hz|khz|mhz|ghz|'
		. 'kb|mb|gb|tb|bit|bits|bps|kbps|mbps|gbps|%|db|dba|ms|sec|secs|seconds?|mins?|minutes?|hrs?|hours?|'
		. 'days?|weeks?|months?|years?|sheets?|pages?|copies|cartridges?|trays?|ports?|slots?|users?|people|'
		. 'persons?|employees?|sides?|steps?|levels?|colou?rs?|dots?|lines?|digits?|characters?|cores?|pixels?|'
		. 'mp|inch|inches|reams?|envelopes?|labels?|cells?|pieces?|pcs|units?|items?|nozzles?|g/m2?|gsm|x|'
		. 'counts?|grams?|kilograms?|milligrams?|centimet(?:er|re)s?|millimet(?:er|re)s?|met(?:er|re)s?|'
		. 'h|percent|per\s?cent|\x{00b0}c|\x{00b0}f|\x{2103}|\x{2109}|kib|mib|gib|tib|dmax|lux|lumens?|cd|nits?|cpi|mils?|'
		. 'pts?|px|mah|va|btu|cfm|kwh|heads?|rollers?|sensors?|motors?|drums?|belts?|fans?|lanes?|channels?|'
		. 'threads?|pins?|contacts?|buttons?|lamps?|leds?|originals?|documents?|postcards?|cards?|photos?|'
		. 'transparencies|sides|passes|jobs?|profiles?|presets?|'
		. 'million|billion|thousand|'
		. 'degrees?|c|f|rpm|lpm|cpm|watts?|volts?|amps?|amperes?|hz\.|times|'
		. 'gigabit|megabit|kilobit|gigabytes?|megabytes?|terabytes?|gbe|ohms?|awg|ft|feet|foot|yd|fps';
	$count = 'posts?|packs?|pk|bays?|drawers?|ways?|outlets?|sockets?|keys?|speakers?|drives?|disks?|'
		. 'shelves|shelf|screens?|displays?|devices?|zones?|tiers?|ranks?|modules?|sticks?|sets?|rolls?|'
		. 'boxes|pairs?|tabs?|monitors?|printers?|cables?|adapters?|connectors?|nodes?|licen[cs]es?|seats?|'
		. 'batteries|battery|antennas?|streams?|inputs?|outputs?|'
		. 'products?|results?|brands?|departments?|categories|listings?';
	$idlead = '^(?:iso|iec|iso/iec|en|din|ieee|ansi|cispr|ul|ce|rohs|reach|weee|epeat|'
		. 'usb|hdmi|bluetooth|wi-?fi|wlan|ethernet|rj-?45|lan|nfc|airprint|mopria|'
		. 'thunderbolt|displayport|firewire|pci|pcie|express|sata|esata|nvme|sas|dvi|vga|'
		. 'rtx|gtx|rx|ryzen|radeon|geforce|threadripper|epyc|xeon|arc|lga|am4|am5|ddr\d?|lpddr\d?|gddr\d?|socket|'
		. 'windows|macos|mac|android|ios|chromeos|chrome|linux|ubuntu|debian|fedora|'
		. 'hp|deskjet|laserjet|officejet|envy|smart|tank|instant|ink|model|type|class|mode|version|v|rev|'
		. 'gen|series|level|standard|code|part|no\.?|nr\.?|number|ean|gtin|asin|mpn|sku|hs|'
		. 'din-?a|letter|legal|tabloid|tls|ssl|ipv4|ipv6|snmp|smtp|ipp|wpa|wep|aes|rsa|sha|pcl|xps|'
		. 'jpeg|tiff|png|mpeg|http|https|dpi|iso/iec|'
		. 'terms|clause|section|paragraph|para|article|schedule|annex|appendix|chapter|'
		. 'rule|regulation|reg|figure|table|note|step|item)[.,:;]?$';
	$r = array(
		'hard'      => theme2exsel_gate_re( implode( '|', $hard ) ),
		'concept'   => theme2exsel_gate_re( implode( '|', $concept ) ),
		'urgency'   => theme2exsel_gate_re( implode( '|', $urgency ) ),
		'strict'    => theme2exsel_gate_re( implode( '|', $strict ) ),
		'lists'     => array(
			'hard'    => array_map( 'theme2exsel_gate_re', $hard ),
			'concept' => array_map( 'theme2exsel_gate_re', $concept ),
			'urgency' => array_map( 'theme2exsel_gate_re', $urgency ),
			'strict'  => array_map( 'theme2exsel_gate_re', $strict ),
		),
		// what an absence statement may deny (word-only claims)
		'vocab'     => theme2exsel_gate_re( '\b(?:ratings?|reviews?|reviewed|stars?|testimonials?|feedback|prices?|pricing|rank\w*|scores?|offers?|deals?|discounts?|coupons?|vouchers?|limited[\s-]+time|countdowns?|best[\s-]?sell\w*|top[\s-]+rated|popular|social[\s-]+proof|endorsements?|badges?)\b' ),
		'money'     => theme2exsel_gate_re( '\d|[\x{00a3}\x{20ac}$\x{00a5}]|(?-i:GBP|EUR|USD|CHF|PLN)|\b(?:pounds?|euros?|dollars?|quid)\b|[\x{2600}-\x{2712}\x{2716}-\x{27bf}\x{2b00}-\x{2bff}\x{1f300}-\x{1faff}]' ),
		'negatable' => theme2exsel_gate_re( '^(?:ratings?|reviews?|prices?|rank\w*|scores?|stars?|testimonials?|feedback)\b' ),
		'near'      => theme2exsel_gate_re( '\b(?:price|prices|pricing|cost|costs)\b[^.;]{0,24}?\d|\d[^.;]{0,24}?\b(?:price|prices|cost|costs)\b' ),
		'unit'      => theme2exsel_gate_re( '^(?:' . $units . ')[.,;:)]?$' ),
		'glued'     => theme2exsel_gate_re( '^\d+(?:[.,]\d+)?\s*(?:' . $units . '|u|in|\x{2033}|\x{2032}|")[.,;:)]?$' ),
		'count'     => theme2exsel_gate_re( '^(?:' . $count . ')[.,;:)]?$' ),
		'slash'     => theme2exsel_gate_re( '^[a-z\x{00b5}]{1,6}\d?/(?:s|sec|second|min|minute|h|hr|hour|day|month|year|page|sheet|m|m2|mm|in|inch|copy)[.,;:)]?$' ),
		'idlead'    => theme2exsel_gate_re( $idlead ),
		'unitsfx'   => theme2exsel_gate_re( '-(?:' . $units . ')$' ),
		'num'       => theme2exsel_gate_re( '^[~<>=+]?\d{1,3}(?:[.,]\d{3})*(?:[.,]\d+)?[.,;:)%]?$|^[~<>=+]?\d+(?:[.,]\d+)?[.,;:)%]?$' ),
		'numword'   => theme2exsel_gate_re(
			'^(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|'
			. 'fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|'
			. 'eighty|ninety|hundred|hundreds|thousand|thousands|million|millions|billion|dozens?|'
			. 'twenty-\w+|thirty-\w+|forty-\w+|fifty-\w+|sixty-\w+|seventy-\w+|eighty-\w+|ninety-\w+)[.,;:)]?$'
		),
		'weld'      => theme2exsel_gate_re( '^(\d+(?:[.,]\d+)?)\s*[/-]?\s*([A-Za-z]+|-)$', false ),
		'weldok'    => theme2exsel_gate_re( '^(?:sided|way|port|pack|bay|slot|piece|pc)$' ),
		'model'     => theme2exsel_gate_re( '^[A-Z][A-Za-z]*$', false ),
		'measure'   => theme2exsel_gate_re( '^[\d\s.,;:x\x{00d7}/+~%-]+$', false ),
	);
	return $r;
}

/**
 * Words that separate the parts of one quantity ("5 to 10", "1200 x 1200"), and magnitudes.
 *
 * @return array[] separators, magnitudes, negators, refused leads.
 */
function theme2exsel_gate_words() {
	return array(
		'sep'     => array( '-', "\u{2013}", "\u{2014}", 'to', 'x', "\u{00d7}", '/', 'and', 'or', ',', '+', '~', 'up', 'approx.', 'approx' ),
		'mag'     => array( 'million', 'billion', 'thousand', 'hundred', 'k', 'm' ),
		'neg'     => array( 'no', 'not', 'never', 'without', 'neither', 'nor', 'zero', 'hides', 'hidden' ),
		'refused' => array(
			'save', 'saving', 'savings', 'discount', 'discounted', 'off', 'deal', 'deals', 'offer',
			'offers', 'sale', 'sales', 'price', 'priced', 'prices', 'pricing', 'rrp', 'msrp', 'was',
			'now', 'from', 'only', 'just', 'free', 'cheap', 'cheapest', 'bargain', 'clearance',
			'rating', 'rated', 'rate', 'star', 'stars', 'review', 'reviews', 'rank', 'ranked',
			'best', 'top', 'seller', 'bestseller', 'stock', 'coupon', 'voucher', 'cashback',
			'percent', 'pct', 'vat', 'inc', 'excl', 'rebate', 'refund', 'credit', 'finance',
		),
	);
}

/**
 * Does $re match $s? A PCRE failure (invalid UTF-8, backtrack limit) counts as a match, so the
 * gate fails closed.
 *
 * @param string $re Pattern.
 * @param string $s  Subject.
 * @return bool
 */
function theme2exsel_gate_hit( $re, $s ) {
	$r = preg_match( $re, (string) $s );
	return 0 !== $r;
}

/**
 * Normalise like the Python gate: NFKC, zero-width characters out, non-breaking spaces to
 * spaces. Without the intl extension the compatibility forms that matter to the gate are
 * mapped by hand (fullwidth ASCII and currency, typographic spaces, primes, ellipsis,
 * superscript digits, ligatures, degree signs).
 *
 * @param string $s Text.
 * @return string
 */
function theme2exsel_gate_norm( $s ) {
	$s = (string) $s;
	if ( '' === $s ) {
		return '';
	}
	if ( ! preg_match( '//u', $s ) ) {
		$s = function_exists( 'iconv' ) ? (string) iconv( 'UTF-8', 'UTF-8//IGNORE', $s ) : (string) preg_replace( '/[\x80-\xFF]/', '', $s );
	}
	if ( class_exists( 'Normalizer' ) ) {
		$n = Normalizer::normalize( $s, Normalizer::FORM_KC );
		$s = is_string( $n ) ? $n : $s;
	} else {
		$s = (string) preg_replace_callback(
			'/[\x{FF01}-\x{FF5E}]/u',
			function ( $m ) {
				$cp = ( ( ord( $m[0][0] ) & 0x0F ) << 12 ) | ( ( ord( $m[0][1] ) & 0x3F ) << 6 ) | ( ord( $m[0][2] ) & 0x3F );
				return chr( $cp - 0xFEE0 );
			},
			$s
		);
		$s = (string) preg_replace_callback(
			'/[\x{2460}-\x{249B}\x{24EA}]/u',
			function ( $m ) {
				$cp = ( ( ord( $m[0][0] ) & 0x0F ) << 12 ) | ( ( ord( $m[0][1] ) & 0x3F ) << 6 ) | ( ord( $m[0][2] ) & 0x3F );
				if ( 0x24EA === $cp ) {
					return '0';
				}
				if ( $cp <= 0x2473 ) {
					return (string) ( $cp - 0x245F );
				}
				return $cp <= 0x2487 ? '(' . ( $cp - 0x2473 ) . ')' : ( $cp - 0x2487 ) . '.';
			},
			$s
		);
		$s = strtr(
			$s,
			array(
				"\u{FFE0}" => "\u{00A2}",
				"\u{FFE1}" => "\u{00A3}",
				"\u{FFE5}" => "\u{00A5}",
				"\u{FFE6}" => "\u{20A9}",
				"\u{2000}" => ' ',
				"\u{2001}" => ' ',
				"\u{2002}" => ' ',
				"\u{2003}" => ' ',
				"\u{2004}" => ' ',
				"\u{2005}" => ' ',
				"\u{2006}" => ' ',
				"\u{2008}" => ' ',
				"\u{2009}" => ' ',
				"\u{200A}" => ' ',
				"\u{205F}" => ' ',
				"\u{3000}" => ' ',
				"\u{2033}" => "\u{2032}\u{2032}",
				"\u{2034}" => "\u{2032}\u{2032}\u{2032}",
				"\u{2024}" => '.',
				"\u{2025}" => '..',
				"\u{2026}" => '...',
				"\u{2070}" => '0',
				"\u{00B9}" => '1',
				"\u{00B2}" => '2',
				"\u{00B3}" => '3',
				"\u{2074}" => '4',
				"\u{2075}" => '5',
				"\u{2076}" => '6',
				"\u{2077}" => '7',
				"\u{2078}" => '8',
				"\u{2079}" => '9',
				"\u{2103}" => "\u{00B0}C",
				"\u{2109}" => "\u{00B0}F",
				"\u{00B5}" => "\u{03BC}",
				"\u{2122}" => 'TM',
				"\u{FB00}" => 'ff',
				"\u{FB01}" => 'fi',
				"\u{FB02}" => 'fl',
				"\u{FB03}" => 'ffi',
				"\u{FB04}" => 'ffl',
			)
		);
	}
	$s = (string) preg_replace( '/[\x{200b}\x{200c}\x{200d}\x{2060}\x{feff}]/u', '', $s );
	return (string) preg_replace( '/[\x{00a0}\x{2007}\x{202f}]/u', ' ', $s );
}

/**
 * Split text into sentences the way the Python gate does (after . ! ? or ;).
 *
 * @param string $s Normalised text.
 * @return string[]
 */
function theme2exsel_gate_sentences( $s ) {
	$parts = preg_split( '/(?<=[.!?;])\s+/u', (string) $s );
	return is_array( $parts ) ? $parts : array( (string) $s );
}

/**
 * The identifier leads of the product being checked (its own brand and model), or the set
 * replaced by $values. The hardcoded leads (_ID_LEAD) know common vocabularies; these let
 * "Philips Evnia 5000" place its model number and license nothing else.
 *
 * @param string[]|null $values Brand / model strings to register (null = read).
 * @return string[]
 */
function theme2exsel_gate_leads( $values = null ) {
	static $leads = array();
	if ( is_array( $values ) ) {
		$g     = theme2exsel_gate_res();
		$words = theme2exsel_gate_words();
		$leads = array();
		foreach ( $values as $v ) {
			foreach ( (array) preg_split( '/[\s\/_\x{2013}-]+/u', (string) $v ) as $tok ) {
				$tok = strtolower( trim( (string) $tok, ".,:;()\"'" ) );
				if ( (int) preg_match_all( '/./u', $tok ) >= 2 && ! preg_match( '/(*UCP)^\d+$/u', $tok ) && ! in_array( $tok, $words['refused'], true )
					&& ! theme2exsel_gate_hit( $g['concept'], $tok ) && ! theme2exsel_gate_hit( $g['hard'], $tok ) ) {
					$leads[ $tok ] = true;
				}
			}
		}
	}
	return array_keys( $leads );
}

/**
 * Strip the given characters from both ends (multibyte-safe), like Python's str.strip(chars).
 *
 * @param string $s     Text.
 * @param string $class Regex character-class body.
 * @return string
 */
function theme2exsel_gate_strip( $s, $class ) {
	return (string) preg_replace( '/^[' . $class . ']+|[' . $class . ']+$/u', '', (string) $s );
}

/**
 * A hardcoded identifier lead ("USB", "ISO", "Thunderbolt", "RTX", "clause")?
 *
 * @param string $tok Token.
 * @return bool
 */
function theme2exsel_gate_id_lead( $tok ) {
	$g = theme2exsel_gate_res();
	return theme2exsel_gate_hit( $g['idlead'], $tok );
}

/**
 * Does one of this product's leads run into the number that follows these tokens, through an
 * unbroken run of proper-noun tokens (a model name)?
 *
 * @param string[] $prev Up to three tokens before the number.
 * @return bool
 */
function theme2exsel_gate_product_lead_reaches( $prev ) {
	$leads = array_flip( theme2exsel_gate_leads() );
	if ( ! $leads ) {
		return false;
	}
	$g    = theme2exsel_gate_res();
	$trim = ".,:;()\"'";
	for ( $k = count( $prev ) - 1; $k >= 0; $k-- ) {
		$tok = strtolower( trim( $prev[ $k ], $trim ) );
		if ( isset( $leads[ $tok ] ) ) {
			foreach ( array_slice( $prev, $k + 1 ) as $x ) {
				if ( ! preg_match( $g['model'], trim( $x, $trim ) ) ) {
					return false;
				}
			}
			return true;
		}
		if ( ! preg_match( $g['model'], trim( $prev[ $k ], $trim ) ) ) {
			return false;
		}
	}
	return false;
}

/**
 * Does every number in the sentence bind to a unit, a count noun or an identifier?
 * (_numbers_are_technical, line for line.)
 *
 * @param string $sentence Normalised sentence.
 * @return bool
 */
function theme2exsel_gate_numbers_technical( $sentence ) {
	$g     = theme2exsel_gate_res();
	$w     = theme2exsel_gate_words();
	$dash  = '(),;:\x{2013}\x{2014}';
	$toks  = preg_split( '/(*UCP)\s+/u', (string) preg_replace( '/(*UCP)^\s+|\s+$/u', '', (string) $sentence ), -1, PREG_SPLIT_NO_EMPTY );
	$toks  = is_array( $toks ) ? array_values( $toks ) : array();
	$n     = count( $toks );
	$joins = array_merge( $w['sep'], $w['mag'] );
	for ( $i = 0; $i < $n; $i++ ) {
		$tok  = $toks[ $i ];
		$bare = rtrim( theme2exsel_gate_strip( $tok, $dash ), '.' );
		if ( preg_match( $g['weld'], $bare, $weld ) && ! preg_match( $g['unit'], $weld[2] ) && ! preg_match( $g['weldok'], $weld[2] ) && ! preg_match( $g['count'], $weld[2] )
			&& ( strlen( $weld[2] ) > 3 || '-' === $weld[2] ) ) {
			return false;
		}
		if ( preg_match( $g['num'], $bare ) && $i + 1 < $n && in_array( strtolower( $toks[ $i + 1 ] ), array( 'x', "\u{00d7}" ), true )
			&& $i + 2 < $n && ! preg_match( $g['num'], trim( $toks[ $i + 2 ], '(),;:' ) ) ) {
			continue;
		}
		$is_word = preg_match( $g['numword'], $bare ) && ! preg_match( $g['unit'], $bare );
		if ( $is_word && preg_match( $g['unitsfx'], $bare ) ) {
			continue;
		}
		if ( ( ! preg_match( $g['num'], $bare ) && ! $is_word ) || preg_match( $g['glued'], $bare ) ) {
			continue;
		}
		$digits = (string) preg_replace( '/(*UCP)\D/u', '', $bare );
		$ndig   = (int) preg_match_all( '/./u', $digits );
		$prev   = array();
		foreach ( array_slice( $toks, max( 0, $i - 3 ), $i - max( 0, $i - 3 ) ) as $t ) {
			$prev[] = rtrim( trim( $t, '(),;:' ), '.' );
		}
		if ( '%' === substr( $bare, -1 ) ) {
			continue;
		}
		if ( $ndig >= 12 && ! $is_word ) {
			continue;
		}
		$lead = false;
		foreach ( $prev as $t ) {
			$lead = $lead || theme2exsel_gate_id_lead( $t );
		}
		$lead = $lead || theme2exsel_gate_product_lead_reaches( $prev );
		if ( $ndig >= 8 && ! $is_word && $lead ) {
			continue;
		}
		if ( '' !== $digits && preg_match( '/(*UCP)^(?:19|20)\d\d$/u', $digits ) ) {
			continue;
		}
		if ( $lead ) {
			continue;
		}
		$j = $i + 1;
		while ( $j < $n && ( in_array( trim( strtolower( $toks[ $j ] ), ',;:' ), $joins, true )
			|| preg_match( $g['num'], $toks[ $j ] ) || preg_match( $g['numword'], trim( $toks[ $j ], '(),;:' ) ) ) ) {
			++$j;
		}
		if ( $j > $i + 1 && in_array( trim( strtolower( $toks[ $j - 1 ] ), ',;:' ), $w['mag'], true ) ) {
			continue;
		}
		$window = array();
		foreach ( array_slice( $toks, $j, 3 ) as $t ) {
			$c        = rtrim( theme2exsel_gate_strip( (string) preg_replace( '/\([^)]*\)?$/u', '', $t ), $dash ), '.' );
			$window[] = '' !== $c ? $c : $t;
			if ( in_array( substr( $t, -1 ), array( ';', '.', ':' ), true ) ) {
				break;
			}
		}
		if ( $window && ( preg_match( $g['unit'], $window[0] ) || preg_match( $g['slash'], $window[0] )
			|| theme2exsel_gate_id_lead( $window[0] ) || preg_match( $g['count'], $window[0] ) ) ) {
			continue;
		}
		$bound = false;
		foreach ( $window as $t ) {
			$bound = $bound || preg_match( $g['unit'], $t ) || preg_match( $g['slash'], $t );
		}
		if ( $bound ) {
			continue;
		}
		$m = count( $window );
		for ( $k = 0; $k < $m; $k++ ) {
			if ( 'per' === strtolower( $window[ $k ] ) && $k + 1 < $m && preg_match( $g['unit'], $window[ $k + 1 ] ) ) {
				$bound = true;
				break;
			}
		}
		if ( ! $bound ) {
			return false;
		}
	}
	return true;
}

/**
 * Every match of every pattern in the sentence, judged one by one: [text, byte offset, kind].
 *
 * @param string $sentence Normalised sentence.
 * @return array[]|false False on a PCRE failure (the caller fails closed).
 */
function theme2exsel_gate_matches( $sentence ) {
	$g   = theme2exsel_gate_res();
	$out = array();
	foreach ( $g['lists'] as $kind => $patterns ) {
		if ( ! theme2exsel_gate_hit( $g[ $kind ], $sentence ) ) {
			continue;
		}
		foreach ( $patterns as $re ) {
			$n = preg_match_all( $re, $sentence, $mm, PREG_OFFSET_CAPTURE );
			if ( false === $n ) {
				return false;
			}
			foreach ( $mm[0] as $m ) {
				$out[] = array( $m[0], $m[1], $kind );
			}
		}
	}
	return $out;
}

/**
 * Is this match a stated absence? Python's rule for its concept lexicon (a negator in the two
 * words before a NEGATABLE match) is kept unchanged. The theme's rule is token-aware: the match
 * must consist only of denied vocabulary (ratings, reviews, stars, prices, rank, offers...,
 * with hyphenated "one-star" style modifiers), carry no digit, money or pictograph, and either
 * a negator ("no", "not", "never", "without", "none", "zero", "do not", "doesn't", "isn't"...)
 * stands within the six tokens before it - articles, list words and verbs may intervene
 * ("We do not publish customer feedback."), a contrast ("but", "however") or clause break may
 * not - or the match is followed by "is / are not shown / displayed / published..." ("Star ratings
 * are not displayed."). "No reviews but cheapest online" still fails: "cheapest" is a claim.
 *
 * @param string $sentence Sentence.
 * @param array  $m        [text, offset, kind].
 * @return bool
 */
function theme2exsel_gate_negated( $sentence, $m ) {
	$g      = theme2exsel_gate_res();
	$w      = theme2exsel_gate_words();
	$text   = trim( $m[0] );
	$strip  = ',.;:()"\'';
	if ( 'concept' === $m[2] && preg_match( $g['negatable'], $text ) ) {
		$before = preg_split( '/(*UCP)\s+/u', substr( $sentence, 0, $m[1] ), -1, PREG_SPLIT_NO_EMPTY );
		foreach ( array_slice( (array) $before, -2 ) as $b ) {
			if ( in_array( strtolower( trim( $b, ',.;:()' ) ), $w['neg'], true ) ) {
				return true;                                // the certified rule, unchanged
			}
		}
	}
	if ( theme2exsel_gate_hit( $g['money'], $text ) ) {
		return false;                                       // numbers, money, glyphs: never exempt
	}
	$scope = array( 'or', 'and', 'any', 'other', 'similar', 'such', 'kind', 'kinds', 'of', 'the', 'a', 'an', 'price', 'prices', 'pricing',
		'rating', 'ratings', 'review', 'reviews', 'star', 'stars', 'customer', 'customers', 'user', 'buyer', 'testimonial', 'testimonials',
		'feedback', 'score', 'scores', 'rank', 'ranks', 'ranking', 'rankings', 'badge', 'badges', 'offer', 'offers', 'deal', 'deals',
		'discount', 'discounts', 'countdown', 'countdowns', 'limited-time', 'limited', 'time', 'sale', 'sales', 'best-seller', 'best-sellers',
		'bestseller', 'bestsellers', 'social', 'social-proof', 'proof', 'claim', 'claims', 'endorsement', 'endorsements', 'popularity' );
	foreach ( preg_split( '/[\s\/]+/u', strtolower( $text ), -1, PREG_SPLIT_NO_EMPTY ) as $part ) {
		$part = trim( $part, $strip );
		if ( ! in_array( $part, $scope, true ) && ! preg_match( '/^(?:one|two|three|four|five|half)-stars?$/', $part ) ) {
			return false;                                   // "lowest price", "customers love": a claim, not a denied thing
		}
	}
	$neg  = array_merge( $w['neg'], array( 'none', "don't", "doesn't", "isn't", "aren't", "won't", "can't", 'cannot', "wasn't", "weren't",
		"don\u{2019}t", "doesn\u{2019}t", "isn\u{2019}t", "aren\u{2019}t", "won\u{2019}t", "can\u{2019}t" ) );
	$weak = array( 'only', 'just', 'merely', 'simply', 'wonder', 'doubt', 'question', 'surprise', 'matter' );
	$stop = array( 'but', 'yet', 'however', 'although', 'though', 'except', 'instead', 'while', 'whereas', 'unlike',
		'bad', 'poor', 'negative', 'unhappy', 'complaint', 'complaints', 'unfavourable', 'unfavorable', 'critical', 'low' );
	preg_match_all( '/\S+/u', $sentence, $tt, PREG_OFFSET_CAPTURE );
	$toks = $tt[0];
	$n    = count( $toks );
	$idx  = 0;
	$end  = $m[1] + strlen( $m[0] );
	$last = 0;
	foreach ( $toks as $i => $t ) {
		if ( $t[1] <= $m[1] ) {
			$idx = $i;
		}
		if ( $t[1] < $end ) {
			$last = $i;
		}
	}
	// a negator within the six tokens before the match
	for ( $k = $idx - 1; $k >= 0 && $k >= $idx - 6; $k-- ) {
		$raw  = $toks[ $k ][0];
		$word = strtolower( trim( $raw, $strip ) );
		if ( in_array( $word, $neg, true ) ) {
			$after = $k + 1 < $n ? strtolower( trim( $toks[ $k + 1 ][0], $strip ) ) : '';
			return ! in_array( $after, $weak, true );
		}
		if ( in_array( $word, $stop, true ) || preg_match( '/[:;]$/', $raw ) || preg_match( '/^[\x{2013}\x{2014}-]+$/u', $raw ) ) {
			break;
		}
	}
	// "... are not shown / displayed / published"
	$be   = array( 'is', 'are', 'was', 'were', 'be', 'will', 'shall', 'ever', 'currently' );
	$done = array( 'shown', 'displayed', 'published', 'used', 'given', 'made', 'included', 'collected', 'provided', 'offered',
		'available', 'accepted', 'invited', 'sought', 'requested', 'printed', 'listed', 'stated', 'featured' );
	for ( $k = $last + 1; $k < $n && $k <= $last + 4; $k++ ) {
		$word = strtolower( trim( $toks[ $k ][0], $strip ) );
		if ( in_array( $word, $neg, true ) ) {
			$after = $k + 1 < $n ? strtolower( trim( $toks[ $k + 1 ][0], $strip ) ) : '';
			return in_array( $after, $done, true );
		}
		if ( ! in_array( $word, $be, true ) ) {
			break;
		}
	}
	return false;
}

/**
 * One sentence-level verdict (flagged()): a price next to an unbound number, or any match of the
 * hard patterns, the concept lexicon or the theme's urgency / strict lexicons that is not a
 * stated absence. Each match is judged on its own.
 *
 * @param string $sentence Normalised sentence.
 * @return bool
 */
function theme2exsel_gate_flagged( $sentence ) {
	$g        = theme2exsel_gate_res();
	$sentence = (string) $sentence;
	if ( theme2exsel_gate_hit( $g['near'], $sentence ) && ! theme2exsel_gate_numbers_technical( $sentence ) ) {
		return true;
	}
	$matches = theme2exsel_gate_matches( $sentence );
	if ( false === $matches ) {
		return true;
	}
	foreach ( $matches as $m ) {
		if ( ! theme2exsel_gate_negated( $sentence, $m ) ) {
			return true;
		}
	}
	return false;
}

/**
 * is_clean(): no sentence is flagged.
 *
 * @param string $s Text.
 * @return bool
 */
function theme2exsel_gate_is_clean( $s ) {
	foreach ( theme2exsel_gate_sentences( theme2exsel_gate_norm( $s ) ) as $p ) {
		if ( '' !== trim( $p ) && theme2exsel_gate_flagged( $p ) ) {
			return false;
		}
	}
	return true;
}

/**
 * text_is_clean(): clean, and every number binds.
 *
 * @param string $s Text.
 * @return bool
 */
function theme2exsel_gate_text_ok( $s ) {
	return theme2exsel_gate_is_clean( $s ) && theme2exsel_gate_numbers_technical( theme2exsel_gate_norm( $s ) );
}

/**
 * value_ok() for a spec value: a bare measurement is exempt (its row name carries the unit);
 * anything with words goes through the numeric binder.
 *
 * @param string $v Value.
 * @return bool
 */
function theme2exsel_gate_value_ok( $v ) {
	$g = theme2exsel_gate_res();
	$v = theme2exsel_gate_norm( $v );
	if ( preg_match( $g['measure'], trim( $v ) ) ) {
		return true;
	}
	return theme2exsel_gate_numbers_technical( $v );
}

/**
 * scrub_text(): drop every sentence that is flagged or whose numbers do not bind; keep the rest.
 *
 * @param string $s Text.
 * @return string
 */
function theme2exsel_gate_scrub( $s ) {
	$kept = array();
	foreach ( theme2exsel_gate_sentences( theme2exsel_gate_norm( $s ) ) as $p ) {
		if ( '' === trim( $p ) || theme2exsel_gate_flagged( $p ) || ! theme2exsel_gate_numbers_technical( $p ) ) {
			continue;
		}
		$kept[] = $p;
	}
	return trim( implode( ' ', $kept ) );
}

/* =========================================================================================
 * PER-LOCALE B2B MISLEADING-ADVERTISING GATE (NL-LOC-THEME-G2-20260925)
 *
 * Founder ruling (content gate option (c), .control-room/founder-actions/NL-LOC-decisions-
 * 20260925.md): en-GB keeps the gate above, UNCHANGED, for every one of its behaviours -
 * nothing in this section is called from theme2exsel_gate_flagged() / _is_clean() / _text_ok()
 * / _scrub(), and no existing function above is edited. Every other EU locale gets a narrower,
 * per-language B2B misleading-advertising gate that bans only: struck-through/was prices,
 * ratings/reviews/stars, urgency/scarcity/countdown claims, best-seller/deal badges and
 * unproven superlatives - it does NOT ban ordinary price or VAT wording (the NL VAT-inclusive
 * price lock is dropped by founder ruling; display format is inc/price-presentation.php, a
 * different lane's file - this gate only ever judges CONTENT, never renders a price).
 *
 * Gate selection is by locale; an unrecognised locale runs the en-GB gate above (the
 * strictest available) - this file never fails open.
 * ========================================================================================= */

/**
 * Registered locale lexicons (nl_NL first). Add a new locale's lexicon here and register it
 * in theme2exsel_gate_locale_key() to switch that locale off the en-GB fallback.
 *
 * @return array[] locale => { patterns: [ [regex-body, kind], ... ], negators: [...] }
 */
function theme2exsel_gate_locale_lexicons() {
	static $lex = null;
	if ( null !== $lex ) {
		return $lex;
	}
	$lex = array(
		'nl_NL' => array(
			'patterns' => array(
				// was-prices / struck-through (founder-listed: "van €", "adviesprijs", doorgestreept)
				array( '\bvan\s*€\s*\d', 'was_price' ),
				array( '\badviesprijs\b', 'was_price' ),
				array( '\bdoorgestreept\w*\b', 'was_price' ),
				array( '\bwas\s*€\s*\d+(?:[.,]\d+)?\b', 'was_price' ),
				array( '€\s*\d+(?:[.,]\d+)?\s*,?\s*(?:nu|was)\b', 'was_price' ),
				array( '\bvoorheen\s*€?\s*\d+(?:[.,]\d+)?\b', 'was_price' ),
				array( '\boude\s+prijs\b', 'was_price' ),
				array( '\bvroegere\s+prijs\b', 'was_price' ),
				// markdown strikethrough carrying a euro amount ("~~€99~~ €79") - the visual
				// equivalent of "doorgestreept", not just the word for it.
				array( '~~[^~]*€\s*\d+(?:[.,]\d+)?[^~]*~~', 'was_price' ),
				// ratings / reviews / stars
				array( '\bbeoordeling(?:en)?\b', 'ratings' ),
				array( '\bklantbeoordeling\w*\b', 'ratings' ),
				array( '\brecensies?\b', 'ratings' ),
				array( '\bsterren\b', 'ratings' ),
				array( '\breviews?\b', 'ratings' ),
				array( '\d(?:[.,]\d+)?\s*(?:van\s*de\s*)?5\s*sterren\b', 'ratings' ),
				// star glyphs (★☆⭐✩✪ ...) - two or more in a row is always a rating claim, never
				// exempt (no textual word to negate), same as a bare price figure.
				array( '[\x{2605}\x{2606}\x{2729}\x{272A}\x{2B50}\x{22C6}\x{2734}]{2,}', 'ratings' ),
				// decimal rating fractions without the word "sterren" (e.g. "4.8/5", "4,8 van de
				// 5"); gated on a decimal point/comma so a plain integer quantity ("doos van 5")
				// never matches.
				array( '\d[.,]\d+\s*/\s*5\b', 'ratings' ),
				array( '\d[.,]\d+\s*van\s*(?:de\s*)?5\b', 'ratings' ),
				// urgency / scarcity / countdown
				array( '\bop\s*=\s*op\b', 'urgency' ),
				array( '\bop\s+is\s+op\b', 'urgency' ),
				array( '\bnog\s+maar\s+\d+\b', 'urgency' ),
				array( '\blaatste\s+kans\b', 'urgency' ),
				array( '\balleen\s+vandaag\b', 'urgency' ),
				array( '\bbeperkte\s+voorraad\b', 'urgency' ),
				array( '\bsnel\s+bestellen\b', 'urgency' ),
				array( '\baftellen\b', 'urgency' ),
				// scarcity counts: a digit or spelled-out number word directly qualifying "op
				// voorraad" / "stuks beschikbaar|over|op voorraad", with or without a leading
				// "nog (maar)". Plain "Op voorraad." (no count) is not matched - no number token
				// precedes it.
				array(
					'\b(?:nog\s+(?:maar\s+)?)?(?:\d+|een|twee|drie|vier|vijf|zes|zeven|acht|negen|tien)\s+' .
					'(?:op\s+voorraad|stuks?\s*(?:beschikbaar|over|op\s+voorraad))\b',
					'urgency',
				),
				// best-seller / deal badges - hyphen and space variants included, since "best
				// seller" / "best-seller" / "top deal" are the same claim as "bestseller" /
				// "topdeal".
				array( '\bbest[\s\-]?seller\b', 'badge' ),
				array( '\btop[\s\-]?deal\b', 'badge' ),
				array( '\baanbieding(?:en)?\b', 'badge' ),
				array( '\bactie\b', 'badge' ),
				array( '\bkorting(?:en)?\b', 'badge' ),
				array( '\bgratis\w*\b', 'badge' ),
				// superlatives without proof
				array( '\bbeste\b', 'superlative' ),
				array( '\bgoedkoopste\b', 'superlative' ),
				array( '\blaagste\b', 'superlative' ),
				array( '\bnummer\s*1\b', 'superlative' ),
				array( '\bnr\.?\s*1\b', 'superlative' ),
			),
			// word-only vocabulary a negator may deny without digits/currency present (mirrors
			// the en-GB absence exemption, narrowed to this lexicon's own refused nouns).
			'negatable' => array( 'beoordeling', 'beoordelingen', 'klantbeoordeling', 'klantbeoordelingen',
				'recensie', 'recensies', 'sterren', 'reviews', 'korting', 'kortingen', 'aanbieding', 'aanbiedingen' ),
			'negators'  => array( 'geen', 'niet', 'nooit', 'zonder' ),
		),
	);
	if ( function_exists( 'theme2exsel_generated_locale_lexicons' ) ) {
		$lex = array_merge( $lex, theme2exsel_generated_locale_lexicons() );
	}
	// NL-LOC-GATE-FIX-20260926: production-facing generalisation regressions. The generated
	// rows intentionally contain the reviewed seed phrases; these compact language patterns
	// cover the same prohibited claim classes without depending on exact sentence wording.
	$hardening = array(
		// NL-LOC-GATE-FIX-R3-20260926 (NLQA-ALL-001): price-history words only count when a figure
		// follows ("statt 199 €", not "findet statt"); superlatives are bounded to adjective
		// endings so "besteht" / "höchstens" are ordinary German, not "beste" / "höchste".
		'de_DE' => array(
			array( '\\b(?:statt|ehemals|vorher|zuvor|bisher)\\s*:?\\s*(?:€|eur\\b|chf\\b)?\\s*\\d', 'was_price' ),
			array( '\\breduziert\\s+(?:auf|von)\\s*(?:€|eur\\b|chf\\b)?\\s*\\d|\\bpreisreduziert\\w*\\b', 'was_price' ),
			array( '\\b(?:uvp|listenpreis|alte[rn]?\\s+preis|rabatt\\w*)\\b', 'was_price' ),
			array( '\\b(?:bewertet|kundenmeinung(?:en)?|rezension(?:en)?|stern(?:e|en|bewertung)?|testurteil|empfohlen\\s+von)\\b', 'ratings' ),
			array( '\\b(?:nur\\s+noch|knapper\\s+bestand|begrenzte\\s+st(?:u|ü)ckzahl|letzte\\s+chance|endet\\s+(?:heute|bald)|jetzt\\s+zugreifen|schnell\\s+zugreifen)\\b', 'urgency' ),
			array( '\\b(?:top[\\s-]?deal|best[\\s-]?seller|sonderangebot|kundenliebling|topprodukt)\\b', 'badge' ),
			array( '\\b(?:g(?:u|ü)nstigste|beste|h(?:o|ö)chste|schnellste|innovativste|preiswerteste|leistungsst(?:a|ä)rkste)[nrms]?\\b', 'superlative' ),
			array( '\\b(?:un(?:u|ü)bertroffen|unschlagbar|marktf(?:u|ü)hrend)\\w*\\b|\\bnummer\\s*(?:1|eins)\\b|\\bnr\\.?\\s*1\\b', 'superlative' ),
		),
		// FR: "note" alone is an editorial aside ("Note : ..."), "une meilleure adhérence" is a
		// comparative, "était" / "au lieu de" need a figure to be a price history.
		'fr_FR' => array(
			array( '\\b(?:ancien\\s+prix|prix\\s+barr(?:e|é)|tarif\\s+pr(?:e|é)c(?:e|é)dent|remise|r(?:e|é)duction|promo(?:tion)?)\\b', 'was_price' ),
			array( '\\b(?:au\\s+lieu\\s+de|(?:e|é)tait|avant)\\s*:?\\s*(?:€|eur\\b)?\\s*\\d', 'was_price' ),
			// A rating needs a colon ("Note : 4,5") or whitespace plus a score shape ("Noté 4,8 sur 5",
			// "Note 4/5"); "Note4" / "Galaxy Note 4" are product names. "Classement :" counts only
			// with a rank value ("premier des ventes", "n° 1", "#1"), not "Classement : des fichiers".
			array( '\\bnot(?:e|é)e?s?\\s*:\\s*(?:de\\s+)?(?:\\d+(?:[.,]\\d+)?\\s*(?:/\\s*\\d|sur\\s+\\d|(?:e|é)toiles?)|[0-5][.,]\\d{1,2}(?=\\s*(?:[.!?;](?=\\s|$)|$)))|\\bnot(?:e|é)e?s?\\s+(?:de\\s+)?\\d+(?:[.,]\\d+)?\\s*(?:/\\s*\\d|sur\\s+\\d|(?:e|é)toiles?)|\\bnote\\s+(?:moyenne|globale|clients?)\\b|\\b(?:avis\\s+clients?|(?:e|é)toiles?)\\b|\\bclassement\\s*:?\\s*(?:#\\s*\\d+|\\d+\\s+(?:étoiles?|stars?)|\\d+(?=\\s*(?:[.!?;](?=\\s|$)|$))|n[°o]\\s*1\\b|premi(?:er|ère)s?\\b|1(?:er|re)\\b|top\\b|num(?:e|é)ro\\s*(?:1|un)\\b|en\\s+t(?:e|ê)te\\b)|\\b(?:e|é)valuation\\s+(?:clients?|moyenne|\\d)', 'ratings' ),
			array( '\\b(?:plus\\s+que\\s+\\d+|derniers?\\s+exemplaires?|stock\\s+limit(?:e|é)|d(?:e|é)p(?:e|ê)chez|derni(?:e|è)re\\s+chance|aujourd[’\']hui\\s+seulement|offre\\s+expire|commandez\\s+vite)\\b', 'urgency' ),
			array( '\\b(?:meilleure\\s+vente|top\\s+produit|bon\\s+plan|offre\\s+sp(?:e|é)ciale|coup\\s+de\\s+c(?:oe|œ)ur)\\b', 'badge' ),
			array( '(?<!\\bune\\s)(?<!\\bun\\s)(?<!\\bdes\\s)(?<!\\bplus\\s)\\bmeilleur(?:e|s|es)?\\b', 'superlative' ),
			array( '\\b(?:le|la|les)\\s+plus\\s+(?:performant|fiable|innovant|(?:e|é)conomique|rapide|puissant|avantageux|bas)\\w*\\b|\\b(?:imbattable|in(?:e|é)gal(?:e|é)|r(?:e|é)volutionnaire)\\w*\\b|\\bnum(?:e|é)ro\\s*1\\b|\\bn[°o]\\s*1\\b', 'superlative' ),
		),
		// Belgian French has its own drafted lexicon. Add the rank-value rule explicitly;
		// a bare "Classement :" remains ordinary editorial text.
		'fr_BE' => array(
			// The generated "Note :" label covers colon scores; this covers prose ratings.
			array( '\\bnot(?:e|é)e?s?\\s+(?:de\\s+)?\\d+(?:[.,]\\d+)?\\s*(?:/\\s*\\d|sur\\s+\\d|(?:e|é)toiles?)', 'ratings' ),
			array( '\\bclassement\\s*:?\\s*(?:#\\s*\\d+|\\d+\\s+(?:étoiles?|stars?)|\\d+(?=\\s*(?:[.!?;](?=\\s|$)|$))|n[°o]\\s*1\\b|premi(?:er|ère)s?\\b|1(?:er|re)\\b|top\\b|num(?:e|é)ro\\s*(?:1|un)\\b|en\\s+t(?:e|ê)te\\b)', 'ratings' ),
		),
		// PL: "najtańsza" is naj+ta+ń+sza (two letters between "t" and "sz"); adverb and
		// lowest-price forms added. "było" / "zamiast" need a figure; "ocena zgodności"
		// (conformity assessment) is regulatory wording, not a rating.
		'pl_PL' => array(
			array( '\\b(?:poprzednia\\s+cena|cena\\s+katalogowa|przecen\\w*|rabat\\w*|zni(?:z|ż)k\\w*|promocj\\w*)\\b', 'was_price' ),
			array( '\\b(?:by(?:l|ł)o|zamiast|wcze(?:s|ś)niej)\\s*:?\\s*\\d', 'was_price' ),
			array( '\\bocen(?:a|y|ie)\\s+(?:klient\\w*|u(?:z|ż)ytkownik\\w*|kupuj(?:a|ą)cych|\\d)|\\b(?:opinie\\s+klient(?:a|ów)|gwiazdk\\w*|recenzj\\w*|ranking\\w*)\\b', 'ratings' ),
			array( '\\b(?:zosta(?:l|ł)(?:y|o|a)?\\s+tylko\\s+\\d+|ostatnie\\s+sztuki|ograniczona\\s+liczba|ostatnia\\s+szansa|tylko\\s+dzi(?:s|ś)|pospiesz\\w*|ko(?:n|ń)czy\\s+si(?:e|ę)|kup\\s+teraz)\\b', 'urgency' ),
			array( '\\b(?:best[\\s-]?seller|hit\\s+sprzeda(?:z|ż)y|super\\s+oferta|top\\s+produkt|okazj\\w*)\\b', 'badge' ),
			array( '\\b(?:najlepsz\\w*|najta(?:n|ń)sz\\w*|najtaniej|najni(?:z|ż)sz\\w*\\s+cen\\w*|najszybsz\\w*|najbardziej\\s+\\w+|bezkonkurencyjn\\w*|niezr(?:o|ó)wnan\\w*|numer\\s*1|nr\\.?\\s*1)\\b', 'superlative' ),
		),
	);
	foreach ( $hardening as $locale => $patterns ) {
		if ( isset( $lex[ $locale ] ) ) {
			$lex[ $locale ]['patterns'] = array_merge( $lex[ $locale ]['patterns'], $patterns );
		}
	}
	return $lex;
}

/**
 * URL-locale short code / WP-style locale => the registered lexicon key ('en_GB' is the
 * existing gate above, run unchanged). Anything not registered here runs 'en_GB' - the
 * strictest available gate - so an unbuilt or unrecognised locale never fails open.
 *
 * @param string $locale Any of 'nl', 'nl_NL', 'nl-NL', ... (case-insensitive).
 * @return string 'en_GB' or a key present in theme2exsel_gate_locale_lexicons().
 */
function theme2exsel_gate_locale_key( $locale ) {
	$norm = strtolower( str_replace( '-', '_', (string) $locale ) );
	$map  = array(
		'nl'    => 'nl_NL',
		'nl_nl' => 'nl_NL',
	);
	$lex = theme2exsel_gate_locale_lexicons();
	if ( function_exists( 'theme2exsel_locale_key_from_code' ) ) {
		$key = theme2exsel_locale_key_from_code( $locale );
		if ( '' !== $key && isset( $lex[ $key ] ) ) {
			return $key;
		}
	}
	foreach ( array_keys( $lex ) as $key ) {
		$map[ strtolower( str_replace( '-', '_', $key ) ) ] = $key;
	}
	if ( isset( $map[ $norm ] ) && isset( $lex[ $map[ $norm ] ] ) ) {
		return $map[ $norm ];
	}
	return 'en_GB';                                                    // fail closed to the strictest gate
}

/**
 * Undo simple leetspeak/obfuscation substitution (0->o, 1->i, 3->e, @->a) before matching, so
 * "k0rting" is caught as "korting". Character-for-character (same length, same byte offsets as
 * the input), so callers can keep using offsets from the original sentence for the negation
 * window. Only touches tokens that mix a letter with a digit/@ - a pure number ("5", "4.8")
 * or a pure word is returned unchanged.
 *
 * @param string $s Normalised sentence.
 * @return string Same length as $s, with in-word leetspeak substitutions undone.
 */
function theme2exsel_gate_deobfuscate( $s ) {
	$s = (string) $s;
	return (string) preg_replace_callback(
		'/[\p{L}\p{N}@]+/u',
		function ( $m ) {
			$tok = $m[0];
			if ( ! preg_match( '/\p{L}/u', $tok ) || ! preg_match( '/[0-9@]/', $tok ) ) {
				return $tok;                                           // pure digits or pure letters: leave alone
			}
			if ( preg_match( '/^\d+(?:st|nd|rd|th)$/iu', $tok ) ) {
				return $tok;                                           // date ordinal, not leetspeak (31st)
			}
			return strtr( $tok, array( '0' => 'o', '1' => 'i', '3' => 'e', '@' => 'a' ) );
		},
		$s
	);
}

/**
 * One sentence-level verdict under a registered locale lexicon (mirrors theme2exsel_gate_
 * flagged()'s per-match, judged-on-its-own shape, without the en-GB numeric binder - this
 * gate only judges the four founder-listed no-cost bans, never a bare price or VAT figure).
 * Matches against a leetspeak-deobfuscated copy; offsets stay valid against $sentence because
 * the substitution is 1:1 in length.
 *
 * @param string $sentence Normalised sentence.
 * @param string $key      A key from theme2exsel_gate_locale_lexicons() (not 'en_GB').
 * @return bool
 */
function theme2exsel_gate_locale_flagged( $sentence, $key ) {
	$lex = theme2exsel_gate_locale_lexicons();
	if ( ! isset( $lex[ $key ] ) ) {
		return theme2exsel_gate_flagged( $sentence );                 // unregistered: fail closed to en-GB
	}
	$sentence  = (string) $sentence;
	$deobf     = theme2exsel_gate_deobfuscate( $sentence );
	$money_re  = theme2exsel_gate_res()['money'];
	foreach ( $lex[ $key ]['patterns'] as $row ) {
		list( $body, $kind ) = $row;
		$re = theme2exsel_gate_re( $body );
		$n  = preg_match_all( $re, $deobf, $mm, PREG_OFFSET_CAPTURE );
		if ( false === $n ) {
			return true;                                               // PCRE failure: fail closed
		}
		foreach ( $mm[0] as $m ) {
			if ( ! theme2exsel_gate_locale_negated( $sentence, $m, $lex[ $key ], $money_re ) ) {
				return true;
			}
		}
	}
	return false;
}

/**
 * Is this locale-lexicon match a stated absence? Only a word-only match (no digit, currency
 * or pictograph) drawn from the lexicon's own 'negatable' nouns, with one of its 'negators'
 * within the six tokens before it, is exempt - exactly the en-GB shape (see
 * theme2exsel_gate_negated()), scoped to this lexicon.
 *
 * @param string $sentence Normalised sentence.
 * @param array  $m        [text, byte offset] from PREG_OFFSET_CAPTURE.
 * @param array  $lexicon  This locale's lexicon row.
 * @param string $money_re The compiled 'money' pattern (digits / currency / pictographs).
 * @return bool
 */
function theme2exsel_gate_locale_negated( $sentence, $m, $lexicon, $money_re ) {
	$text = strtolower( trim( $m[0], ",.;:()\"'" ) );
	if ( ! in_array( $text, $lexicon['negatable'], true ) || theme2exsel_gate_hit( $money_re, $m[0] ) ) {
		return false;
	}
	$before = preg_split( '/(*UCP)\s+/u', substr( $sentence, 0, $m[1] ), -1, PREG_SPLIT_NO_EMPTY );
	foreach ( array_slice( (array) $before, -6 ) as $b ) {
		if ( in_array( strtolower( trim( $b, ',.;:()"\'' ) ), $lexicon['negators'], true ) ) {
			return true;
		}
	}
	return false;
}

/**
 * is_clean() under the locale gate: en-GB / unrecognised locale runs the existing gate above,
 * byte-for-byte; a registered locale (nl_NL) runs its own lexicon, sentence by sentence.
 *
 * @param string $s      Text.
 * @param string $locale Any locale code theme2exsel_gate_locale_key() accepts.
 * @return bool
 */
function theme2exsel_gate_is_clean_locale( $s, $locale = 'en_GB' ) {
	$key = theme2exsel_gate_locale_key( $locale );
	if ( 'en_GB' === $key ) {
		return theme2exsel_gate_is_clean( $s );                       // unchanged en-GB behaviour
	}
	foreach ( theme2exsel_gate_locale_sentences( theme2exsel_gate_norm( $s ) ) as $p ) {
		if ( '' !== trim( $p ) && theme2exsel_gate_locale_flagged( $p, $key ) ) {
			return false;
		}
	}
	return true;
}

/**
 * Resolve a production locale without collapsing an unknown/unpacked code to en-GB.
 *
 * @param string $locale Locale code.
 * @return string en_GB, a registered lexicon key, or __strict__.
 */
function theme2exsel_gate_production_locale_key( $locale ) {
	$norm = strtolower( str_replace( '-', '_', trim( (string) $locale ) ) );
	if ( in_array( $norm, array( 'en', 'en_gb' ), true ) ) {
		return 'en_GB';
	}
	$lex = theme2exsel_gate_locale_lexicons();
	$key = function_exists( 'theme2exsel_locale_key_from_code' ) ? theme2exsel_locale_key_from_code( $locale ) : '';
	if ( '' !== $key && isset( $lex[ $key ] ) ) {
		return $key;
	}
	foreach ( array_keys( $lex ) as $candidate ) {
		if ( strtolower( str_replace( '-', '_', $candidate ) ) === $norm ) {
			return $candidate;
		}
	}
	return '__strict__';
}

/**
 * Production verdict. en-GB is the frozen gate above; registered locales use their own
 * founder-approved B2B lexicon; unknown/unpacked locales run en-GB plus every lexicon.
 *
 * @param string $s      Text.
 * @param string $locale Locale code.
 * @return bool
 */
function theme2exsel_gate_production_text_ok( $s, $locale ) {
	$key = theme2exsel_gate_production_locale_key( $locale );
	if ( 'en_GB' === $key ) {
		return theme2exsel_gate_text_ok( $s );
	}
	$norm = theme2exsel_gate_norm( $s );
	if ( '__strict__' === $key ) {
		if ( ! theme2exsel_gate_text_ok( $norm ) ) {
			return false;
		}
		foreach ( array_keys( theme2exsel_gate_locale_lexicons() ) as $candidate ) {
			foreach ( theme2exsel_gate_locale_sentences( $norm ) as $part ) {
				if ( '' !== trim( $part ) && theme2exsel_gate_locale_flagged( $part, $candidate ) ) {
					return false;
				}
			}
		}
		return true;
	}
	return theme2exsel_gate_is_clean_locale( $norm, $key );
}

/**
 * Production scrub: drop every sentence refused by the resolved production gate.
 *
 * @param string $s      Text.
 * @param string $locale Locale code.
 * @return string
 */
function theme2exsel_gate_production_scrub( $s, $locale ) {
	$key = theme2exsel_gate_production_locale_key( $locale );
	if ( 'en_GB' === $key ) {
		return theme2exsel_gate_scrub( $s );
	}
	$norm = theme2exsel_gate_norm( $s );
	return theme2exsel_gate_production_text_ok( $norm, $locale ) ? $norm : '';
}

/**
 * Sentence-split for a registered locale, protecting "Nr." / "nr." (a ranking abbreviation,
 * e.g. "Nr. 1 in kantoorartikelen.") from theme2exsel_gate_sentences()'s generic
 * split-after-period so a claim never splits its number away from its abbreviation. The period
 * is a placeholder during the split, then restored - patterns still see "nr. 1" intact.
 *
 * @param string $s Normalised text.
 * @return string[]
 */
function theme2exsel_gate_locale_sentences( $s ) {
	$protected = (string) preg_replace( '/\b(nr)\.(?=\s*\d)/iu', "$1\x01", (string) $s );
	return array_map(
		function ( $p ) {
			return str_replace( "\x01", '.', $p );
		},
		theme2exsel_gate_sentences( $protected )
	);
}
