"""Coin Creeper API (v2): FastAPI + SQLite.

Keeps the exact HTTP contract of the legacy http.server backend
(see tests/test_api_contract.py), including the {"error": "..."} format.
"""

import os
import time
from pathlib import Path
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field, StrictStr, field_validator
from starlette.exceptions import HTTPException

from .storage import Storage

TOKEN_TTL_SECONDS = 60 * 60
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", 5_000_000))
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

store = Storage(DATA_DIR / "coin-creeper.db")
hasher = PasswordHasher()


def _load_secret_key() -> str:
    """SECRET_KEY from the environment, else a key generated once and stored in the
    database, so tokens stay valid across restarts, redeploys and worker processes.
    (Database backups then contain the key: set SECRET_KEY in production.)"""
    return os.environ.get("SECRET_KEY") or store.secret_key()


SECRET_KEY = _load_secret_key()

# Interactive API docs (/docs, /openapi.json) only when API_DOCS=1: the docs page
# loads Swagger UI from a CDN and is not part of the legacy contract.
_docs = os.environ.get("API_DOCS") == "1"
app = FastAPI(
    title="Coin Creeper API", version="2.0.0", root_path=os.environ.get("ROOT_PATH", ""),
    docs_url="/docs" if _docs else None, redoc_url=None, openapi_url="/openapi.json" if _docs else None,
    redirect_slashes=False,  # legacy: /data/ is simply 404, not a redirect
)


class BodySizeLimit:
    """Rejects requests whose Content-Length exceeds the limit (plain ASGI: no per-request
    overhead of BaseHTTPMiddleware). nginx enforces the same limit for chunked bodies."""

    def __init__(self, app, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            length = dict(scope["headers"]).get(b"content-length", b"0")
            if not length.isdigit() or int(length) > self.limit:
                await JSONResponse({"error": "Request too large"}, status_code=413)(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(BodySizeLimit, limit=MAX_BODY_BYTES)


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


@app.exception_handler(ApiError)
def _api_error(_: Request, exc: ApiError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
def _validation_error(request: Request, exc: RequestValidationError):
    errors = exc.errors()
    if any(e["type"] == "json_invalid" or (e["type"] == "missing" and tuple(e["loc"]) == ("body",)) for e in errors):
        message = "Invalid JSON"  # unparseable or empty body, as in legacy
    elif request.url.path in ("/register", "/login"):
        message = "Invalid email or password"
    else:
        message = "Invalid data"
    return JSONResponse({"error": message}, status_code=400)


@app.exception_handler(HTTPException)
def _http_error(_: Request, exc: HTTPException):
    # Legacy answered every unknown route (and method) with 404 Not Found.
    if exc.status_code in (404, 405):
        return JSONResponse({"error": "Not Found"}, status_code=404)
    if exc.status_code == 400:  # FastAPI could not parse the body (e.g. nested too deeply)
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)


@app.exception_handler(Exception)
def _unexpected_error(_: Request, exc: Exception):
    # Keep the {"error": ...} contract even for bugs; the traceback still goes to the log.
    return JSONResponse({"error": "Internal server error"}, status_code=500)


class Credentials(BaseModel):
    email: StrictStr = Field(min_length=1, max_length=320)
    password: StrictStr = Field(min_length=1, max_length=1024)

    @field_validator("email", "password")
    @classmethod
    def _utf8_encodable(cls, value: str) -> str:
        value.encode("utf-8")  # a lone surrogate ("\ud800") raises UnicodeEncodeError -> 400
        return value


def create_token(email: str) -> str:
    return jwt.encode({"email": email, "exp": int(time.time()) + TOKEN_TTL_SECONDS}, SECRET_KEY, algorithm="HS256")


def token_email(authorization: str = Header(default="")) -> str:
    """Email from a valid Bearer token. Whether that user still exists is checked
    by the data query itself (one database round trip per request)."""
    if not authorization.startswith("Bearer "):
        raise ApiError(401, "No token")
    try:
        claims = jwt.decode(authorization.split(" ", 1)[1], SECRET_KEY, algorithms=["HS256"],
                            options={"require": ["exp", "email"]})
    except jwt.InvalidTokenError:
        raise ApiError(401, "Invalid token")
    if not isinstance(claims["email"], str):
        raise ApiError(401, "Invalid token")
    return claims["email"]


# Endpoints are plain `def`: FastAPI runs them in a thread pool, so slow
# Argon2 hashing in one request does not block the others.

@app.post("/register")
def register(creds: Credentials):
    empty = {"balance": 0, "transactions": [], "tags": []}
    if not store.create_user(creds.email, hasher.hash(creds.password), empty):
        raise ApiError(400, "User already exists")
    return {"token": create_token(creds.email)}


@app.post("/login")
def login(creds: Credentials):
    stored = store.password_hash(creds.email)
    if stored is None:
        raise ApiError(401, "Invalid credentials")
    try:
        hasher.verify(stored, creds.password)
    except (VerificationError, InvalidHashError):
        raise ApiError(401, "Invalid credentials")
    return {"token": create_token(creds.email)}


@app.get("/data")
def get_data(email: str = Depends(token_email)):
    stored = store.get_data_json(email)
    if stored is None:
        raise ApiError(401, "Invalid token")
    # Already JSON in the database: send as-is instead of decoding and re-encoding.
    return Response(stored, media_type="application/json")


@app.post("/data")
def set_data(data: dict[str, Any], email: str = Depends(token_email)):
    try:
        saved = store.set_data(email, data)
    except ValueError:  # NaN / Infinity: not valid JSON, would break every later GET
        raise ApiError(400, "Invalid data")
    if not saved:
        raise ApiError(401, "Invalid token")
    return {"success": True}


@app.get("/health")
def health():
    store.ping()
    return {"status": "ok"}
