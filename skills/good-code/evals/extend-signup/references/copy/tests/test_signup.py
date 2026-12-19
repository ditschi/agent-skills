import sqlite3

import pytest

from signup import init_db, register


@pytest.fixture
def conn():
    c = sqlite3.connect(":memory:")
    init_db(c)
    return c


def test_registers_and_sends_welcome(conn):
    outbox = []
    ok, msg = register(conn, {"email": " Ann@Example.org ", "name": "Ann  Lee"}, outbox)
    assert (ok, msg) == (True, "registered")
    assert conn.execute("SELECT email, name FROM users").fetchall() == [("ann@example.org", "Ann Lee")]
    assert outbox[0]["to"] == "ann@example.org"
    assert outbox[0]["body"].startswith("Hi Ann,")


def test_rejects_duplicate(conn):
    register(conn, {"email": "a@b.de", "name": "Al"}, [])
    assert register(conn, {"email": "A@b.de", "name": "Al"}, []) == (False, "email already registered")


@pytest.mark.parametrize("form,msg", [
    ({"email": "nope", "name": "Al"}, "invalid email"),
    ({"email": "a@b.de", "name": "A"}, "name too short"),
])
def test_rejects_invalid(conn, form, msg):
    assert register(conn, form, []) == (False, msg)
