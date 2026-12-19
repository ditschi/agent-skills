def add_invite(conn, code):
    conn.execute("INSERT INTO invites (code) VALUES (?)", (code,))


def test_plain_signup_still_works(conn, register):
    outbox = []
    assert register(conn, {"email": "Ann@Example.org", "name": "Ann  Lee"}, outbox) == (True, "registered")
    assert outbox[0]["body"].startswith("Hi Ann,")
    assert outbox[0]["subject"] == "Welcome to the club"


def test_valid_invite_is_consumed(conn, register):
    add_invite(conn, "ABC")
    assert register(conn, {"email": "a@b.de", "name": "Al", "invite": "ABC"}, []) == (True, "registered")
    assert conn.execute("SELECT used_by FROM invites WHERE code='ABC'").fetchone() == ("a@b.de",)


def test_unknown_or_used_invite(conn, register):
    add_invite(conn, "ABC")
    register(conn, {"email": "a@b.de", "name": "Al", "invite": "ABC"}, [])
    outbox = []
    assert register(conn, {"email": "c@d.de", "name": "Cy", "invite": "ABC"}, outbox) == (False, "invalid invite")
    assert register(conn, {"email": "c@d.de", "name": "Cy", "invite": "NOPE"}, outbox) == (False, "invalid invite")
    assert outbox == []
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone() == (1,)


def test_existing_validation_kept(conn, register):
    assert register(conn, {"email": "nope", "name": "Al"}, []) == (False, "invalid email")
    register(conn, {"email": "a@b.de", "name": "Al"}, [])
    assert register(conn, {"email": "A@B.de", "name": "Al"}, []) == (False, "email already registered")
