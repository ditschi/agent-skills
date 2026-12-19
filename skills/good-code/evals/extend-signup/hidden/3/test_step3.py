def test_german_mail(conn, register):
    outbox = []
    assert register(conn, {"email": "a@b.de", "name": "Jörg Paul", "lang": "de"}, outbox)[0]
    assert outbox[0]["subject"] == "Willkommen im Verein"
    assert outbox[0]["body"] == "Hallo Jörg,\n\ndanke für deine Anmeldung.\n"


def test_english_default_and_explicit(conn, register):
    outbox = []
    register(conn, {"email": "a@b.de", "name": "Al"}, outbox)
    register(conn, {"email": "c@b.de", "name": "Cy", "lang": "en"}, outbox)
    assert [m["subject"] for m in outbox] == ["Welcome to the club"] * 2
    assert outbox[1]["body"] == "Hi Cy,\n\nthanks for signing up.\n"


def test_unsupported_language(conn, register):
    outbox = []
    assert register(conn, {"email": "a@b.de", "name": "Al", "lang": "xx"}, outbox) == (False, "unsupported language")
    assert outbox == []
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone() == (0,)
