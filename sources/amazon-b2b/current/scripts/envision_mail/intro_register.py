"""Local copy of the public company register, used to verify a company before an introduction email (founder ruling R48, 3 Dec 2026).

The data is the register's own free "BasicCompanyData" bulk file (a CSV the founder or a session saves on this PC; it is public register
data, not customer data). It is loaded into a local sqlite file under ENVISION_MAIL_HOME and never leaves the PC. A company passes only when
it is on the register, is a private limited company, public limited company or LLP of the United Kingdom, is exactly 'Active', and the name
the lead gives matches the register name. Anything else (sole trader, partnership, unclear, missing, struck off, proposal to strike off)
fails closed: the lead is refused.
"""
from __future__ import annotations

import csv
import re
import sqlite3
import urllib.request
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path

from . import config, db

ELIGIBLE_CATEGORIES = frozenset({"private limited company", "public limited company", "limited liability partnership"})
ELIGIBLE_STATUS = "active"
ELIGIBLE_ORIGIN = "united kingdom"
_SUFFIX = re.compile(r"\b(limited|ltd|plc|llp|public limited company)\b\.?")
_NUMBER = re.compile(r"^(?:[0-9]{8}|(?:SC|NI|OC|SO|NC|R0|FC|NF|LP|SL|SA|NL|NA)[0-9A-Z]{6})$")


COMPANY_PAGE = "https://find-and-update.company-information.service.gov.uk/company/"
CACHE_DAYS = 30
_FETCH_USER_AGENT = "Mozilla/5.0 (compatible; EnvisionRegisterCheck)"


class RegisterUnavailable(RuntimeError):
    """The local register copy is missing or unreadable: no company can be verified, so no introduction may be sent."""


def register_path() -> Path:
    return config.mail_home() / "company_register.sqlite"


def normalise_name(name: str) -> str:
    value = (name or "").lower().replace("&", " and ")
    value = _SUFFIX.sub(" ", value)
    return re.sub(r"[^a-z0-9]+", " ", value).strip()


def normalise_number(number: str) -> str:
    value = re.sub(r"\s+", "", (number or "")).upper()
    if re.fullmatch(r"[0-9]{1,7}", value):
        value = value.zfill(8)  # the register's numbers are 8 characters; spreadsheets drop leading zeros
    return value if _NUMBER.match(value) else ""


def load_basic_company_data(csv_path: Path) -> dict:
    """Rebuild the local register copy from the register's bulk CSV. Returns counts only. Rows without a valid number are skipped."""
    if db.backend() == "postgres":  # the cloud never bulk-loads the register (millions of rows, long locks): it verifies each company from the register page and caches it
        raise ValueError("bulk register loading is local-only; the cloud verifies each company from its register page")
    path = register_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    kept = skipped = 0
    with closing(sqlite3.connect(tmp)) as con, open(csv_path, encoding="utf-8-sig", newline="") as handle:
        con.execute("CREATE TABLE company(number TEXT PRIMARY KEY, name TEXT NOT NULL, norm_name TEXT NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL, origin TEXT NOT NULL, postcode TEXT NOT NULL, checked_utc TEXT NOT NULL DEFAULT '')")
        reader = csv.reader(handle)
        header = [h.strip() for h in next(reader)]
        need = ["CompanyName", "CompanyNumber", "CompanyCategory", "CompanyStatus", "CountryOfOrigin", "RegAddress.PostCode"]
        missing = [h for h in need if h not in header]
        if missing:
            raise ValueError(f"register file lacks columns: {', '.join(missing)}")
        idx = {h: header.index(h) for h in need}
        batch = []
        for r in reader:
            if len(r) < len(header):
                skipped += 1
                continue
            number = normalise_number(r[idx["CompanyNumber"]])
            if not number:
                skipped += 1
                continue
            name = r[idx["CompanyName"]].strip()
            batch.append((number, name, normalise_name(name), r[idx["CompanyCategory"]].strip(), r[idx["CompanyStatus"]].strip(), r[idx["CountryOfOrigin"]].strip(), r[idx["RegAddress.PostCode"]].strip()))
            if len(batch) >= 50000:
                con.executemany("INSERT OR REPLACE INTO company(number, name, norm_name, category, status, origin, postcode) VALUES(?,?,?,?,?,?,?)", batch)
                kept += len(batch)
                batch = []
        if batch:
            con.executemany("INSERT OR REPLACE INTO company(number, name, norm_name, category, status, origin, postcode) VALUES(?,?,?,?,?,?,?)", batch)
            kept += len(batch)
        con.execute("UPDATE company SET checked_utc=?", (datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),))  # a bulk row is as old as the file load: stale after 30 days, then fetched
        con.execute("CREATE INDEX company_norm ON company(norm_name)")
        con.commit()
    tmp.replace(path)
    return {"companies": kept, "skipped": skipped, "path": str(path)}


def _ensure_cache() -> Path:
    path = register_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as con:
        con.execute("CREATE TABLE IF NOT EXISTS company(number TEXT PRIMARY KEY, name TEXT NOT NULL, norm_name TEXT NOT NULL, category TEXT NOT NULL, status TEXT NOT NULL, origin TEXT NOT NULL, postcode TEXT NOT NULL)")
        have = [r[1] for r in con.execute("PRAGMA table_info(company)")]
        if "checked_utc" not in have:
            con.execute("ALTER TABLE company ADD COLUMN checked_utc TEXT NOT NULL DEFAULT ''")
        con.commit()
    return path


def parse_company_page(html: str, number: str) -> dict:
    """The public register page for one company: name, type and status (the page is the register's own, so these are as the register shows them)."""
    text = re.sub(r"<(script|style)[^>]*>.*?</(?:script|style)>", " ", html, flags=re.S | re.I)
    title = re.search(r"<title[^>]*>\s*(.*?)\s+overview", text, flags=re.S | re.I)
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))
    status = re.search(r"Company status (.*?) (?:Company type|Incorporated on)", text)
    ctype = re.search(r"Company type (.*?) (?:Incorporated on|Accounts|Nature of business|Registered office)", text)
    if not (title and status and ctype):
        raise RegisterUnavailable("the register page was not in the expected shape")
    uk_number = not number.startswith(("FC", "BR", "NF"))
    return {"name": re.sub(r"\s+", " ", title.group(1)).strip().upper(), "category": ctype.group(1).strip(), "status": status.group(1).strip(),
            "origin": "United Kingdom" if uk_number else "Overseas", "postcode": ""}


def fetch_company_page(number: str) -> dict:
    """Plain fetch of the register's public company page (one company at a time). Any failure is RegisterUnavailable (fail closed)."""
    try:
        req = urllib.request.Request(COMPANY_PAGE + number, headers={"User-Agent": _FETCH_USER_AGENT})
        html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
    except Exception as exc:
        raise RegisterUnavailable(f"register page not readable for {number} ({type(exc).__name__})") from None
    return parse_company_page(html, number)


FETCHER = fetch_company_page  # replaced in tests; never replaced in production code


def _fresh(checked: str) -> bool:
    if not checked:
        return False  # no recorded date: never trusted
    try:
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(checked.replace("Z", "+00:00"))).total_seconds()
        return 0 <= age <= CACHE_DAYS * 86400  # a future date is never trusted
    except ValueError:
        return False


def lookup(number: str) -> dict | None:
    """Cached record (kept locally with the date it was read), else one plain fetch of the register's company page. None = not on the register."""
    key = normalise_number(number)
    if not key:
        return None
    if db.backend() == "postgres":
        try:
            with closing(db.connect_postgres()) as con:
                row = con.execute("SELECT number,name,category,status,origin,postcode,checked_utc FROM register_cache WHERE number=?", (key,)).fetchone()
                if row and _fresh(row[6]):
                    return dict(zip(("number", "name", "category", "status", "origin", "postcode"), row[:6]))
                rec = FETCHER(key)
                if rec is None:
                    return None
                con.execute("INSERT INTO register_cache(number,name,norm_name,category,status,origin,postcode,checked_utc) VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(number) DO UPDATE SET name=excluded.name,norm_name=excluded.norm_name,category=excluded.category,status=excluded.status,origin=excluded.origin,postcode=excluded.postcode,checked_utc=excluded.checked_utc", (key, rec["name"], normalise_name(rec["name"]), rec["category"], rec["status"], rec["origin"], rec.get("postcode", ""), datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
                con.commit()
            return {"number": key, "name": rec["name"], "category": rec["category"], "status": rec["status"], "origin": rec["origin"], "postcode": rec.get("postcode", "")}
        except RegisterUnavailable:
            raise
        except Exception as exc:
            raise RegisterUnavailable(f"register cache unavailable ({type(exc).__name__})") from None
    path = _ensure_cache()
    with closing(sqlite3.connect(path, timeout=30)) as con:
        row = con.execute("SELECT number, name, category, status, origin, postcode, checked_utc FROM company WHERE number=?", (key,)).fetchone()
        if row and _fresh(row[6]):
            return dict(zip(("number", "name", "category", "status", "origin", "postcode"), row[:6]))
        rec = FETCHER(key)
        if rec is None:
            return None
        con.execute("INSERT OR REPLACE INTO company(number, name, norm_name, category, status, origin, postcode, checked_utc) VALUES(?,?,?,?,?,?,?,?)",
                    (key, rec["name"], normalise_name(rec["name"]), rec["category"], rec["status"], rec["origin"], rec.get("postcode", ""),
                     datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
        con.commit()
    return {"number": key, "name": rec["name"], "category": rec["category"], "status": rec["status"], "origin": rec["origin"], "postcode": rec.get("postcode", "")}


def verify(company_number: str, company_name: str) -> tuple[list[str], dict | None]:
    """(reasons it fails, the register record). Empty reasons = eligible. Raises RegisterUnavailable (fail closed)."""
    if not normalise_number(company_number):
        return ["company number missing or not a valid register number"], None
    rec = lookup(company_number)
    if rec is None:
        return ["company number is not on the register"], None
    reasons = []
    if rec["category"].lower() not in ELIGIBLE_CATEGORIES:
        reasons.append(f"company type {rec['category']!r} is not a limited company, PLC or LLP")
    if rec["status"].strip().lower() != ELIGIBLE_STATUS:
        reasons.append(f"company status is {rec['status']!r}, not Active")
    if rec["origin"].strip().lower() != ELIGIBLE_ORIGIN:
        reasons.append(f"country of origin is {rec['origin']!r}, not United Kingdom")
    if not normalise_name(company_name) or normalise_name(company_name) != normalise_name(rec["name"]):
        reasons.append("company name does not match the register name for that number")
    return reasons, rec
