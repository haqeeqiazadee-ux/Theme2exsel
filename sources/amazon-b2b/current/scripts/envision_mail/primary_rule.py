"""Primary email rule (founder directive, 2 Dec 2026): one business per email. Fail closed. Runs before suppression and before any
send, including the dry run and the test send. See pc-maintenance/PRIMARY-EMAIL-RULE.md.

An email speaks only as the business it is sent for. The checker is a NET, not a proof: it refuses when any organisation-like name,
host or past-dealing phrase is not on an allowlist, and a second reviewer (Codex) still reads every template and a sample of every batch.

Allowed organisation names in the subject, body, signature, footer, link hosts, UTM values and sender name:
  the represented business, the recipient's own company, and the maintained product/manufacturer brand list.
A local never-list (names and domains of the founder's other businesses; built on this PC, never committed) is a negative control.
"""
from __future__ import annotations

import csv
import re
from contextlib import closing
from email.message import EmailMessage
from email.utils import getaddresses
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import config, db

BUSINESSES = {
    "envision-connect": {
        "names": ["Envision Connect", "Envision Connect Sales", "Envision Connect Trade", "Envision Connect Trade Desk", "Envision Connect B.V.", "Envision Connect BV"],
        "hosts": set(config.SITE_HOSTS),
        "fixed_links": frozenset({"https://wa.me/442046467221"}),  # the business's website number link, part of its fixed signature
        "facts": [config.LEGAL_FOOTER],  # the business's own address and registration line, which is not "another organisation"
        # Systems whose records are this business's own dealings. Empty by default: the founder/MC names them in
        # <home>/own_systems_<business>.txt, because a quote or order in any other system proves nothing about THIS business.
        "own_systems": frozenset(),
    }
}
NO_RELATIONSHIP = "none"
FOOTER_MARKER = "\n\n--\n"

# Past dealings: allowed only when relationship_business == represented_business and the record is cited (system + id) AND that record is in
# the local evidence index. The phrase list is a deliberately broad net (fail closed: a false positive costs a rewrite, a miss costs a false claim).
PAST_DEALING = re.compile(
    r"\b(again|returning|re-?order|repeat order|previous(?:ly)?|earlier (?:order|quote|purchase)|last (?:order|time|purchase)|recent (?:order|purchase)"
    r"|your (?:order|orders|quote|quotes|account|purchase|purchases|enquiry|enquiries|request|invoice|delivery)|as before|formerly|we(?:'ve| have) changed|new name|rebrand\w*|used to|welcome back"
    r"|been a while|long time|since you (?:last )?(?:bought|ordered|purchased)|(?:bought|ordered|purchased) from us|thank you for your (?:last|recent|previous)"
    r"|(?:last|recent) order with"
    r"|you(?:'ve| have| had)?\s+(?:previously\s+|already\s+)?(?:bought|ordered|purchased|used|requested|dealt|worked|enquired|contacted|asked|been)"
    r"|we(?:'ve| have| had)?\s+(?:previously\s+|already\s+)?(?:supplied|sold|shipped|delivered|worked|dealt|spoken|talked|met|quoted|provided|served|helped|invoiced)"
    r"|(?:supplied|sold|shipped|delivered|quoted|invoiced)\s+(?:you|your)"
    r"|(?:last|previous|prior|earlier|past)\s+(?:year|years|month|months|week|weeks|season|time|times|order|orders|quote|quotes|purchase|invoice|conversation|call|email|enquiry|delivery|supply)"
    r"|(?:working|worked|dealt|dealing|doing business)\s+with\s+(?:you|us)|our\s+(?:previous|earlier|last|past)"
    r"|as\s+(?:discussed|agreed|promised|requested)|when\s+we\s+(?:spoke|met|last)|follow(?:ing)?\s+up\s+(?:on|from)\s+(?:our|your|the)"
    r"|regular customer|existing customer|over the years|since\s+(?:19|20)\d\d|for\s+(?:many|several|\d+)\s+years)\b",
    re.I,
)

_NUMW = (r"(?:\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
         r"|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?|hundred|a\s+few|a\s+couple\s+of|several|many|some)")
_SPAN = _NUMW + r"(?:\s?(?:-|to)\s?" + _NUMW + r")?\s?(?:working\s+|business\s+)?(?:days?|hours?|weeks?)"

# An OFFER is a price, stock, discount or delivery/dispatch promise. Wording like this needs offer_evidence checked within 7 days.
OFFER_CLAIM = re.compile(
    r"[\u00a3\u20ac$]\s?\d|\b\d[\d,.]*\s?(?:gbp|eur|usd|p|pence|pounds?|euros?|dollars?)\b|\b(?:gbp|eur|usd)\s?\d"
    r"|\bper\s+(?:unit|box|case|carton|pack|piece|item|pallet|each)\b|\b(?:only|just|from|starting\s+at|priced\s+at)\s+\d|\bpriced\b|\bprices?\s+(?:is|are|of|from|starts?|was|now|at)\b"
    r"|\bin stock\b|\bstock\s+(?:available|ready|levels?)\b|\bavailable\s+(?:now|today|immediately|from\s+stock)\b|\b(?:units?|boxes|cartons|cases|pallets)\s+(?:available|left|ready|remaining)\b"
    r"|\bon\s+(?:the\s+)?shelf\b|\bon\s+(?:our\s+)?shelves\b|\bon\s+hand\b|\bto\s+hand\b|\bready\s+(?:to\s+(?:go|ship|send|dispatch|despatch|collect)|for\s+(?:dispatch|despatch|collection|delivery|shipping))\b|\b(?:we|i)\s+(?:have|hold|carry|keep)\b[^.\n]{0,60}?\b(?:stock|ready|available|spare|left|to\s+hand|on\s+hand|on\s+the\s+shelf)\b|\b(?:we|i)\s+(?:stock|hold\s+stock)\b|\bstocked\b|\b(?:available|ready)\s+to\s+(?:ship|dispatch|despatch|send)\b|\bin\s+(?:our|the)\s+warehouse\b|\bin\s+hand\b|\bin-stock\b|\bstock\s+on\b|\bwarehouse\s+stock\b"
    r"|\bavailab\w*|\bimmediate\w*|\b(?:plenty|lots|loads|ample|sufficient|enough|abundan\w*)\b|\b(?:large|good|big|bulk|healthy|limited|small)\s+(?:quantit\w+|volumes?|amounts?|numbers?)\b|\bfor\s+(?:immediate\s+)?(?:collection|purchase|sale)\b|\bin\s+(?:our\s+)?(?:possession|inventory)\b|\binventory\b|\bsold\s+out\b|\bout\s+of\s+stock\b|\bback\s+in\s+stock\b|\brestock\w*|\bre-stock\w*|\bover\s?stock\w*|\bsurplus\b|\bleftover\b|\b(?:few|many|several|dozens?|hundreds?|thousands?)\s+(?:units?|boxes|cartons|cases|pallets|pieces|cartridges|items|left)\b"
    r"|\b(?:we|i)\s+(?:[a-z'-]+\s+){0,3}?(?:have|hold|carry|keep|got|has)\s+(?:[a-z'-]+\s+){0,3}?(?:\d[\d,]*|" + _NUMW + r")\b|\b(?:\d[\d,]*|" + _NUMW + r")\s+(?:[A-Za-z0-9'-]+\s+){0,4}?(?:x\s+)?(?:units?|boxes|cartons|cases|pallets|pieces|cartridges|items|toners?|drums?|packs?|switches|routers?|laptops?|monitors?|printers?|cables?|adapters?|chargers?|disks?|drives?|ssds?|servers?)\b"
    r"|\bdiscount\w*|\b(?:special |limited )?offers?\b|\d\s?%|\bfree\s+(?:delivery|shipping|postage)\b"
    r"|\bpercent(?:age)?\b|\bper\s?cent\b|\b(?:sav(?:e|es|ed|ing|ings)|cheaper|cheapest|reduc(?:ed|tion|tions)|rebates?|bargains?|deals?|on\s+sale|sale\s+(?:price|offer)|markdowns?|bundle\s+price|price\s+(?:break|drop|cut|match|list))\b"
    r"|\b(?:prices?|pricing|priced|costs?|costing|costly|pounds?|quid|pence|pennies|euros?|dollars?|bucks|fiver|tenner|pay|pays|paying|paid|payment|charges?|charged|fees?|free|gratis|complimentary"
    r"|half|usual|rrp|afford\w*|cheap\w*|inexpensive|worth|bonus|bogof|waiv\w*|no\s+extra|extra\s+cost|(?:buy|get)\s+(?:one|two|1|2)|(?:one|two|three)\s+(?:free|for)|multi-?buy|clearance|promo\w*|coupon|voucher)\b"
    r"|\brates?\b|\b" + _NUMW + r"\s+(?:percent|per\s?cent|off)\b|\boff\s+(?:the\s+)?(?:list|retail|rrp|usual|normal)\b|\b(?:competitive|attractive|keen|reasonable|great|good|low|lower)\s+(?:price\w*|rates?|cost\w*)\b"
    r"|\b(?:lowest|best|better|special|bulk|volume)\s+(?:price|prices|pricing|rate|rates)\b|\bmatch\s+(?:any\s+|your\s+|that\s+)?price\b|\b(?:half|double|\w+\s+off)\s+(?:price|rrp|retail)\b|\b(?:money|cost)[- ]sav\w*|\bmargins?\b|\bmark-?ups?\b"
    r"|\b(?:deliver\w*|dispatch\w*|ship(?:s|ped|ping)?|lead\s?time|turnaround|arriv\w*)\b(?:\s+\w+){0,5}?\s+" + _SPAN + r"\b"
    r"|\b" + _SPAN + r"\b(?:\s+\w+){0,3}?\s+(?:delivery|dispatch|shipping|lead\s?time|turnaround)\b"
    r"|\b(?:next|same)[- ]day\b|\bovernight\b|\b(?:delivery|dispatch)\s+(?:time|lead\s?time)s?\s+(?:of|is|are)\b",
    re.I,
)

NEUTRAL = frozenset(
    """a about all alternatively and are as at be before but by call can contact dear do email enquiry for from go have hello hi how i if in is it
    its kind let may new no not now of on one or our please quote quotes regards reply see send so stock stop subject thank thanks that the their there
    these this to today tomorrow tell up we what when where which while who will with would yes you your yours
    monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
    gbp eur usd vat sku moq uk eu nl ddp dhl ean gtin mpn pdf rrp whatsapp tel ram ssd hdd cpu gpu usb pcie ddr atx nvme sata
    tray boxed bulk retail oem server edition pro max plus ultra series kit pack set unit units pcs available price prices delivered delivery lead time
    test trade team sales account customer customers order orders list parts part""".split()
)

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'&.\-]*|\d[\w.\-/]*")
_LEGAL = re.compile(r"\b((?:[A-Z][\w&'.\-]*\s+){1,6}(?:Ltd\.?|Limited|LLC|LLP|PLC|Plc|Inc\.?|Corp\.?|GmbH|B\.?V\.?|N\.?V\.?|S\.?A\.?|S\.?L\.?|SARL|S\.?r\.?l\.?|AG|AB|Co\.))")
_HOST = re.compile(r"(?<![\w@.-])((?:[a-z0-9-]+\.)+[a-z]{2,})(?![\w-])", re.I)
_EMAIL = re.compile(r"[\w.+-]+@((?:[a-z0-9-]+\.)+[a-z]{2,})", re.I)
_URL = re.compile(r"[a-z][a-z0-9+.-]*://[^\s<>\"')\]]+|mailto:[^\s<>\"')\]]+", re.I)
_UTM_OK = re.compile(r"^[a-z0-9_-]{1,100}$")


class GateUnavailable(RuntimeError):
    """A list the gate depends on cannot be read: nothing may be sent."""


def allow_dir() -> Path:
    return Path(__file__).resolve().parent / "allowlists"


def _read_list(path: Path, required: bool) -> list[str]:
    try:
        return [x.strip() for x in path.read_text(encoding="utf-8-sig").splitlines() if x.strip() and not x.lstrip().startswith("#")]
    except OSError:
        if required:
            raise GateUnavailable(f"primary-rule list not readable: {path.name}") from None
        return []


def brands() -> list[str]:
    items = _read_list(allow_dir() / "brands.txt", True)
    if not items:
        raise GateUnavailable("brand allowlist is empty")
    return items + _read_list(config.mail_home() / "extra_brands.txt", False)


def own_systems(business: str) -> set[str]:
    base = set(BUSINESSES[business]["own_systems"])
    return base | {x.lower() for x in _read_list(config.mail_home() / f"own_systems_{business}.txt", False)}


def evidence_index_path(business: str) -> Path:
    return config.mail_home() / f"evidence_index_{business}.csv"


def evidence_index(business: str) -> set[tuple[str, str]]:
    """Local index of record ids that exist in the business's OWN systems (DM CRM orders/deals, website enquiries, store orders), exported
    read-only by whoever owns those systems. A claimed piece of evidence is verified against it, never trusted from the batch column.
    Missing or malformed = the gate refuses drafts that claim a past dealing (fail closed)."""
    if db.backend() == "postgres":
        try:
            with closing(db.connect_postgres(read_only=True)) as con:
                return {(r[0].lower(), r[1].lower()) for r in con.execute("SELECT system,record_id FROM evidence_index WHERE business=?", (business,)).fetchall()}
        except Exception as exc:
            raise GateUnavailable(f"evidence index not readable ({type(exc).__name__})") from None
    path = evidence_index_path(business)
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not {"system", "record_id"} <= set(reader.fieldnames or []):
                raise GateUnavailable(f"{path.name} needs the columns system,record_id")
            return {((r["system"] or "").strip().lower(), (r["record_id"] or "").strip().lower()) for r in reader if (r["system"] or "").strip() and (r["record_id"] or "").strip()}
    except OSError:
        raise GateUnavailable(f"evidence index not readable: {path.name} (run build-evidence-index)") from None


def build_evidence_index(business: str, system: str, record_ids: list[str]) -> dict:
    """Merge record ids of one system into the local evidence index (adds only; nothing is removed)."""
    if db.backend() == "postgres":
        clean = sorted({r.strip().lower() for r in record_ids if r.strip()})
        with closing(db.connect_postgres()) as con:
            added = 0
            for record in clean:
                key = f"{system.strip().lower()}:{record}"
                added += con.execute("INSERT INTO evidence_index(business,key,system,record_id) VALUES(?,?,?,?) ON CONFLICT DO NOTHING", (business, key, system.strip().lower(), record)).rowcount
            con.commit()
            total = con.execute("SELECT COUNT(*) FROM evidence_index WHERE business=?", (business,)).fetchone()[0]
        return {"added": added, "total": total, "path": "postgres:evidence_index"}
    path = evidence_index_path(business)
    try:
        have = evidence_index(business)
    except GateUnavailable:
        have = set()
    new = {(system.strip().lower(), r.strip().lower()) for r in record_ids if r.strip()} - have
    rows = sorted(have | new)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["system", "record_id"])
        writer.writerows(rows)
    return {"added": len(new), "total": len(rows), "path": str(path)}


def never_list_path() -> Path:
    return config.mail_home() / "never_list.txt"


def never_list() -> list[str]:
    """Local only: names and domains of the founder's other businesses. Missing or empty = the gate refuses everything."""
    items = _read_list(never_list_path(), True)
    if not items:
        raise GateUnavailable("never-list is empty: run build-never-list first")
    return items


def build_never_list(names: list[str]) -> dict:
    """Write the never-list (merged with what is there). A name that is, or contains, the represented business is refused: it would
    block every email, and it is not another business."""
    own = [n.lower() for biz in BUSINESSES.values() for n in biz["names"]] + [h for biz in BUSINESSES.values() for h in biz["hosts"]]
    keep, rejected = [], []
    for raw in names:
        item = raw.strip()
        if not item or item.startswith("#"):
            continue
        low = item.lower()
        if any(o in low or low in o for o in own):
            rejected.append(item)
        else:
            keep.append(low)
    path = never_list_path()
    existing = _read_list(path, False)
    merged = sorted(set(existing) | set(keep))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# Names and domains of other businesses; local only, never committed. One per line.\n" + "\n".join(merged) + "\n", encoding="utf-8")
    return {"entries": len(merged), "added": len(set(keep) - set(existing)), "rejected_as_own": rejected, "path": str(path)}


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", text.replace("’", "'"))).strip().lower()  # 'old-co_name' reads as 'old co name'


def _contains_term(haystack: str, term: str) -> bool:
    t = _norm(term)
    return bool(t) and re.search(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])", haystack) is not None


def _text_parts(msg: EmailMessage) -> tuple[str, str, str]:
    """(subject, main body, footer) of a rendered message."""
    part = msg if not msg.is_multipart() else msg.get_body(preferencelist=("plain",))
    body = part.get_content() if part is not None else ""
    main, sep, foot = body.rpartition(FOOTER_MARKER)
    if not sep:
        return str(msg["Subject"] or ""), body, ""
    return str(msg["Subject"] or ""), main, sep + foot


def _phrases(row: dict, biz: dict) -> list[str]:
    # Only the recipient's own company is allowed from the batch. offer_product is NOT trusted (QAFIX 3 Dec 2026): a product or brand may appear
    # only if it is on the maintained brand list (brands.txt, or the local extra_brands.txt), so another business cannot be named through it.
    own = [row.get("company", "") or ""]
    out = list(biz["names"]) + list(biz["facts"]) + brands() + [x for x in own if x.strip()]
    return sorted({_norm(x) for x in out if x.strip()}, key=lambda s: -len(s))


def _unrecognised_names(text: str, allowed: list[str], row: dict) -> list[str]:
    """Capitalised words, and legal-suffix names, left over once every allowed phrase has been taken out of the text."""
    first = _norm(row.get("first_name", "") or "")
    covered = _EMAIL.sub(" ", _URL.sub(" ", text.replace("’", "'")))  # links and addresses are judged by host, not word by word
    for phrase in allowed:  # longest first, so a phrase's own words are not judged one by one
        covered = re.sub(r"(?<![A-Za-z0-9])" + re.escape(phrase).replace(r"\ ", r"[\s\-_]+") + r"(?![A-Za-z0-9])", " ", covered, flags=re.I)
    bad = [m.group(1) for m in _LEGAL.finditer(covered)]
    for m in _WORD.finditer(covered):
        word = m.group(0).strip(".-'&")
        if not word or not word[0].isupper():
            continue
        low = word.lower()
        if low in NEUTRAL or low == first or any(ch.isdigit() for ch in word):
            continue
        bad.append(word)
    seen, out = set(), []
    for item in bad:
        if _norm(item) not in seen:
            seen.add(_norm(item))
            out.append(item)
    return out


def _offer_age_days(value: str):
    """Days since the offer was checked, or None when the value is missing or not an ISO date/time."""
    from datetime import datetime, timezone
    text = (value or "").strip().replace("Z", "+00:00")
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text)
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - when).total_seconds() / 86400.0


def _link_host(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme.lower() == "mailto":
        return url.split(":", 1)[1].split("?")[0].rsplit("@", 1)[-1].lower() if "@" in url else ""
    return (parts.hostname or "").lower()


def _is_r48_introduction(row: dict) -> bool:
    """Only the introduction sender's rows: corporate-subscriber basis, no relationship claimed, and the R48 marker the intro gate sets."""
    return ((row.get("intro_ruling") or "") == "R48" and (row.get("basis") or "") == config.BASIS_CORPORATE
            and (row.get("relationship_business") or "").strip() == NO_RELATIONSHIP)


def check_purpose(row: dict, mailbox: str) -> list[str]:
    """Each identity has one purpose (founder R29 amended): trade@ = introductions, sales@ = one-to-one mail to proven customers.
    A draft that claims a past dealing is customer mail and must come from sales@; an introduction (no dealing claimed) must come from trade@."""
    box = config.MAILBOXES.get(mailbox)
    if box is None:
        return [f"unknown mailbox {mailbox!r}"]
    claims_dealing = (row.get("relationship_business") or "").strip() in BUSINESSES
    if box["purpose"] == "introduction" and claims_dealing:
        return [f"this draft claims a proven past dealing, so it is one-to-one customer mail: write it from the main mailbox ({config.MAILBOXES['main']['address']}), not {box['address']}"]
    if box["purpose"] == "customer" and not claims_dealing and _is_r48_introduction(row):
        return []  # founder ruling R48 (3 Dec 2026): approved introduction emails to eligible UK companies are sent from sales@
    if box["purpose"] == "customer" and not claims_dealing:
        return [f"this draft is an introduction (no proven past dealing): write it from {config.MAILBOXES['trade']['address']}, not {box['address']}"]
    return []


def check_message(row: dict, msg: EmailMessage, campaign: str, mailbox: str = "trade") -> list[str]:
    """Violations of the primary email rule for one rendered message; empty = clean.
    Raises GateUnavailable when a list the gate needs is unreadable (fail closed)."""
    problems: list[str] = []
    rep = (row.get("represented_business") or "").strip()
    rel = (row.get("relationship_business") or "").strip()
    system, record = (row.get("evidence_system") or "").strip(), (row.get("evidence_record_id") or "").strip()
    summary = (row.get("context_summary") or "").strip()
    biz = BUSINESSES.get(rep)
    if biz is None:
        return [f"represented_business {rep!r} is not a known business (known: {', '.join(BUSINESSES)})"]
    # (a) required fields and the relationship
    if rel != NO_RELATIONSHIP and rel not in BUSINESSES:
        problems.append(f"relationship_business {rel!r} must be {NO_RELATIONSHIP!r} or the represented business: history with any other business is never used")
    if rel in BUSINESSES and rel != rep:
        problems.append(f"relationship_business {rel!r} does not match represented_business {rep!r}")
    if len(summary) < 30:
        problems.append("context_summary is missing or too short (the email must be written from the real context)")
    proven = False
    if rel == rep:
        if not (system and record):
            problems.append("relationship_business is set but evidence_system / evidence_record_id are empty")
        elif system.lower() not in own_systems(rep):
            problems.append(f"evidence_system {system!r} is not a recognised record system of {rep} (see own_systems_{rep}.txt)")
        elif (system.lower(), record.lower()) not in evidence_index(rep):
            problems.append(f"evidence record {system!r} {record!r} was not found in the local index of {rep}'s own records (the batch column is not trusted)")
        else:
            proven = True
    # (e) sender, Reply-To and signature are fixed per business; one recipient; nothing else addressed or attached
    addrs = {h: [a.lower() for _, a in getaddresses([str(v) for v in msg.get_all(h, [])])] for h in ("From", "Reply-To", "To", "Cc", "Bcc", "Sender")}
    from_name = str(msg["From"] or "").split("<")[0].strip().strip('"')
    box = config.MAILBOXES.get(mailbox) or {"address": "", "sender_name": "", "reply_to": ""}
    sender = box["address"]
    if not sender or addrs["From"] != [sender] or from_name != box["sender_name"]:
        problems.append("From is not the business's fixed sender")
    if addrs["Reply-To"] != [box["reply_to"]]:
        problems.append("Reply-To is not the business's fixed sender")
    if addrs["Cc"] or addrs["Bcc"] or addrs["Sender"] or len(addrs["To"]) != 1:
        problems.append("message must have exactly one To recipient and no Cc, Bcc or Sender")
    if config.message_shows_forbidden_phone(msg):
        problems.append("the automation-only phone number appears in the email: it must never be shown to a customer (founder R23 FINAL)")
    subject, main, footer = _text_parts(msg)
    if not (mailbox in config.MAILBOXES and _norm(main).endswith(_norm(config.signature(mailbox)))):
        problems.append("body does not end with the business's fixed signature")
    if any(True for _ in msg.iter_attachments()):
        problems.append("attachments are not allowed")
    # (c) past-dealing wording needs same-business evidence
    dealing = sorted({m.group(0).lower() for m in PAST_DEALING.finditer(subject + "\n" + main)})
    if dealing and not proven:
        problems.append("past-dealing wording without same-business evidence: " + ", ".join(dealing))
    if (row.get("basis") or "") == config.BASIS_EXISTING_CUSTOMER and not proven:
        problems.append("lawful basis 'existing customer' claims past dealings but there is no same-business evidence")
    # (d) every link host belongs to the represented business; no stray hostnames or addresses in the text
    whole = "\n".join([subject, main, footer])
    allowed_hosts = set(biz["hosts"]) | {m["address"].split("@")[1] for m in config.MAILBOXES.values()}
    for m in _URL.finditer(whole):
        url = m.group(0).rstrip(".,;:!?")
        host = _link_host(url)
        if url in biz["fixed_links"]:
            continue
        if urlsplit(url).scheme.lower() not in ("http", "https", "mailto") or host not in allowed_hosts:
            problems.append(f"link host not allowed: {host or url[:40]}")
        for key, value in parse_qsl(urlsplit(url).query, keep_blank_values=True):
            if key.startswith("utm_") and not _UTM_OK.match(value):
                problems.append(f"UTM value not allowed: {key}")
    bare = _URL.sub(" ", whole)
    for m in _HOST.finditer(bare):
        if m.group(1).lower().rstrip(".") not in allowed_hosts:
            problems.append(f"hostname in text not allowed: {m.group(1)}")
    for m in _EMAIL.finditer(bare):
        if m.group(1).lower() not in allowed_hosts:
            problems.append(f"email address in text not allowed: {m.group(0)}")
    # (f) an offer (a price, stock, a discount, delivery terms) must be true and current: evidence recorded and checked recently (R29)
    offer = sorted({m.group(0).lower() for m in OFFER_CLAIM.finditer(subject + "\n" + main)})
    if offer:
        if not (row.get("offer_evidence") or "").strip():
            problems.append("offer wording without offer_evidence (price/stock/delivery source): " + ", ".join(offer[:4]))
        age = _offer_age_days(row.get("offer_checked_utc") or "")
        if age is None or age < -0.1 or age > config.OFFER_MAX_AGE_DAYS:
            problems.append(f"offer wording but offer_checked_utc is missing, in the future or older than {config.OFFER_MAX_AGE_DAYS} days")
    # (b) negative control: the never-list, over every place text can appear (headers and campaign included)
    extra_headers = "\n".join(str(msg[h] or "") for h in ("X-Envision-Campaign", "List-Unsubscribe", "Message-ID", "From", "Reply-To"))
    haystack = _norm(whole + "\n" + extra_headers + "\n" + campaign + "\n" + " ".join(str(v) for v in row.values()))
    for term in never_list():
        if _contains_term(haystack, term):
            problems.append("never-list name or domain present (another business)")
            break
    # (b) allowlist: any organisation-like name other than the business, the recipient's company and brands
    allowed = _phrases(row, biz)
    for name in _unrecognised_names(subject + "\n" + main + "\n" + footer + "\n" + from_name, allowed, row):
        problems.append(f"unrecognised name {name!r}: not the represented business, the recipient's company or a listed brand")
    return problems
