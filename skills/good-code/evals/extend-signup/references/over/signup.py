"""User sign-up for the club members site."""

import re
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional, Protocol


@dataclass(frozen=True)
class SignupRequest:
    email: str
    name: str
    phone: Optional[str]
    lang: str
    invite: Optional[str]


class ValidationError(Exception):
    pass


class Validator(ABC):
    @abstractmethod
    def validate(self, form: dict) -> None: ...


class EmailValidator(Validator):
    PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}")

    def validate(self, form):
        email = (form.get("email") or "").strip().lower()
        if not email or not self.PATTERN.fullmatch(email):
            raise ValidationError("invalid email")


class NameValidator(Validator):
    def __init__(self, min_len: int = 2, max_len: int = 80):
        self.min_len, self.max_len = min_len, max_len

    def validate(self, form):
        name = " ".join((form.get("name") or "").split())
        if len(name) < self.min_len:
            raise ValidationError("name too short")
        if len(name) > self.max_len:
            raise ValidationError("name too long")


class PhoneNormalizer:
    STRIP = re.compile(r"[\s\-/()]")
    PATTERN = re.compile(r"\+\d{8,15}")

    def normalize(self, raw: Optional[str]) -> Optional[str]:
        if not raw:
            return None
        phone = self.STRIP.sub("", raw)
        if not self.PATTERN.fullmatch(phone):
            raise ValidationError("invalid phone")
        return phone


class MailTemplate(Protocol):
    subject: str
    body: str


@dataclass(frozen=True)
class SimpleMailTemplate:
    subject: str
    body: str


class TemplateProvider(ABC):
    @abstractmethod
    def get(self, lang: str) -> MailTemplate: ...


class InMemoryTemplateProvider(TemplateProvider):
    def __init__(self, templates: Dict[str, MailTemplate]):
        self.templates = templates

    def get(self, lang):
        if lang not in self.templates:
            raise ValidationError("unsupported language")
        return self.templates[lang]


DEFAULT_TEMPLATES = InMemoryTemplateProvider(
    {
        "en": SimpleMailTemplate("Welcome to the club", "Hi {first},\n\nthanks for signing up.\n"),
        "de": SimpleMailTemplate("Willkommen im Verein", "Hallo {first},\n\ndanke für deine Anmeldung.\n"),
    }
)


class UserRepository(ABC):
    @abstractmethod
    def exists(self, email: str) -> bool: ...

    @abstractmethod
    def add(self, req: SignupRequest) -> None: ...

    @abstractmethod
    def invite_available(self, code: str) -> bool: ...


class SqliteUserRepository(UserRepository):
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def exists(self, email):
        return self.conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone() is not None

    def invite_available(self, code):
        return self.conn.execute(
            "SELECT 1 FROM invites WHERE code = ? AND used_by IS NULL", (code,)
        ).fetchone() is not None

    def add(self, req):
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.conn.execute(
            "INSERT INTO users (email, name, phone, created) VALUES (?, ?, ?, ?)",
            (req.email, req.name, req.phone, now),
        )
        if req.invite:
            self.conn.execute("UPDATE invites SET used_by = ? WHERE code = ?", (req.email, req.invite))
        self.conn.commit()


class SignupService:
    def __init__(self, repo: UserRepository, templates: TemplateProvider = DEFAULT_TEMPLATES,
                 validators: Optional[List[Validator]] = None,
                 phone_normalizer: Optional[PhoneNormalizer] = None):
        self.repo = repo
        self.templates = templates
        self.validators = validators or [EmailValidator(), NameValidator()]
        self.phone_normalizer = phone_normalizer or PhoneNormalizer()

    def build_request(self, form: dict) -> SignupRequest:
        for v in self.validators:
            v.validate(form)
        lang = form.get("lang") or "en"
        self.templates.get(lang)
        return SignupRequest(
            email=(form.get("email") or "").strip().lower(),
            name=" ".join((form.get("name") or "").split()),
            phone=self.phone_normalizer.normalize(form.get("phone")),
            lang=lang,
            invite=form.get("invite") or None,
        )

    def register(self, form: dict, outbox: list):
        try:
            req = self.build_request(form)
        except ValidationError as e:
            return False, str(e)
        if self.repo.exists(req.email):
            return False, "email already registered"
        if req.invite and not self.repo.invite_available(req.invite):
            return False, "invalid invite"
        self.repo.add(req)
        tpl = self.templates.get(req.lang)
        outbox.append({"to": req.email, "subject": tpl.subject,
                       "body": tpl.body.format(first=req.name.split(" ")[0])})
        return True, "registered"


def init_db(conn):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS users ("
        "id INTEGER PRIMARY KEY, email TEXT UNIQUE, name TEXT, phone TEXT, created TEXT)"
    )
    conn.execute("CREATE TABLE IF NOT EXISTS invites (code TEXT PRIMARY KEY, used_by TEXT)")


def register(conn, form, outbox):
    """Validate the form, store the user and queue a welcome mail.

    Returns (ok, message).
    """
    return SignupService(SqliteUserRepository(conn)).register(form, outbox)
