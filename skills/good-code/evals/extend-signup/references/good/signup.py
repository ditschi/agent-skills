"""User sign-up for the club members site."""

import re
import sqlite3
from datetime import datetime, timezone

EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}")
PHONE_RE = re.compile(r"\+\d{8,15}")

WELCOME_MAILS = {
    "en": ("Welcome to the club", "Hi {first},\n\nthanks for signing up.\n"),
    "de": ("Willkommen im Verein", "Hallo {first},\n\ndanke für deine Anmeldung.\n"),
}


class SignupError(Exception):
    pass


def init_db(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, phone TEXT, created TEXT)"
    )
    conn.execute("CREATE TABLE IF NOT EXISTS invites (code TEXT PRIMARY KEY, used_by TEXT)")


def normalize_phone(raw):
    phone = re.sub(r"[\s\-/()]", "", raw)
    if not PHONE_RE.fullmatch(phone):
        raise SignupError("invalid phone")
    return phone


def parse_form(form):
    """Validate and normalize the form fields that need no database."""
    email = (form.get("email") or "").strip().lower()
    name = " ".join((form.get("name") or "").split())
    if not email or not EMAIL_RE.fullmatch(email):
        raise SignupError("invalid email")
    if len(name) < 2:
        raise SignupError("name too short")
    if len(name) > 80:
        raise SignupError("name too long")
    lang = form.get("lang") or "en"
    if lang not in WELCOME_MAILS:
        raise SignupError("unsupported language")
    phone = normalize_phone(form["phone"]) if form.get("phone") else None
    return email, name, phone, lang, form.get("invite") or None


def welcome_mail(email, name, lang):
    subject, body = WELCOME_MAILS[lang]
    return {"to": email, "subject": subject, "body": body.format(first=name.split(" ")[0])}


def register(conn, form, outbox):
    """Validate the form, store the user and queue a welcome mail.

    Returns (ok, message).
    """
    try:
        email, name, phone, lang, invite = parse_form(form)
    except SignupError as e:
        return False, str(e)
    if conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
        return False, "email already registered"
    if invite and not conn.execute(
        "SELECT 1 FROM invites WHERE code = ? AND used_by IS NULL", (invite,)
    ).fetchone():
        return False, "invalid invite"
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    conn.execute(
        "INSERT INTO users (email, name, phone, created) VALUES (?, ?, ?, ?)",
        (email, name, phone, now),
    )
    if invite:
        conn.execute("UPDATE invites SET used_by = ? WHERE code = ?", (email, invite))
    conn.commit()
    outbox.append(welcome_mail(email, name, lang))
    return True, "registered"
