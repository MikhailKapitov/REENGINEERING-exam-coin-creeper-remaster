"""Frontend benchmarks in headless Chromium (Playwright + Chrome DevTools Protocol).

usage:
  python bench/frontend_bench.py network APP_URL API_URL LABEL OUT_JSON
  python bench/frontend_bench.py render  APP_URL API_URL LABEL OUT_CSV

network: bytes / requests that actually hit the network (cache hits excluded) for
         1) first visit of /login, 2) opening the dashboard, 3) a short session
         (type 50 characters, delete 5 transactions), 4) a repeat visit (reload).
render:  time to process one edit of a transaction amount (React render + commit +
         style/layout) with N transactions on the dashboard; median of 55 (after 5 warm-up).
"""

import csv
import json
import statistics
import sys
import uuid

import httpx
from playwright.sync_api import sync_playwright

RENDER_SIZES = [100, 500, 1000, 2000]
KEYSTROKES = 60


def seed(api_url, n):
    creds = {"email": f"fe-{uuid.uuid4().hex[:8]}@test.local", "password": "a" * 64}
    token = httpx.post(f"{api_url}/register", json=creds).json()["token"]
    txns = [{"id": f"t{i}", "name": f"Transaction {i}", "amount": (i % 7 - 3) * 50, "description": "",
             "tag": "other", "date": f"2026-12-{1 + i % 28:02d}T12:00"} for i in range(n)]
    data = {"balance": sum(t["amount"] for t in txns), "transactions": txns, "tags": [{"id": "other", "name": "Other"}]}
    httpx.post(f"{api_url}/data", json=data, headers={"Authorization": f"Bearer {token}"}, timeout=30)
    return token


class NetLog:
    """Counts requests that went to the network (not served from cache) via CDP."""

    def __init__(self, page):
        self.reqs = {}
        cdp = page.context.new_cdp_session(page)
        cdp.send("Network.enable")
        cdp.on("Network.requestWillBeSent", self._sent)
        cdp.on("Network.requestServedFromCache", lambda e: self._mark(e, cached=True))
        cdp.on("Network.responseReceived", self._resp)
        cdp.on("Network.loadingFinished", lambda e: self._mark(e, bytes=e["encodedDataLength"]))

    def _sent(self, e):
        if e["request"]["url"].startswith(("http", "ws")) and e.get("type") != "WebSocket":
            self.reqs[e["requestId"]] = {"url": e["request"]["url"], "type": e.get("type", "Other"),
                                         "cached": False, "bytes": 0, "status": None}

    def _resp(self, e):
        r = e["response"]
        self._mark(e, status=r["status"], cached=r.get("fromDiskCache") or r.get("fromPrefetchCache")
                   or self.reqs.get(e["requestId"], {}).get("cached", False))

    def _mark(self, e, **kw):
        if e["requestId"] in self.reqs:
            self.reqs[e["requestId"]].update(kw)

    def take(self):
        net = [r for r in self.reqs.values() if not r["cached"]]
        media = [r for r in net if r["url"].split("?")[0].endswith(".ogg")]
        self.reqs = {}
        return {"requests": len(net), "kbytes": round(sum(r["bytes"] for r in net) / 1024, 1),
                "audio_requests": len(media), "audio_kbytes": round(sum(r["bytes"] for r in media) / 1024, 1),
                "by_type": _by_type(net)}


def _by_type(reqs):
    out = {}
    for r in reqs:
        t = out.setdefault(r["type"], {"requests": 0, "kbytes": 0})
        t["requests"] += 1
        t["kbytes"] = round(t["kbytes"] + r["bytes"] / 1024, 1)
    return out


def open_dashboard(browser, app_url, token, min_cards):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(f"{app_url}/login")
    page.evaluate("t => localStorage.setItem('token', t)", token)
    page.goto(f"{app_url}/dashboard")
    page.wait_for_function("n => document.querySelectorAll('.transaction-card').length >= n", arg=min_cards, timeout=60000)
    return ctx, page


def network(app_url, api_url, label, out):
    token = seed(api_url, 20)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context()
        page = ctx.new_page()
        log = NetLog(page)
        res = {"label": label}

        page.goto(f"{app_url}/login", wait_until="networkidle")
        res["1_first_visit_login"] = log.take()

        page.evaluate("t => localStorage.setItem('token', t)", token)
        page.goto(f"{app_url}/dashboard", wait_until="networkidle")
        page.wait_for_selector(".transaction-card")
        page.wait_for_timeout(1500)
        res["2_open_dashboard"] = log.take()

        page.locator(".transaction-name").first.press_sequentially("x" * 50, delay=30)
        for _ in range(5):
            page.locator(".transaction-deletion-button").first.click()
            page.wait_for_timeout(400)
        page.wait_for_timeout(2500)
        res["3_session_type50_delete5"] = log.take()

        page.reload(wait_until="networkidle")
        page.wait_for_timeout(1500)
        res["4_repeat_visit"] = log.take()
        browser.close()

    print(json.dumps(res, indent=1))
    json.dump(res, open(out, "w"), indent=1)


KEYSTROKE_JS = """
async (count) => {
  // Edit the amount of the first transaction, one step at a time. React flushes updates
  // from discrete events (input) in a microtask, so after two awaited microtasks the
  // render + commit are done; offsetHeight then forces style + layout synchronously.
  // The balance text must have changed, proving the update was committed inside the window.
  const input = document.querySelector('.transaction-value-number');
  const balance = document.querySelector('#balance-display');
  const setValue = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  const pause = () => new Promise(r => setTimeout(r, 50));
  const times = [];
  let unflushed = 0;
  for (let i = 0; i < count; i++) {
    await pause();
    const before = balance.textContent;
    const t0 = performance.now();
    setValue.call(input, String(Number(input.value) + 1));
    input.dispatchEvent(new Event('input', { bubbles: true }));
    await Promise.resolve();
    await Promise.resolve();
    document.body.offsetHeight;
    times.push(performance.now() - t0);
    if (balance.textContent === before) unflushed++;
  }
  return { times, unflushed };
}
"""


def render(app_url, api_url, label, out):
    rows = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for n in RENDER_SIZES:
            ctx, page = open_dashboard(browser, app_url, seed(api_url, n), n)
            page.wait_for_timeout(1500)
            res = page.evaluate(KEYSTROKE_JS, KEYSTROKES)
            assert res["unflushed"] == 0, f"{res['unflushed']} updates were not committed inside the timed window"
            times = res["times"][5:]  # drop warm-up
            row = {"label": label, "transactions": n, "median_ms": round(statistics.median(times), 2),
                   "p95_ms": round(sorted(times)[int(len(times) * 0.95) - 1], 2)}
            print(row, flush=True)
            rows.append(row)
            ctx.close()
        browser.close()
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    {"network": network, "render": render}[sys.argv[1]](*sys.argv[2:6])
