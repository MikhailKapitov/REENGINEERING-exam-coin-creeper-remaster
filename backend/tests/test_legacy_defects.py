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
