"""Tests for behaviour that only exists in the re-engineered backend."""

import httpx

from app import main
from app.storage import Storage


def test_data_survives_a_restart(tmp_path, creds, start_server):
    with start_server(tmp_path) as url:
        token = httpx.post(f"{url}/register", json=creds).json()["token"]
        httpx.post(f"{url}/data", json={"balance": 5, "transactions": [], "tags": []},
                   headers={"Authorization": f"Bearer {token}"})
    with start_server(tmp_path) as url:  # same data dir, new process
        r = httpx.get(f"{url}/data", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 200, "token issued before the restart must still be valid"
        assert r.json()["balance"] == 5
        assert httpx.post(f"{url}/login", json=creds).status_code == 200


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_storage_rejects_duplicate_user(tmp_path):
    s = Storage(tmp_path / "db.sqlite")
    assert s.create_user("a@b.c", "hash", {})
    assert not s.create_user("a@b.c", "other", {})


def test_secret_key_generated_once_and_shared(tmp_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    first = Storage(tmp_path / "db.sqlite").secret_key()
    second = Storage(tmp_path / "db.sqlite").secret_key()  # e.g. another worker process
    assert len(first) == 64
    assert first == second


def test_secret_key_from_environment(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "from-env")
    assert main._load_secret_key() == "from-env"


def test_password_is_stored_as_argon2_hash(tmp_path):
    s = Storage(tmp_path / "db.sqlite")
    s.create_user("a@b.c", main.hasher.hash("secret"), {})
    assert s.password_hash("a@b.c").startswith("$argon2id$")


def test_valid_token_for_unknown_user_is_rejected():
    from fastapi.testclient import TestClient

    client = TestClient(main.app)
    headers = {"Authorization": f"Bearer {main.create_token('ghost@test.local')}"}
    for r in (client.get("/data", headers=headers), client.post("/data", json={}, headers=headers)):
        assert r.status_code == 401
        assert r.json() == {"error": "Invalid token"}
