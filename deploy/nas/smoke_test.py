#!/usr/bin/env python3
"""Black-box NAS-mode smoke test using only the Python standard library.

Requires a container/server with STREAMVAULT_AUTH=required, a fresh /data volume,
the generated initial credential file, and audio/video/extractor dependencies.
No credential is printed by this script; use a disposable runtime only.
"""
from __future__ import annotations
import argparse
import base64
import http.cookiejar
import json
from pathlib import Path
import secrets
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18765")
    parser.add_argument("--password-file", required=True)
    parser.add_argument("--expect-container", action="store_true")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    lines = Path(args.password_file).read_text(encoding="utf-8").splitlines()
    username = lines[1].split("：", 1)[1].strip()
    initial = lines[2].split("：", 1)[1].strip()
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect())

    def call(method, path, payload=None, raw=None, content_type="application/json", expected=()):
        data = raw if raw is not None else (json.dumps(payload).encode("utf-8") if payload is not None else None)
        headers = {"Accept": "application/json", "Origin": base}
        if data is not None: headers["Content-Type"] = content_type
        request = urllib.request.Request(base + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=15) as response:
                code, response_headers, body = response.status, response.headers, response.read()
        except urllib.error.HTTPError as exc:
            code, response_headers, body = exc.code, exc.headers, exc.read()
        if expected and code not in expected:
            raise AssertionError(f"{method} {path}: HTTP {code}, expected {expected}: {body[:300]!r}")
        return code, response_headers, body

    def obj(method, path, payload=None, expected=(200,)):
        _, _, body = call(method, path, payload, expected=expected)
        value = json.loads(body.decode("utf-8"))
        if not value.get("ok"):
            raise AssertionError(f"{method} {path}: not ok: {value}")
        return value

    def check(condition, label):
        if not condition: raise AssertionError(label)
        print("PASS", label, flush=True)

    health = obj("GET", "/api/health")
    check(health["version"] == "1.1.5" and health["auth_required"] is True, "health public; authentication required")
    code, headers, _ = call("GET", "/api/state", expected=(401,))
    check(headers.get("Cache-Control") == "no-store" and headers.get("X-Content-Type-Options") == "nosniff", "private API rejects anonymous access and forbids caching")
    _, headers, _ = call("GET", "/", expected=(303,))
    check(headers.get("Location") == "/login", "anonymous main page redirects to login")
    _, _, login_html = call("GET", "/login", expected=(200,))
    check("password" in login_html.decode("utf-8").lower(), "login page serves correctly")
    code, _, _ = call("GET", "/favicon.ico", expected=(200,)); check(code == 200, "login-page favicon is public")
    call("POST", "/api/auth/login", raw=b"username=admin", content_type="application/x-www-form-urlencoded", expected=(400,))
    check(True, "non-JSON login is a validation error, not HTTP 500")
    status = obj("GET", "/api/auth/status"); check(status["authenticated"] is False, "anonymous status is unauthenticated")
    code, _, _ = call("POST", "/api/auth/login", {"username": username, "password": "definitely-not-the-password"}, expected=(401,))
    check(True, "wrong password rejected")
    _, _, login_body = call("POST", "/api/auth/login", {"username": username, "password": initial}, expected=(200,))
    check(json.loads(login_body)["ok"] is True and bool(jar), "initial administrator login succeeds")
    code, headers, _ = call("POST", "/api/auth/login", {"username": username, "password": initial}, expected=(200,))
    cookie_line = next((c for c in jar if c.name == "sv_session"), None)
    check(cookie_line is not None and cookie_line.secure is False and cookie_line.has_nonstandard_attr("HttpOnly"), "HttpOnly session cookie issued")
    # Raw Set-Cookie attributes are checked on a fresh login so rotation below starts from a known state.
    jar.clear()
    code, headers, _ = call("POST", "/api/auth/login", {"username": username, "password": initial}, expected=(200,))
    set_cookie = (headers.get("Set-Cookie") or "").lower()
    check("httponly" in set_cookie and "samesite=strict" in set_cookie and "path=/" in set_cookie, "session cookie has HttpOnly, SameSite=Strict, Path=/")
    state = obj("GET", "/api/state"); check(state["stats"]["engine_running"] is True and state["ffmpeg_ready"] is True, "authenticated state reports running engine and FFmpeg")
    cfg = obj("GET", "/api/config"); check(bool(cfg.get("config")), "authenticated config readable")
    old_cookie = next(c for c in jar if c.name == "sv_session").value
    replacement = "N7!" + secrets.token_urlsafe(24)
    call("POST", "/api/auth/password", {"current_password": "wrong-password", "new_password": replacement}, expected=(403,))
    call("POST", "/api/auth/password", {"current_password": initial, "new_password": "short"}, expected=(400,))
    call("POST", "/api/auth/password", {"current_password": initial, "new_password": initial}, expected=(400,))
    rotated = obj("POST", "/api/auth/password", {"current_password": initial, "new_password": replacement})
    check(rotated["ok"] is True and bool(jar), "password rotation succeeds and refreshes this session")
    replay = urllib.request.Request(base + "/api/state", headers={"Cookie": "sv_session=" + old_cookie})
    try:
        urllib.request.urlopen(replay, timeout=10); raise AssertionError("old session remained valid")
    except urllib.error.HTTPError as exc: check(exc.code == 401, "pre-rotation session invalidated")
    jar.clear()
    call("POST", "/api/auth/login", {"username": username, "password": initial}, expected=(401,))
    check(True, "old password rejected after rotation")
    _, _, body = call("POST", "/api/auth/login", {"username": username, "password": replacement}, expected=(200,))
    check(json.loads(body)["ok"] is True, "new password authenticates")
    diagnostics = obj("GET", "/api/diagnostics")["diagnostics"]
    checks = {item["name"]: item for item in diagnostics["checks"]}
    check(bool(diagnostics["ffmpeg_path"]) and diagnostics["encoders"].get("libx264") and diagnostics["encoders"].get("aac"), "FFmpeg with libx264 + AAC discovered")
    check(bool(diagnostics["streamget"]) and bool(diagnostics["yt_dlp"]), "streamget and yt-dlp import successfully")
    check(checks["FFmpeg 可执行文件"]["ok"] and checks["视频编码器 libx264 / AAC"]["ok"] and checks["直播提取器 streamget"]["ok"] and checks["yt-dlp 回退提取器"]["ok"], "required diagnostic checks pass")
    cloud = obj("GET", "/api/cloud/status")
    check("AES-256-GCM" in json.dumps(cloud, ensure_ascii=False), "POSIX credential vault reports AES-256-GCM")
    if args.expect_container:
        check(diagnostics["runtime_dir"] == "/data" and diagnostics["python"].startswith("3.13."), "container runtime uses /data and Python 3.13")
        check(diagnostics["ffmpeg_path"] == "/usr/bin/ffmpeg", "container uses distro FFmpeg")
    code, _, _ = call("POST", "/api/auth/logout", expected=(200,)); check(code == 200, "logout endpoint succeeds")
    status = obj("GET", "/api/auth/status"); check(status["authenticated"] is False, "browser cookie cleared by logout")
    print("NAS_SMOKE_ALL_PASS", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"NAS_SMOKE_FAILED: {type(exc).__name__}: {exc}", file=sys.stderr, flush=True)
        raise SystemExit(1)
