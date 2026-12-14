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
from pydantic import BaseModel, StrictStr
from starlette.exceptions import HTTPException

from .storage import Storage

TOKEN_TTL_SECONDS = 60 * 60
DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

store = Storage(DATA_DIR / "coin-creeper.db")
hasher = PasswordHasher()


def _load_secret_key() -> str:
    """SECRET_KEY from the environment, else a key generated once and stored in the
    database, so tokens stay valid across restarts, redeploys and worker processes."""
    return os.environ.get("SECRET_KEY") or store.secret_key()


SECRET_KEY = _load_secret_key()

app = FastAPI(title="Coin Creeper API", version="2.0.0", root_path=os.environ.get("ROOT_PATH", ""))


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        self.status, self.message = status, message


@app.exception_handler(ApiError)
def _api_error(_: Request, exc: ApiError):
    return JSONResponse({"error": exc.message}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
def _validation_error(request: Request, exc: RequestValidationError):
    if any(e["type"] == "json_invalid" for e in exc.errors()):
        message = "Invalid JSON"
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
    return JSONResponse({"error": str(exc.detail)}, status_code=exc.status_code)


class Credentials(BaseModel):
    email: StrictStr
    password: StrictStr


def create_token(email: str) -> str:
    return jwt.encode({"email": email, "exp": int(time.time()) + TOKEN_TTL_SECONDS}, SECRET_KEY, algorithm="HS256")


def token_email(authorization: str = Header(default="")) -> str:
    """Email from a valid Bearer token. Whether that user still exists is checked
    by the data query itself (one database round trip per request)."""
    if not authorization.startswith("Bearer "):
        raise ApiError(401, "No token")
    try:
        return jwt.decode(authorization.split(" ", 1)[1], SECRET_KEY, algorithms=["HS256"])["email"]
    except (jwt.InvalidTokenError, KeyError):
        raise ApiError(401, "Invalid token")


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
    if not store.set_data(email, data):
        raise ApiError(401, "Invalid token")
    return {"success": True}


@app.get("/health")
def health():
    store.ping()
    return {"status": "ok"}
