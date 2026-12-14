"""Characterization tests: the HTTP contract the frontend relies on.

Written against the legacy server (v1.0-legacy) before any change was made;
every test here passes on both the legacy and the re-engineered backend.
"""


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_returns_token(client, creds):
    r = client.post("/register", json=creds)
    assert r.status_code == 200
    assert isinstance(r.json()["token"], str)


def test_register_duplicate_is_rejected(client, creds):
    client.post("/register", json=creds)
    r = client.post("/register", json=creds)
    assert r.status_code == 400
    assert r.json() == {"error": "User already exists"}


def test_login_with_correct_password(client, creds):
    client.post("/register", json=creds)
    r = client.post("/login", json=creds)
    assert r.status_code == 200
    assert isinstance(r.json()["token"], str)


def test_login_with_wrong_password(client, creds):
    client.post("/register", json=creds)
    r = client.post("/login", json={**creds, "password": "b" * 64})
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid credentials"}


def test_login_unknown_user(client, creds):
    r = client.post("/login", json=creds)
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid credentials"}


def test_new_user_starts_with_empty_data(client, token):
    r = client.get("/data", headers=auth(token))
    assert r.status_code == 200
    assert r.json() == {"balance": 0, "transactions": [], "tags": []}


def test_data_round_trip(client, token):
    data = {
        "balance": -150.5,
        "transactions": [
            {"id": "t1", "name": "Café ☕", "amount": -150.5, "description": "", "tag": "other", "date": "2026-12-14T09:30"}
        ],
        "tags": [{"id": "other", "name": "Other"}],
    }
    r = client.post("/data", json=data, headers=auth(token))
    assert r.status_code == 200
    assert r.json() == {"success": True}
    assert client.get("/data", headers=auth(token)).json() == data


def test_token_from_login_works_like_token_from_register(client, creds):
    client.post("/register", json=creds)
    token = client.post("/login", json=creds).json()["token"]
    assert client.get("/data", headers=auth(token)).status_code == 200


def test_data_without_token(client):
    for r in (client.get("/data"), client.post("/data", json={})):
        assert r.status_code == 401
        assert r.json() == {"error": "No token"}


def test_data_with_invalid_token(client):
    r = client.get("/data", headers=auth("not-a-jwt"))
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid token"}


def test_invalid_json_body(client):
    r = client.post("/register", content=b"{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid JSON"}


def test_unknown_path(client):
    for r in (client.get("/nope"), client.post("/nope", json={})):
        assert r.status_code == 404
        assert r.json() == {"error": "Not Found"}


def test_empty_body_is_invalid_json(client):
    r = client.post("/register", content=b"", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid JSON"}


def test_trailing_slash_is_not_found(client, token):
    r = client.get("/data/", headers=auth(token))
    assert r.status_code == 404
    assert r.json() == {"error": "Not Found"}


def test_token_signed_with_another_key_is_rejected(client):
    import jwt

    forged = jwt.encode({"email": "someone@test.local", "exp": 4102444800}, "not-the-server-key-but-long-enough-for-hs256", algorithm="HS256")
    r = client.get("/data", headers=auth(forged))
    assert r.status_code == 401
    assert r.json() == {"error": "Invalid token"}
