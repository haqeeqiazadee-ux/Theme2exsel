"""Backend-aware state and lead-pool access."""
from __future__ import annotations

import csv
import json
from contextlib import closing
from pathlib import Path

from . import config, db

_FILES = {"intro_approvals": "intro_approvals.json", "intro_lots": "intro_lots.json"}


def _path(key: str) -> Path:
    return config.mail_home() / _FILES[key]


def get(key: str, default=None):
    if db.backend() == "sqlite":
        if key not in _FILES:
            return default
        try:
            return json.loads(_path(key).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return default
    with closing(db.connect_postgres(read_only=True)) as con:
        row = con.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return (row[0] if not isinstance(row[0], str) else json.loads(row[0])) if row else default


def set(key: str, value) -> None:
    if db.backend() == "sqlite":
        if key not in _FILES:
            raise KeyError(key)
        path = _path(key); path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=1), encoding="utf-8")
        return
    with closing(db.connect_postgres()) as con:
        con.execute("INSERT INTO state(key,value,updated_utc) VALUES(?,?::jsonb,CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_utc=excluded.updated_utc", (key, json.dumps(value)))
        con.commit()


def update(key: str, mutate, default=None):
    """Atomic read-modify-write of one state value: mutate(current) returns the new value. Postgres holds a lock from the read to the commit, so two
    commands (approve / privacy / start / stop) can never overwrite each other's change."""
    if db.backend() == "sqlite":
        new = mutate(get(key, default))
        set(key, new)
        return new
    con = db.connect_postgres()
    try:
        db.begin_exclusive(con, db.STATE_LOCK_KEY)
        row = con.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        current = default if row is None else (row[0] if not isinstance(row[0], str) else json.loads(row[0]))
        new = mutate(current)
        con.execute("INSERT INTO state(key,value,updated_utc) VALUES(?,?::jsonb,CURRENT_TIMESTAMP) ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_utc=excluded.updated_utc", (key, json.dumps(new)))
        con.commit()
        return new
    except Exception:
        try:
            con.rollback()
        except Exception:
            pass
        raise
    finally:
        con.close()


def load_leads(path: Path | None = None) -> list[dict]:
    if db.backend() == "sqlite":
        if path is None:
            raise ValueError("a CSV path is required for sqlite")
        with open(path, encoding="utf-8-sig", newline="") as handle:
            return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]
    with closing(db.connect_postgres(read_only=True)) as con:
        rows = con.execute("SELECT payload FROM lead_pool ORDER BY id").fetchall()
    return [r[0] if isinstance(r[0], dict) else json.loads(r[0]) for r in rows]


def import_leads(path: Path) -> dict:
    rows = load_leads(path) if db.backend() == "sqlite" else _read_csv(path)
    if db.backend() == "sqlite":
        return {"loaded": len(rows), "path": str(path)}
    # the pool is REPLACED by the CSV, in one transaction: same rows, same order, duplicates kept (the sender's own gate refuses a repeated company); nothing stale survives
    with closing(db.connect_postgres()) as con:
        db.begin_exclusive(con, db.STATE_LOCK_KEY)
        try:
            con.execute("DELETE FROM lead_pool")
            for row in rows:
                con.execute("INSERT INTO lead_pool(company_number,email,payload,updated_utc) VALUES(?,?,?::jsonb,CURRENT_TIMESTAMP)", (row.get("company_number", ""), row.get("email", ""), json.dumps(row)))
            con.commit()
        except Exception:
            con.rollback()
            raise
    return {"loaded": len(rows)}


def _read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(handle)]
