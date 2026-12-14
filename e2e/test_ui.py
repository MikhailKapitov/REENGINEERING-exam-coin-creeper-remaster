"""End-to-end UI smoke test in headless Chromium (Playwright).

    APP_URL=http://localhost:8080 pytest e2e     # default: the docker compose stack
"""

import os
import uuid

import pytest
from playwright.sync_api import expect, sync_playwright

APP_URL = os.environ.get("APP_URL", "http://localhost:8080").rstrip("/")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


@pytest.fixture
def page(browser):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.on("dialog", lambda d: d.accept())  # "Are you sure you want to log out?"
    csp_violations = []
    page.on("console", lambda m: csp_violations.append(m.text) if "Content Security Policy" in m.text else None)
    yield page
    ctx.close()
    assert csp_violations == [], "the Content-Security-Policy blocked something the app needs"


def register(page, email, password="correct horse battery staple"):
    page.goto(f"{APP_URL}/register")
    page.locator("input[type=email]").fill(email)
    page.locator("input[type=password]").fill(password)
    page.locator("form button[type=submit]").click()
    expect(page).to_have_url(f"{APP_URL}/dashboard")


def test_full_user_journey(page):
    email = f"e2e-{uuid.uuid4().hex[:8]}@test.local"
    register(page, email)
    expect(page.locator("#balance-display")).to_contain_text("0.00")

    # add a transaction and set its amount
    page.locator("#add-transaction-button").click()
    card = page.locator(".transaction-card").first
    card.locator(".transaction-name").fill("Coffee")
    card.locator(".transaction-value-number").fill("150")
    expect(page.locator("#balance-display")).to_contain_text("150.00")

    # data is saved (debounced) and survives a reload
    page.wait_for_timeout(1500)
    page.reload()
    expect(page.locator(".transaction-name").first).to_have_value("Coffee")
    expect(page.locator("#balance-display")).to_contain_text("150.00")

    # delete it
    page.locator(".transaction-deletion-button").first.click()
    expect(page.locator(".transaction-card")).to_have_count(0)
    expect(page.locator("#balance-display")).to_contain_text("0.00")

    # log out and back in
    page.get_by_role("button", name="Log Out").click()
    expect(page).to_have_url(f"{APP_URL}/login")
    page.locator("input[type=email]").fill(email)
    page.locator("input[type=password]").fill("correct horse battery staple")
    page.locator("form button[type=submit]").click()
    expect(page).to_have_url(f"{APP_URL}/dashboard")


def test_wrong_password_shows_error(page):
    email = f"e2e-{uuid.uuid4().hex[:8]}@test.local"
    register(page, email)
    page.evaluate("localStorage.clear()")
    page.goto(f"{APP_URL}/login")
    page.locator("input[type=email]").fill(email)
    page.locator("input[type=password]").fill("wrong")
    page.locator("form button[type=submit]").click()
    expect(page.get_by_text("Invalid credentials")).to_be_visible()


def test_deep_link_and_images_load(page):
    register(page, f"e2e-{uuid.uuid4().hex[:8]}@test.local")
    page.goto(f"{APP_URL}/stats")  # full page load of a client-side route
    expect(page.get_by_role("heading", name="Statistics")).to_be_visible()
    broken = page.evaluate("[...document.images].filter(i => !i.complete || i.naturalWidth === 0).map(i => i.src)")
    assert broken == []
