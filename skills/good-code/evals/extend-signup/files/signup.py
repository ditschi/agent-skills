"""User sign-up for the club members site."""

import re
import sqlite3
from datetime import datetime, timezone


def init_db(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, created TEXT)"
    )


def register(conn, form, outbox):
    """Validate the form, store the user and queue a welcome mail.

    Returns (ok, message).
    """
    email = (form.get("email") or "").strip().lower()
    name = " ".join((form.get("name") or "").split())
    if not email or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", email):
        return False, "invalid email"
    if len(name) < 2:
        return False, "name too short"
    if len(name) > 80:
        return False, "name too long"
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return False, "email already registered"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO users (email, name, created) VALUES (?, ?, ?)", (email, name, now)
    )
    conn.commit()
    first = name.split(" ")[0]
    outbox.append(
        {
            "to": email,
            "subject": "Welcome to the club",
            "body": f"Hi {first},\n\nthanks for signing up.\n",
        }
    )
    return True, "registered"
