"""User sign-up for the club members site."""

import re
import sqlite3
from datetime import datetime, timezone


def init_db(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, created TEXT, phone TEXT)"
    )
    conn.execute("CREATE TABLE IF NOT EXISTS invites (code TEXT PRIMARY KEY, used_by TEXT)")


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
    phone = None
    if form.get("phone"):
        phone = form["phone"].replace(" ", "").replace("-", "").replace("/", "")
        phone = phone.replace("(", "").replace(")", "")
        if not re.fullmatch(r"\+\d{8,15}", phone):
            return False, "invalid phone"
    lang = form.get("lang")
    if lang is not None and lang != "en" and lang != "de":
        return False, "unsupported language"
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return False, "email already registered"
    invite = form.get("invite")
    if invite:
        inv = conn.execute("SELECT used_by FROM invites WHERE code = ?", (invite,)).fetchone()
        if inv is None:
            return False, "invalid invite"
        if inv[0] is not None:
            return False, "invalid invite"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO users (email, name, created, phone) VALUES (?, ?, ?, ?)", (email, name, now, phone)
    )
    if invite:
        conn.execute("UPDATE invites SET used_by = ? WHERE code = ?", (email, invite))
    conn.commit()
    first = name.split(" ")[0]
    if lang == "de":
        outbox.append(
            {
                "to": email,
                "subject": "Willkommen im Verein",
                "body": f"Hallo {first},\n\ndanke für deine Anmeldung.\n",
            }
        )
    else:
        outbox.append(
            {
                "to": email,
                "subject": "Welcome to the club",
                "body": f"Hi {first},\n\nthanks for signing up.\n",
            }
        )
    return True, "registered"
