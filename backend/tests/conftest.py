"""Black-box test setup.

The contract tests talk to a running server over HTTP, so the same suite can be
run against the legacy server (v1.0-legacy) and the re-engineered one:

    API_URL=http://localhost:8000 pytest tests/test_api_contract.py   # any running server

Without API_URL, a fresh instance of the current backend is started on a free
port with an empty temporary data directory.
"""

import os
import socket
import subprocess
import sys
import time
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path

import httpx
import pytest

# In-process imports of app.main must never touch a real data directory.
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="coin-creeper-test-")
BACKEND_DIR = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextmanager
def run_server(data_dir):
    """Start the current backend on a free port; yields its base URL."""
    port = _free_port()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port), "--log-level", "warning"],
        cwd=BACKEND_DIR,
        env={**os.environ, "DATA_DIR": str(data_dir)},
    )
    url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        else:
            pytest.fail("backend did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=10)


@pytest.fixture(scope="session")
def api_url(tmp_path_factory):
    if os.environ.get("API_URL"):
        yield os.environ["API_URL"].rstrip("/")
        return
    with run_server(tmp_path_factory.mktemp("data")) as url:
        yield url


@pytest.fixture
def client(api_url):
    with httpx.Client(base_url=api_url, timeout=10) as c:
        yield c


@pytest.fixture
def creds():
    # The real frontend sends a SHA-256 hex digest as the password.
    return {"email": f"user-{uuid.uuid4().hex[:8]}@test.local", "password": "a" * 64}


@pytest.fixture
def token(client, creds):
    return client.post("/register", json=creds).json()["token"]


@pytest.fixture
def start_server():
    return run_server
