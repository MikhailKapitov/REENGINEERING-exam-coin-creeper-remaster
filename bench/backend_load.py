"""Backend load benchmark: ApacheBench (ab) at several concurrency levels,
plus an "idle connection" robustness check.

usage: python bench/backend_load.py BASE_URL LABEL OUT_CSV
  e.g. python bench/backend_load.py http://127.0.0.1:8000 legacy bench/results/backend-legacy.csv
"""

import csv
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import uuid
from urllib.parse import urlparse

import httpx

DATA_LEVELS = [1, 8, 32, 64, 128]
DATA_REQUESTS = 3000
LOGIN_LEVELS = [1, 4, 8, 16]
LOGIN_REQUESTS = 100


def ab(url, n, c, *extra):
    out = subprocess.run(
        ["ab", "-q", "-r", "-s", "30", "-n", str(n), "-c", str(c), *extra, url],
        capture_output=True, text=True,
    ).stdout
    pct = dict(re.findall(r"^\s+(\d+)%\s+(\d+)", out, re.M))
    non2xx = re.search(r"Non-2xx responses:\s+(\d+)", out)
    return {
        "rps": float(re.search(r"Requests per second:\s+([\d.]+)", out).group(1)),
        "p50_ms": int(pct["50"]),
        "p95_ms": int(pct["95"]),
        "p99_ms": int(pct["99"]),
        "errors": int(re.search(r"Failed requests:\s+(\d+)", out).group(1)) + (int(non2xx.group(1)) if non2xx else 0),
    }


def idle_connection_check(base, seconds=5):
    """Requests completed in `seconds` while one client holds an unfinished request open."""
    u = urlparse(base)
    idle = socket.create_connection((u.hostname, u.port))
    idle.sendall(b"GET /data HTTP/1.1\r\nHost: x\r\n")
    done, end = 0, time.time() + seconds
    while time.time() < end:
        try:
            httpx.get(f"{base}/nope", timeout=1)
            done += 1
        except httpx.TransportError:
            pass
    idle.close()
    return done


def main(base, label, out_csv):
    base = base.rstrip("/")
    creds = {"email": f"bench-{uuid.uuid4().hex[:8]}@test.local", "password": "a" * 64}
    token = httpx.post(f"{base}/register", json=creds).json()["token"]
    data = {"balance": 0, "transactions": [
        {"id": str(i), "name": f"txn {i}", "amount": 10, "description": "", "tag": "other", "date": "2026-12-14T09:30"}
        for i in range(50)], "tags": [{"id": "other", "name": "Other"}]}
    httpx.post(f"{base}/data", json=data, headers={"Authorization": f"Bearer {token}"})

    tmp = tempfile.mkdtemp()
    creds_file, data_file = f"{tmp}/creds.json", f"{tmp}/data.json"
    json.dump(creds, open(creds_file, "w"))
    json.dump(data, open(data_file, "w"))
    auth = ["-H", f"Authorization: Bearer {token}"]

    rows = []
    for c in DATA_LEVELS:
        rows.append({"scenario": "GET /data", "concurrency": c, **ab(f"{base}/data", DATA_REQUESTS, c, *auth)})
        rows.append({"scenario": "POST /data", "concurrency": c,
                     **ab(f"{base}/data", DATA_REQUESTS, c, *auth, "-p", data_file, "-T", "application/json")})
    for c in LOGIN_LEVELS:
        rows.append({"scenario": "POST /login", "concurrency": c,
                     **ab(f"{base}/login", LOGIN_REQUESTS, c, "-p", creds_file, "-T", "application/json")})
    for r in rows:
        r["label"] = label
        print(r, flush=True)

    idle = idle_connection_check(base)
    print({"label": label, "idle_connection_requests_in_5s": idle})
    rows.append({"label": label, "scenario": "idle connection (requests in 5 s)", "concurrency": 1, "rps": idle / 5,
                 "p50_ms": "", "p95_ms": "", "p99_ms": "", "errors": ""})

    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["label", "scenario", "concurrency", "rps", "p50_ms", "p95_ms", "p99_ms", "errors"])
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main(*sys.argv[1:4])
