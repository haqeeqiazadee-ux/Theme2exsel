"""Primary email rule checker (founder directive 2 Dec 2026). Fails closed. Nothing here sends anything.

Rule file: C:/Users/PC/skill-webhook/pc-maintenance/PRIMARY-EMAIL-RULE.md. One business per email: an email speaks only as the
business it is sent for, never names or hints at another business, and refers to past dealings only when a record in THAT
business's own system proves them. This module is pure (no network, no customer data). A draft writer / sender calls
check_email() for every message and refuses unless the result is ok. It is a floor, not the last line: Codex reads every
template and a sample of every batch for hints the checker cannot see (rule point 5).

Past dealings are proven only through `resolver(msg) -> bool`, supplied by the caller and bound to the Envision Connect CRM
(record ids, recipient, dates, products). Without a resolver any past-dealing wording fails.

Message fields (strings unless noted): mode ("one_to_one" | "campaign"), recipient_email, recipient_company, allowed_brands (list),
subject, body, signature, footer, from_address, reply_to, sender_name, relationship_business ("Envision Connect (proven)" | "none"),
evidence_system, evidence_record_ids, context_summary, lawful_basis, subscriber_type ("corporate" | other), offer_evidence,
hold (non-empty = unresolved hold), offer (dict: price, moq, read_utc), attachments / file_names / links (lists), utm (dict), allowed_link_hosts (list, exact hosts).
"""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import datetime, timezone
from urllib.parse import unquote
from typing import Any, Callable, Optional

from email_vocab import COMMON_WORDS as VOCAB

REPRESENTED = "Envision Connect"
PROVEN = "Envision Connect (proven)"
SALES = "sales@envision-connect.com"
TRADE = "trade@envision-connect.com"   # R29 amended 2 Dec: introduction campaign mailbox (From and Reply-To)
SENDER_NAME = "Envision Connect Sales"
CAMPAIGN_SENDER_NAME = "Envision Connect Trade Desk"
WHATSAPP_PATH = "442046467221"
AUTOMATION_NUMBER_DIGITS = "7888659535"   # R23 FINAL: kept for automation workflows, never shown (digits only, so every spacing/prefix form matches)
OWN_DOMAIN = "envision-connect.com"
EVIDENCE_SYSTEMS = ("Envision Connect CRM app.sales_order", "Envision Connect CRM app.sales_order + app.opportunity")
FREE_MAIL = {"gmail.com", "googlemail.com", "yahoo.com", "yahoo.co.uk", "hotmail.com", "hotmail.co.uk", "outlook.com", "live.com", "icloud.com",
             "aol.com", "msn.com", "btinternet.com", "sky.com", "protonmail.com", "proton.me", "me.com", "talktalk.net", "virginmedia.com", "ntlworld.com"}
# Other businesses (past or present) that must never appear. Matched on a squashed form (letters and digits only) so spacing,
# hyphens, entities and zero-width characters cannot hide them. No exemption for recipient or represented-business names.
OTHER_BUSINESS_NAMES = ("exsel", "yousell", "final dynamics", "viralbargains", "viral bargains", "fairfields", "media360", "media 360",
                        "theme2exsel", "my scraper", "amazon-b2b", "envisionconnect.shop", "dm crm")
# Continuity / sister-business wording: refused outright, evidence cannot unlock it (rule points 1 and 2).
CONTINUITY = re.compile(
    r"\b(formerly|previously (?:known|traded|trading|called|operated)|new name|changed our name|name change|rebrand\w*|renamed|same team|"
    r"sister (?:company|business|brand)|parent (?:company|business)|our other (?:business|company|brand)|other (?:business|company) of ours|"
    r"earlier venture|previous venture|former (?:business|company|name)|old (?:business|company)|group of companies|you may remember|"
    r"you will remember|as before|like before|long time no|it has been a while since we last|we (?:also )?(?:represent|own|run|operate)|on behalf of)\b", re.I)
# Statements of past dealing: allowed only when the resolver proves them against the Envision Connect CRM.
PAST_DEALING = re.compile(
    r"\b(thank you for your [a-z0-9 ,-]{0,40}?(?:order|purchase)|your (?:last |recent |previous |earlier |[a-z]+ )?(?:order|purchase|quote|quotes|re-?order)(?!\s+(?:requirements?|details|list|number|form|history))|"
    r"we (?:have|had|were|'ve) (?:been )?(?:discussing|talking|speaking|in touch|corresponding)|(?:our|your) (?:recent |last |earlier |previous )?(?:conversation|call|chat|discussion|correspondence|enquiry|email thread)|(?:short )?follow-?\s?up on|welcome back|"
    r"you (?:last |recently |previously )?(?:ordered|bought|purchased)|bought from us|ordered (?:from|with) us|since your (?:last|previous) (?:order|purchase)|"
    r"returning customer|as a (?:valued |returning |previous |past )?customer|valued customer|previous customer|"
    r"you (?:previously|recently) (?:dealt|traded|worked) with|last (?:ordered|purchased))\b", re.I)
RELATIONSHIP_WORDS = re.compile(
    r"\b(thanks? (?:you )?for (?:buying|ordering|purchasing|choosing|your|being|working|doing|shopping|trusting|the)|"
    r"(?:working|dealing|trading|doing business|business) with (?:you|us)|(?:from|with|for|by) us (?:before|previously|in the past|last)|"
    r"(?:bought|ordered|purchased|supplied|sold|delivered|shipped)[a-z ]{0,25}(?:from|by|to) (?:us|you)|"
    r"last (?:year|month|week|time|quarter|season|order)|good (?:to|working)|again|once more|as usual|as always|back with|regular customer|"
    r"existing (?:customer|client|account|relationship)|(?:our|your) (?:account|relationship|history|partnership|previous|past)|"
    r"(?:previous|past|earlier|prior) (?:order|orders|purchase|purchases|deal|deals|business|supply|supplies|account)|since (?:you|we|last|then)|"
    r"keep(?:ing)? (?:in touch|you supplied|supplying)|(?:long|while|time) (?:since|ago)|used to (?:buy|order|supply)|repeat|returning|loyal|loyalty|valued|previously|formerly|helped|helping you|enjoyed|appreciate|appreciated|remember|reconnect|catch up|follow(?:ing)? up|before|earlier|ago|already|continu[a-z]*|ongoing|renew[a-z]*|welcome back|returned|last|past|history|historic[a-z]*|together|(?:we|i|you|they|team|us)(?:'ve|’ve| have| had| were| was| did| got| made| sent| gave| sold| bought| took| saw| met| spoke| talked| wrote| called| emailed| ran| built| fitted| supplied)|(?:we|i|you|they|team|us|our)(?: [a-z]+)? [a-z]{3,}ed|(?:was|were|been) [a-z]{3,}ed|(?:provided|assisted|supported|serviced|supplied|sold|gave|offered|quoted|advised|equipped|worked|collaborated|partnered) |(?:to|with|for) you (?:in|on|last|before|previously)|completed|delivered|fulfilled|handled|processed|invoiced|serviced|installed|dispatched|refunded|resolved|your (?:delivery|deliveries|invoice|invoices|purchase|purchases|shipment|shipments|ticket|warranty|refund|payment|payments)|(?:in|during|back in|since|from|of) (?:19|20)\d\d|(?:in|during|back in|since|from|of) (?:january|february|march|april|may|june|july|august|september|october|november|december)|(?:last|this|that) (?:christmas|summer|winter|spring|autumn|fall|january|february|march|april|may|june|july|august|september|october|november|december))\b", re.I)
# Any past-tense wording at all is a past-dealing claim unless the relationship is proven: regexes over specific phrases keep missing paraphrases, so the general form is refused.
PAST_TENSE = re.compile(r"\b(?!(?:" + "|".join(["limited", "unlimited", "required", "based", "designed", "related", "listed", "priced", "sealed", "boxed", "certified", "qualified", "branded",
                                                  "licensed", "refurbished", "packed", "unopened", "needed", "included", "specified", "approved", "rated", "tested", "supported", "guaranteed",
                                                  "stated", "shipped", "dispatched", "delivered"][:19]) + r")\b)[a-z]{3,}ed\b|"
                        r"\b(?:was|were|had|did|made|sent|gave|sold|bought|took|saw|met|spoke|talked|wrote|chose|chosen|ran|built|got|came|went|knew|thought|felt|left|kept|held|paid|told|found|lost|won|"
                        r"arrived|served|helped|pleasure)\b", re.I)
URGENCY_DISCOUNT = re.compile(r"\b(discounts?|\d+\s?% off|(?:big|summer|winter|flash|clearance|on|for|in the) sale|sale (?:price|ends|now)|limited time|today only|while (?:stocks?|supplies) last|hurry|last chance|deadline|expires?|ends (?:today|soon|on))\b", re.I)
# Commercial claims need recorded evidence (offer_evidence).
CLAIM = re.compile(r"(£\s?\d|€\s?\d|\bin stock\b|\bMOQ\b|minimum order|delivery[^.\n]{0,25}included|delivered price|free delivery|\bdelivery included\b)", re.I)
ORG_SUFFIX = re.compile(
    r"\b((?:[A-Z][\w&'’.-]*[ \t]+){0,4}[A-Z][\w&'’.-]*[ \t]+(?:Ltd\.?|Limited|LLC|LLP|PLC|plc|Inc\.?|GmbH|B\.V\.|BV|N\.V\.|S\.A\.|SARL|S\.r\.l\.|AG|Corp\.?|Co\.|Group|Holdings|Technologies|Solutions|Trading))\b")
ORG_SUFFIX_CI = re.compile(
    r"\b((?:[\w&'\u2019.-]+[ \t]+){1,4}(?:ltd\.?|limited|llc|llp|plc|inc\.?|gmbh|b\.v\.|bv|n\.v\.|s\.a\.|sarl|s\.r\.l\.|ag|corp\.?|holdings|group))\b", re.I)
LEGAL = {"ltd", "limited", "plc", "llp", "inc", "llc", "gmbh", "bv", "nv", "sa", "ag", "corp", "co", "sarl", "srl"}
LEAD_WORDS = {"hello", "hi", "dear", "hey", "thanks", "thank", "you", "from", "at", "to", "for", "with", "and", "the", "our", "your", "of", "by", "regards", "kind", "best"}
URL = re.compile(r"(?:https?://|(?<![\w:/.])//)([^/\s\"'<>)]+)([^\s\"'<>)]*)", re.I)
EMAIL = re.compile(r"[A-Z0-9._%+-]+@([A-Z0-9.-]+\.[A-Z]{2,})", re.I)
VALID_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
REQUIRED = ("mode", "recipient_email", "recipient_company", "subject", "body", "from_address", "reply_to", "sender_name", "relationship_business",
            "evidence_system", "context_summary", "lawful_basis")
_ZW = re.compile("[\u200b-\u200f\u2060\ufeff\u00ad]")

ALLOWED_PHONE_NATIONAL = "2046467221"   # +44 (0) 20 4646 7221, the only number a customer-visible text may carry (R23 FINAL)
PHONE_CANDIDATE = re.compile(r"(\+|00)?\d(?:[\W\d_]|(?<=[\W\d_])(?:ext|extn|x|tel|ph|phone|mob|mobile|option|opt)(?=[\W\d_])){5,}\d", re.I)   # no boundary: digits glued to a letter ("x01234567890", a path or an id) still count
# Mid-sentence capitalised words that need no approval: the company's own identification block, calendar words, short acronyms (Codex P1: a name outside the
# deny list must not pass). Anything else must be the recipient's company or name, a listed brand, or declared per message in allowed_terms.
OWN_VAT = "NL869541894B01"
OWN_BLOCK_TOKENS = {"envision", "connect", "b", "v", "campus", "seven", "cities", "lange", "kleiweg", "rijswijk", "netherlands", "kvk", "vat", "nl", "whatsapp",
                    "stop", "uk", "gbp", "eur", "moq", "ex", "trade", "desk", "sales", "team", "united", "kingdom", "nl869541894b01"}
CALENDAR = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march", "april", "may", "june", "july",
            "august", "september", "october", "november", "december"}
GREETING = {"hello", "hi", "dear", "hey", "thanks", "thank", "regards", "kind", "best"}
WORD = re.compile(r"[A-Z][A-Za-z0-9&'\u2019-]*")

# Plain English words that may start a sentence or appear capitalised in a business email (Codex: sentence-initial and greeting positions are not exempt; a name
# not in this list, the recipient's own words, a listed brand or allowed_terms is refused wherever it stands).
COMMON_WORDS = set("""a about above after again all also an and any are as at be because been before best but by can could dear did do does each email enquiry
for from get give go good great had has have hello help hey hi how i if in into is it its just kind know last like list look made make many may me more most my need
new no not now of on one only or order orders other our out over please price prices quantities quantity quote quotes reply regards request see send sent so some stock
such supply thank thanks that the their them then there these they this to today under until up us use very want was we welcome well were what when where which while
who will with within would yes you your yours days day week weeks month months year years units unit item items product products range ranges brand brands trade
business businesses customer customers buyer buyers supplier suppliers team company companies delivery delivered shipping minimum available availability details
detail information contact call phone whatsapp website page link visit below attached attachment enclosed offer offers monitor monitors monitors printer printers
laptop laptops accessories cables cable storage memory drive drives display displays screen screens keyboard keyboards mouse network networking server servers
hardware software reseller resellers wholesale distributor distributors catalogue catalog lines line models model parts part spare spares consumables toner
introduction introduce introducing cartridge cartridges ink paper supplies supplies office equipment technology technologies solutions IT""".lower().split())
DOC_WORDS = set("""catalog catalogue price pricelist list quote quotation datasheet specs spec sheet offer brochure terms conditions invoice order pdf xlsx xls csv docx
doc txt png jpg jpeg zip""".split())


def _clean(s: Any) -> str:
    t = str(s or "")
    for _ in range(3):
        u = unquote(html.unescape(t))
        if u == t:
            break
        t = u
    return re.sub(r"\s+", " ", _ZW.sub("", unicodedata.normalize("NFKC", t))).strip()


def _clean_nl(s: Any) -> str:
    """Like _clean but keeps line breaks (sentence starts matter for the proper-name check)."""
    t = str(s or "")
    for _ in range(3):
        u = unquote(html.unescape(t))
        if u == t:
            break
        t = u
    return _ZW.sub("", unicodedata.normalize("NFKC", t))


def _national(digits: str) -> str:
    n = digits[2:] if digits.startswith("00") else digits
    n = n[2:] if n.startswith("44") else n
    return n[1:] if n.startswith("0") else n


def _phone_failures(text: str) -> list[str]:
    """R23 FINAL: the only phone number a customer-visible text may carry is +44 (0) 20 4646 7221 (any spacing, +44 / 0044 / 0 prefix, brackets, tel: or
    wa.me). Any other number-like run is refused, so is the automation-only number in any form (also run together)."""
    out: list[str] = []
    iso = lambda x: re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", re.sub(r"\(0\)", "", x))   # noqa: E731  an ISO date is not a phone number
    # twice: with HTML tags removed (digits split by a tag render continuous) and as written (a number inside an attribute such as href="...441234567890")
    text = text.replace(OWN_VAT, " ")   # the company's own VAT number is the one long alphanumeric id the identification block carries
    attrs = [a or b or c for a, b, c in re.findall(r'=\s*"([^"]*)"|=\s*\'([^\']*)\'|=\s*([^\s>"\']+)', text)]   # attribute values, e.g. href="https://envision-connect.com/call/441234567890"
    flats = [iso(re.sub(r"<[^>]*>", "", text))] + [iso(a) for a in attrs]
    seen_runs: set = set()
    for m in (mm for fl in flats for mm in PHONE_CANDIDATE.finditer(fl)):
        if m.group(0) in seen_runs:
            continue
        seen_runs.add(m.group(0))
        d = re.sub(r"\D", "", m.group(0))
        explicit = bool(m.group(1))
        if len(d) < 9 and not (explicit and len(d) >= 7):
            continue   # a short number (KvK, price, date) is not a phone number
        if _national(d) != ALLOWED_PHONE_NATIONAL:
            out.append("phone number not allowed (only +44 (0) 20 4646 7221): " + m.group(0).strip())
    for m in re.finditer(r"(?:tel:|wa\.me/)\s*\+?([0-9][0-9 ()\-]*)", text, re.I):
        if _national(re.sub(r"\D", "", m.group(1))) != ALLOWED_PHONE_NATIONAL:
            out.append("tel/wa.me number not allowed: " + m.group(0).strip())
    if AUTOMATION_NUMBER_DIGITS in re.sub(r"\D", "", text):
        out.append("the automation-only phone number must not appear in a customer-visible text")
    return list(dict.fromkeys(out))


def _approved_vocabulary(msg: dict) -> set:
    ok = set(OWN_BLOCK_TOKENS) | CALENDAR | GREETING | COMMON_WORDS | VOCAB
    for src in ([msg.get("recipient_company"), msg.get("recipient_name")] + list(msg.get("allowed_brands") or []) + list(msg.get("allowed_terms") or [])):
        ok |= {t.lower() for t in re.findall(r"[A-Za-z0-9&'\u2019-]+", _clean(src))}
    ok |= {t for t in re.split(r"[^a-z0-9]+", _clean(msg.get("recipient_email")).lower().split("@")[0]) if t}
    return ok


def _known(lw: str, ok: set) -> bool:
    """lw or its plain inflection (plural, -ed, -ing, -ly, -er, -ion, 'd/'ll/'re) is in the vocabulary; a name has no vocabulary root."""
    if lw in ok:
        return True
    for suf in ("s", "es", "ed", "d", "ing", "ly", "er", "ers", "ion", "ions", "ment", "ments", "able", "ness", "ies"):
        if lw.endswith(suf) and len(lw) - len(suf) >= 3:
            base = lw[: -len(suf)]
            if base in ok or base + "e" in ok or (suf == "ies" and base + "y" in ok) or (len(base) > 3 and base[-1] == base[-2] and base[:-1] in ok):
                return True
    return False


WORD_ANY = re.compile(r"[A-Za-z][A-Za-z'\u2019]*")


ATTR_URL = re.compile(r"""\b(?:href|src|action|formaction|poster|background|srcset|data|cite|longdesc|usemap|codebase|manifest|ping)\s*=\s*(?:"\s*([^"]*)"|'\s*([^']*)'|([^\s>"']+))""", re.I)
BAD_SCHEME = re.compile(r"\b(?:javascript|vbscript|data|ftp|sftp|file|sms|callto|skype|intent|blob|ws|wss)\s*:(?=[^\s])", re.I)


def _link_form_failures(msg: dict, text: str) -> list[str]:
    """A link must be an absolute http(s) URL: relative paths, scheme-relative (//host), and unsupported schemes (javascript:, data:, ftp:, file:, sms:, ...) are refused
    (they would bypass the host and word checks)."""
    out: list[str] = []
    for l in msg.get("links") or []:
        l = _clean(l).strip()
        if not re.match(r"https?://[^/\s]", l, re.I):
            out.append(f"link is not an absolute http(s) URL: {l[:40]}")
    for a, b, c in ATTR_URL.findall(text):
        v = (a or b or c).strip()
        if v and not re.match(r"(https?://|//|mailto:|tel:)", v, re.I):
            out.append(f"markup link is not an absolute http(s) URL: {v[:40]}")
    if BAD_SCHEME.search(text):
        out.append("unsupported link scheme")
    return list(dict.fromkeys(out))


def _tags_to_visible(text: str) -> str:
    """HTML tags become their attribute values (alt, title, aria-label, ...): customer-visible or screen-reader text must pass the same name check; tag and attribute
    names themselves are markup, not prose."""
    def one(m: "re.Match") -> str:
        vals = [a or b or c for a, b, c in re.findall(r"=\s*\"([^\"]*)\"|=\s*'([^']*)'|=\s*([^\s>\"']+)", m.group(0))]
        return " " + " ".join(vals) + " "
    return re.sub(r"<[^>]*>", one, text)


def _unapproved_names(msg: dict) -> list[str]:
    """Closed world (Codex rounds 3-4): EVERY alphabetic word of the customer-visible text, in any case and any position, must be plain vocabulary (email_vocab),
    the company's own block, a calendar word, a short upper-case acronym, or a word of the recipient company / name / address local part / listed brands /
    allowed_terms. URLs, addresses and HTML tags are removed first (links and domains have their own rules). Anything else is refused."""
    ok = _approved_vocabulary(msg)
    bad: list[str] = []
    for key in ("subject", "body", "signature", "footer", "sender_name"):
        raw = _tags_to_visible(_clean_nl(msg.get(key)))
        raw = EMAIL.sub(" ", URL.sub(" ", raw))
        for m in WORD_ANY.finditer(raw):
            w = m.group(0).strip("'\u2019")
            lw = w.lower().replace("\u2019", "'")
            if not w or _known(lw, ok) or len(w) < 2 or (w.isupper() and len(w) <= 4) or lw.endswith("'s") and lw[:-2] in ok:
                continue
            bad.append(w)
    return list(dict.fromkeys(bad))


URL_WORDS = {"utm", "source", "medium", "campaign", "term", "content", "ec", "followup", "email", "account", "trade", "enquiry", "quote", "contact", "product",
             "products", "category", "shop", "delivery", "returns", "terms", "about", "faq", "help", "track", "tracking", "page", "wp", "www", "html", "php", "cpc", "google"}


def _unapproved_host_and_address_words(msg: dict) -> list[str]:
    """Words in the subdomain labels of own/recipient hosts and in the local part of every e-mail address: a business name there is still a business name
    (northwind.envision-connect.com, northwind@envision-connect.com). The registered domain itself is checked by the link and address rules."""
    ok = _approved_vocabulary(msg) | URL_WORDS | {"info", "hello", "sales", "trade", "support", "orders", "enquiries", "admin", "www", "shop", "mail"}
    recip = (_clean(msg.get("recipient_email")).lower().split("@")[-1]) if "@" in _clean(msg.get("recipient_email")) else ""
    ok |= {t for t in re.split(r"[^a-z0-9]+", recip) if t}
    bad: list[str] = []
    fields = [msg.get(k) for k in ("subject", "body", "signature", "footer", "from_address", "reply_to")] + list(msg.get("links") or [])
    for raw in fields:
        text = _tags_to_visible(_clean_nl(raw))
        for host, _p in URL.findall(text):
            host = re.sub(r":\d{1,5}$", "", host.lower().rstrip(".,;:!?"))
            for dom in (OWN_DOMAIN, recip):
                if dom and (host == dom or host.endswith("." + dom)):
                    host = host[: -len(dom)].rstrip(".")
                    break
            else:
                continue   # another host is refused by the link rule
            for w in re.findall(r"[a-z]{2,}", host):
                if not _known(w, ok):
                    bad.append(w)
        for local, dom in re.findall(r"([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})", text):
            if not (dom.lower() == OWN_DOMAIN or dom.lower().endswith("." + OWN_DOMAIN) or (recip and dom.lower() == recip)):
                continue   # another domain is refused by the address rule
            for w in re.findall(r"[A-Za-z]{2,}", local):
                if not _known(w.lower(), ok):
                    bad.append(w)
    return list(dict.fromkeys(bad))


def _unapproved_url_words(msg: dict) -> list[str]:
    """Words in the path and query of every URL in the message (a business name in an allowed-domain path is still a business name). Codes after '=' are values, not
    prose, so only keys and path words are checked; path words must be plain vocabulary or URL words."""
    ok = _approved_vocabulary(msg) | URL_WORDS
    bad: list[str] = []
    fields = [msg.get(k) for k in ("subject", "body", "signature", "footer")] + list(msg.get("links") or [])
    for raw in fields:
        for _host, path in URL.findall(_clean_nl(raw)):
            path_only, _, query = path.partition("?")
            words = re.findall(r"[A-Za-z]{2,}", path_only) + re.findall(r"[A-Za-z]{2,}", re.sub(r"=[^&#]*", "", query))
            words += re.findall(r"[A-Za-z]{2,}", " ".join(v for v in re.findall(r"=([^&#]*)", query) if v and not v.isdigit()).replace("_", " ").replace("-", " "))
            for w in words:
                if not _known(w.lower(), ok):
                    bad.append(w)
    return list(dict.fromkeys(bad))


def _unapproved_utm_words(msg: dict) -> list[str]:
    """Keys and values of the utm dict are tracking text that reaches the recipient inside links: their words must be plain vocabulary or URL words too."""
    ok = _approved_vocabulary(msg) | URL_WORDS
    utm = msg.get("utm") or {}
    bad: list[str] = []
    for k, v in (utm.items() if isinstance(utm, dict) else []):
        for w in re.findall(r"[A-Za-z]{2,}", f"{k} {v}"):
            if not _known(w.lower(), ok):
                bad.append(w)
    return list(dict.fromkeys(bad))


def _unapproved_file_words(msg: dict) -> list[str]:
    """Words in attachment file names (case-insensitive) that are not approved vocabulary, document words, dates or numbers."""
    ok = _approved_vocabulary(msg) | DOC_WORDS
    bad: list[str] = []
    for a in list(msg.get("attachments") or []) + list(msg.get("file_names") or []):
        for w in re.findall(r"[A-Za-z]{3,}", _clean(a)):
            if w.lower() not in ok:
                bad.append(w)
    return list(dict.fromkeys(bad))


def _squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _canon(name: str) -> str:
    toks = re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\([^)]*\)", " ", name.lower())).split()
    return " ".join(t for t in toks if t not in LEGAL)


def _text(msg: dict) -> str:
    parts = [msg.get(k) for k in ("subject", "body", "signature", "footer", "sender_name", "from_address", "reply_to")]
    parts += list(msg.get("attachments") or []) + list(msg.get("file_names") or []) + list(msg.get("links") or [])
    utm = msg.get("utm") or {}
    parts += [f"{k}={v}" for k, v in (utm.items() if isinstance(utm, dict) else [])]
    return "\n".join(_clean(p) for p in parts if p)


def _offer_failures(msg: dict, text: str, now: Optional[datetime]) -> list[str]:
    """Structured offer {"price": "287.93", "moq": 6, "read_utc": "2026-12-02T15:00:00Z"}: every GBP amount and every minimum order in the
    text must match it, ex VAT must be stated, the read must be fresh (<= 24 h) and the evidence string must carry the figures."""
    out: list[str] = []
    o = msg.get("offer")
    if not isinstance(o, dict) or not all(k in o for k in ("price", "moq", "read_utc")):
        return ["commercial claim without a structured offer (price, moq, read_utc)"]
    try:
        price = float(str(o["price"]).replace(",", ""))
        for amt in re.findall(r"£\s?([0-9][0-9,]*(?:\.[0-9]+)?)", text):
            if abs(float(amt.replace(",", "")) - price) > 0.005:
                out.append(f"amount £{amt} does not match the offer price {o['price']}")
        for n in re.findall(r"minimum order(?: quantity)?(?: of)? (\d+)", text, re.I):
            if int(n) != int(o["moq"]):
                out.append(f"minimum order {n} does not match the offer MOQ {o['moq']}")
        if "£" in text and not re.search(r"ex\.? VAT|excl(?:uding|\.)? VAT", text, re.I):
            out.append("price shown without 'ex VAT'")
        ev = _clean(msg.get("offer_evidence"))
        if f"{price:.2f}" not in ev or str(int(o["moq"])) not in ev:
            out.append("offer_evidence does not carry the price and MOQ")
        read = datetime.strptime(str(o["read_utc"]), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        age = ((now or datetime.now(timezone.utc)) - read).total_seconds() / 3600
        if age > 24 or age < -1:
            out.append(f"offer read is not fresh ({age:.1f} h old)")
    except Exception as exc:
        out.append(f"offer check error: {type(exc).__name__}")
    return out


LIST_FIELDS = ("allowed_brands", "allowed_terms", "allowed_attachments", "attachments", "file_names", "links", "allowed_link_hosts")
STRING_FIELDS = ("mode", "recipient_email", "recipient_company", "recipient_name", "subject", "body", "signature", "footer", "from_address", "reply_to", "sender_name",
                 "relationship_business", "evidence_system", "evidence_record_ids", "context_summary", "lawful_basis", "subscriber_type", "offer_evidence", "hold")


def _schema_failures(msg: Any) -> list[str]:
    """Exact field types before any check: a string where a list is expected (or a dict of links) would be silently skipped or half-iterated (Codex round 7 P1)."""
    if not isinstance(msg, dict):
        return ["message is not an object"]
    out: list[str] = []
    for k in LIST_FIELDS:
        v = msg.get(k)
        if v is not None and not (isinstance(v, list) and all(isinstance(x, str) for x in v)):
            out.append(f"field {k} must be a list of strings")
    for k in STRING_FIELDS:
        v = msg.get(k)
        if v is not None and not isinstance(v, str):
            if k == "evidence_record_ids" and isinstance(v, (list, tuple)) and all(isinstance(x, str) for x in v):
                continue
            out.append(f"field {k} must be a string")
    u = msg.get("utm")
    if u is not None and not (isinstance(u, dict) and all(isinstance(a, str) and isinstance(b, str) for a, b in u.items())):
        out.append("field utm must be an object of string keys and string values")
    o = msg.get("offer")
    if o is not None and not isinstance(o, dict):
        out.append("field offer must be an object")
    return out


def check_email(msg: dict, resolver: Optional[Callable[[dict], bool]] = None, extra_other_business_names: tuple = (), now: Optional[datetime] = None) -> dict:
    """Return {"ok": bool, "failures": [...]}. ok only when every check passes; any exception is a failure."""
    f: list[str] = []
    bad_schema = _schema_failures(msg)
    if bad_schema:
        return {"ok": False, "failures": bad_schema}
    try:
        for k in REQUIRED:
            if not _clean(msg.get(k)):
                f.append(f"empty required field: {k}")
        text = _text(msg)
        sq = _squash(text)
        mode = _clean(msg.get("mode"))
        rel = _clean(msg.get("relationship_business"))
        recip_email = _clean(msg.get("recipient_email")).lower()
        recip_domain = recip_email.split("@")[-1] if VALID_EMAIL.match(recip_email) else ""
        if not recip_domain:
            f.append("recipient_email is not a valid address")
        if mode not in ("one_to_one", "campaign"):
            f.append("mode must be one_to_one or campaign")
        if _clean(msg.get("hold")):
            f.append("unresolved hold")

        # 1. no other business anywhere (subject, body, signature, footer, links, tracking values, file names, sender name)
        for name in tuple(OTHER_BUSINESS_NAMES) + tuple(extra_other_business_names):
            if _squash(name) and _squash(name) in sq:
                f.append(f"other business name present: {name}")
        # 2. continuity / sister-business wording is refused whatever the evidence
        if CONTINUITY.search(text):
            f.append("continuity or other-business wording: " + CONTINUITY.search(text).group(0).lower())
        # 3. organisation names: exactly Envision Connect, the recipient's company or a listed product brand
        brands = {_canon(b) for b in (msg.get("allowed_brands") or [])} - {""}
        allowed = {_canon(REPRESENTED)} | {_canon(msg.get("recipient_company") or "")} | brands
        allowed.discard("")
        for m in ORG_SUFFIX.finditer(text):
            toks = m.group(1).split()
            while toks and toks[0].lower().strip(".,;:!?") in LEAD_WORDS:
                toks.pop(0)
            c = _canon(" ".join(toks))
            # exact, or the leading/trailing words of an allowed name (the pattern stops at lower-case words such as "of" and at non-suffix words)
            if c not in allowed and not any(x.endswith(" " + c) or x.startswith(c + " ") for x in allowed) and not any(c.startswith(b + " ") for b in brands):
                f.append(f"organisation name not allowed: {m.group(1)}")
        # 3b. lower-case / ALL-CAPS organisation names with a legal form ("northwind holdings", "NORTHWIND LTD"): same exact allow-list comparison
        for m in ORG_SUFFIX_CI.finditer(text):
            toks = m.group(1).split()
            cut = max((i for i, t in enumerate(toks[:-1]) if t.lower().strip(".,;:!?") in (LEAD_WORDS | COMMON_WORDS | {"to", "at", "from"})), default=-1)
            toks = toks[cut + 1:]   # the name is the run of words after the last ordinary word ("... to Acme Limited" -> "Acme Limited")
            if len(toks) < 2:
                continue
            c = _canon(" ".join(toks))
            if c and c not in allowed and not any(x.endswith(" " + c) or x.startswith(c + " ") for x in allowed) and not any(c.startswith(b + " ") for b in brands):
                f.append(f"organisation name not allowed: {m.group(1)}")
        # 4. links: own domain (and subdomains), the pinned WhatsApp number, or an exact per-message host
        f.extend(_link_form_failures(msg, text))
        extra_hosts = {_clean(h).lower() for h in (msg.get("allowed_link_hosts") or [])}
        for host, path in URL.findall(text):
            host = re.sub(r":\d{1,5}$", "", host.lower().rstrip(".,;:!?"))   # an explicit port is not part of the host
            path = path.rstrip(".,;:!?")
            own = host == OWN_DOMAIN or host.endswith("." + OWN_DOMAIN)
            if host == "wa.me":
                if path.strip("/") != WHATSAPP_PATH:
                    f.append(f"WhatsApp link is not the Envision Connect number: {host}{path}")
            elif not (own or (host in extra_hosts and recip_domain and (host == recip_domain or host.endswith("." + recip_domain)))):
                f.append(f"link host not allowed: {host}")   # allowed_link_hosts only ever admits the recipient's own domain (Codex round 6)
        for d in EMAIL.findall(text):
            d = d.lower().rstrip(".")
            if not (d == OWN_DOMAIN or d.endswith("." + OWN_DOMAIN) or (recip_domain and d == recip_domain)):
                f.append(f"e-mail domain not allowed: {d}")
        # 4b. R23 FINAL (founder, 2 Dec 2026): the number kept for automation workflows is never displayed in any form (spaces, dashes, 0 or 44 prefix, wa.me)
        f.extend(_phone_failures(text))
        # 4c. any capitalised name that is not the recipient, a listed brand, the company's own block or declared in allowed_terms (the deny list is a floor, not the rule)
        for w in _unapproved_names(msg):
            f.append(f"unrecognised name not approved for this message: {w}")
        for w in _unapproved_host_and_address_words(msg):
            f.append(f"host label or address local part carries an unapproved word: {w}")
        for w in _unapproved_utm_words(msg):
            f.append(f"utm value carries an unapproved word: {w}")
        for w in _unapproved_url_words(msg):
            f.append(f"link path or query carries an unapproved word: {w}")
        # 4d. attachments: only file names declared in allowed_attachments (a file name can carry another business's name)
        for w in _unapproved_file_words(msg):
            f.append(f"attachment file name carries an unapproved word: {w}")
        allowed_files = {_clean(a).lower() for a in (msg.get("allowed_attachments") or [])}
        for a in list(msg.get("attachments") or []) + list(msg.get("file_names") or []):
            if _clean(a).lower() not in allowed_files:
                f.append(f"attachment not declared in allowed_attachments: {_clean(a)}")
        # 5. sender identity: the shared sales mailbox only, no named staff member; campaigns go from trade@ (From and Reply-To), personal one-to-ones from sales@
        frm, rto = _clean(msg.get("from_address")).lower(), _clean(msg.get("reply_to")).lower()
        want_from = TRADE if mode == "campaign" else SALES
        want_name = CAMPAIGN_SENDER_NAME if mode == "campaign" else SENDER_NAME
        if frm != want_from:
            f.append(f"{mode} from_address must be {want_from}")
        if rto != want_from:
            f.append(f"{mode} reply_to must be {want_from}")
        if _clean(msg.get("sender_name")) != want_name:
            f.append(f"sender_name must be {want_name}")
        # 6. relationship: exact value; a past-dealing statement needs the resolver to prove it against the CRM
        views = (text, html.unescape(re.sub(r"<[^>]*>", "", text)), html.unescape(re.sub(r"<[^>]*>", " ", text)), _tags_to_visible(text))
        mentions_past = any(PAST_DEALING.search(v) or RELATIONSHIP_WORDS.search(v) or PAST_TENSE.search(re.sub(r"<[^>]*>", " ", v)) for v in views)
        if rel not in (PROVEN, "none"):
            f.append("relationship_business must be exactly 'Envision Connect (proven)' or 'none'")
        if rel == "none":
            if _clean(msg.get("evidence_system")) != "none":
                f.append("evidence_system must be 'none' when there is no relationship")
            if mentions_past:
                f.append("past-dealing wording but no relationship recorded")
        if rel == PROVEN:
            if _clean(msg.get("evidence_system")) not in EVIDENCE_SYSTEMS:
                f.append("evidence_system is not the Envision Connect CRM")
            if not _clean(msg.get("evidence_record_ids")):
                f.append("proven relationship without record ids")
            if resolver is None or resolver(msg) is not True:   # strictly True: "unknown", 1 or a non-empty object is not proof
                f.append("relationship not proven by the Envision Connect CRM resolver")
        if mentions_past and rel == PROVEN and not _clean(msg.get("context_summary")):
            f.append("past-dealing wording with empty context summary")
        # 7. marketing gate (both modes): identification, opt-out, a confirmed corporate subscriber, work-domain address
        body_c = _clean(msg.get("body"))
        if "reply stop" not in text.lower():
            f.append("no opt-out line (reply STOP)")
        if "Envision Connect" not in body_c:
            f.append("body does not identify Envision Connect")
        if mode == "campaign" and not ("KvK" in body_c and "VAT" in body_c):
            f.append("campaign body lacks the company identification block (KvK, VAT)")
        if _clean(msg.get("subscriber_type")) != "corporate":
            f.append("recipient is not confirmed as a corporate subscriber")
        if recip_domain in FREE_MAIL:
            f.append("recipient uses a free-mail address")
        # 8. claims: no discounts or deadlines; price, stock, MOQ and delivery claims need recorded evidence
        if URGENCY_DISCOUNT.search(text):
            f.append("discount or urgency wording: " + URGENCY_DISCOUNT.search(text).group(0).lower())
        if CLAIM.search(text):
            if not _clean(msg.get("offer_evidence")):
                f.append("commercial claim without offer_evidence: " + CLAIM.search(text).group(0).lower())
            f.extend(_offer_failures(msg, text, now))
    except Exception as exc:  # fail closed
        f.append(f"checker error: {type(exc).__name__}")
    return {"ok": not f, "failures": f}


def check_batch(msgs: list[dict], resolver: Optional[Callable[[dict], bool]] = None, extra_other_business_names: tuple = (), now: Optional[datetime] = None) -> dict:
    """All messages must pass; an empty batch fails (a skipped check must never read as a pass)."""
    if not msgs:
        return {"ok": False, "failures": ["empty batch"], "results": []}
    results = [check_email(m, resolver, extra_other_business_names, now) for m in msgs]
    failures = [f"message {i}: {x}" for i, r in enumerate(results) for x in r["failures"]]
    return {"ok": all(r["ok"] for r in results), "failures": failures, "results": results}
