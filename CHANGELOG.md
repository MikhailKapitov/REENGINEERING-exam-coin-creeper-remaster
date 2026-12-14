# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [Semantic Versioning](https://semver.org/).
The HTTP API is the compatibility boundary: v2.0.0 keeps the v1.0 contract unchanged.

## [2.0.0] — 2026-12-15

Re-engineering release (SFT7303 final project). Same UI, same API.

### Added
- Docker Compose deployment on one port: nginx serves the app and proxies `/api/*` to the backend.
- SQLite persistence: accounts, data and the token signing key survive restarts and redeploys.
- Tests: API contract tests (pass on v1.0 and v2.0), regression tests for v1.0 defects, backend unit tests,
  frontend unit/component tests, Playwright end-to-end tests, a stack smoke test.
- CI (GitHub Actions) with coverage, Bandit, dependency audits and a Trivy image scan; tag `v*` publishes images to
  ghcr.io. `scripts/ci.sh` runs the same steps locally. Dependabot configuration.
- `scripts/backup.sh` / `scripts/restore.sh`; `/health` endpoint; optional API docs at `/api/docs` (`API_DOCS=1`).
- Benchmarks (`bench/`) comparing v1.0 and v2.0.

### Changed
- Backend: `http.server` → FastAPI + uvicorn (thread pool, optional worker processes).
- Frontend dependencies upgraded (Vite 8, React 19.3, ESLint 10, …); `react-router-dom` 7 → `react-router` 8;
  `crypto-js` → `@noble/hashes` (byte-identical SHA-256, existing passwords keep working).
- Frontend state: reducer actions, memoized transaction cards, Stats page lazy-loaded.
- Images resized to display size (WebP), font shipped as woff2 only; sounds loaded on first use.
- API base URL is `/api` (same origin) instead of `http://localhost:8000`; CORS headers removed (not needed).
- Requests must declare `Content-Type: application/json` (the frontend always did); bodies are limited to 5 MB.
- Pages wait for the user's data ("Loading…", Retry after a failed load); `/login` redirects when logged in.
- Tag names are trimmed; whitespace-only names are ignored.
- Containers run as unprivileged users with read-only root filesystems and no capabilities.

### Fixed
- Production build left out all images and sounds (paths only worked on the dev server).
- Backend crashed on a missing password or a non-string email; accepted non-object data.
- One idle connection blocked the single-threaded backend for everyone.
- Passwords were printed to the server log; the token was printed to the browser console.
- New transactions got the UTC time instead of local time.
- Any network error logged the user out; after a failed load an edit could overwrite server data.
- Found by independent review: logging in as another user while a session was open could save the previous user's
  data into the new account; edits made less than a second before logging out were lost; nginx kept a stale backend
  IP after the backend was recreated (502); 404s under `/assets/` were cacheable for a year; tokens without expiry
  were accepted; NaN/Infinity were stored as invalid JSON; a lone Unicode surrogate caused a plain-text 500;
  `/data/` redirected to an internal URL; `restore.sh` could replace the database with a corrupt file without a
  safety copy (second review round).

### Removed
- Unused files (`App.css`, `index.css`, `static_version.html`, template SVGs), IE-era font formats.

## [1.0-legacy] — 2025-05-13

Frontend exam version by Mikhail Kapitov and Nodirbek Umarov (tag `v1.0-legacy`).
