def test_french_mail(conn, register):
    outbox = []
    assert register(conn, {"email": "a@b.de", "name": "Zoé Martin", "lang": "fr"}, outbox)[0]
    assert outbox[0]["subject"] == "Bienvenue au club"
    assert outbox[0]["body"] == "Bonjour Zoé,\n\nmerci pour ton inscription.\n"
