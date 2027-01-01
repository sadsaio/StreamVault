"""Single-administrator authentication for StreamVault NAS / LAN deployments.

Standard library only. Passwords are stored as salted PBKDF2-HMAC-SHA256 verifiers;
session cookies are HttpOnly, SameSite=Strict, HMAC-authenticated and expire.
The NAS compose file supplies a strong password or lets StreamVault generate one
in the private runtime/auth directory on first start.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import math
import os
import secrets
import threading
import time
from collections import deque
from pathlib import Path
from urllib.parse import quote

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, RedirectResponse

COOKIE_NAME = "sv_session"
DEFAULT_ITERATIONS = 600_000
PUBLIC_PATHS = frozenset({"/login", "/api/auth/login", "/api/auth/logout", "/api/auth/status", "/api/health"})
PUBLIC_PREFIXES = ("/assets/", "/favicon.ico")


class AuthConfigError(RuntimeError):
    pass


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64d(text: str) -> bytes:
    text = str(text)
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _truthy(value: str | bool | None) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def is_loopback_host(host: str) -> bool:
    value = str(host or "").strip().strip("[]").lower()
    if value == "localhost":
        return True
    try:
        return ipaddress.ip_address(value).is_loopback
    except ValueError:
        return False


def auth_required_for_host(host: str, environ: dict | None = None) -> bool:
    env = os.environ if environ is None else environ
    setting = str(env.get("STREAMVAULT_AUTH", "auto")).strip().lower()
    if setting in ("1", "true", "yes", "on", "required"):
        return True
    if setting in ("0", "false", "no", "off", "disabled"):
        return False
    return not is_loopback_host(host)


def _write_private(path: Path, data: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + secrets.token_hex(6))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        try:
            os.chmod(tmp, mode)
        except OSError:
            pass
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


class AdminAuth:
    """Local administrator verifier and signed-cookie session issuer."""

    def __init__(self, runtime_dir: Path, *, required: bool = True, username: str | None = None,
                 password: str | None = None, password_file: str | None = None,
                 iterations: int | None = None, session_ttl: int | None = None):
        self.required = bool(required)
        self.auth_dir = Path(runtime_dir) / "auth"
        self.state_path = self.auth_dir / "nas_admin.json"
        self.secret_path = self.auth_dir / "session_secret"
        self.initial_path = self.auth_dir / "initial_admin_password.txt"
        self.initial_generated = False
        self.state: dict = {}
        self.cookie_secure = _truthy(os.environ.get("STREAMVAULT_COOKIE_SECURE"))
        try:
            ttl = int(session_ttl if session_ttl is not None else os.environ.get("STREAMVAULT_SESSION_TTL", str(7 * 86400)))
        except ValueError:
            ttl = 7 * 86400
        self.session_ttl = max(300, min(ttl, 30 * 86400))
        if iterations is None:
            try:
                iterations = int(os.environ.get("STREAMVAULT_AUTH_ITERATIONS", str(DEFAULT_ITERATIONS)))
            except ValueError:
                iterations = DEFAULT_ITERATIONS
        self.iterations = max(10_000, min(int(iterations), 2_000_000))
        self._secret = self._load_or_create_secret()
        if self.required:
            self._configure(username, password, password_file)

    @property
    def username(self) -> str:
        return str(self.state.get("username") or "")

    def _load_or_create_secret(self) -> bytes:
        self.auth_dir.mkdir(parents=True, exist_ok=True)
        try:
            os.chmod(self.auth_dir, 0o700)
        except OSError:
            pass
        if self.secret_path.exists():
            try:
                raw = _b64d(self.secret_path.read_text(encoding="ascii").strip())
                if len(raw) >= 32:
                    return raw
            except Exception:
                pass
            raise AuthConfigError(f"NAS 会话密钥文件无效，请备份后移走 {self.secret_path}")
        raw = secrets.token_bytes(48)
        _write_private(self.secret_path, _b64e(raw).encode("ascii"))
        return raw

    def _read_state(self) -> dict | None:
        if not self.state_path.exists():
            return None
        try:
            doc = json.loads(self.state_path.read_text(encoding="utf-8"))
            if doc.get("version") != 1 or not isinstance(doc.get("username"), str) or not doc["username"]:
                raise ValueError("invalid admin record")
            salt = _b64d(doc["salt"]); verifier = _b64d(doc["verifier"])
            iterations = int(doc["iterations"])
            if len(salt) < 16 or len(verifier) != 32 or not 10_000 <= iterations <= 2_000_000:
                raise ValueError("invalid password verifier")
            return {"version": 1, "username": doc["username"], "salt": doc["salt"], "iterations": iterations,
                    "verifier": doc["verifier"], "source": str(doc.get("source") or "generated")}
        except Exception as exc:
            raise AuthConfigError(f"NAS 管理员凭据文件损坏，请恢复备份或移走后重新初始化：{self.state_path}") from exc

    def _make_state(self, username: str, password: str, source: str) -> dict:
        salt = secrets.token_bytes(24)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, self.iterations)
        return {"version": 1, "username": username, "salt": _b64e(salt), "iterations": self.iterations,
                "verifier": _b64e(digest), "source": source}

    def _persist_state(self, state: dict) -> None:
        doc = json.dumps(state, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        _write_private(self.state_path, doc)
        self.state = state

    def _verify(self, username: str, password: str, state: dict | None = None) -> bool:
        st = state or self.state
        if not st or not isinstance(username, str) or not isinstance(password, str):
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), _b64d(st["salt"]), int(st["iterations"]))
        return hmac.compare_digest(str(username).encode("utf-8"), str(st["username"]).encode("utf-8")) and hmac.compare_digest(candidate, _b64d(st["verifier"]))

    def _configure(self, username: str | None = None, password: str | None = None, password_file: str | None = None) -> None:
        existing = self._read_state()
        supplied_user = username if username is not None else os.environ.get("STREAMVAULT_ADMIN_USER", "")
        username = str(supplied_user or (existing or {}).get("username") or "admin").strip()
        if not username or len(username) > 128 or any(ord(c) < 32 for c in username):
            raise AuthConfigError("STREAMVAULT_ADMIN_USER 无效")
        if password is None and password_file is None:
            password = os.environ.get("STREAMVAULT_ADMIN_PASSWORD", "")
            password_file = os.environ.get("STREAMVAULT_ADMIN_PASSWORD_FILE", "")
        if password_file:
            try:
                password = Path(password_file).read_text(encoding="utf-8").rstrip("\r\n")
            except OSError as exc:
                raise AuthConfigError(f"无法读取 STREAMVAULT_ADMIN_PASSWORD_FILE：{password_file}") from exc
        password = str(password or "")
        if password:
            if len(password) < 12:
                raise AuthConfigError("NAS 管理员密码至少需要 12 个字符")
            if password.isspace():
                raise AuthConfigError("NAS 管理员密码不能全为空白字符")
            if existing and self._verify(username, password, existing):
                self.state = existing
                self._remove_bootstrap()
                return
            self._persist_state(self._make_state(username, password, "env"))
            self._remove_bootstrap()
            return
        if existing:
            self.state = existing
            return
        initial = secrets.token_urlsafe(24)
        self._persist_state(self._make_state(username, initial, "generated"))
        note = ("StreamVault NAS · 初次登录凭据\n"
                f"用户名：{username}\n密码：{initial}\n\n"
                "请登录后在设置中修改或通过 STREAMVAULT_ADMIN_PASSWORD 指定自己的强密码，然后删除本文件。\n"
                "本文件只应保存在 NAS 的私有数据卷中，切勿上传或发给他人。\n")
        _write_private(self.initial_path, note.encode("utf-8"))
        self.initial_generated = True

    def _remove_bootstrap(self) -> None:
        try:
            self.initial_path.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass

    @property
    def _password_version(self) -> str:
        material = self.state["salt"] + ":" + self.state["verifier"]
        return _b64e(hashlib.sha256(material.encode("ascii")).digest()[:18])

    def login(self, username: str, password: str) -> bool:
        if not self.required or not isinstance(username, str) or not isinstance(password, str):
            return False
        if len(username) > 256 or len(password) > 1024:
            return False
        return self._verify(username, password)

    def change_password(self, current_password: str, new_password: str) -> bool:
        """Rotate the verifier after re-checking the current password; invalidates old sessions."""
        if not self.required or not self.login(self.username, current_password):
            return False
        if not isinstance(new_password, str) or len(new_password) < 12 or new_password.isspace():
            raise ValueError("新密码至少需要 12 个字符，且不能全为空白字符")
        if len(new_password) > 1024:
            raise ValueError("新密码过长")
        if hmac.compare_digest(new_password.encode("utf-8"), current_password.encode("utf-8")):
            raise ValueError("新密码不能与当前密码相同")
        self._persist_state(self._make_state(self.username, new_password, "configured"))
        self._remove_bootstrap()
        return True

    def issue_session(self, now: int | None = None) -> tuple[str, int]:
        now = int(time.time() if now is None else now)
        expires = now + self.session_ttl
        payload = _b64e(json.dumps({"sub": self.username, "iat": now, "exp": expires, "pv": self._password_version}, separators=(",", ":")).encode("utf-8"))
        signature = _b64e(hmac.new(self._secret, payload.encode("ascii"), hashlib.sha256).digest())
        return payload + "." + signature, expires

    def validate_session(self, token: str | None, now: int | None = None) -> str | None:
        if not self.required or not token or len(token) > 4096 or token.count(".") != 1:
            return None
        payload, signature = token.split(".", 1)
        try:
            expected = _b64e(hmac.new(self._secret, payload.encode("ascii"), hashlib.sha256).digest())
            if not hmac.compare_digest(signature, expected):
                return None
            doc = json.loads(_b64d(payload).decode("utf-8"))
            now = int(time.time() if now is None else now)
            if int(doc["exp"]) <= now or int(doc["iat"]) > now + 60 or not 0 < int(doc["exp"]) - int(doc["iat"]) <= self.session_ttl:
                return None
            if not hmac.compare_digest(str(doc.get("sub", "")), self.username) or not hmac.compare_digest(str(doc.get("pv", "")), self._password_version):
                return None
            return self.username
        except Exception:
            return None


class LoginRateLimiter:
    """Bounded in-memory brute-force throttle; no credential material is stored."""

    def __init__(self, max_failures: int = 8, window: int = 300, lockout: int = 900, max_clients: int = 2048):
        self.max_failures, self.window, self.lockout, self.max_clients = max_failures, window, lockout, max_clients
        self._lock = threading.Lock()
        self._events: dict[str, tuple[deque, float]] = {}

    def retry_after(self, key: str, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        with self._lock:
            item = self._events.get(key)
            if not item:
                return 0
            events, blocked_until = item
            while events and events[0] <= now - self.window:
                events.popleft()
            if blocked_until > now:
                return max(1, math.ceil(blocked_until - now))
            if not events:
                self._events.pop(key, None)
            elif blocked_until:
                self._events[key] = (events, 0.0)
            return 0

    def failure(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            if key not in self._events and len(self._events) >= self.max_clients:
                cutoff = now - self.window
                self._events = {k: v for k, v in self._events.items() if v[1] > now or (v[0] and v[0][-1] > cutoff)}
                if len(self._events) >= self.max_clients:
                    oldest = min(self._events, key=lambda k: max(self._events[k][1], self._events[k][0][-1] if self._events[k][0] else 0))
                    self._events.pop(oldest, None)
            events, blocked_until = self._events.get(key, (deque(), 0.0))
            while events and events[0] <= now - self.window:
                events.popleft()
            events.append(now)
            if len(events) >= self.max_failures:
                blocked_until = now + self.lockout
            self._events[key] = (events, blocked_until)

    def success(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


class AdminAuthMiddleware(BaseHTTPMiddleware):
    """Require a signed admin session for UI, API, downloads, and live media."""

    def __init__(self, app, *, auth: AdminAuth):
        super().__init__(app)
        self.auth = auth

    @staticmethod
    def _headers(response, path: str):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    async def dispatch(self, request, call_next):
        if not self.auth.required:
            return self._headers(await call_next(request), request.url.path)
        path = request.url.path
        public = path in PUBLIC_PATHS or path.startswith(PUBLIC_PREFIXES)
        if not public:
            user = self.auth.validate_session(request.cookies.get(COOKIE_NAME))
            if not user:
                if path.startswith("/api/"):
                    response = JSONResponse({"ok": False, "error": "未登录或登录已过期", "auth_required": True}, status_code=401)
                else:
                    target = "/login"
                    if request.method == "GET" and path not in ("/", ""):
                        target += "?next=" + quote(path, safe="/")
                    response = RedirectResponse(target, status_code=303)
                return self._headers(response, path)
            request.state.auth_user = user
        return self._headers(await call_next(request), path)