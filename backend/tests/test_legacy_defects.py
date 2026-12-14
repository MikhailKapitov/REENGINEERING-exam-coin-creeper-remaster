"""Regression tests for defects found in v1.0-legacy.

Each of these FAILS against the legacy server and must pass after re-engineering.
"""

import socket
from urllib.parse import urlparse

import httpx


def test_register_without_password_is_a_400_not_a_crash(client, creds):
    # Legacy hashed the password before validating it -> TypeError, connection dropped.
    r = client.post("/register", json={"email": creds["email"]})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid email or password"}


def test_login_with_non_string_email_is_a_400_not_a_crash(client):
    # Legacy did `email in users` with a list -> TypeError (unhashable), connection dropped.
    r = client.post("/login", json={"email": ["x"], "password": "a" * 64})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid email or password"}


def test_data_must_be_a_json_object(client, token):
    # Legacy stored any JSON (e.g. a list), which then broke the frontend on next load.
    r = client.post("/data", json=[1, 2, 3], headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid data"}


def test_data_with_nan_is_rejected(client, token):
    # Legacy stored NaN/Infinity and then served invalid JSON on every later GET.
    r = client.post("/data", content=b'{"balance": NaN, "transactions": [], "tags": []}',
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    assert r.status_code == 400
    assert client.get("/data", headers={"Authorization": f"Bearer {token}"}).json()["balance"] == 0


def test_empty_email_or_password_is_rejected(client):
    for creds in ({"email": "", "password": "a" * 64}, {"email": "x@test.local", "password": ""}):
        r = client.post("/register", json=creds)
        assert r.status_code == 400
        assert r.json() == {"error": "Invalid email or password"}


def test_unencodable_email_is_a_400_not_a_crash(client):
    # A lone surrogate is valid JSON but cannot be stored or put in a token (legacy: crash).
    r = client.post("/register", content=b'{"email": "\\ud800@test.local", "password": "x"}',
                    headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid email or password"}


def test_one_idle_connection_does_not_block_other_clients(api_url):
    # Legacy served one connection at a time: a client that opens a connection
    # and sends nothing blocks everyone else (a trivial denial of service).
    u = urlparse(api_url)
    idle = socket.create_connection((u.hostname, u.port))
    idle.sendall(b"GET /data HTTP/1.1\r\nHost: x\r\n")  # headers never finished
    try:
        r = httpx.get(f"{api_url}/nope", timeout=3)
        assert r.status_code == 404
    finally:
        idle.close()


def test_deeply_nested_json_is_a_400_not_a_crash(client):
    # Legacy: json.loads raised RecursionError (not JSONDecodeError) -> unhandled -> dropped connection.
    r = client.post("/register", content=b"[" * 100_000 + b"]" * 100_000, headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert r.json() == {"error": "Invalid JSON"}
