"""Eligibility gate for introduction emails (founder ruling R48, 3 Dec 2026). Fail closed: every check must pass, any doubt refuses.

A lead is {email, company, company_number, source_kind, source_url, trade}. It passes only when ALL hold:
  1. one plain business address whose local part is a general trade role (sales, info, purchasing, accounts...), never a named person;
  2. not a free-mail domain and not a German or Dutch address (consent would be needed there);
  3. the company is a UK limited company, PLC or LLP, Active, name matching the register (intro_register);
  4. the source is recorded: the company's own website page on the address's own domain, or our own lead data used strictly as a new introduction;
  5. the address and its domain are not on the do-not-contact list, and the address and the company number have never been contacted.
Customer and lead data stay on this PC: nothing here opens a connection.
"""
from __future__ import annotations

import sqlite3
import time
from contextlib import closing
from datetime import date
from urllib.parse import urlsplit

from . import company_filter, config, db, intro_register, store

ROLE_LOCALPARTS = frozenset("sales info purchasing procurement accounts enquiries enquiry office orders trade hello contact".split())
BLOCKED_TLDS = (".de", ".nl")
SOURCE_KINDS = ("own_website",)  # R48 source rule: the address must be on the company's own public website, seen within SOURCE_MAX_AGE_DAYS of the send
SOURCE_MAX_AGE_DAYS = 7
SOURCE_URL_MAX = 200  # keeps page + date inside the 300-character ledger field
TRADES = ("office-supplies", "it-support", "cctv-dashcam", "print-photo")


def intro_db_path():
    return config.mail_home() / "intro.sqlite"


def init_intro_db() -> None:
    if db.backend() == "postgres":
        try:
            with closing(db.connect_postgres(read_only=True)) as con:
                con.execute("SELECT 1 FROM intro_company LIMIT 1").fetchall()
            return
        except Exception as exc:
            raise store.SuppressionUnavailable(f"introduction ledger unavailable ({type(exc).__name__})") from None
    path = intro_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS intro_company(
                company_number TEXT PRIMARY KEY, email_hash TEXT NOT NULL, send_ref TEXT NOT NULL, trade TEXT NOT NULL, ts_epoch INTEGER NOT NULL, ts_utc TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS intro_log(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, send_ref TEXT NOT NULL, company_number TEXT NOT NULL, address TEXT NOT NULL,
                trade TEXT NOT NULL, template_sha TEXT NOT NULL, lot_url TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS intro_halt(day TEXT PRIMARY KEY, reason TEXT NOT NULL, ts_utc TEXT NOT NULL);
            """
        )
        con.commit()


def _intro_connect():
    if db.backend() == "postgres":
        try:
            return db.connect_postgres()
        except Exception as exc:
            raise store.SuppressionUnavailable(f"introduction ledger unavailable ({type(exc).__name__})") from None
    path = intro_db_path()
    if not path.is_file():
        raise store.SuppressionUnavailable(f"introduction ledger not found at {path}: run intro-init first")
    return sqlite3.connect(path, timeout=30)


def company_contacted(company_number: str, con: sqlite3.Connection | None = None) -> bool:
    own = con is None
    con = con or _intro_connect()
    try:
        return con.execute("SELECT 1 FROM intro_company WHERE company_number=?", (intro_register.normalise_number(company_number),)).fetchone() is not None
    finally:
        if own:
            con.close()


def address_contacted(address: str, mail_con: sqlite3.Connection) -> bool:
    """Any ledger row for the address, in any campaign and any status (a draft the founder may already have sent counts as contact)."""
    return mail_con.execute("SELECT 1 FROM sent WHERE email_hash=?", (store.email_hash(address),)).fetchone() is not None


def source_problems(lead: dict, address: str, today: date | None = None) -> list[str]:
    kind = (lead.get("source_kind") or "").strip()
    url = (lead.get("source_url") or "").strip()
    if kind not in SOURCE_KINDS:
        return [f"source_kind must be one of {', '.join(SOURCE_KINDS)}"]
    if len(url) > SOURCE_URL_MAX:
        return [f"source_url is longer than {SOURCE_URL_MAX} characters"]
    parts = urlsplit(url)
    host = (parts.hostname or "").lower().removeprefix("www.")
    if parts.scheme != "https" or host != address.rsplit("@", 1)[1]:
        return ["own_website source must be an https page on the address's own domain"]
    try:
        seen = date.fromisoformat((lead.get("source_seen") or "").strip())
    except ValueError:
        return ["source_seen (the date the address was seen on that page, YYYY-MM-DD) is required"]
    age = ((today or date.today()) - seen).days
    if age < 0 or age > SOURCE_MAX_AGE_DAYS:
        return [f"source_seen must be within the last {SOURCE_MAX_AGE_DAYS} days"]
    return []


def source_phrase(lead: dict) -> str:
    """The sentence fragment that says where the address was found; it never implies any earlier dealing."""
    return "on your company website"  # the only allowed source; the page and date are recorded in the intro ledger (a hostname in the text would fail the primary rule)


def check_lead(lead: dict, mail_con: sqlite3.Connection | None = None, today: date | None = None) -> list[str]:
    """Reasons the lead may not receive an introduction; empty = eligible. Raises SuppressionUnavailable / RegisterUnavailable (fail closed)."""
    try:
        address = store.normalise_email(lead.get("email", ""))
    except ValueError:
        return ["not a plain single email address"]
    local, domain = address.rsplit("@", 1)
    problems: list[str] = []
    if local not in ROLE_LOCALPARTS:
        problems.append("address is not a general trade address (sales, info, purchasing, accounts...): it may be a named person")
    if domain.endswith(BLOCKED_TLDS):
        problems.append("German or Dutch domain: not eligible")
    problems += company_filter.check({"email": address, "company": lead.get("company", "")})
    if (lead.get("trade") or "") not in TRADES:
        problems.append(f"trade must be one of {', '.join(TRADES)}")
    reasons, _ = intro_register.verify(lead.get("company_number", ""), lead.get("company", ""))
    problems += reasons
    problems += source_problems(lead, address, today)
    own = mail_con is None
    mail_con = mail_con or store.connect_read()
    try:
        suppressed, why = store.check_suppressed(address, mail_con)
        if suppressed:
            problems.append(f"on the do-not-contact list ({why})")
        if address_contacted(address, mail_con):
            problems.append("this address has been contacted before")
    finally:
        if own:
            mail_con.close()
    if intro_register.normalise_number(lead.get("company_number", "")) and company_contacted(lead.get("company_number", "")):
        problems.append("this company has been contacted before (one introduction per company, ever)")
    return problems


def reserve_company(company_number: str, address: str, send_ref: str, trade: str, con: sqlite3.Connection) -> bool:
    """Claim the company for this send. False when it is already taken (the primary key refuses a second claim)."""
    try:
        cur = con.execute("INSERT INTO intro_company(company_number, email_hash, send_ref, trade, ts_epoch, ts_utc) VALUES(?,?,?,?,?,?) ON CONFLICT DO NOTHING",
                          (intro_register.normalise_number(company_number), store.email_hash(address), send_ref, trade, int(time.time()), store.now_utc()))
        return cur.rowcount == 1
    except Exception as exc:
        if isinstance(exc, sqlite3.IntegrityError) or type(exc).__name__ in {"UniqueViolation", "IntegrityError"}:
            return False
        raise
