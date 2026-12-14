# Changelog

Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions: [Semantic Versioning](https://semver.org/).
The HTTP API is the compatibility boundary: v2.0.0 keeps the v1.0 contract unchanged.

## [2.0.0] — 2026-12-15

Re-engineering release (SFT7303 final project). Same UI, same API.

### Added
- Docker Compose deployment on one port: nginx serves the app and proxies `/api/*` to the backend.
- SQLite persistence: accounts, data and the token signing key survive restarts and redeploys.
- Tests: 12 API contract tests (pass on v1.0 and v2.0), 4 regression tests for v1.0 defects,
  7 backend unit tests, 20 frontend unit/component tests, 3 Playwright end-to-end tests, a stack smoke test.
- CI (GitHub Actions) with dependency audits; tag `v*` publishes images to ghcr.io. `scripts/ci.sh` runs it locally.
- `scripts/backup.sh` / `scripts/restore.sh`; `/health` endpoint; interactive API docs at `/api/docs`.
- Benchmarks (`bench/`) comparing v1.0 and v2.0.

### Changed
- Backend: `http.server` → FastAPI + uvicorn (thread pool, optional worker processes).
- Frontend dependencies upgraded (Vite 8, React 19.3, ESLint 10, …); `react-router-dom` 7 → `react-router` 8;
  `crypto-js` → `@noble/hashes` (byte-identical SHA-256, existing passwords keep working).
- Frontend state: reducer actions, memoized transaction cards, Stats page lazy-loaded.
- Images resized to display size (WebP), font shipped as woff2 only; sounds loaded on first use.
- API base URL is `/api` (same origin) instead of `http://localhost:8000`.

### Fixed
- Production build left out all images and sounds (paths only worked on the dev server).
- Backend crashed on a missing password or a non-string email; accepted non-object data.
- One idle connection blocked the single-threaded backend for everyone.
- Passwords were printed to the server log; the token was printed to the browser console.
- New transactions got the UTC time instead of local time.
- Any network error logged the user out; after a failed load an edit could overwrite server data.

### Removed
- Unused files (`App.css`, `index.css`, `static_version.html`, template SVGs), IE-era font formats.

## [1.0-legacy] — 2025-05-13

Frontend exam version by Mikhail Kapitov and Nodirbek Umarov (tag `v1.0-legacy`).
