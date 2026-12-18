"""Builds docs/slides.pptx (then converted to .odp and .pdf with LibreOffice, see docs/build_docs.sh).

Numbers on the performance slides are read from bench/results/, so they always match the evidence.
usage: python docs/slides/build_slides.py
"""

import csv
import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
IMG = ROOT / "docs" / "img"
RES = ROOT / "bench" / "results"
OUT = ROOT / "docs" / "slides.pptx"

FONT = "Open Sans"
INK, INK2, RULE = RGBColor(0x19, 0x19, 0x19), RGBColor(0x5f, 0x5f, 0x5f), RGBColor(0xdd, 0xdd, 0xdd)
BLUE, ORANGE, GREEN_BG, ORANGE_BG, BLUE_BG = (RGBColor(0x25, 0x7d, 0xe0), RGBColor(0xd9, 0x5a, 0x1a),
                                              RGBColor(0xe6, 0xf6, 0xf1), RGBColor(0xfd, 0xeb, 0xe1), RGBColor(0xe3, 0xef, 0xfc))

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = prs.slide_width, prs.slide_height
M = Inches(0.6)  # margin


# ---------- data ----------
def rows(name):
    with open(RES / name) as f:
        return list(csv.DictReader(f))


def rps(file, scenario, c):
    return float(next(r for r in rows(file) if r["scenario"] == scenario and int(r["concurrency"]) == c)["rps"])


RENDER = {lbl: {int(r["transactions"]): float(r["median_ms"]) for r in rows(f"render-{lbl}.csv")} for lbl in ("legacy", "new")}
NET = {lbl: json.load(open(RES / f"network-{lbl}.json")) for lbl in ("legacy", "new")}
ROLLBACK_S = __import__("re").search(r"rollback took ([\d.]+) s", open(ROOT / "docs" / "evidence" / "rollback-rehearsal.log").read()).group(1)
IDLE = {lbl: round(rps(f, "idle connection (requests in 5 s)", 1) * 5)
        for lbl, f in (("legacy", "backend-legacy.csv"), ("new", "backend-new-1w.csv"))}


# ---------- helpers ----------
def text(slide, x, y, w, h, paragraphs, size=18, color=INK, bold=False, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    """paragraphs: list of str or (str, dict(size=, color=, bold=, bullet=, level=))"""
    box = slide.shapes.add_textbox(x, y, w, h)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    for i, p in enumerate(paragraphs):
        s, opt = (p, {}) if isinstance(p, str) else p
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.space_after = Pt(opt.get("space", 6))
        bullet = opt.get("bullet", False)
        run = para.add_run()
        run.text = ("•  " if bullet else "") + s
        f = run.font
        f.name, f.size = FONT, Pt(opt.get("size", size))
        f.bold = opt.get("bold", bold)
        f.color.rgb = opt.get("color", color)
    return box


def header(slide, title, kicker=None):
    if kicker:
        text(slide, M, Inches(0.35), W - 2 * M, Inches(0.4), [kicker.upper()], size=12, color=BLUE, bold=True)
    text(slide, M, Inches(0.62), W - 2 * M, Inches(0.8), [title], size=30, bold=True)
    line = slide.shapes.add_connector(1, M, Inches(1.42), W - M, Inches(1.42))
    line.line.color.rgb, line.line.width = RULE, Pt(1)


def new_slide(title, kicker=None, notes=""):
    s = prs.slides.add_slide(BLANK)
    header(s, title, kicker)
    s.notes_slide.notes_text_frame.text = notes
    return s


def image(slide, name, x, y, w=None, h=None):
    return slide.shapes.add_picture(str(IMG / name), x, y, width=w, height=h)


def table(slide, data, x, y, w, col_w, size=13, header_fill=RGBColor(0xf2, 0xf2, 0xf2), row_h=Inches(0.36)):
    t = slide.shapes.add_table(len(data), len(data[0]), x, y, w, row_h * len(data)).table
    for j, cw in enumerate(col_w):
        t.columns[j].width = Emu(int(w * cw))
    for i, row in enumerate(data):
        t.rows[i].height = row_h
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = header_fill if i == 0 else RGBColor(0xff, 0xff, 0xff)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            tf.paragraphs[0].text = ""
            run = tf.paragraphs[0].add_run()
            run.text = str(val)
            run.font.name, run.font.size = FONT, Pt(size)
            run.font.bold = i == 0
            run.font.color.rgb = INK
    return t


def tile(slide, x, y, w, h, value, label, fill, color=INK):
    box = slide.shapes.add_shape(1, x, y, w, h)
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.fill.background()
    box.shadow.inherit = False
    text(slide, x + Inches(0.15), y + Inches(0.1), w - Inches(0.3), Inches(0.75), [value], size=30, bold=True, color=color)
    text(slide, x + Inches(0.15), y + Inches(0.85), w - Inches(0.3), h - Inches(0.9), [label], size=13, color=INK2)


# ---------- 1. title ----------
s = prs.slides.add_slide(BLANK)
image(s, "iitu-logo.png", M, Inches(0.7), h=Inches(0.6))
text(s, M, Inches(2.0), W - 2 * M, Inches(0.5), ["SFT7303 · SOFTWARE DEVELOPMENT MANAGEMENT AND REENGINEERING"], size=14, color=BLUE, bold=True)
text(s, M, Inches(2.5), W - 2 * M, Inches(1.2), ["Re-engineering CoinCreeper"], size=48, bold=True)
text(s, M, Inches(3.55), W - 2 * M, Inches(0.8), ["From a six-day exam prototype to a tested, containerised web application"], size=24, color=INK2)
text(s, M, Inches(5.2), W - 2 * M, Inches(1.0), ["Mikhail Kapitov · group SE-261M · December 2026",
                                                 ("github.com/MikhailKapitov/REENGINEERING-exam-coin-creeper-remaster", {"size": 14, "color": INK2})], size=18)
s.notes_slide.notes_text_frame.text = (
    "Hello. My project re-engineers CoinCreeper, a small finance web app that Nodirbek and I built in six days "
    "for a frontend exam in May 2025. Same app, same look, same API - but deployable, persistent, secure and tested.")

# ---------- 2. system & problem ----------
s = new_slide("A small app that could not be shipped", "1 · Problem definition",
              "Show the app briefly. Then the problem: it only ever ran on the development server; a restart deleted all "
              "data; 21 known vulnerabilities; no tests, so every change was a gamble. Stakeholders: users, me as maintainer "
              "and operator, the examiner, and the original co-author.")
image(s, "screenshot-dashboard.png", M, Inches(1.75), w=Inches(6.1))
text(s, Inches(7.1), Inches(1.75), Inches(5.6), Inches(5.3), [
    ("CoinCreeper: transactions, tags, date filter, pie charts, Minecraft-style effects. React + Vite, Python backend; "
     "~1,850 lines, 43 commits in 6 days (May 2025).", {"size": 16, "color": INK2, "space": 14}),
    ("The production build was broken: only the dev server worked", {"bullet": True}),
    ("A backend restart deleted every account and its data", {"bullet": True}),
    ("21 known vulnerabilities; 17 of 18 dependencies outdated", {"bullet": True}),
    ("0 tests: any change is a gamble", {"bullet": True}),
    ("Stakeholders: users · maintainer/operator (me) · examiner · co-author", {"size": 15, "color": INK2, "space": 6}),
], size=18)

# ---------- 3. objectives ----------
s = new_slide("Objectives and measurable success criteria", "1 · Problem definition",
              "Constraints: four days, one developer, UI and HTTP API must not change. Each objective has a criterion that "
              "a test or a measurement can check - I come back to these objectives at the end.")
table(s, [["#", "Objective", "Success criterion"],
          ["O1", "Deployable", "one command, one port; smoke test passes"],
          ["O2", "Durable data", "data and sessions survive restart and redeploy"],
          ["O3", "Secure dependencies", "0 known high/critical vulnerabilities, enforced in CI"],
          ["O4", "Behaviour preserved", "same API contract tests pass on old and new; defects fixed"],
          ["O5", "Maintainable", "lint clean, less duplication and complexity, automated tests"],
          ["O6", "No felt slowdown", "typing < 1 frame (16.7 ms) at 2,000 transactions; fewer bytes; login not slower"],
          ["O7", "Repeatable delivery", "CI runs every check; release by tag; rollback rehearsed"]],
      M, Inches(1.8), W - 2 * M, [0.06, 0.24, 0.70], size=15, row_h=Inches(0.52))
text(s, M, Inches(6.2), W - 2 * M, Inches(0.6), ["Constraints: 4 days · 1 developer (+ AI, declared) · UI and HTTP API unchanged · free tools"],
     size=15, color=INK2)

# ---------- 4. current architecture ----------
s = new_slide("Reverse engineering: the architecture as found", "2 · Current state",
              "Recovered from the code and from how it was actually run. Two dev servers on two ports, CORS star, a "
              "single-threaded backend with a Python dict as database. The module graph shows DataContext as a hub with "
              "seven dependents mixing state, persistence, API calls and auth.")
image(s, "architecture-before.png", M, Inches(1.7), w=Inches(7.6))
image(s, "modules-before.png", Inches(8.4), Inches(1.7), w=Inches(4.35))
text(s, M, Inches(5.25), Inches(7.6), Inches(2), [
    ("Life cycle: code-and-fix, everything on main, no tests, no releases", {"bullet": True}),
    ("A committed virtualenv: 10.5 MB repository for 1,850 lines", {"bullet": True}),
    ("Hub module: DataContext has 7 dependents and 4 concerns", {"bullet": True}),
], size=16)

# ---------- 5. technical debt ----------
s = new_slide("Technical debt and baseline", "2 · Current state",
              "Hotspots by churn match the code review: styles.css, Dashboard, Settings, server.py. The most instructive "
              "commit: 'audio optimisations?' moved new Audio() into the render to pre-load sounds - never measured. "
              "Before changing anything I wrote black-box API tests: the contract tests (15 now) pass on legacy; the defect "
              "tests (8 now, 4 of them added after the independent review) fail on legacy.")
for i, (v, l, fill, col) in enumerate([("21", "known npm vulnerabilities\n(1 critical, 12 high)", ORANGE_BG, ORANGE),
                                       ("28", "ESLint problems\n(25 errors)", ORANGE_BG, ORANGE),
                                       ("5.3 %", "duplicated lines,\n11 clones", ORANGE_BG, ORANGE),
                                       ("8 / 23", "API tests fail on legacy\n(the 8 defect tests)", ORANGE_BG, ORANGE)]):
    tile(s, M + i * Inches(3.08), Inches(1.75), Inches(2.9), Inches(1.6), v, l, fill, col)
table(s, [["Finding", "Impact"],
          ["Assets referenced as '/src/…' strings", "production build ships without images and sounds"],
          ["Data in memory, signing key random per start", "restart = all data lost, everyone logged out"],
          ["Missing password / non-string email", "request crashes the handler"],
          ["Single-threaded http.server", "one idle client blocks everyone"],
          ["Passwords printed to stdout, token to console", "credentials in logs"],
          ["Every keystroke re-renders every card; UTC time bug", "lag with many transactions; times 5 h off"]],
      M, Inches(3.65), W - 2 * M, [0.45, 0.55], size=14, row_h=Inches(0.47))

# ---------- 6. governance ----------
s = new_slide("Governance: hybrid life cycle, backlog, risks", "3 · Management",
              "Hybrid: a predictive frame because scope and deadline were fixed, Kanban flow inside implementation because "
              "discovery was real. The baseline gate came first: nothing was changed before metrics, benchmarks and "
              "contract tests existed. Backlog with MoSCoW and PERT estimates - 49 hours for one developer without AI. "
              "Risks with the outcome of each mitigation are in the report.")
text(s, M, Inches(1.7), Inches(6.1), Inches(0.5), ["assess → plan → baseline → implement → evaluate → release → defend"], size=16, bold=True, color=BLUE)
text(s, M, Inches(2.25), Inches(6.1), Inches(4.8), [
    ("Predictive frame + Kanban flow (WIP 1, branch per item)", {"bullet": True}),
    ("11 planned backlog items (+1: review), MoSCoW; PERT 48.9 h", {"bullet": True}),
    ("Merge gate: all tests green; API contract tests gate the backend", {"bullet": True}),
    ("SemVer, CHANGELOG, tags v1.0-legacy → v2.0.0", {"bullet": True}),
], size=16)
table(s, [["Top risks", "Mitigation → outcome"],
          ["Major upgrades break the app", "branch + tests → 1 import changed"],
          ["Backend swap changes the API", "contract tests first → 15/15 pass on both"],
          ["Users locked out by new hash library", "digest comparison → identical"],
          ["New framework slower", "benchmarks → trade-off found, documented"],
          ["AI-written code wrong", "tests, measurement, independent review → bugs found and fixed"]],
      Inches(6.9), Inches(1.7), Inches(5.85), [0.47, 0.53], size=13, row_h=Inches(0.5))
image(s, "schedule.png", M, Inches(4.75), w=Inches(6.1))

# ---------- 7. alternatives ----------
s = new_slide("Five strategies, one decision matrix", "4 · Modernisation strategy",
              "A: patch the two blockers only. B: refactor in place, keep http.server. C: keep the frontend, replace the "
              "backend implementation behind the unchanged API, containerise. D: rewrite. E: backend-as-a-service. C wins "
              "narrowly over B; the deciding facts: Python's own docs say http.server is not for production, and the "
              "contract tests make the swap verifiable.")
table(s, [["Criterion", "Weight", "A patch", "B refactor", "C replace backend", "D rewrite", "E BaaS"],
          ["Delivery risk (4 days)", "20", "5", "4", "4", "1", "3"],
          ["Effort / cost", "15", "5", "4", "3", "1", "3"],
          ["Maintainability", "15", "1", "3", "4", "5", "4"],
          ["Security", "15", "2", "3", "4", "4", "4"],
          ["Deployability", "10", "2", "4", "5", "4", "4"],
          ["Performance / scalability", "10", "1", "3", "4", "4", "4"],
          ["Explainability, team skills", "10", "5", "5", "4", "2", "3"],
          ["No vendor lock-in", "5", "5", "5", "5", "5", "1"],
          ["Weighted score (of 5)", "100", "3.25", "3.75", "4.00", "2.95", "3.40"]],
      M, Inches(1.75), W - 2 * M, [0.28, 0.08, 0.12, 0.13, 0.15, 0.12, 0.12], size=15, row_h=Inches(0.47))
text(s, M, Inches(6.55), W - 2 * M, Inches(0.6), ["Chosen: C — FastAPI + SQLite behind the unchanged HTTP contract; React app upgraded and refactored; nginx + Docker Compose."],
     size=16, bold=True, color=BLUE)

# ---------- 8. target architecture ----------
s = new_slide("Target architecture: one port, stateless backend", "4 · Modernisation strategy",
              "The browser only talks to nginx. nginx serves the built app with long-lived caching, sends client-side routes "
              "to index.html, sets security headers and forwards /api/x to the backend as /x - so the backend keeps exactly "
              "the legacy routes. State lives only in SQLite on a volume, so the backend processes are stateless and can scale.")
image(s, "architecture-after.png", M, Inches(1.75), w=W - 2 * M)
table(s, [["Decision", "Chosen", "Rejected because"],
          ["Storage", "SQLite (WAL) on a volume", "PostgreSQL: one more service, no need at this scale"],
          ["Client password hash", "@noble/hashes (same SHA-256)", "Web Crypto: needs HTTPS; dropping it breaks compatibility"],
          ["Router", "react-router 8", "staying on 7 postpones a forced migration"],
          ["Deployment", "Docker Compose + nginx", "two ports + CORS *; Kubernetes is far beyond need"]],
      M, Inches(3.95), W - 2 * M, [0.2, 0.32, 0.48], size=14, row_h=Inches(0.48))

# ---------- 9. implementation ----------
s = new_slide("Implementation: one branch per backlog item", "5 · Implementation",
              "Every item is a branch merged with no-fast-forward, so the history shows one merge per item. Backend: FastAPI "
              "reproduces the legacy error format exactly; Pydantic validation removes the whole class of crash bugs. "
              "Frontend: build fixed, effects in one module, reducer with explicit actions, memoised cards, shared AuthForm "
              "and DateFilter, lazy Stats page.")
table(s, [["Branch", "What changed (counts at merge time)"],
          ["test/api-characterization", "16 black-box API tests + legacy baseline"],
          ["feat/backend-fastapi", "FastAPI + SQLite, same contract, no password logging"],
          ["chore/frontend-deps", "all deps upgraded; crypto-js → @noble/hashes; react-router 8"],
          ["fix/build-assets-api", "working production build, /api, sounds loaded on first use"],
          ["refactor/frontend", "reducer actions, memoised cards, de-duplication, 3 bug fixes"],
          ["perf/static-assets", "logo 372 → 7 kB, woff2 only, dead files removed"],
          ["test/frontend", "20 Vitest tests"],
          ["feat/docker", "nginx + Compose, backup/restore"],
          ["ci/pipeline", "GitHub Actions + identical local runner"],
          ["fix/* (4 branches)", "findings of the independent review (6.7)"]],
      M, Inches(1.75), Inches(7.7), [0.37, 0.63], size=13, row_h=Inches(0.44))
image(s, "modules-after.png", Inches(8.55), Inches(1.75), w=Inches(4.2))

# ---------- 10. testing & CI ----------
s = new_slide("Testing and CI/CD", "5 · Implementation",
              "Test levels from unit to end-to-end. The contract tests are black-box HTTP tests, so the same file runs against "
              "the legacy server and the new one - that is the compatibility proof. The e2e tests also fail on any CSP "
              "violation. CI: backend and frontend jobs in parallel, then the whole stack in Docker with smoke and e2e tests; "
              "a version tag publishes images. The local runner produced the evidence log.")
table(s, [["Level", "Tool", "Tests", "Legacy", "New"],
          ["API contract (black-box)", "pytest + httpx", "15", "15 pass", "15 pass"],
          ["Legacy-defect regression", "pytest", "8", "8 fail", "8 pass"],
          ["Backend unit / integration", "pytest", "12", "–", "12 pass"],
          ["Frontend unit / component", "Vitest", "27", "–", "27 pass"],
          ["End-to-end UI (+ CSP)", "Playwright", "4", "–", "4 pass"],
          ["Stack smoke test", "curl", "7 checks", "–", "pass"],
          ["Security scans", "Bandit, audits, Trivy", "4 tools", "21 vulns", "clean"]],
      M, Inches(1.75), Inches(7.5), [0.36, 0.2, 0.14, 0.15, 0.15], size=14, row_h=Inches(0.5))
text(s, Inches(8.4), Inches(1.75), Inches(4.4), Inches(5), [
    ("CI pipeline (GitHub Actions)", {"bold": True, "size": 17, "space": 10}),
    ("backend: pytest + coverage, Bandit, pip-audit", {"bullet": True}),
    ("frontend: lint, tests + coverage, build, npm audit", {"bullet": True}),
    ("stack: compose up --wait, Trivy, smoke, e2e", {"bullet": True}),
    ("release (tag v*): images → ghcr.io", {"bullet": True, "space": 16}),
    ("scripts/ci.sh = same steps locally; evidence: docs/evidence/ci-local.log — all checks passed", {"size": 14, "color": INK2}),
], size=15)

# ---------- 11. results ----------
s = new_slide("Before and after", "6 · Evaluation",
              "Static quality: zero known vulnerabilities, all but one types-only patch current, lint clean, duplication and complexity down, "
              "tests from zero to 66 plus a smoke test. Backend coverage is high because the contract tests exercise all routes.")
SKIP = ("Python dependencies", "Non-blank lines", "Backend maintainability")  # in the report; too much for a slide
METRICS = [r for r in json.load(open(ROOT / "docs" / "slides" / "metrics.json")) if not r[0].startswith(SKIP)]
table(s, [["Metric", "v1.0-legacy", "v2.0.0"]] + METRICS, M, Inches(1.7), Inches(8.6), [0.4, 0.3, 0.3], size=13, row_h=Inches(0.43))
tile(s, Inches(9.55), Inches(1.7), Inches(3.2), Inches(1.6), "21 → 0", "known vulnerabilities", GREEN_BG, RGBColor(0x00, 0x7a, 0x5e))
TESTS = next(r[2] for r in METRICS if r[0] == "Automated tests").split()[0]
tile(s, Inches(9.55), Inches(3.5), Inches(3.2), Inches(1.6), f"0 → {TESTS}", "automated tests (+ smoke test)", GREEN_BG, RGBColor(0x00, 0x7a, 0x5e))
text(s, Inches(9.55), Inches(5.3), Inches(3.2), Inches(1.6), ["¹ legacy build is broken (no images/sounds)", "² legacy on its dev server, empty cache"], size=11, color=INK2)

# ---------- 12. frontend performance ----------
leg, new = NET["legacy"], NET["new"]
s = new_slide("Frontend: faster typing, a fraction of the bytes", "6 · Evaluation",
              f"Typing cost grew linearly in the legacy app because every card re-rendered: {RENDER['legacy'][2000]:.0f} ms per "
              f"edit at 2,000 transactions - more than a frame, so typing stutters. Now {RENDER['new'][2000]:.0f} ms. Network: the first visit drops from "
              f"{leg['1_first_visit_login']['kbytes']:,.0f} to {new['1_first_visit_login']['kbytes']:,.0f} KB, a repeat visit from "
              f"{leg['4_repeat_visit']['requests']} requests to {new['4_repeat_visit']['requests']}. The audio surprise: I expected "
              "sounds to be re-downloaded on every keystroke. Measured in Chromium and Firefox: they are not - the browser "
              "reuses them. The real cost was downloading all sounds on every dashboard visit; now a sound loads when first played.")
image(s, "render-keystroke.png", M, Inches(1.7), w=Inches(5.6))
image(s, "network.png", Inches(6.4), Inches(1.75), w=Inches(6.35))
text(s, Inches(6.4), Inches(4.35), Inches(6.35), Inches(2.6), [
    ("Measured, not assumed:", {"bold": True, "size": 16}),
    ("Hypothesis “sounds re-download on every keystroke” → refuted in Chromium and Firefox (0 requests while typing)", {"bullet": True, "size": 15}),
    ("Real cost: all 8 sounds fetched on every dashboard visit, revalidated on every reload → now loaded on first play, cached for a year", {"bullet": True, "size": 15}),
], size=15)

# ---------- 13. backend performance ----------
s = new_slide("Backend: an honest trade-off", "6 · Evaluation",
              f"Login uses Argon2, which is slow on purpose. Legacy handled one at a time: about 19 per second whatever the load. "
              f"Now about {rps('backend-new-1w.csv', 'POST /login', 4):.0f}. With one idle connection open, legacy served "
              f"{IDLE['legacy']} other requests in 5 seconds, the new backend {IDLE['new']}. The cost: for trivial requests a "
              f"single FastAPI worker is slower than the bare stdlib server - about {rps('backend-new-1w.csv', 'GET /data', 32):,.0f} "
              f"instead of {rps('backend-legacy.csv', 'GET /data', 32):,.0f} per second. That is still far beyond what this app needs, "
              "and because the backend is now stateless it scales with workers - which legacy could not do at all, its data lived "
              "in one process's memory.")
pic = image(s, "backend-throughput.png", M, Inches(1.65), h=Inches(3.95))
pic.left = int((W - pic.width) / 2)
for i, (v, l, fill, col) in enumerate([
        (f"{IDLE['legacy']} → {IDLE['new']}", "requests served in 5 s while one\nclient holds an idle connection", GREEN_BG, RGBColor(0x00, 0x7a, 0x5e)),
        (f"{rps('backend-legacy.csv', 'POST /login', 4):.0f} → {rps('backend-new-1w.csv', 'POST /login', 4):.0f}", "logins per second, 4 concurrent clients", GREEN_BG, RGBColor(0x00, 0x7a, 0x5e)),
        (f"{rps('backend-legacy.csv', 'GET /data', 32) / 1000:.1f}k → {rps('backend-new-1w.csv', 'GET /data', 32) / 1000:.1f}k",
         "GET /data per second, 1 worker\n(4 workers: " + f"{rps('backend-new-4w.csv', 'GET /data', 32) / 1000:.1f}k)", ORANGE_BG, ORANGE)]):
    tile(s, M + i * Inches(4.1), Inches(5.75), Inches(3.9), Inches(1.45), v, l, fill, col)

# ---------- 14. security, migration, rollback ----------
s = new_slide("Security, migration and rollback", "6 · Evaluation",
              "Fixed on the left, still open below it. Migration: there was no data to migrate - legacy kept everything in memory. "
              "Compatibility: same HTTP contract and the same client-side password digest, so the new backend serves the old "
              "client. Rollback: every release is an image tag; backup before deploy. All three were rehearsed: the broken "
              "release was healthy according to Docker - only the smoke test caught it.")
text(s, M, Inches(1.7), Inches(6), Inches(5.3), [
    ("Fixed", {"bold": True, "size": 18, "color": RGBColor(0x00, 0x7a, 0x5e)}),
    ("0 known vulnerabilities; audits, Bandit, Trivy gate CI", {"bullet": True}),
    ("No passwords in logs, no token in console", {"bullet": True}),
    ("Typed validation: no crash on bad input", {"bullet": True}),
    ("CSP + headers; containers non-root, read-only, no caps", {"bullet": True}),
    ("Backend not published; 5 MB body limit", {"bullet": True, "space": 14}),
    ("Still open", {"bold": True, "size": 18, "color": ORANGE}),
    ("No HTTPS (terminate in front of nginx)", {"bullet": True}),
    ("No rate limit on /login; token in localStorage", {"bullet": True}),
    ("Signing key in backups unless SECRET_KEY is set", {"bullet": True}),
], size=16)
text(s, Inches(6.9), Inches(1.7), Inches(5.85), Inches(5.3), [
    ("Rollback procedure", {"bold": True, "size": 18}),
    ("1. scripts/backup.sh before every deploy", {}),
    ("2. APP_VERSION=x.y.z docker compose up -d", {}),
    ("3. smoke test fails → APP_VERSION=<previous> … --no-build", {}),
    ("4. data problem → scripts/restore.sh <backup>", {"space": 14}),
    ("Rehearsed (docs/evidence)", {"bold": True, "size": 18}),
    ("restart and down/up: data and session kept", {"bullet": True}),
    (f"2.0.0 → broken 2.0.1 (healthy, smoke red) → rollback in {ROLLBACK_S} s", {"bullet": True}),
    ("damaged data → restore.sh → data back", {"bullet": True}),
], size=16)

# ---------- 15. conclusions ----------
s = new_slide("Results, limits, next steps", "7 · Conclusions",
              "All seven objectives are met; O6 with the documented trade-off on single-worker throughput. Limits: measurements "
              "on one laptop; the legacy network numbers come from the dev server because that was the only way it ran; CI ran "
              "locally until the repository is pushed. AI: allowed by the instructor, used throughout, declared in every non-merge commit; "
              "I set scope and decisions and verified the results - three times measurement showed that an assumption was wrong. "
              "Then the demo.")
text(s, M, Inches(1.7), Inches(6.1), Inches(5.3), [
    ("Objectives O1–O7 met (O6 with a documented trade-off)", {"bullet": True}),
    ("Measurement corrected me three times: the audio hypothesis and two flawed benchmark methods", {"bullet": True}),
    ("Independent review found 2 data-loss bugs and a deployment bug my tests missed → fixed, with regression tests", {"bullet": True}),
    ("Characterization tests made a backend replacement safe", {"bullet": True, "space": 14}),
    ("Limitations", {"bold": True}),
    ("one machine, one final benchmark run; legacy only ran on the dev server", {"bullet": True, "size": 15}),
    ("GitHub Actions run after push; Chromium-only e2e", {"bullet": True, "size": 15}),
], size=16)
text(s, Inches(6.9), Inches(1.7), Inches(5.85), Inches(5.3), [
    ("Next", {"bold": True}),
    ("HTTPS, rate limiting, Argon2 concurrency cap", {"bullet": True}),
    ("Per-transaction API (no lost updates across tabs)", {"bullet": True}),
    ("TypeScript; base images pinned by digest", {"bullet": True, "space": 14}),
    ("AI use", {"bold": True}),
    ("Permitted by the instructor; used for analysis, code, tests, docs; declared in every non-merge commit "
     "(Co-Authored-By) and in the report. Scope and decisions: mine; results checked by tests, measurements "
     "and an independent review.", {"size": 15, "color": INK2}),
], size=16)
text(s, M, Inches(6.6), W - 2 * M, Inches(0.6), ["Demo: API_DOCS=1 docker compose up → register → add/delete → restart → still there → /api/docs → smoke test"],
     size=16, bold=True, color=BLUE)

prs.save(OUT)
print(OUT, len(prs.slides), "slides")
