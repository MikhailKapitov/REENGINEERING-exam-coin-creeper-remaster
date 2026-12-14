# MikhailAndNodirbek (MAN) CoinCreeper 🪙🧟 — re-engineered

🪙 Simplistic Coin-Keeper-like finance manager: transactions, tags, pie charts, 💣 explosions.

Originally our uni frontend exam project (May 2025, tag [`v1.0-legacy`](../../tree/v1.0-legacy)).
This version is the **SFT7303 Software Development Management and Reengineering** final project:
same app, same look, same API, re-engineered underneath.

| | v1.0-legacy | v2.0.0 |
|---|---|---|
| Run it | Vite dev server + `python server.py` (no prod build worked) | `docker compose up` — one port |
| Backend | `http.server`, single thread, data in memory | FastAPI + SQLite, thread pool / workers |
| Frontend deps | 21 known vulnerabilities, 17/17 outdated | 0 vulnerabilities, all current |
| Tests / CI | none | 23 backend + 20 frontend + 3 e2e, GitHub Actions |

Details and measurements: [`docs/REPORT.pdf`](docs/REPORT.pdf) · slides: [`docs/slides.pdf`](docs/slides.pdf) (`.odp` alongside).

## Quick start

Requirements: Docker with the Compose plugin.

```bash
docker compose up --build -d      # http://localhost:8080
scripts/smoke.sh                  # optional: check the running stack
docker compose down               # stop (data is kept in the 'data' volume)
```

| Path | What |
|---|---|
| `http://localhost:8080/` | the app |
| `http://localhost:8080/api/*` | the API (`/register`, `/login`, `/data`, `/health`) |
| `http://localhost:8080/api/docs` | interactive API documentation |

Configuration (environment variables or a `.env` file next to `compose.yaml`):

| Variable | Default | Meaning |
|---|---|---|
| `PORT` | `8080` | host port of the app |
| `WEB_CONCURRENCY` | `2` | backend worker processes |
| `SECRET_KEY` | *(generated)* | token signing key; if unset, generated once and stored in the database |
| `APP_VERSION` | `latest` | image tag, used for rollback (below) |

## Development

```bash
# backend (Python 3.12)
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000        # data in backend/data/

# frontend (Node 24) — another terminal; /api is proxied to :8000
cd frontend
npm ci
npm run dev                                       # http://localhost:5173
```

## Tests and checks

```bash
cd backend && pytest --cov=app                    # API contract, legacy-defect regressions, unit
cd frontend && npm run lint && npm test           # ESLint, Vitest
APP_URL=http://localhost:8080 pytest e2e          # Playwright UI tests against a running stack
scripts/ci.sh                                     # everything CI does, locally (own compose project, port 18080)
```

The backend contract tests are black-box HTTP tests: `API_URL=http://localhost:8000 pytest tests/test_api_contract.py`
runs them against any server, including the legacy one.

CI: [`.github/workflows/ci.yml`](.github/workflows/ci.yml) — tests, linters, dependency audits, then the whole stack
with smoke + e2e tests. Pushing a tag `v*` also publishes versioned images to `ghcr.io`.

## Operations

**Backup / restore** (online, safe while running):

```bash
scripts/backup.sh                         # -> backups/coin-creeper-<timestamp>.db
scripts/restore.sh backups/<file>.db      # stops the backend, restores, starts it again
```

**Release and rollback.** Build every release with its version tag, so earlier images stay available:

```bash
git checkout v2.0.0 && APP_VERSION=2.0.0 docker compose build      # release
scripts/backup.sh                                                   # always before deploying
APP_VERSION=2.0.0 docker compose up -d                              # deploy
APP_VERSION=<previous> docker compose up -d --no-build              # rollback: previous images, same data volume
scripts/restore.sh backups/<file>.db                                # only if the data itself must go back
```

The database carries a schema version (`PRAGMA user_version`, currently 1) for future migrations.

**Dependency updates.** Python dependencies are pinned in `backend/requirements*.txt`, npm ones locked in
`package-lock.json`. Update on a branch, run `scripts/ci.sh`; CI fails on known high/critical vulnerabilities.

## Benchmarks

`bench/run_all.sh` re-runs all before/after benchmarks (legacy from the `v1.0-legacy` tag vs. this version),
`python bench/plot.py` draws the charts into `docs/img/`. Raw results: `bench/results/`.

## Credits and AI use

- Sounds: [Minecraft Wiki](https://minecraft.wiki/w/Category:Explosion_sounds); font: Minecraft Rus.
- v1.0 by Mikhail Kapitov and Nodirbek Umarov. v2.0 re-engineering by Mikhail Kapitov, with AI assistance
  (Claude, Anthropic) for code analysis, implementation, tests, benchmarks and documentation, as permitted by
  the instructor. All results were checked by running the tests and benchmarks in this repository.
