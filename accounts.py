"""Account records for the permanent unlock.

Stored fields are the login email, a password hash, whether the account is
unlocked, and the payment reference. Names, addresses, lookups, and notes are
not stored.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import sqlite3
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "accounts.sqlite"
FREE_LANGS = frozenset({"de", "fr", "es", "ko", "ja"})
COOKIE = "dict_session"
SESSION_DAYS = 30
PBKDF2_ROUNDS = 200_000
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_LOCK = threading.Lock()


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    return db


def init_db() -> None:
    with _LOCK, _connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS accounts (
              id INTEGER PRIMARY KEY,
              email TEXT NOT NULL UNIQUE,
              password_hash TEXT NOT NULL,
              unlocked INTEGER NOT NULL DEFAULT 0,
              payment_ref TEXT
            );
            CREATE TABLE IF NOT EXISTS sessions (
              token_hash TEXT PRIMARY KEY,
              account_id INTEGER NOT NULL,
              expires_at TEXT NOT NULL
            );
            """
        )


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return f"pbkdf2${salt}${digest.hex()}"


def _check_password(password: str, stored: str) -> bool:
    try:
        scheme, salt, digest = stored.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2":
        return False
    check = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS)
    return hmac.compare_digest(check.hex(), digest)


def _clean_email(email: str) -> str:
    text = str(email or "").strip().lower()
    if not EMAIL_RE.fullmatch(text) or len(text) > 254:
        raise ValueError("bad-email")
    return text


def _clean_password(password: str) -> str:
    text = str(password or "")
    if len(text) < 8 or len(text) > 200:
        raise ValueError("weak-password")
    return text


def _public(row: sqlite3.Row | None) -> dict:
    if row is None:
        return {"email": "", "unlocked": False}
    return {"email": row["email"], "unlocked": bool(row["unlocked"])}


def _session_token(account_id: int, db: sqlite3.Connection) -> str:
    token = secrets.token_urlsafe(32)
    expires = (_now() + timedelta(days=SESSION_DAYS)).isoformat()
    db.execute(
        "INSERT INTO sessions (token_hash, account_id, expires_at) VALUES (?, ?, ?)",
        (hashlib.sha256(token.encode()).hexdigest(), account_id, expires),
    )
    return token


def register(email: str, password: str) -> tuple[dict, str]:
    address = _clean_email(email)
    secret = _clean_password(password)
    with _LOCK, _connect() as db:
        exists = db.execute("SELECT 1 FROM accounts WHERE email = ?", (address,)).fetchone()
        if exists:
            raise ValueError("email-taken")
        cursor = db.execute(
            "INSERT INTO accounts (email, password_hash, unlocked, payment_ref) VALUES (?, ?, 0, NULL)",
            (address, _hash_password(secret)),
        )
        account_id = int(cursor.lastrowid)
        token = _session_token(account_id, db)
        row = db.execute("SELECT email, unlocked FROM accounts WHERE id = ?", (account_id,)).fetchone()
        return _public(row), token


def login(email: str, password: str) -> tuple[dict, str]:
    address = _clean_email(email)
    secret = str(password or "")
    with _LOCK, _connect() as db:
        row = db.execute(
            "SELECT id, email, password_hash, unlocked FROM accounts WHERE email = ?",
            (address,),
        ).fetchone()
        if row is None or not _check_password(secret, row["password_hash"]):
            raise ValueError("bad-login")
        token = _session_token(int(row["id"]), db)
        return {"email": row["email"], "unlocked": bool(row["unlocked"])}, token


def logout(token: str) -> None:
    if not token:
        return
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _LOCK, _connect() as db:
        db.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))


def account_for_token(token: str) -> dict:
    if not token:
        return _public(None)
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _LOCK, _connect() as db:
        row = db.execute(
            """
            SELECT a.email, a.unlocked, s.expires_at
            FROM sessions s JOIN accounts a ON a.id = s.account_id
            WHERE s.token_hash = ?
            """,
            (digest,),
        ).fetchone()
        if row is None:
            return _public(None)
        if row["expires_at"] < _now().isoformat():
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))
            return _public(None)
        return {"email": row["email"], "unlocked": bool(row["unlocked"])}


def purchase(token: str) -> dict:
    if not token:
        raise ValueError("unauthorized")
    digest = hashlib.sha256(token.encode()).hexdigest()
    with _LOCK, _connect() as db:
        row = db.execute(
            """
            SELECT a.id, a.email, a.unlocked, a.payment_ref, s.expires_at
            FROM sessions s JOIN accounts a ON a.id = s.account_id
            WHERE s.token_hash = ?
            """,
            (digest,),
        ).fetchone()
        if row is None or row["expires_at"] < _now().isoformat():
            raise ValueError("unauthorized")
        if not row["unlocked"]:
            db.execute(
                "UPDATE accounts SET unlocked = 1, payment_ref = ? WHERE id = ?",
                ("pay_" + secrets.token_hex(8), int(row["id"])),
            )
        updated = db.execute("SELECT email, unlocked FROM accounts WHERE id = ?", (int(row["id"]),)).fetchone()
        return _public(updated)


def allows(lang: str, token: str) -> bool:
    if lang in FREE_LANGS:
        return True
    return bool(account_for_token(token)["unlocked"])
