"""Small single-process login service for self-hosted installations."""

import getpass
import hashlib
import hmac
import re
import secrets
import time
import tomllib
from collections import deque
from pathlib import Path
from threading import Lock
from urllib.parse import parse_qs

from fastapi import HTTPException, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pricescout_collectors.policy import valid_groups
from starlette.concurrency import run_in_threadpool

COOKIE = "pricescout_session"
TTL = 12 * 3600
_sessions: dict[str, tuple[str, str, float]] = {}
_attempts: deque[float] = deque()
_hash_lock = Lock()


def password_hash(password: str, salt: str | None = None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(
        password.encode(),
        salt=bytes.fromhex(salt),
        n=2**17,
        r=8,
        p=1,
        maxmem=256 * 1024**2,
    )
    return f"scrypt${salt}${digest.hex()}"


def users(path: Path):
    with path.open("rb") as stream:
        entries = tomllib.load(stream)["users"]
    for entry in entries.values():
        if not valid_groups(entry["groups"]) or not re.fullmatch(
            r"scrypt\$[0-9a-f]{32}\$[0-9a-f]{128}", entry["password_hash"]
        ):
            raise ValueError("Invalid user")
    return entries


def credentials(request: Request):
    header = request.headers.get("authorization")
    if header is None:
        return request.cookies.get(COOKIE, "")
    scheme, _, token = header.partition(" ")
    return token if scheme.lower() == "bearer" else ""


def secure(request, origin):
    return bool(
        origin
        or request.url.scheme == "https"
        or (
            request.client
            and request.client.host in {"127.0.0.1", "::1"}
            and request.url.hostname in {"localhost", "127.0.0.1", "::1"}
        )
    )


def groups(request: Request, path: Path, origin: str):
    token = credentials(request)
    session = _sessions.get(token)
    if session and secure(request, origin) and path.exists():
        name, stored, expires = session
        entry = users(path).get(name)
        if expires > time.monotonic() and entry and entry["password_hash"] == stored:
            return set(entry["groups"])
        _sessions.pop(token, None)
    if "authorization" in request.headers:
        raise HTTPException(401)
    return set()


def verify(entry, password):
    stored = (
        entry["password_hash"] if entry else "scrypt$" + "00" * 16 + "$" + "00" * 64
    )
    if not _hash_lock.acquire(blocking=False):
        raise HTTPException(429)
    try:
        actual = password_hash(password, stored.split("$")[1])
        return hmac.compare_digest(actual, stored) and bool(entry)
    finally:
        _hash_lock.release()


def register(app, root, origin):
    path = root / "users.toml"

    @app.api_route("/login", methods=["GET", "POST"], include_in_schema=False)
    @app.api_route("/logout", methods=["GET", "POST"], include_in_schema=False)
    async def login(request: Request):
        if not path.exists():
            raise HTTPException(404)
        if not secure(request, origin):
            raise HTTPException(403, "HTTPS required")
        logout = request.url.path == "/logout"
        if request.method == "GET":
            fields = """<label>User <input required name=username autocomplete=username></label>
            <label>Password <input required type=password name=password autocomplete=current-password></label>"""
            return HTMLResponse(f"""<!doctype html><html lang=en><meta charset=utf-8>
            <meta name=viewport content="width=device-width, initial-scale=1"><title>PriceScout</title>
            <style>:root{{color-scheme:light dark;font:1rem system-ui}}form{{margin:12vh auto;width:min(90%,21rem)}}
            input,button{{display:block;box-sizing:border-box;width:100%;padding:.75rem;font:inherit;margin:.5rem 0 1rem;border:1px solid #888;border-radius:.7rem}}
            button{{background:#b4f5e8;color:#142921;font-weight:bold}}</style>
            <form method=post><h1>PriceScout</h1>{"" if logout else fields}
            <button>{"Sign out" if logout else "Sign in"}</button></form></html>""")
        expected = origin or str(request.base_url).rstrip("/")
        if request.headers.get("origin", expected) != expected:
            raise HTTPException(403)
        if logout:
            if (
                "authorization" not in request.headers
                and "origin" not in request.headers
            ):
                raise HTTPException(403)
            _sessions.pop(credentials(request), None)
            if "authorization" in request.headers:
                return Response(status_code=204)
            response = RedirectResponse("/", 303)
            response.delete_cookie(COOKIE)
            return response
        size = request.headers.get("content-length", "")
        if (
            not size.isdigit()
            or len(size) > 4
            or int(size) > 4096
            or "transfer-encoding" in request.headers
        ):
            raise HTTPException(413)
        kind = request.headers.get("content-type", "").split(";")[0]
        if kind == "application/x-www-form-urlencoded":
            if "origin" not in request.headers:
                raise HTTPException(403)
            payload = {
                k: v[0]
                for k, v in parse_qs(
                    (await request.body()).decode(errors="replace")
                ).items()
            }
        elif kind == "application/json":
            try:
                payload = await request.json()
            except (ValueError, RecursionError):
                raise HTTPException(400) from None
        else:
            raise HTTPException(415)
        if not isinstance(payload, dict) or not all(
            isinstance(payload.get(k), str) and payload[k]
            for k in ("username", "password")
        ):
            raise HTTPException(400)
        now = time.monotonic()
        while _attempts and now - _attempts[0] >= 60:
            _attempts.popleft()
        if len(_attempts) >= 12:
            raise HTTPException(429)
        _attempts.append(now)
        name = payload["username"]
        entry = users(path).get(name)
        if not await run_in_threadpool(verify, entry, payload["password"]):
            raise HTTPException(401, "Invalid credentials")
        while len(_sessions) >= 256:
            del _sessions[next(iter(_sessions))]
        token = secrets.token_urlsafe(32)
        _sessions[token] = (name, entry["password_hash"], now + TTL)
        if kind == "application/json":
            return {"access_token": token, "token_type": "bearer", "expires_in": TTL}
        response = RedirectResponse("/", 303)
        response.set_cookie(
            COOKIE, token, max_age=TTL, secure=True, httponly=True, samesite="lax"
        )
        return response


if __name__ == "__main__":
    password = getpass.getpass()
    if not password or password != getpass.getpass("Confirm password: "):
        raise SystemExit("Passwords must match and be nonempty")
    print(password_hash(password))
