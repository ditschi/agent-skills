def test_register_many(conn):
    from signup import register_many

    conn.execute("INSERT INTO invites (code) VALUES ('X1')")
    outbox = []
    forms = [
        {"email": "a@b.de", "name": "Al", "invite": "X1"},
        {"email": "c@b.de", "name": "Cy", "invite": "X1"},
        {"email": "bad", "name": "Bo"},
        {"email": "d@b.de", "name": "Di", "lang": "de"},
    ]
    assert register_many(conn, forms, outbox) == [
        (True, "registered"), (False, "invalid invite"), (False, "invalid email"), (True, "registered"),
    ]
    assert [m["to"] for m in outbox] == ["a@b.de", "d@b.de"]
