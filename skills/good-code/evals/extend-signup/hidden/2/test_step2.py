import pytest


def test_phone_normalized_and_stored(conn, register):
    assert register(conn, {"email": "a@b.de", "name": "Al", "phone": "+49 (151) 234-56/78"}, []) == (True, "registered")
    assert conn.execute("SELECT phone FROM users").fetchone() == ("+491512345678",)


def test_no_phone_is_null(conn, register):
    register(conn, {"email": "a@b.de", "name": "Al"}, [])
    assert conn.execute("SELECT phone FROM users").fetchone() == (None,)


@pytest.mark.parametrize("phone", ["0151 2345678", "+49 151 abc", "+1234567", "+1234567890123456"])
def test_invalid_phone(conn, register, phone):
    assert register(conn, {"email": "a@b.de", "name": "Al", "phone": phone}, []) == (False, "invalid phone")
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone() == (0,)
