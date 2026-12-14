"""Database compatibility layer for the local SQLite and cloud PostgreSQL stores."""
from __future__ import annotations

import os
import re
import sqlite3
from typing import Any


class DatabaseUnavailable(RuntimeError):
    pass


def backend() -> str:
    value = os.environ.get("ENVISION_MAIL_BACKEND", "sqlite").strip().lower()
    if value not in {"sqlite", "postgres"}:
        raise DatabaseUnavailable("unsupported ENVISION_MAIL_BACKEND")
    return value


def normalise_dsn(dsn: str) -> str:
    """Accept the SQLAlchemy-style scheme 'postgresql+psycopg://' that the CRM variables use; libpq wants 'postgresql://'."""
    return re.sub(r"^postgres(?:ql)?\+[a-z0-9_]+://", "postgresql://", dsn.strip(), count=1)


_SCHEMA_RE = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")


def pg_schema() -> str:
    """The Postgres schema holding the mail tables: 'envision_mail' (production) unless ENVISION_MAIL_PG_SCHEMA names a scratch schema (tests only)."""
    name = os.environ.get("ENVISION_MAIL_PG_SCHEMA", "envision_mail").strip()
    if not _SCHEMA_RE.match(name):
        raise DatabaseUnavailable("invalid ENVISION_MAIL_PG_SCHEMA")
    return name


def translate_placeholders(sql: str) -> str:
    """Translate qmark parameters outside SQL string literals."""
    out: list[str] = []
    quote: str | None = None
    i = 0
    while i < len(sql):
        ch = sql[i]
        if quote:
            out.append(ch)
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(sql[i + 1]); i += 1
                else:
                    quote = None
        elif ch in ("'", '"'):
            quote = ch; out.append(ch)
        elif ch == "?":
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


class PostgresConnection:
    _envision_backend = "postgres"

    def __init__(self, raw: Any):
        self._raw = raw

    def execute(self, sql: str, params=()):
        try:
            return self._raw.execute(translate_placeholders(sql), params)
        except Exception as exc:
            raise DatabaseUnavailable(f"postgres operation failed ({type(exc).__name__})") from None

    def executemany(self, sql: str, params):
        try:
            return self._raw.executemany(translate_placeholders(sql), params)
        except Exception as exc:
            raise DatabaseUnavailable(f"postgres operation failed ({type(exc).__name__})") from None

    def commit(self):
        try:
            return self._raw.commit()
        except Exception as exc:
            raise DatabaseUnavailable(f"postgres commit failed ({type(exc).__name__})") from None

    def rollback(self):
        try:
            return self._raw.rollback()
        except Exception as exc:
            raise DatabaseUnavailable(f"postgres rollback failed ({type(exc).__name__})") from None

    def close(self):
        try:
            return self._raw.close()
        except Exception:
            return None


def connect_postgres(*, read_only: bool = False) -> PostgresConnection:
    dsn = os.environ.get("ENVISION_MAIL_DATABASE_URL", "")
    if not dsn:
        raise DatabaseUnavailable("ENVISION_MAIL_DATABASE_URL is required for postgres")
    try:
        import psycopg  # type: ignore
        raw = psycopg.connect(normalise_dsn(dsn), autocommit=True, prepare_threshold=None)  # no server-side prepared statements: safe behind a pooler
        con = PostgresConnection(raw)
        try:
            con.execute(f'SET search_path TO "{pg_schema()}"')
            if con.execute("SELECT current_schema()").fetchone()[0] != pg_schema():  # a transaction-mode pooler can drop a session setting: refuse rather than read the wrong tables
                raise DatabaseUnavailable("postgres search_path was not applied (use a session-mode or direct connection)")
            if read_only:
                con.execute("BEGIN")
                con.execute("SET TRANSACTION READ ONLY")
        except BaseException:
            con.close()  # never leak the connection when setup fails
            raise
        return con
    except DatabaseUnavailable:
        raise
    except Exception as exc:
        raise DatabaseUnavailable(f"postgres connection failed ({type(exc).__name__})") from None


def connect_sqlite(path, *, read_only: bool = False, timeout: int = 30, isolation_level=None):
    if read_only:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=timeout)
    else:
        con = sqlite3.connect(path, timeout=timeout, isolation_level=isolation_level)
    return con


STORE_LOCK_KEY = 73421901  # every writer that must be ordered against the send check-and-reserve takes this lock
STATE_LOCK_KEY = 73421902  # approvals / privacy / start read-modify-write


def is_postgres(con) -> bool:
    return isinstance(con, PostgresConnection) or getattr(con, "_envision_backend", "") == "postgres"


def begin_exclusive(con, lock_key: int = STORE_LOCK_KEY) -> None:
    if is_postgres(con):
        con.execute("BEGIN")
        con.execute("SELECT pg_advisory_xact_lock(?)", (lock_key,))
    else:
        con.execute("BEGIN IMMEDIATE")


def connect(*, sqlite_path=None, read_only: bool = False, timeout: int = 30, isolation_level=None):
    if backend() == "postgres":
        return connect_postgres(read_only=read_only)
    if sqlite_path is None:
        raise DatabaseUnavailable("sqlite_path is required for sqlite")
    return connect_sqlite(sqlite_path, read_only=read_only, timeout=timeout, isolation_level=isolation_level)
