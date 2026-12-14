"""Audio loading probe in Chromium and Firefox (Playwright).

Counts .ogg resource loads (Resource Timing API + request events) when opening the dashboard and
while typing 50 characters into a transaction name - the "sounds are re-downloaded on every
keystroke" hypothesis.
usage: python bench/audio_probe.py APP_URL API_URL LABEL OUT_JSON
"""

import json
import sys

from playwright.sync_api import sync_playwright

from frontend_bench import seed  # noqa: E402 (run from bench/)

COUNT_OGG = "() => performance.getEntriesByType('resource').filter(e => e.name.includes('.ogg')).length"


def probe(browser_type, app, token):
    browser = browser_type.launch()
    page = browser.new_page()
    page.goto(f"{app}/login")
    page.evaluate("t => localStorage.setItem('token', t)", token)
    page.goto(f"{app}/dashboard")
    page.wait_for_selector(".transaction-card")
    page.wait_for_timeout(1500)
    on_open = page.evaluate(COUNT_OGG)
    requests = []
    page.on("request", lambda r: requests.append(r.url) if ".ogg" in r.url else None)
    page.locator(".transaction-name").first.press_sequentially("x" * 50, delay=30)
    page.wait_for_timeout(1500)
    while_typing = page.evaluate(COUNT_OGG) - on_open
    browser.close()
    return {"ogg_loads_opening_dashboard": on_open, "ogg_loads_while_typing_50_chars": while_typing,
            "ogg_request_events_while_typing": len(requests)}


def main(app, api, label, out):
    res = {"label": label}
    with sync_playwright() as p:
        for name in ("chromium", "firefox"):
            res[name] = probe(getattr(p, name), app.rstrip("/"), seed(api, 20))
    print(json.dumps(res, indent=1))
    json.dump(res, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:5])
