"""Authentication for the WASHEEJ MVP. SYNTHETIC DEMO PRODUCT: not connected to any bank identity system.

Scope (deliberately small, standard library only):
  * OFF by default (WASHEEJ_AUTH unset): the API behaves exactly as before, so existing tests and the classic UI are unaffected.
  * ON (WASHEEJ_AUTH=on): every /api/* route (except /api/auth/*) and the RM report downloads need a valid session cookie.
  * Accounts live in a local JSON file (data/auth/users.json, or WASHEEJ_USERS). Passwords are stored only as salted scrypt hashes.
    There are NO built-in credentials. Create an account:  python -m washeej.api.auth add rm@example.test "Name"
  * Demo access (WASHEEJ_DEMO=1): POST /api/auth/demo opens a clearly labelled, time-limited DEMO session without a password,
    for judges. It is a different session type ("demo": true) and is refused unless WASHEEJ_DEMO is set.
  * Demo perspectives (platform mode, WASHEEJ_DEMO_PERSPECTIVES=1, off by default): POST /api/auth/demo/as signs this
    machine's browser in as one of five fixed SYNTHETIC demonstration accounts, without a password. NEVER enable it on
    a host other people can reach: it hands out the administrator account.
  * Sessions: HttpOnly, SameSite=Lax cookie holding a signed payload (HMAC-SHA256). The signing key is WASHEEJ_AUTH_SECRET or,
    if unset, random per process (all sessions end when the server restarts).
  * Login attempts are rate-limited per client and account; wrong user and wrong password give the same answer and take similar time.
  * State-changing requests whose Origin header names another host are refused (basic CSRF guard).
Not covered: password reset, MFA, roles beyond a label, audit of logins, TLS (put the server behind HTTPS before real use).
"""
from __future__ import annotations

import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import time
from pathlib import Path

from fastapi import Body, FastAPI, Request
from fastapi.responses import JSONResponse

COOKIE = "wj_session"
SESSION_SECONDS = 8 * 3600
DEMO_SECONDS = 4 * 3600
LOOPBACK = ("127.0.0.1", "::1")
PERSPECTIVES = ("rm", "junior", "supervisor", "analyst", "admin")
PUBLIC_PATHS = frozenset({"/api/health", "/api/ready"})   # health and readiness: no sign-in, no data (washeej/api/health.py)
MAX_FAILURES, WINDOW = 5, 300
_SCRYPT = dict(n=2 ** 14, r=8, p=1, dklen=32)
_DUMMY = None


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ------------------------------------------------------------------------------------------------ passwords and accounts
def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    h = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return f"scrypt${_SCRYPT['n']}${_SCRYPT['r']}${_SCRYPT['p']}${_b64(salt)}${_b64(h)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        kind, n, r, p, salt, h = stored.split("$")
        if kind != "scrypt":
            return False
        calc = hashlib.scrypt(password.encode("utf-8"), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=len(_unb64(h)))
        return hmac.compare_digest(calc, _unb64(h))
    except Exception:
        return False


def users_path() -> Path:
    if os.environ.get("WASHEEJ_USERS"):
        return Path(os.environ["WASHEEJ_USERS"])
    from washeej import config
    return config.DATA / "auth" / "users.json"


def load_users(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except Exception:
        return {}


def add_user(path: Path, email: str, name: str, password: str, role: str = "rm") -> None:
    if len(password) < 10:
        raise ValueError("password must have at least 10 characters")
    email = email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError("invalid email")
    users = load_users(path)
    users[email] = dict(name=name, role=role, pw=hash_password(password))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(users, indent=1, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------------------------------------------ sessions
def _this_machine(request: Request) -> bool:
    """The browser is on this machine and asks for it by a local name (a foreign name pointing here is refused)."""
    return bool(request.client) and request.client.host in LOOPBACK and request.url.hostname in (*LOOPBACK, "localhost")


class Auth:
    def __init__(self, enabled: bool, demo: bool, users: Path, secret: bytes | None = None):
        self.enabled, self.demo, self.users = enabled, demo, users
        self.secret = secret or (os.environ["WASHEEJ_AUTH_SECRET"].encode() if os.environ.get("WASHEEJ_AUTH_SECRET") else secrets.token_bytes(32))
        self.failures: dict[str, list[float]] = {}
        self.lookup = None          # platform mode (washeej/ops/web.py): where accounts come from instead of the users file
        self.on_login = None        # platform mode: records each sign-in attempt
        self.perspective = None     # platform mode with demo perspectives on: key -> that demonstration account, or None

    def sign(self, payload: dict) -> str:
        body = _b64(json.dumps(payload, separators=(",", ":")).encode())
        return f"{body}.{_b64(hmac.new(self.secret, body.encode(), hashlib.sha256).digest())}"

    def read(self, token: str | None) -> dict | None:
        if not token or "." not in token:
            return None
        body, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(_b64(hmac.new(self.secret, body.encode(), hashlib.sha256).digest()), sig):
            return None
        try:
            p = json.loads(_unb64(body))
        except Exception:
            return None
        return p if isinstance(p, dict) and p.get("exp", 0) > time.time() else None

    def session(self, request: Request) -> dict | None:
        s = self.read(request.cookies.get(COOKIE))
        if s and ("p" in s or (s.get("dp") and not (self.perspective and _this_machine(request)))):
            return None          # a print link is not a sign-in; a demo perspective only works where it was entered
        return s

    def print_link(self, request: Request) -> dict | None:
        """A signed, short-lived token naming one user and one case, so the PDF renderer on this machine can load that
        case's report as that user. Only GET, only that report, only from loopback."""
        token = request.query_params.get("print_token")
        if not token or request.method != "GET" or not request.client or request.client.host not in ("127.0.0.1", "::1"):
            return None
        p = self.read(token)
        if not p or not p.get("p") or request.url.path not in (f"/cases/{p['p']}/report", f"/api/cases/{p['p']}/report"):
            return None
        return p

    def throttled(self, key: str) -> int:
        now = time.time()
        recent = [t for t in self.failures.get(key, []) if now - t < WINDOW]
        self.failures[key] = recent
        return int(WINDOW - (now - recent[0])) + 1 if len(recent) >= MAX_FAILURES else 0


def _public_user(p: dict | None) -> dict | None:
    return None if not p else dict(email=p.get("u"), name=p.get("n"), role=p.get("r"), demo=bool(p.get("d") or p.get("dp")),
                               perspective=bool(p.get("dp")))


def install(app: FastAPI, enabled: bool | None = None, demo: bool | None = None, users: Path | None = None, secret: bytes | None = None) -> Auth:
    on = lambda v: str(v or "").lower() in ("1", "on", "true", "yes")
    a = Auth(on(os.environ.get("WASHEEJ_AUTH")) if enabled is None else enabled, on(os.environ.get("WASHEEJ_DEMO")) if demo is None else demo,
             users or users_path(), secret)
    app.state.auth = a

    def set_cookie(resp: JSONResponse, request: Request, payload: dict, ttl: int) -> None:
        resp.set_cookie(COOKIE, a.sign({**payload, "exp": int(time.time()) + ttl}), max_age=ttl, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/")

    @app.get("/api/auth/me")
    def me(request: Request):
        s = a.session(request)
        return dict(auth_required=a.enabled, authenticated=(not a.enabled) or bool(s), user=_public_user(s), demo_available=a.enabled and a.demo,
                    demo_perspectives=list(PERSPECTIVES) if a.perspective and _this_machine(request) else [])

    @app.post("/api/auth/login")
    def login(request: Request, body: dict = Body(...)):
        global _DUMMY
        email, password = str(body.get("email", "")).strip().lower(), str(body.get("password", ""))
        key = f"{request.client.host if request.client else '?'}|{email}"
        wait = a.throttled(key)
        if wait:
            return JSONResponse({"error": "too_many_attempts", "retry_after": wait}, status_code=429, headers={"Retry-After": str(wait)})
        u = a.lookup(email) if a.lookup else load_users(a.users).get(email)
        if _DUMMY is None:
            _DUMMY = hash_password("dummy-password-for-timing")
        ok = verify_password(password, u["pw"] if u else _DUMMY) and bool(u)
        if a.on_login:
            a.on_login(email, ok)
        if not ok:
            a.failures.setdefault(key, []).append(time.time())
            return JSONResponse({"error": "invalid_credentials"}, status_code=401)
        a.failures.pop(key, None)
        resp = JSONResponse(dict(ok=True, user=dict(email=email, name=u["name"], role=u["role"], demo=False)))
        set_cookie(resp, request, dict(u=email, n=u["name"], r=u["role"], d=False), SESSION_SECONDS)
        return resp

    @app.post("/api/auth/demo")
    def demo_login(request: Request):
        if not (a.enabled and a.demo):
            return JSONResponse({"error": "demo_disabled"}, status_code=403)
        resp = JSONResponse(dict(ok=True, user=dict(email=None, name="Demo", role="demo", demo=True)))
        set_cookie(resp, request, dict(u=None, n="Demo", r="demo", d=True), DEMO_SECONDS)
        return resp

    @app.post("/api/auth/demo/as")
    def demo_perspective(request: Request, body: dict = Body(...)):
        if not (a.perspective and _this_machine(request)):
            return JSONResponse({"error": "demo_disabled"}, status_code=403)
        key = body.get("perspective")
        u = a.perspective(key) if key in PERSPECTIVES else None
        if u is None:
            return JSONResponse({"error": "no_such_perspective"}, status_code=404)
        resp = JSONResponse(dict(ok=True, user=dict(email=u["email"], name=u["name"], role=u["role"], demo=True, perspective=True)))
        set_cookie(resp, request, dict(u=u["email"], n=u["name"], r=u["role"], d=False, dp=True), DEMO_SECONDS)
        return resp

    @app.post("/api/auth/logout")
    def logout():
        resp = JSONResponse(dict(ok=True))
        resp.delete_cookie(COOKIE, path="/")
        return resp

    @app.middleware("http")
    async def guard(request: Request, call_next):
        if a.enabled:
            path = request.url.path
            protected = ((path.startswith("/api/") and not path.startswith("/api/auth/") and path not in PUBLIC_PATHS)
                         or re.match(r"^/cases/[^/]+/report", path))
            if protected and not a.session(request) and not a.print_link(request):
                return JSONResponse({"error": "unauthenticated"}, status_code=401)
            if request.method in ("POST", "PUT", "PATCH", "DELETE") and path.startswith("/api/"):
                origin = request.headers.get("origin")
                if origin and re.sub(r"^https?://", "", origin) != request.headers.get("host", ""):
                    return JSONResponse({"error": "cross_origin_refused"}, status_code=403)
        return await call_next(request)

    return a


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "add":
        email, name = argv[1], argv[2] if len(argv) > 2 else argv[1].split("@")[0]
        pw = getpass.getpass("Password (min 10 characters): ")
        if pw != getpass.getpass("Repeat: "):
            print("Passwords differ.")
            return 1
        add_user(users_path(), email, name, pw)
        print(f"Saved {email} in {users_path()} (password stored as a salted scrypt hash).")
        return 0
    print("usage: python -m washeej.api.auth add <email> [name]")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
