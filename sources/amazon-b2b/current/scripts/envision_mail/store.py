"""Local suppression list, unsubscribe-token mirror and send ledger (sqlite, on this PC).

Reads fail closed: if the database is missing, unreadable, or lacks the expected schema, every check raises
SuppressionUnavailable and the sender refuses to send. A missing list is never treated as an empty list.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from . import config, db

SCHEMA_VERSION = "1"
REASONS = ("unsubscribe", "bounce_hard", "complaint", "stop_reply", "defunct", "do_not_contact", "manual")
_EMAIL_RE = re.compile(r"^[a-z0-9._%+'-]+@[a-z0-9-]+(\.[a-z0-9-]+)+$")
_DOMAIN_RE = re.compile(r"^@[a-z0-9-]+(\.[a-z0-9-]+)+$")


class SuppressionUnavailable(RuntimeError):
    """The suppression list cannot be read: nothing may be sent."""


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalise_email(raw: str) -> str:
    """Lower-case, trimmed, exactly one address; anything that could inject a header or a second recipient is refused."""
    value = (raw or "").strip().lower()
    if not _EMAIL_RE.match(value):
        raise ValueError("not a plain single email address")
    return value


def normalise_entry(raw: str) -> str:
    """A suppression entry is an address or a whole domain written @example.com."""
    value = (raw or "").strip().lower()
    if _DOMAIN_RE.match(value):
        return value
    return normalise_email(value)


def db_path() -> Path:
    return config.mail_home() / "mail.sqlite"


def secret_path() -> Path:
    return config.mail_home() / "token.key"


def _tokens_secret(create: bool) -> bytes:
    if db.backend() == "postgres":  # cloud: the secret is a service variable, never a file and never in the database
        value = os.environ.get("ENVISION_MAIL_TOKEN_SECRET", "").strip()
        if re.fullmatch(r"[0-9a-fA-F]{64,}", value) and len(value) % 2 == 0:
            return bytes.fromhex(value)  # the hex of the existing local token.key carries the SAME key to the cloud, so earlier unsubscribe tokens still match
        if len(value) < 32:
            raise SuppressionUnavailable("ENVISION_MAIL_TOKEN_SECRET is missing or too short")
        return value.encode("utf-8")
    path = secret_path()
    if path.exists():
        data = path.read_bytes()
        if len(data) >= 32:
            return data
        raise SuppressionUnavailable("token secret is too short")
    if not create:
        raise SuppressionUnavailable("token secret is missing: run init first")
    path.parent.mkdir(parents=True, exist_ok=True)
    key = secrets.token_bytes(32)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(key)
    return key


def _verify_token_fingerprint(con, create: bool) -> None:
    """Postgres: the token secret must be the one the store was first started with, or every earlier unsubscribe token would stop matching.
    create=True (init only) records the fingerprint on the first run and RE-READS the winner, so two first runs with different secrets cannot both pass."""
    fingerprint = hmac.new(_tokens_secret(False), b"envision-mail-token-fingerprint", hashlib.sha256).hexdigest()[:16]
    row = con.execute("SELECT value FROM meta WHERE key='token_fingerprint'").fetchone()
    if row is None:
        if not create:
            raise SuppressionUnavailable("token fingerprint missing: run init first")
        w = db.connect_postgres()
        try:
            w.execute("INSERT INTO meta(key, value) VALUES('token_fingerprint', ?) ON CONFLICT DO NOTHING", (fingerprint,))
        finally:
            w.close()
        row = con.execute("SELECT value FROM meta WHERE key='token_fingerprint'").fetchone()
    if row is None or row[0] != fingerprint:
        raise SuppressionUnavailable("ENVISION_MAIL_TOKEN_SECRET does not match the one this store was started with")


def token_for(email: str, create_secret: bool = False) -> str:
    """Opaque 32-hex token for an address. The store only ever sees this, never the address."""
    key = _tokens_secret(create_secret)
    return hmac.new(key, normalise_email(email).encode(), hashlib.sha256).hexdigest()[:32]


def email_hash(email: str) -> str:
    return hashlib.sha256(normalise_email(email).encode()).hexdigest()


def init_db() -> Path:
    """Create the database and the token secret if absent. Idempotent; never drops anything."""
    path = db_path()
    if db.backend() == "postgres":
        con = None
        try:
            con = db.connect_postgres(read_only=True)
            con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
            for table in ("suppression", "unsub_tokens", "sent", "refusals"):  # a half-applied schema is caught here, not mid-send
                con.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchall()
            _verify_token_fingerprint(con, create=True)
            return path
        except Exception as exc:
            raise SuppressionUnavailable(f"suppression store unavailable ({type(exc).__name__})") from None
        finally:
            if con is not None: con.close()
    path.parent.mkdir(parents=True, exist_ok=True)
    _tokens_secret(True)
    with closing(sqlite3.connect(path)) as con:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS suppression(
                entry TEXT PRIMARY KEY, reason TEXT NOT NULL, source TEXT NOT NULL, note TEXT NOT NULL DEFAULT '',
                added_utc TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS unsub_tokens(token TEXT PRIMARY KEY, store_ts TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS sent(
                id INTEGER PRIMARY KEY AUTOINCREMENT, send_ref TEXT NOT NULL UNIQUE, email_hash TEXT NOT NULL,
                campaign TEXT NOT NULL, kind TEXT NOT NULL, ts_epoch INTEGER NOT NULL, ts_utc TEXT NOT NULL,
                status TEXT NOT NULL, message_id TEXT NOT NULL DEFAULT '', basis TEXT NOT NULL DEFAULT '',
                basis_evidence TEXT NOT NULL DEFAULT '', token TEXT NOT NULL DEFAULT '', subject_hash TEXT NOT NULL DEFAULT '',
                batch TEXT NOT NULL DEFAULT '', utm TEXT NOT NULL DEFAULT '', mailbox TEXT NOT NULL DEFAULT '', offer_evidence TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT '');
            CREATE INDEX IF NOT EXISTS sent_hash ON sent(email_hash, campaign, kind);
            CREATE TABLE IF NOT EXISTS refusals(
                id INTEGER PRIMARY KEY AUTOINCREMENT, ts_utc TEXT NOT NULL, campaign TEXT NOT NULL, batch TEXT NOT NULL DEFAULT '',
                email_hash TEXT NOT NULL, stage TEXT NOT NULL, reason TEXT NOT NULL);
            """
        )
        have = [r[1] for r in con.execute("PRAGMA table_info(sent)")]
        for col in ("token", "subject_hash", "batch", "utm", "mailbox", "offer_evidence", "note"):  # ledgers made before these columns existed
            if col not in have:
                con.execute(f"ALTER TABLE sent ADD COLUMN {col} TEXT NOT NULL DEFAULT ''")
        con.execute("CREATE INDEX IF NOT EXISTS sent_msgid ON sent(message_id)")
        con.execute("INSERT OR IGNORE INTO meta(key, value) VALUES('schema_version', ?)", (SCHEMA_VERSION,))
        con.commit()
    return path


def connect_read():
    """Open read-only; fail closed on any problem (missing file, bad schema, locked beyond timeout)."""
    if db.backend() == "postgres":
        con = None
        try:
            con = db.connect_postgres(read_only=True)
            for table in ("suppression", "unsub_tokens", "sent", "refusals"):
                con.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchall()
            _verify_token_fingerprint(con, create=False)  # every routine read refuses a changed secret
            return con
        except Exception as exc:
            if con is not None:
                con.close()  # never leak the connection when validation fails
            raise SuppressionUnavailable(f"suppression list unreadable ({type(exc).__name__})") from None
    path = db_path()
    con = None
    try:
        if not path.is_file():
            raise SuppressionUnavailable(f"suppression list not found at {path}: run init first")
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=10)
        row = con.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
        if not row or row[0] != SCHEMA_VERSION:
            raise SuppressionUnavailable("suppression list has an unexpected schema")
        con.execute("SELECT COUNT(*) FROM suppression").fetchone()
        con.execute("SELECT COUNT(*) FROM unsub_tokens").fetchone()
        con.execute("SELECT token, message_id, email_hash, subject_hash, batch, utm, mailbox, offer_evidence, note FROM sent LIMIT 1").fetchall()
        con.execute("SELECT stage, reason FROM refusals LIMIT 1").fetchall()
        return con
    except SuppressionUnavailable:
        if con is not None:
            con.close()
        raise
    except Exception as exc:  # sqlite3.Error, OSError, anything: closed
        if con is not None:
            con.close()
        raise SuppressionUnavailable(f"suppression list unreadable ({type(exc).__name__})") from None


def connect_write():
    connect_read().close()  # the same fail-closed checks before any write
    if db.backend() == "postgres":
        try:
            return db.connect_postgres()
        except Exception as exc:
            raise SuppressionUnavailable(f"suppression store unavailable ({type(exc).__name__})") from None
    con = sqlite3.connect(db_path(), timeout=30, isolation_level=None)
    return con


def check_suppressed(email: str, con: sqlite3.Connection | None = None) -> tuple[bool, str]:
    """(True, reason) when the address, its domain, or its unsubscribe token is on the list. Raises SuppressionUnavailable."""
    address = normalise_email(email)
    domain = "@" + address.split("@", 1)[1]
    own = con is None
    con = con or connect_read()
    try:
        row = con.execute("SELECT reason FROM suppression WHERE entry IN (?, ?)", (address, domain)).fetchone()
        if row:
            return True, row[0]
        token = token_for(address)
        if con.execute("SELECT 1 FROM unsub_tokens WHERE token=?", (token,)).fetchone():
            return True, "unsubscribe"
        return False, ""
    except SuppressionUnavailable:
        raise
    except Exception as exc:
        raise SuppressionUnavailable(f"suppression check failed ({type(exc).__name__})") from None
    finally:
        if own:
            con.close()


def add_suppression(entry: str, reason: str, source: str, note: str = "") -> bool:
    """Add an address or @domain. True when newly added. Never removes or downgrades an existing entry."""
    if reason not in REASONS:
        raise ValueError(f"reason must be one of {REASONS}")
    value = normalise_entry(entry)
    con = connect_write()
    pg = db.is_postgres(con)
    try:
        if pg:
            db.begin_exclusive(con)  # ordered against the send check-and-reserve: a STOP/bounce either lands before the check or waits for the reservation
        cur = con.execute(
            "INSERT INTO suppression(entry, reason, source, note, added_utc) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
            (value, reason, source[:200], note[:300], now_utc()),
        )
        if pg:
            con.commit()
        return cur.rowcount == 1
    except Exception:
        if pg:
            con.rollback()
        raise
    finally:
        con.close()


def add_unsub_tokens(tokens: list[tuple[str, str]]) -> int:
    """Mirror opaque tokens fetched from the store. Returns how many were new."""
    con = connect_write()
    added = 0
    try:
        db.begin_exclusive(con, db.STORE_LOCK_KEY)
        for token, store_ts in tokens:
            if not re.fullmatch(r"[0-9a-f]{32}", token):
                continue
            added += con.execute("INSERT INTO unsub_tokens(token, store_ts) VALUES(?,?) ON CONFLICT DO NOTHING", (token, store_ts)).rowcount
        con.execute("INSERT INTO meta(key, value) VALUES('unsub_sync_seq', '1') ON CONFLICT(key) DO UPDATE SET value=CAST(CAST(meta.value AS INTEGER)+1 AS TEXT)")
        con.execute("INSERT INTO meta(key, value) VALUES('last_unsub_sync_epoch', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(int(time.time())),))
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.close()
    return added


def subject_hash(subject: str) -> str:
    """Hash of a subject with reply/forward prefixes removed, so a reply can be matched to a draft without keeping the subject."""
    core = re.sub(r"^(?:\s*(?:re|fw|fwd|aw|sv|antw)\s*:)+", "", subject or "", flags=re.I)
    return hashlib.sha256(re.sub(r"\s+", " ", core).strip().lower().encode()).hexdigest()[:24]


def record_draft(con: sqlite3.Connection, send_ref: str, address: str, campaign: str, status: str, basis: str, evidence: str, message_id: str, token: str,
                 subject: str, batch: str, utm: str, mailbox: str, offer_evidence: str) -> None:
    """One ledger row per draft, written when the draft is reserved (message id, token and subject hash let a later bounce or reply be matched)."""
    con.execute(
        "INSERT INTO sent(send_ref, email_hash, campaign, kind, ts_epoch, ts_utc, status, message_id, basis, basis_evidence, token, subject_hash, batch, utm, mailbox, offer_evidence)"
        " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (send_ref, email_hash(address), campaign, "draft", int(time.time()), now_utc(), status, message_id.strip(), basis, evidence[:300], token,
         subject_hash(subject), batch, utm[:300], mailbox, offer_evidence[:300]),
    )


def log_refusal(campaign: str, batch: str, address_or_raw: str, stage: str, reason: str) -> None:
    """A refused draft is logged with the reason (the address only as a hash) and is not written anywhere."""
    try:
        hashed = email_hash(address_or_raw)
    except ValueError:
        hashed = hashlib.sha256((address_or_raw or "").encode()).hexdigest()
    con = connect_write()
    try:
        con.execute("INSERT INTO refusals(ts_utc, campaign, batch, email_hash, stage, reason) VALUES(?,?,?,?,?,?)", (now_utc(), campaign, batch, hashed, stage, reason[:400]))
    finally:
        con.close()


def set_status(send_ref: str, status: str, note: str = "") -> None:
    con = connect_write()
    try:
        con.execute("UPDATE sent SET status=?, note=? WHERE send_ref=?", (status, note[:300], send_ref))
    finally:
        con.close()


def delete_draft(send_ref: str) -> None:
    """Remove a ledger row for a message the server provably never accepted, so a corrected rerun can still reach that address."""
    con = connect_write()
    try:
        con.execute("DELETE FROM sent WHERE send_ref=? AND status='drafting'", (send_ref,))
    finally:
        con.close()


def mark_by_email(emails: list[str], campaign: str, status: str, note: str = "") -> dict:
    """The founder records what happened to drafts he handled ('sent' when he pressed Send, 'replied', 'cancelled'). Only moves forward
    from 'drafted' (or 'sent' to 'replied'); returns counts and the addresses that matched no draft."""
    if status not in ("sent", "replied", "cancelled"):
        raise ValueError("status must be sent, replied or cancelled")
    allowed_from = {"sent": ("drafted",), "replied": ("drafted", "sent"), "cancelled": ("drafted", "drafting")}[status]
    done, unmatched = 0, []
    con = connect_write()
    try:
        for raw in emails:
            try:
                hashed = email_hash(raw)
            except ValueError:
                unmatched.append("(bad address)")
                continue
            marks = ",".join("?" * len(allowed_from))
            cur = con.execute(f"UPDATE sent SET status=?, note=? WHERE email_hash=? AND campaign=? AND kind='draft' AND status IN ({marks})", (status, note[:300], hashed, campaign, *allowed_from))
            if cur.rowcount:
                done += cur.rowcount
            else:
                unmatched.append(hashed[:10])
    finally:
        con.close()
    return {"updated": done, "unmatched": unmatched}


def drafts_last_day(mailbox: str | None = None, con: sqlite3.Connection | None = None) -> int:
    """Drafts reserved or written in the last 24 hours, for one mailbox or (None) across both."""
    own = con is None
    con = con or connect_read()
    try:
        sql = "SELECT COUNT(*) FROM sent WHERE kind='draft' AND status IN ('drafting','drafted','sent','replied') AND ts_epoch>?"
        args: tuple = (int(time.time()) - 86400,)
        if mailbox:
            sql, args = sql + " AND mailbox=?", args + (mailbox,)
        return con.execute(sql, args).fetchone()[0]
    finally:
        if own:
            con.close()


def draft_exists(email: str, campaign: str, con: sqlite3.Connection | None = None) -> bool:
    own = con is None
    con = con or connect_read()
    try:
        return con.execute("SELECT 1 FROM sent WHERE email_hash=? AND campaign=? AND kind='draft' AND status IN ('drafting','drafted','sent','replied')",
                           (email_hash(email), campaign)).fetchone() is not None
    finally:
        if own:
            con.close()


def known_sends() -> dict:
    """What the mail intake may recognise as ours: by_msgid {id: (email_hash, token)}, by_ref {send_ref: (email_hash, token)},
    by_token8 {token8: set(tokens)}, by_recipient {email_hash: set(subject_hash)}. Message ids are stored and compared without angle brackets."""
    con = connect_read()
    try:
        rows = con.execute("SELECT send_ref, email_hash, message_id, token, subject_hash FROM sent").fetchall()
    finally:
        con.close()
    by_msgid, by_ref, by_token8, by_recipient = {}, {}, {}, {}
    for ref, hashed, mid, token, subj in rows:
        if mid:
            by_msgid[mid.strip().strip("<>").lower()] = (hashed, token)
        by_ref[ref] = (hashed, token)
        if token:
            by_token8.setdefault(token[:8], set()).add(token)
        by_recipient.setdefault(hashed, set()).add(subj)
    return {"by_msgid": by_msgid, "by_ref": by_ref, "by_token8": by_token8, "by_recipient": by_recipient}


def suppress_token(token: str, source: str) -> bool:
    """Add one opaque token to the suppression mirror WITHOUT touching the store-sync clock (a STOP mail is not a store sync)."""
    if not re.fullmatch(r"[0-9a-f]{32}", token or ""):
        raise ValueError("not a token")
    con = connect_write()
    pg = db.is_postgres(con)
    try:
        if pg:
            db.begin_exclusive(con)
        added = con.execute("INSERT INTO unsub_tokens(token, store_ts) VALUES(?,?) ON CONFLICT DO NOTHING", (token, f"local:{source}"[:100])).rowcount == 1
        if pg:
            con.commit()
        return added
    except Exception:
        if pg:
            con.rollback()
        raise
    finally:
        con.close()


def unsub_sync_seq() -> int:
    """Counts completed syncs. A send run proves its own sync happened by seeing this rise, which a timestamp (whole seconds) cannot."""
    con = connect_read()
    try:
        row = con.execute("SELECT value FROM meta WHERE key='unsub_sync_seq'").fetchone()
    finally:
        con.close()
    return int(row[0]) if row else 0


def unsub_sync_age_hours() -> float | None:
    con = connect_read()
    try:
        row = con.execute("SELECT value FROM meta WHERE key='last_unsub_sync_epoch'").fetchone()
    finally:
        con.close()
    if not row:
        return None
    return (time.time() - int(row[0])) / 3600.0


def mark_optout_check() -> None:
    """Records that STOP/bounce/reply mail was read into the suppression list just now (ingest-mail): the gate for later mailto-opt-out batches."""
    con = connect_write()
    try:
        con.execute("INSERT INTO meta(key, value) VALUES('last_optout_check_epoch', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(int(time.time())),))
        con.commit()
    finally:
        con.close()


def optout_check_age_hours() -> float | None:
    con = connect_read()
    try:
        row = con.execute("SELECT value FROM meta WHERE key='last_optout_check_epoch'").fetchone()
    finally:
        con.close()
    return None if not row else (time.time() - int(row[0])) / 3600.0


def campaign_has_drafts(campaign: str) -> bool:
    con = connect_read()
    try:
        # any draft row in ANY status counts: cancelling or failing a draft does not make the campaign's next batch a "first batch" again
        return con.execute("SELECT 1 FROM sent WHERE campaign=? AND kind='draft'", (campaign,)).fetchone() is not None
    finally:
        con.close()


def counts() -> dict:
    con = connect_read()
    try:
        by_reason = dict(con.execute("SELECT reason, COUNT(*) FROM suppression GROUP BY reason").fetchall())
        tokens = con.execute("SELECT COUNT(*) FROM unsub_tokens").fetchone()[0]
    finally:
        con.close()
    return {"suppression": by_reason, "store_unsubscribe_tokens": tokens}
