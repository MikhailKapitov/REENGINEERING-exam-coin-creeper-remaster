---
title: "Re-engineering CoinCreeper"
subtitle: "From a six-day exam prototype to a tested, containerised web application"
author: "Mikhail Kapitov · group SE-261M · SFT7303 Software Development Management and Reengineering"
date: "December 2026"
---

**Repository:** `github.com/MikhailKapitov/REENGINEERING-exam-coin-creeper-remaster` — baseline tag `v1.0-legacy`, release tag `v2.0.0`.
All measurements, metrics and test results in this report come from files in the repository (`bench/results/`, `docs/evidence/`) and can be reproduced with the commands in the README; estimates, scores and plans are marked as such.

# 1. Problem definition

## 1.1 System context

CoinCreeper is a small personal-finance web app in the spirit of CoinKeeper: users register, record income and expense
transactions, tag them, filter by date and see pie charts per tag. Deleting things triggers Minecraft-style sound and
confetti effects. It was written by two students in six days (8–13 May 2025) as a *frontend* exam project: a React +
Vite single-page app and a deliberately minimal Python backend (`http.server`, ~150 lines). It has not been touched
since, so this project inherits it as a real, slightly dated codebase of ~1,850 lines.

![The dashboard (unchanged UI, v2.0.0)](img/screenshot-dashboard.png){width=70%}

## 1.2 Stakeholders

| Stakeholder | Interest | Influence |
|---|---|---|
| End users (people tracking spending) | data is kept, app works and is responsive | low (no direct voice) |
| Maintainer — the author | can change the code safely, can deploy it | high |
| Operator (whoever hosts it; today the author) | one-command deployment, backups, rollback | medium |
| Course examiner | evidence of management and re-engineering skills | high (assessment) |
| Original co-author (N. Umarov) | credit, knowledge of the UI code | low (informed) |

## 1.3 Business problem

The app cannot be put in front of users. Concretely: (1) the production build is broken — it only ever ran on the Vite
development server; (2) every backend restart deletes all accounts and data, and logs everybody out; (3) 21 known
vulnerabilities in the npm dependency tree, 17 of 18 direct dependencies outdated; (4) no tests at all, so any change is a
gamble; (5) running it needs two terminals, two ports and a hard-coded `localhost` URL.

## 1.4 Constraints

Four days until the defense, one developer; the UI and the HTTP API must stay as they are (no redesign, old clients and
data formats keep working); free tools; one Linux laptop (16 cores, 14 GB) for builds and measurements. AI assistance is
permitted by the instructor and is declared in Appendix A.

## 1.5 Objectives and success criteria

| # | Objective | Measurable success criterion |
|---|---|---|
| O1 | Deployable | `docker compose up` serves the whole app on one port; smoke test passes |
| O2 | Durable data | data and login sessions survive a restart / redeploy (automated test + manual check) |
| O3 | Secure dependencies | 0 known high/critical vulnerabilities (npm audit, pip-audit), enforced in CI |
| O4 | Behaviour preserved | the same API contract tests pass on v1.0 and v2.0; known defects fixed (regression tests) |
| O5 | Maintainable | ESLint clean; duplication and complexity reduced; automated tests for backend, frontend, UI |
| O6 | No performance regression where users feel it | typing stays under one frame (16.7 ms) with 2,000 transactions; less data transferred; login throughput not lower |
| O7 | Repeatable delivery | CI runs all checks; release by tag; backup/restore and rollback documented and rehearsed |

# 2. Current-state assessment (reverse engineering)

## 2.1 Life cycle

The repository history (43 commits, 2 authors, 26/17 commits) shows a *code-and-fix* life cycle compressed into six days:
everything committed straight to `main`, no issues, branches or reviews, two accidental merges from parallel work, no
releases and no tests. Commit messages document trial and error ("We venv'ing now." → "Oh whoops no not venving.";
"We open to LAN now." → "Rolling back..."). A whole Python virtual environment was committed and deleted again, so
the repository is 10.5 MB for 1,850 lines of code. After the exam the project was abandoned for 19 months — long enough
for the dependency tree to rot.

## 2.2 Architecture as found

![Legacy architecture, recovered from the code and from how the app was run](img/architecture-before.png){width=100%}

The browser loads the app from the Vite dev server and talks directly to `python server.py` on `localhost:8000`
(CORS `*`). The backend keeps all users in a Python dict and generates a new JWT signing key at every start. Passwords
are hashed twice: SHA-256 in the browser (`crypto-js`), then Argon2id on the server.

![Frontend module dependencies before (left) and after (right), generated from import statements](img/modules-before.png){width=49%} ![](img/modules-after.png){width=49%}

`context/DataContext` is the hub of the legacy frontend: seven modules depend on it and it mixes four concerns — state,
persistence (debounced saves), API calls and authentication.

## 2.3 Repository analysis: hotspots, smells, defects

Churn (number of commits touching a file) points at the same files the code review flags:

| File | Commits | Lines changed | Findings |
|---|---|---|---|
| `css/styles.css` | 16 | 796 | 3 duplicated blocks (jscpd) |
| `pages/Dashboard.jsx` | 11 | 188 | effects in render, duplicate filter, all cards re-render |
| `pages/Settings.jsx` | 8 | 129 | duplicated explosion/sound code |
| `backend/server.py` | 6 | 185 | `do_POST` cyclomatic complexity 14, crash bugs, prints passwords |

| ID | Finding (smell / defect) | Where | Impact |
|---|---|---|---|
| D1 | Images and sounds referenced as `'/src/...'` strings | Header, Dashboard, Settings | **production build ships without them** |
| D2 | Hard-coded `http://localhost:8000`; backend binds `localhost` | api.js, server.py | cannot run on any other host or in a container |
| D3 | Data in memory, signing key random per start | server.py | restart = all data lost, everyone logged out |
| D4 | Hash before validation; `email in users` with a list | server.py | missing password / non-string email crash the request |
| D5 | Single-threaded `HTTPServer` | server.py | one slow or idle client blocks everyone |
| D6 | Passwords printed to stdout; token printed to console | server.py, DataContext | credential leak into logs |
| D7 | 21 vulnerable / 17 outdated npm packages; `crypto-js` discontinued; no `requirements.txt` | package.json | known vulnerabilities, backend deps unauditable |
| D8 | Duplicated code: Login/Register, date filter, explosion effect | 6 files | 5.3 % duplicated lines, 11 clones |
| D9 | `new Audio()` ×4 inside the component body | Dashboard, Settings | new media elements on every render |
| D10 | Every keystroke re-renders every transaction card | Dashboard | typing lags with many transactions |
| D11 | New transaction time = `toISOString()` (UTC) | Dashboard | times 5 h off in UTC+5 |
| D12 | Any load error logs the user out; a failed load followed by an edit overwrites server data | DataContext | lost sessions, possible data loss |
| D13 | Derived state stored (`balance`) | DataContext | can drift from transactions |
| D14 | Dead files (template CSS/SVGs, static mock-up), IE-era font formats, 736 px images shown at 48–64 px | src/ | wasted bytes |

An instructive detail from the history: commit `a381848` "NVM. Also some audio optimisations?" moved `new Audio()` from
the click handler into the component body to *pre-load* sounds — and thereby created four media elements per render.
It was never measured. Section 6.2 shows what measuring it actually reveals.

## 2.4 Baseline metrics

Collected before any change (raw outputs in `bench/results/legacy/`); see Section 6.1 for the full before/after comparison.

| Metric | v1.0-legacy |
|---|---|
| npm audit (critical / high / moderate / low) | 1 / 12 / 5 / 3 = **21** |
| Outdated direct npm dependencies | 17 of 18 |
| ESLint problems | 28 (25 errors) |
| Duplicated lines (jscpd, min 40 tokens) | 5.29 % (11 clones) |
| Backend: max / average cyclomatic complexity; maintainability index | 14 (C) / 4.0; 41.7 |
| Automated tests | 0 |
| API tests written in this project, run on legacy | contract tests pass; defect tests fail (final: 15 pass, 8 fail) |

# 3. Governance plan

## 3.1 Life-cycle model

| Model | Fits when | Here |
|---|---|---|
| Predictive (waterfall) | requirements stable, little discovery | scope and deadline are fixed, but discovery is real (unknown breaking changes, unknown defects) |
| Iterative / Scrum | team, evolving requirements, several sprints | one developer, four days: ceremonies cost more than they return |
| Kanban | continuous flow of independent items | matches the backlog: many small, independent changes |
| **Hybrid (chosen)** | fixed frame + flexible execution | predictive frame (fixed scope, phase gates, deadline) with Kanban flow inside implementation |

Phase gates: **assess → plan → baseline → implement → evaluate → release → defend**. The baseline gate matters most:
nothing was changed before the legacy metrics, benchmarks and contract tests were recorded. Inside "implement",
backlog items flowed one at a time (work-in-progress limit 1), each on its own branch, merged only when all tests passed.

## 3.2 Scope

*In scope:* deployment, persistence, dependency modernisation, defect fixes, refactoring of the worst smells, tests, CI,
measurements. *Out of scope:* UI redesign, new features, TypeScript migration, HTTPS/hosting on a public server,
multi-device sync conflicts, mobile app.

## 3.3 Prioritised backlog and estimates

Priorities use MoSCoW (Must / Should / Could / Won't have). Estimates are three-point (optimistic O / most likely M /
pessimistic P, in hours) for a solo developer *without* AI assistance, combined with the PERT formula E = (O + 4M + P) / 6.
"Actual" is the elapsed time of the AI-assisted work: from commit timestamps for B1–B9, from the work log for B10–B11
(committed together at the end). It does not include the author's review of the changes.

| ID | Backlog item | Pri. | O | M | P | E | Actual | Fixes |
|---|---|---|---|---|---|---|---|---|
| B1 | Baseline metrics + API characterization tests | Must | 2 | 4 | 8 | 4.3 | ≈ 10 min | — |
| B2 | Backend → FastAPI + SQLite, same contract | Must | 3 | 6 | 12 | 6.5 | ≈ 6 min | D3–D7 |
| B3 | Frontend dependency upgrades / replacements | Must | 1 | 3 | 8 | 3.5 | ≈ 2 min | D7 |
| B4 | Working production build, relative API URL | Must | 1 | 2 | 4 | 2.2 | ≈ 2 min | D1, D2, D9 |
| B5 | Frontend refactor (reducer, memo, dedupe, bugs) | Should | 3 | 6 | 10 | 6.2 | ≈ 2 min | D8, D10–D13 |
| B6 | Static asset optimisation, dead files | Could | 0.5 | 1 | 2 | 1.1 | ≈ 1 min | D14 |
| B7 | Frontend unit/component tests | Should | 2 | 4 | 6 | 4.0 | ≈ 1.5 min | — |
| B8 | Docker, nginx, Compose, backup/restore | Must | 2 | 4 | 8 | 4.3 | ≈ 4 min | D2 |
| B9 | CI pipeline | Must | 1 | 2 | 4 | 2.2 | ≈ 2 min | — |
| B10 | Benchmarks, evaluation, charts | Must | 2 | 4 | 8 | 4.3 | ≈ 30 min | — |
| B11 | Report and slides | Must | 6 | 10 | 16 | 10.3 | ≈ 1 h | — |
| B12 | Independent review and fixes (added during the project) | Must | – | – | – | – | ≈ 45 min | 6.7 |
| | **Total** | | | | | **48.9 h** | ≈ 3 h | |

The plan's critical path is B1 → B2 (backend contract) and B3 → B4 → B8 (deployable frontend); B5–B7 and B6 could be
dropped without failing an objective, which is what made the fixed deadline safe. AI assistance compressed the coding
items far more than the estimates assumed; verification did not compress as much — three of my own assumptions were proved
wrong by measurement (Section 6), which is exactly the work a time estimate cannot skip.

## 3.4 Schedule

![](img/schedule.png){width=100%}

## 3.5 Responsibilities

| Activity | Author (developer, product owner) | AI assistant (tool) | Instructor | Co-author |
|---|---|---|---|---|
| Scope, priorities, approval of decisions | **R/A** | C | C | I |
| Implementation, tests | **A** | R | — | — |
| Verification of results (tests, benchmarks, review) | **R/A** | R | — | — |
| Report, slides, defense | **R/A** | R (drafting) | I | I |

## 3.6 Change control

Every change is a branch named after its backlog item (`feat/…`, `fix/…`, `refactor/…`, `test/…`, `perf/…`, `ci/…`),
merged into `main` with `--no-ff` so the history keeps one merge commit per item (Section 5.1). The gate for a merge is
"all tests green" — locally `scripts/ci.sh`, on GitHub the same steps in Actions. The API contract tests are the gate for
any backend change: a change that alters observable API behaviour fails them. Scope changes are recorded in the commit
messages (e.g. the React Router 8 decision). Versions follow SemVer; `CHANGELOG.md` lists user-visible changes.

## 3.7 Risk register

| ID | Risk | P | I | Mitigation | Outcome |
|---|---|---|---|---|---|
| R1 | Major upgrades (Vite 8, React Router 8, ESLint 10) break the app | M | H | upgrade on a branch; build, unit and e2e tests; fall back to latest minor | RR 8 removed `react-router-dom` → one import change; no fallback needed |
| R2 | Backend migration changes API behaviour | M | H | black-box contract tests written against legacy first | 15/15 pass on both |
| R3 | Users cannot log in after replacing `crypto-js` | L | H | compare digests of both libraries incl. non-ASCII input; unit test with the legacy value | identical |
| R4 | New framework is slower | M | M | benchmark before/after, same machine, back to back | trade-off found and documented (6.2) |
| R5 | Strict CSP breaks features (confetti, charts, sounds) | M | M | e2e tests fail on any CSP violation | none |
| R6 | Deadline overrun | M | H | MoSCoW; Could/Should items droppable | all items done |
| R7 | AI-generated code wrong or not understood | M | H | tests at every level, benchmarks, independent review, author review, small diffs | 3 wrong assumptions caught by measurement (6.2, 6.6); review findings fixed (6.7) |
| R8 | Secrets committed | L | H | key generated at runtime and stored in the data volume; `.env` ignored | none committed |
| R9 | Benchmark results distorted by the environment | M | M | scripted runs, legacy and new back to back | one distorted run found and repeated (6.6) |

P/I: probability / impact (L, M, H).

## 3.8 Stakeholder communication

| Who | What | When / channel |
|---|---|---|
| Instructor | clarification of requirements (scope, base system, AI limits) | 14 Dec, course chat (AI use clarified) |
| Instructor | report, slides, repository link; live demo | defense, 18 Dec |
| Co-author | notice that the exam project is being re-engineered, credit kept in README | before publishing the repository |
| Users / operator | README (run, backup, rollback), CHANGELOG | with the release |

# 4. Modernisation strategy

## 4.1 Alternatives

* **A. Minimal patch** — fix asset paths and the API URL, nothing else.
* **B. Refactor in place** — keep `http.server` (add threading, validation, a JSON file for persistence), upgrade
  dependencies, containerise.
* **C. Incremental re-engineering with backend replacement (chosen)** — keep the React frontend and upgrade/refactor it;
  replace the backend implementation by FastAPI + SQLite behind the *unchanged* HTTP contract; containerise behind nginx.
* **D. Full rewrite** — e.g. Next.js + TypeScript + PostgreSQL.
* **E. Backend-as-a-service** — replace the backend with Supabase/Firebase auth and storage.

## 4.2 Decision matrix

Scores 1 (poor) – 5 (good); weights reflect the constraints in 1.4. The scores are judgements, so the key ones were
checked by measurement afterwards (performance, compatibility).

| Criterion | Weight | A | B | **C** | D | E |
|---|---|---|---|---|---|---|
| Delivery risk within four days | 20 | 5 | 4 | 4 | 1 | 3 |
| Effort / cost | 15 | 5 | 4 | 3 | 1 | 3 |
| Maintainability afterwards | 15 | 1 | 3 | 4 | 5 | 4 |
| Security | 15 | 2 | 3 | 4 | 4 | 4 |
| Deployability / operations | 10 | 2 | 4 | 5 | 4 | 4 |
| Performance and scalability | 10 | 1 | 3 | 4 | 4 | 4 |
| Explainability, fits team skills | 10 | 5 | 5 | 4 | 2 | 3 |
| Independence (no vendor lock-in, data ownership) | 5 | 5 | 5 | 5 | 5 | 1 |
| **Weighted score** (of 5) | 100 | 3.25 | 3.75 | **4.00** | 2.95 | 3.40 |

C wins, but narrowly over B (4.00 vs 3.75). *Sensitivity:* C leads B by 25 weighted points (C is better on
maintainability, security, deployability and performance; B on effort and explainability). Moving 13 or more weight
points from one of C's criteria to one of B's would make B the winner; no smaller re-weighting changes the ranking, and
A, D and E trail C by 60 points or more. The deciding facts for C over B: the Python documentation explicitly warns that
`http.server` is "not recommended for production"; B would hand-write validation, threading and persistence that FastAPI,
uvicorn and SQLite provide tested; and C's extra cost is contained because the contract tests make the backend swap
verifiable. D and E fail on risk and effort (D) and on lock-in plus a changed auth protocol (E), for no user-visible gain.

## 4.3 Key technical decisions

| Decision | Chosen | Rejected and why |
|---|---|---|
| Persistence | SQLite (WAL), one row per user, data as a JSON document | PostgreSQL: another service to operate, no need at this scale; JSON file: no atomic writes, no concurrency |
| Signing key | generated once, stored in the database (`INSERT OR IGNORE`, safe with several worker processes) or `SECRET_KEY` | key file: race between workers starting together |
| Client-side SHA-256 | keep (`@noble/hashes`, byte-identical) | Web Crypto: unavailable over plain HTTP on non-localhost; dropping pre-hashing: changes what the server stores → breaks compatibility and rollback |
| Router | `react-router` 8 | stay on 7.x: postpones a forced migration; v8 only removed the `-dom` package for our usage |
| One port | nginx reverse proxy, `/api` prefix stripped | two ports + CORS: more config, CORS `*` stays; Kubernetes: far beyond need |
| Test environment | happy-dom | jsdom 31 requires Node ≥ 24.15 (dev machine has 24.4) |

## 4.4 Target architecture

![Target architecture: one port, the backend is not published](img/architecture-after.png){width=100%}

The browser talks only to nginx. nginx serves the built app (content-hashed files cached for a year, `index.html`
always revalidated), returns `index.html` for client-side routes, adds security headers, and forwards `/api/x` to the
backend as `/x`, so the backend keeps exactly the legacy routes. The backend runs FastAPI on uvicorn as an unprivileged
user; state lives only in the SQLite file on a named volume — the processes are stateless and can be scaled with
`WEB_CONCURRENCY`, which the in-memory legacy design made impossible.

## 4.5 Roadmap

Done in this project: phases 1–5 of the schedule (Section 3.4). Next, in priority order: HTTPS termination in front of
nginx; rate limiting on `/login`; a cap on concurrent Argon2 hashes (memory); per-transaction API endpoints instead of
saving the whole data document (lost updates with two open tabs); TypeScript; pinning base images by digest.

# 5. Implementation

## 5.1 Git workflow

```text
$ git log --first-parent --format='%h %s' v1.0-legacy..main      (oldest first; annotations added)
fc8fee8 Merge branch 'test/api-characterization'   B1: contract + defect tests, legacy baseline
e63905f Merge branch 'bench/baseline'              B1/B10: benchmark scripts, legacy results
17b3a83 Merge branch 'feat/backend-fastapi'        B2
73e98ab chore: stop tracking Python bytecode cache (direct fix on main)
3421888 Merge branch 'chore/frontend-deps'         B3
81fd594 Merge branch 'fix/build-assets-api'        B4 (+ e2e tests)
189ecb2 Merge branch 'refactor/frontend'           B5
694b1db Merge branch 'perf/static-assets'          B6
ffa3380 Merge branch 'test/frontend'               B7
36e92b3 Merge branch 'feat/docker'                 B8
1f178cb Merge branch 'ci/pipeline'                 B9
5fd1830 Merge branch 'bench/final'                 B10
a4940b0 Merge branch 'docs/report'                 B11 (first complete version)
315fa77 Merge branch 'fix/backend-hardening'       B12: review round 1
3d60a9a Merge branch 'fix/frontend-session'        B12: review round 1
144ee77 Merge branch 'fix/ops-hardening'           B12: review round 1
e92e010 Merge branch 'evidence/final'              B10/B11: evidence re-run, report corrected
ccc6e7b Merge branch 'fix/restore-safety'          B12: review round 2
        Merge branch 'docs/final'                  this version of the report
        Merge branch 'fix/restore-keeps-version'   restore keeps the image version; tag v2.0.0
```

Each merge commit has one feature commit whose message explains *what* and *why*; every commit made with AI
assistance carries a `Co-Authored-By` trailer. The baseline is the annotated tag `v1.0-legacy`, the release `v2.0.0`.

## 5.2 Backend

`app/main.py` (FastAPI) and `app/storage.py` (SQLite) replace `server.py`. Compatibility was the main design constraint:
custom exception handlers reproduce the legacy error format (`{"error": "..."}`, status 400 instead of FastAPI's 422,
404 for unknown routes *and* methods, "Invalid JSON" for empty or unparseable bodies), and a catch-all handler keeps that
format even for unexpected errors. Request bodies are validated by Pydantic models with strict, length-limited strings,
which removes the whole class of crash bugs rather than the instances found. Endpoints are plain `def` functions, so
FastAPI runs them in a thread pool: a 50 ms Argon2 hash no longer blocks other requests. `GET /data` returns the JSON
document exactly as stored; every authenticated request costs one database query; tokens must carry an expiry; request
bodies are capped at 5 MB with a JSON 413 (a plain ASGI middleware, no per-request overhead); data that is not valid JSON
(NaN, Infinity) is rejected; the interactive API docs are opt-in (`API_DOCS=1`). Passwords are no longer logged.

Deliberate, documented differences from legacy: requests must declare `Content-Type: application/json` (the frontend
always did), and the CORS headers are gone (nginx makes everything same-origin).

## 5.3 Frontend

* **Build and API (D1, D2).** Assets are `import`ed, so Vite bundles them with content hashes; the API base is `/api`,
  proxied by Vite in development and by nginx in production.
* **Effects (D8, D9).** `effects.js` contains the explosion and firework code once; each sound file is loaded the first
  time it is played and reused afterwards.
* **State (D10–D13).** A pure reducer with explicit actions (`ADD_TXN`, `UPDATE_TXN`, `DELETE_TXN`, `ADD_TAG`,
  `DELETE_TAG`) derives the balance; `TransactionCard` is memoised and receives callbacks that only depend on `dispatch`,
  so typing re-renders one card.
* **Sessions (D12 and review findings, 6.7).** A login starts from a clean state; a save still waiting for its debounce
  is sent on logout, on login and when the page is hidden; results of requests from an earlier session are ignored;
  pages show "Loading…" (and Retry after a failure) until the data has arrived; only a 401 ends the session.
* **Duplicates (D8).** `AuthForm` serves Login and Register; `DateFilter` + `filterByDate` serve Dashboard and Stats.
* **Size (D14).** Stats (with Chart.js) is lazy-loaded; images resized to twice their display size as WebP (logo
  372 kB → 7 kB); only the woff2 font is shipped.

## 5.4 Containers and operations

Two images: `backend` (python:3.12-slim) and `web` (multi-stage: node:24-alpine builds, the official nginx:1.30-alpine
serves). Both apply OS security updates at build time and run as unprivileged users (`app`, `nginx`) with a read-only
root filesystem, all Linux capabilities dropped and `no-new-privileges`; only nginx is published. nginx re-resolves the
backend through Docker's DNS every 2 s, so recreating the backend (as a restore does) cannot leave a stale address.
Two configuration pitfalls worth recording: nginx does not inherit `add_header` into a `location` that sets its own
headers (security headers therefore live in a snippet included in every location), and `always` on a cache header also
caches error responses. `scripts/backup.sh` takes an online SQLite backup (mode 600, unique names); `scripts/restore.sh`
checks the file's integrity and schema before touching anything, aborts if the safety backup fails, restores as the app
user, waits until the API answers through nginx and puts the safety backup back if it does not.

## 5.5 Testing

| Level | Tool | Tests | What it guards |
|---|---|---|---|
| API contract (black-box HTTP) | pytest + httpx | 15 | behaviour the frontend relies on; runs against *any* server |
| Legacy-defect regression | pytest | 8 | defects of v1.0 (4 found in the assessment, 4 in the review); fail on legacy by design |
| Backend unit / integration | pytest | 12 | persistence across restart, signing key, token rules, limits, error format |
| Frontend unit / component | Vitest + Testing Library | 27 | reducer, filters, local time, hash compatibility, save logic, sessions, routing |
| End-to-end UI | Playwright (Chromium) | 4 | user journey, tags, charts, deep links, images, no CSP violations |
| Stack smoke test | curl | 7 checks | routing, headers, caching, auth through nginx |
| Security scans | Bandit, pip-audit, npm audit, Trivy | — | code, dependencies, container images |

| Run | Result |
|---|---|
| Contract + defect tests on v1.0-legacy | 15 passed, **8 failed** (`docs/evidence/pytest-backend-legacy.txt`) |
| All backend tests on v2.0 | 35 passed; coverage 99 % (lines and branches) |
| Frontend | 27 passed; line coverage 62 % (logic modules high; pages mainly covered by e2e) |
| e2e + smoke on the Compose stack | 4 passed; smoke 7/7 |
| Security scans | Bandit: no issues; pip-audit / npm audit: 0; Trivy: no fixable HIGH/CRITICAL in either image |

All from `docs/evidence/ci-local.log`. Two session tests were checked against the previous code: both fail there.

## 5.6 CI/CD

`.github/workflows/ci.yml` runs on every push and pull request: **backend** (tests with coverage, Bandit, pip-audit) and
**frontend** (lint, tests with coverage, build, `npm audit --audit-level=high`) in parallel, then **stack** (build
images, `docker compose up --wait`, Trivy image scan, smoke test, Playwright e2e). A pushed tag `v*` adds **release**:
versioned images are pushed to `ghcr.io`. Dependabot proposes weekly dependency updates, which go through the same
gates. `scripts/ci.sh` runs the same steps locally; its complete output is `docs/evidence/ci-local.log` (all checks
passed). The GitHub-hosted run follows when the repository is pushed.

# 6. Evaluation

## 6.1 Before / after

| Metric | v1.0-legacy | v2.0.0 |
|---|---|---|
| Known npm vulnerabilities | 21 (1 critical, 12 high) | 0 (0 critical, 0 high) |
| Outdated direct npm dependencies | 17 of 18 | 1 of 23 |
| Python dependencies declared / audited | none / no | 4 pinned / pip-audit: 0 |
| ESLint problems (project config) | 28 | 0 |
| Duplicated lines (jscpd) | 5.29 % (11 clones) | 1.58 % (3 clones) |
| Backend complexity: max / mean (radon CC) | 14 / 4.0 | 6 / 2.0 |
| Backend maintainability index (per module) | 42 | 64 / 55 |
| Non-blank lines: frontend / backend | 1316 / 137 | 1221 / 205 |
| Automated tests | 0 | 66 (35 backend, 27 frontend, 4 e2e) |
| Line coverage: backend / frontend | – | 99 % / 62 % |
| Main JS bundle (production build) | 399 kB (134 kB gzip)¹ | 295 kB (99 kB gzip) |
| First visit, login page² | 2,640 KB / 32 requests | 112 KB / 5 requests |
| Repeat visit (reload)² | 35 KB / 39 requests | 1 KB / 2 requests |

¹ The legacy production build does not work (images and sounds missing); its size is given for comparison only.
² Headless Chromium, empty cache. Legacy measured the only way it ran (Vite dev server, unbundled development build),
v2 through nginx — so these rows combine the build fix with the other changes. Raw data: `bench/results/`.
The duplication and complexity rows are not strictly like-for-like: the code base changed shape (more, smaller
modules), which by itself lowers the mean complexity; the maximum (14 → 6) is the more robust figure. The one
outdated v2 package is a types-only patch (`@types/react` 19.3.4) published *during* the project — dependency drift is
continuous, which is why Dependabot was configured.

## 6.2 Performance

All measurements: `bench/run_all.sh` (legacy from the `v1.0-legacy` tag, then v2), one final run, same machine, back to
back. Earlier runs with the same methods (superseded, not kept) showed the same picture, with individual values up to
about 25 % apart; the randomly chosen sounds also change step 3 of the network session from run to run.

![](img/render-keystroke.png){width=72%}

**Typing.** One edit of a transaction's amount (React render + commit + style/layout, median of 55 edits, production
builds of both versions in the same browser). Legacy grows linearly — every card re-renders — from 3.4 ms with 100
transactions to 24.9 ms with 2,000, crossing the 16.7 ms frame budget at roughly 1,300 transactions. v2 stays between
2.2 and 6.0 ms because only the edited card re-renders.

![](img/network.png){width=100%}

**Network.** A scripted visit (open the login page, open the dashboard with 20 transactions, type 50 characters,
delete 5 transactions, reload) transfers 2,927 KB in 106 requests on legacy and 185 KB in 13 requests on v2. The
repeat visit shows the caching policy: legacy revalidates 39 resources (`Cache-Control: no-cache`), v2 sends two
requests (`index.html` and the data) because content-hashed assets are cached as immutable.

**The audio hypothesis — refuted.** I expected the sounds to be re-downloaded on every keystroke (four `new Audio()`
per render). Measured (`bench/audio_probe.py`, `bench/results/audio-*.json`): zero audio loads while typing 50
characters, in Chromium *and* in Firefox — browsers reuse media by URL. The real costs were different: opening the
dashboard loaded the sound files 8 times in Chromium and 16 times in Firefox, whether or not anything was ever deleted,
and every reload revalidated them (14 requests). In v2, opening the dashboard loads no sound at all; a sound is fetched
the first time it is played (in the scripted session: 3 sounds, 70 KB) and then cached for a year. The fix was right;
the reason I had for it was wrong — measurement found the actual problem.

![](img/backend-throughput.png){width=100%}

**Backend.** *Login* runs Argon2id (64 MiB, 3 passes, ≈ 50 ms): legacy handles one at a time, 19 logins/s whatever the
load; v2 hashes in parallel: 34 logins/s from 4 clients on (then CPU-bound — Argon2 is expensive by design). With a single
client both are equal within measurement noise (19.2 vs 18.5/s); with 16 concurrent logins the median latency is higher
on v2 (474 vs 360 ms), because the hashes share the CPU instead of queuing.
*Robustness:* while one client holds an unfinished request, legacy serves **0** other requests in 5 s, v2 serves 369.
*The trade-off:* for a trivial request (`GET /data`, 50 transactions) one FastAPI worker manages 1,386 requests/s at
32 clients against 5,179 for the bare stdlib server (p95 latency 31 ms vs 1 ms) — per-request framework overhead
(validation, dependency injection, thread-pool hand-off) in one Python process. Writes are slower still (1,042/s vs
4,882/s), most likely because v2 *writes to disk* while legacy wrote to a dict that was lost on restart. In context: a
user editing transactions causes at most about one save per second (debounced), so one worker is three orders of
magnitude above need. And v2 scales out: with 4 worker processes it serves 5,314 requests/s — the ceiling of the
single-threaded load client (≈ 5,000/s), so both versions are client-bound there. Legacy *cannot* use a second process
at all: its data lives in one process's memory. The shipped default is 2 workers.

## 6.3 Success criteria

| # | Criterion | Result | Met |
|---|---|---|---|
| O1 | one command, one port, smoke test passes | `docker compose up --wait`; smoke 7/7; e2e 4/4 on the stack | yes |
| O2 | data and sessions survive restart/redeploy | automated restart test; restart and `down`/`up` in the rehearsal log | yes |
| O3 | 0 known high/critical vulnerabilities, enforced | npm audit 0, pip-audit 0, Trivy 0 fixable HIGH/CRITICAL; all gate CI | yes |
| O4 | same contract on both; defects fixed | contract 15/15 on v1.0 and v2.0; defect tests 0/8 → 8/8 | yes |
| O5 | lint clean, less duplication/complexity, tests | ESLint 28 → 0; duplication 5.29 % → 1.58 %; max CC 14 → 6; 0 → 66 tests | yes |
| O6 | typing < 16.7 ms at 2,000; fewer bytes; login not slower | 24.9 → 6.0 ms; 2,927 → 185 KB per session; logins 19 → 34/s (equal for a single client) | yes, with the documented trade-offs (6.2) |
| O7 | CI, release by tag, rollback rehearsed | workflow + local run log; release job; rehearsal log | yes (GitHub-hosted run after push) |

## 6.4 Security

*Fixed:* known dependency vulnerabilities 21 → 0; fixable HIGH/CRITICAL image vulnerabilities 9 + 3 (first build) → 0
(`docs/evidence/trivy.txt`);
audits, Bandit and Trivy are CI gates. Passwords no longer logged, token no longer in the console; typed validation
instead of crashes; tokens must expire; request bodies limited to 5 MB in nginx *and* the backend (legacy read any
`Content-Length` into memory); one idle client can no longer block the server; CORS `*` gone (same origin); the
backend is not published; containers run as non-root with read-only root filesystems and no capabilities;
Content-Security-Policy (no inline scripts), `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy`, no nginx version
banner; API docs off by default; the signing key is generated at runtime, never in the repository.

*Remaining risks, accepted for this scope and listed in the roadmap:*

| Risk | Why it matters | Mitigation / next step |
|---|---|---|
| No TLS | credentials travel in clear; the SHA-256 pre-hash is password-equivalent, not a protection | terminate HTTPS in front of nginx |
| No rate limiting on `/login` | online password guessing | `limit_req` in nginx or app-level lockout |
| Parallel Argon2 (64 MiB each) | a login flood can exhaust memory | cap concurrent hashes (semaphore) |
| Signing key in the database unless `SECRET_KEY` is set | a leaked backup allows forging tokens | set `SECRET_KEY` in production (README); backups are mode 600 |
| JWT in `localStorage` | readable by any XSS | CSP blocks inline scripts; HttpOnly cookie later |
| Whole-document saves | two open tabs: last write wins | per-transaction endpoints |
| Account enumeration | `register` says "User already exists"; login is faster for unknown users | inherent in the unchanged contract |
| `style-src 'unsafe-inline'` | weaker CSP for styles | needed by React inline styles; move styles to CSS |

## 6.5 Migration and rollback

**Data migration.** None was needed: v1.0 kept everything in memory, so every v1.0 restart already started empty.
The new backend accepts exactly what the old client sends — identical HTTP contract (15 contract tests) and the same
client-side SHA-256 digest (unit test with the value produced by the legacy library) — and stores passwords in the
same Argon2id format. The database records a schema version (`PRAGMA user_version = 1`), so future migrations can be
detected and run after a backup.

**Validation criteria for a release:** CI green (tests, linters, audits, scans); after deployment the smoke test
passes. **Rollback triggers:** smoke test fails; errors in the logs; a data problem reported.

**Procedure** (README): `scripts/backup.sh` → `APP_VERSION=x.y.z docker compose up -d` → `scripts/smoke.sh` → on failure
`APP_VERSION=<previous> docker compose up -d --no-build` → only if data is affected, `scripts/restore.sh <backup>`.

**Rehearsal** (`docs/evidence/rollback-rehearsal.log`, script alongside): deploy 2.0.0; create a user with data;
restart the backend, then `docker compose down` and `up` — data and login survive both; back up; deploy a deliberately
broken 2.0.1 (nginx forwards `/api` to a wrong port). Both containers reported *healthy*, but the smoke test failed at
`/api/health`; rolling back to the 2.0.0 images took 12.6 s without a rebuild; the smoke test passed and the user's
data and token were intact. Finally a simulated data problem (wrong data saved) was undone with `restore.sh`.
Lesson: container health checks alone would have shipped the broken release — the end-to-end smoke test is the real
release gate. A rollback to v1.0-legacy is possible (`git checkout v1.0-legacy`) but brings back the defects; the data
volume stays untouched for the next roll-forward.

## 6.6 Threats to validity and limitations

* **One machine, one final run.** Absolute numbers are specific to this laptop; legacy and v2 were measured back to
  back with the same scripts, so the comparison holds better than the absolute values.
* **Load generator.** ApacheBench is single-threaded and saturates near 5,000 requests/s; above that both versions
  are client-bound.
* **Unequal network baseline.** Legacy could only be measured on the dev server (Section 6.1, note ²).
* **Two of my own measurement errors, found and fixed.** (1) A benchmark run measured a stale 4-worker server left from
  a manual test instead of the 1-worker configuration — killing one process does not stop uvicorn's workers. The
  runner now kills whole process groups and refuses to start on a busy port. (2) The first keystroke method waited for
  the next browser task, which sometimes queued behind a frame: results were bimodal (2 ms / 32 ms). The current
  method waits only for React's microtask flush and checks that the update was committed. Both errors surfaced only
  because results disagreed between repeated runs — repetition is part of the method.
* **Coverage.** Frontend unit tests cover 62 % of lines; pages are covered mostly by the e2e tests, which run in
  Chromium only. The audio probe used Chromium and Firefox.
* **CI evidence** is local until the repository is pushed.
* **Effort.** The "actual" column measures AI-assisted work, not the author's review time (planned for 15–16 Dec);
  estimating AI-assisted work remains an open question.

## 6.7 Independent review

Self-written tests only check what their author thought of. After the first complete version, four reviewers with no
access to my reasoning (fresh AI agents, each given only the repository, the assignment and a scope: backend,
frontend, operations/CI/benchmarks, documentation) were asked to find defects and to prove each with a reproduction.
They found no critical issue, but real ones:

| Finding (reproduced by the reviewer) | Fix | Evidence |
|---|---|---|
| Logging in as user B while user A's unsaved state was pending could save A's data into B's account | login starts a clean state; pending saves are tied to their session | session test fails on the old code |
| Edits made less than 1 s before logging out were lost (also in legacy) | pending save sent on logout and page hide | session test fails on the old code |
| After the backend was recreated with a new IP, nginx kept the old one: `/api` returned 502 | DNS re-resolution in nginx | backend recreated with a new IP; restore rehearsal |
| 404s under `/assets/` were cacheable for a year | cache header only on success | smoke/manual check |
| Tokens without expiry accepted; NaN stored as invalid JSON; a lone Unicode surrogate gave a plain-text 500; `/data/` redirected to an internal URL | stricter validation, catch-all handler | 4 new defect tests, 5 unit tests |
| Report claims without evidence (restore rehearsal, frontend coverage, Firefox), wrong counts (17 of 17), overstatements | evidence added, text corrected | this report |

Two of my fixes introduced new problems, caught by checking the fixes as hard as the features: an "unprivileged" nginx
base image turned out to lag behind and carried four critical nginx vulnerabilities (Trivy) — replaced by the official
image run as a non-root user; and the new safety backup in `restore.sh` could overwrite the very file being restored
when both were made within the same second — caught by a restore test with a fresh user, fixed with unique names.
A second, smaller review round (one code and one documentation reviewer) confirmed all fixes and found two more defects,
both in `restore.sh`: a failing safety backup did not stop the restore, and the validation only checked the file
header, so a corrupt file could replace the database with no way back. Both were fixed (integrity and schema check
before any change, abort without a safety copy, automatic revert if the restored database does not come up) and tested
in six scenarios: normal restore, corrupt file, foreign SQLite file, backend stopped, relative path, forced failure
with automatic revert. The documentation reviewer's remaining corrections were applied.

# 7. Conclusions

All seven objectives were met — O6 with explicitly documented trade-offs. The app now deploys with one command,
keeps its data, has no known vulnerable dependencies or fixable image vulnerabilities, is covered by 66 automated tests
plus a smoke test and four security scanners, and is measurably faster where users feel it (typing, page weight,
logins under load).

Four lessons carry beyond this project. **First**, characterization tests written *before* any change turned the
riskiest step — replacing the backend implementation — into a verifiable one: the same contract tests pass on both
servers. **Second**, measurement corrected assumptions three times: my hypothesis about the audio was wrong (the legacy
"optimisation" that caused the problem had never been measured either), and two of my own benchmark methods were
distorted until repeated runs exposed them. **Third**, an independent review found what self-testing missed — two
data-loss bugs and a deployment bug — and fixes need the same scrutiny as features. **Fourth**, modernisation is a
trade: a framework costs per-request CPU but buys validation, durability and horizontal scaling; such costs belong in
the report, not hidden behind a favourable chart.

Recommended next steps, in order: HTTPS; login rate limiting and a cap on concurrent Argon2 hashes; per-transaction API
endpoints; TypeScript; pin base images by digest; let Dependabot plus CI keep the dependencies current.

# References

1. Python Software Foundation. *http.server — HTTP servers* (security warning). docs.python.org/3/library/http.server.html
2. OWASP. *Password Storage Cheat Sheet* (Argon2id). cheatsheetseries.owasp.org
3. Vite. *Static Asset Handling*; *Building for Production*. vite.dev/guide
4. React. *memo*; *Keeping Components Pure*. react.dev/reference
5. Remix Software. *React Router v8.0.0 changelog*. github.com/remix-run/react-router
6. Chikofsky, E. J., Cross, J. H. (1990). Reverse engineering and design recovery: a taxonomy. *IEEE Software* 7(1).
7. Feathers, M. (2004). *Working Effectively with Legacy Code* (characterization tests). Prentice Hall.
8. Fowler, M. (2018). *Refactoring*, 2nd ed. Addison-Wesley.
9. Preston-Werner, T. *Semantic Versioning 2.0.0*. semver.org

# Appendix A. Use of AI

As allowed by the instructor (course chat, 14 Dec 2026), AI assistance (Claude, Anthropic) was used throughout: code
analysis, implementation, tests, benchmarks, diagrams, this report and the slides. Every commit made with it carries a
`Co-Authored-By` trailer (merge commits excepted). The author set the scope and priorities and approved the key
decisions (FastAPI + SQLite, Docker + nginx, local-only work); the results are checked by the automated tests, the CI
script, the benchmarks and an independent review (Section 6.7), and the author reviews every change before the defense
(planned 15–16 Dec). The evidence files are in the repository.
