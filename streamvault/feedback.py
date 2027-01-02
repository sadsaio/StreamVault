"""Sanitized, opt-in diagnostic report for the in-app feedback button.

Reports are generated locally. Nothing here uploads data; the UI decides what
the user copies, saves, or pastes into a GitHub issue after previewing it.
"""
from __future__ import annotations

import json
import platform
import re
from datetime import datetime
from typing import Any

CATEGORIES = {
    "recording": "录制 / 开播检测",
    "processing": "压制 / 转码",
    "publish": "B 站投稿",
    "cloud": "云归档",
    "login": "登录 / 连接",
    "danmaku": "弹幕 / 字幕",
    "other": "其他 / 说不清",
}
VIEW_LABELS = {
    "dashboard": "直播监控",
    "library": "录像库",
    "bili": "B 站投稿",
    "cloud": "云归档",
    "settings": "设置",
    "logs": "运行日志",
}

# Do not copy these fields into a report. Paths and names can identify a user's
# machine or streamer even when they are not credentials.
_DROP_FIELDS = {
    "url", "task_url", "base_url", "server", "host", "path", "remote_path",
    "runtime", "runtime_dir", "data_dir", "ffmpeg_path", "biliup", "filename",
    "title", "anchor", "client", "uname", "mid", "uid", "cover", "room_id",
    "user_agent", "headers", "cookies", "password", "token", "cookie",
}
_SENSITIVE_KEY_RE = re.compile(
    r"(?i)(?:^|[_-])(?:password|passwd|pwd|token|secret|cookie|authorization|"
    r"auth|session(?:id)?|webhook|api[_-]?key|credential|signature|sign|key|"
    r"sessdata|bili_jct|dedeuserid(?:__ckmd5)?|acf_auth|mstoken)(?:$|[_-])"
)
_SECRET_WORDS = (
    r"access[_-]?token|refresh[_-]?token|id[_-]?token|client[_-]?secret|"
    r"api[_-]?key|webhook[_-]?url|password|passwd|pwd|token|secret|cookie|"
    r"authorization|session(?:[_-]?id)?|credential|signature|sessdata|"
    r"bili_jct|dedeuserid(?:__ckmd5)?|acf_auth|mstoken"
)
_COOKIE_LINE_RE = re.compile(r"(?im)^(?P<indent>[ \t]*)(?P<name>set-cookie|cookie)\s*[:：]\s*.*$")
_BEARER_RE = re.compile(r"(?i)\b(Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{8,}")
_JWT_RE = re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}")
_TOKEN_RE = re.compile(r"(?i)(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9_]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,})")
_KNOWN_COOKIE_RE = re.compile(
    r"(?i)\b(SESSDATA|bili_jct|DedeUserID(?:__ckMd5)?|buvid3|buvid4|b_nut|b_lsid|"
    r"acf_auth|acf_ltkid|dy_auth|udb_token|udb_pwToken|yyuid|msToken|ttwid|"
    r"sessionid(?:_ss)?|sid_guard|uid_tt(?:_ss)?|kuaishou\.web\.cp\.api_[a-z_]+)"
    r"\s*=\s*[^;\s&\"'<>]+"
)
_KV_SECRET_RE = re.compile(
    r"(?ix)(?P<prefix>(?P<q>[\"']?)\b(?:" + _SECRET_WORDS + r")\b(?P=q)\s*[:=：]\s*)"
    r"(?P<value>(?!(?:Bearer|Basic)\b)(?:\"(?:[^\"\\]|\\.)*\"|'(?:[^'\\]|\\.)*'|[^\s,;&<>]+))"
)
_URL_RE = re.compile(r'(?i)https?://[^\s<>"\'`，。；、）)】]+')
_WIN_PATH_RE = re.compile(r'(?i)(?<![A-Za-z0-9])[A-Za-z]:\\(?:[^\\\r\n"\'<>|:]+\\)*[^\\\r\n"\'<>|:]*')
_UNC_PATH_RE = re.compile(r'\\\\[^\s\\/"\'<>]+\\[^\s"\'<>]+')
_POSIX_PATH_RE = re.compile(
    r'(?<![\w:/])/(?:home|Users|root|mnt|srv|opt|var|tmp|data|recordings|app|'
    r'volume\d+|vol\d+|share)(?:/[^\r\n"\'<>`，。；、）)】:：]*)?'
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_IPV4_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|"
    r"127(?:\.\d{1,3}){3}|169\.254(?:\.\d{1,3}){2})\b"
)
_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_TRAILING_URL_PUNCT = ".,;:!?"


def _hide_kv(match: re.Match) -> str:
    value = match.group("value")
    if len(value) >= 2 and value[0] in "\"'" and value[-1] == value[0]:
        value = value[0] + "<已隐藏>" + value[0]
    else:
        value = "<已隐藏>"
    return match.group("prefix") + value


def _hide_url(match: re.Match) -> str:
    raw = match.group(0)
    suffix = ""
    while raw and raw[-1] in _TRAILING_URL_PUNCT:
        suffix = raw[-1] + suffix
        raw = raw[:-1]
    return "<链接已隐藏>" + suffix


def _safe_text(value: Any, max_len: int = 6000) -> str:
    """Redact common credential/path patterns while keeping error semantics."""
    if value is None:
        return ""
    text = str(value)
    text = _COOKIE_LINE_RE.sub(lambda m: m.group("indent") + m.group("name") + ": <已隐藏>", text)
    # Hide whole URLs before key=value redaction: otherwise a half-redacted URL
    # could leave its remaining query parameters behind.
    text = _URL_RE.sub(_hide_url, text)
    text = _BEARER_RE.sub(lambda m: m.group(1) + " <已隐藏>", text)
    text = _JWT_RE.sub("<令牌已隐藏>", text)
    text = _TOKEN_RE.sub("<令牌已隐藏>", text)
    text = _KNOWN_COOKIE_RE.sub(lambda m: m.group(1) + "=<已隐藏>", text)
    text = _KV_SECRET_RE.sub(_hide_kv, text)
    text = _WIN_PATH_RE.sub("<本地路径>", text)
    text = _UNC_PATH_RE.sub("<本地路径>", text)
    text = _POSIX_PATH_RE.sub("<本地路径>", text)
    text = _EMAIL_RE.sub("<邮箱>", text)
    text = _IPV4_RE.sub("<内网地址>", text)
    text = _PHONE_RE.sub("<手机号>", text)
    if len(text) > max_len:
        text = text[:max_len] + "\n…<已截断>"
    return text


def _safe_scalar(value: Any, max_len: int = 600) -> Any:
    if value is None or isinstance(value, (bool, int, float)):
        return value
    if isinstance(value, str):
        return _safe_text(value, max_len)
    return "<复杂内容已省略>"


def sanitize_log_entry(entry: dict) -> dict:
    """Return an allow-listed, redacted copy of one structured log entry."""
    if not isinstance(entry, dict):
        return {"level": "info", "message": _safe_text(entry, 1000)}
    out: dict[str, Any] = {}
    for key in ("time", "level", "message"):
        if key in entry:
            out[key] = _safe_text(entry.get(key), 12000 if key == "message" else 500)
    for key, value in entry.items():
        if key in ("time", "level", "message"):
            continue
        if not isinstance(key, str) or key.lower() in _DROP_FIELDS:
            continue
        if _SENSITIVE_KEY_RE.search(key):
            out[key] = "<已隐藏>"
            continue
        if key.lower() == "traceback":
            out[key] = _safe_text(value, 12000)
            continue
        out[key] = _safe_scalar(value, 1200)
    return out


def _select_log_indices(logs: list[dict], *, max_errors: int = 8, context: int = 4, max_lines: int = 90):
    errors = [i for i, item in enumerate(logs) if str(item.get("level", "")).lower() in ("error", "fatal", "critical")]
    if errors:
        chosen: set[int] = set()
        for idx in errors[-max_errors:]:
            chosen.update(range(max(0, idx - context), min(len(logs), idx + context + 1)))
        ordered = sorted(chosen)
        if len(ordered) > max_lines:
            ordered = ordered[-max_lines:]
        return ordered, len(errors)
    chosen = set(range(max(0, len(logs) - 20), len(logs)))
    warnings = [i for i, item in enumerate(logs) if str(item.get("level", "")).lower() in ("warning", "warn")]
    for idx in warnings[-5:]:
        chosen.update(range(max(0, idx - 2), min(len(logs), idx + 3)))
    return sorted(chosen)[-max_lines:], 0


def build_environment(diag: dict | None) -> dict:
    """Whitelist environment fields from /api/diagnostics (no paths or usernames)."""
    info = diag or {}
    raw_os = str(info.get("os") or platform.platform())
    system = platform.system() or ""
    if system == "Windows" or raw_os.startswith("Windows"):
        deployment = "Windows 桌面版"
    elif system == "Linux" or raw_os.startswith("Linux"):
        deployment = "Linux 容器 / NAS 版"
    else:
        deployment = system or "其他系统"
    ffmpeg = str(info.get("ffmpeg_version") or "未检测到")
    ffmpeg = _safe_text(ffmpeg.splitlines()[0] if ffmpeg else "", 180)
    checks = []
    for item in info.get("checks") or []:
        if not isinstance(item, dict):
            continue
        checks.append({"name": _safe_text(item.get("name") or "未命名检查", 100), "ok": bool(item.get("ok"))})
    encoders = {}
    for key in ("libx264", "libx265", "libvpx-vp9", "aac"):
        if key in (info.get("encoders") or {}):
            encoders[key] = bool(info["encoders"][key])
    auth_ok = None
    for item in checks:
        if item["name"] == "B 站扫码会话":
            auth_ok = item["ok"]
            break
    return {
        "version": _safe_text(info.get("version") or "", 40) or "未知",
        "deployment": deployment,
        "os": _safe_text(raw_os, 160),
        "architecture": _safe_text(platform.machine() or "未知", 60),
        "python": _safe_text(info.get("python") or "未知", 40),
        "ffmpeg": ffmpeg or "未检测到",
        "extractors": {
            "streamget": _safe_text(info.get("streamget") or "未安装", 80),
            "yt_dlp": _safe_text(info.get("yt_dlp") or "未安装", 80),
        },
        "upload_kernel": "已检测到" if info.get("biliup") else "未检测到（可选）",
        "encoders": encoders,
        "checks": checks,
        "bilibili_session": auth_ok,
    }


def _environment_lines(env: dict) -> list[str]:
    lines = [
        f"- 版本：v{env['version']}",
        f"- 运行方式：{env['deployment']}",
        f"- 系统：{env['os']}",
        f"- 架构：{env['architecture']}",
        f"- Python：{env['python']}",
        f"- FFmpeg：{env['ffmpeg']}",
        f"- 提取器：streamget {env['extractors']['streamget']} · yt-dlp {env['extractors']['yt_dlp']}",
        f"- 上传内核（可选）：{env['upload_kernel']}",
    ]
    if env.get("bilibili_session") is not None:
        lines.append(f"- B 站扫码登录：{'已登录' if env['bilibili_session'] else '未登录'}")
    enc = env.get("encoders") or {}
    if enc:
        labels = {"libx264": "libx264", "libx265": "libx265", "libvpx-vp9": "libvpx-vp9", "aac": "AAC"}
        lines.append("- 编码器：" + "；".join(f"{labels.get(k, k)} {'可用' if v else '不可用'}" for k, v in enc.items()))
    optional = {"B 站扫码会话", "biliup 上传内核（可选）"}
    failed = [c["name"] for c in env.get("checks", []) if not c["ok"] and c["name"] not in optional]
    if failed:
        lines.append("- 自检未通过：" + "、".join(failed))
    return lines


def build_feedback_report(*, diag: dict | None, logs: list[dict] | None, note: str = "", category: str = "other", include_logs: bool = True, view: str = "") -> dict:
    """Build a local Markdown report plus safe metadata for the feedback UI."""
    now = datetime.now().astimezone()
    cat = category if category in CATEGORIES else "other"
    env = build_environment(diag)
    safe_note = _safe_text((note or "").strip(), 2000)
    raw_logs = [item for item in (logs or []) if isinstance(item, dict)] if include_logs else []
    indices, error_count = _select_log_indices(raw_logs) if raw_logs else ([], 0)
    selected = [sanitize_log_entry(raw_logs[idx]) for idx in indices]
    selected_errors = sum(1 for item in selected if str(item.get("level", "")).lower() in ("error", "fatal", "critical"))

    lines: list[str] = [
        "# 星舷录播问题反馈",
        "",
        f"- 生成时间：{now.strftime('%Y-%m-%d %H:%M:%S %z')}",
        f"- 功能环节：{CATEGORIES[cat]}",
    ]
    if view in VIEW_LABELS:
        lines.append(f"- 当前界面：{VIEW_LABELS[view]}")
    lines += ["", "## 文字补充", safe_note or "未填写文字描述（下面已自动附带运行环境与错误现场）。", "", "## 运行环境", *_environment_lines(env)]

    lines += ["", "## 最近错误现场"]
    if not include_logs:
        lines.append("本次未附带运行日志（在反馈面板中取消了「附带最近错误现场」）。")
    elif not raw_logs:
        lines.append("当前服务没有可用的运行日志。")
    elif error_count:
        lines.append(f"从最近 {len(raw_logs)} 条运行日志中发现 {error_count} 条 error，自动挑选最近最多 8 条及前后各 4 条（共 {len(selected)} 条）：")
    else:
        lines.append(f"最近 {len(raw_logs)} 条运行日志里没有 error 级别记录，附带最近 {len(selected)} 条运行日志：")
    if selected and include_logs:
        lines += ["", "```jsonl"]
        for item in selected:
            lines.append(json.dumps(item, ensure_ascii=False, separators=(",", ":")))
        lines += ["```"]
        lines += ["", "> 上述内容已自动隐藏链接、常见凭据字段、本地路径、内网地址和邮箱；自动脱敏可能有遗漏，公开到 GitHub 前请先检查并删改。"]

    filename = "StreamVault-feedback-" + now.strftime("%Y%m%d-%H%M%S") + ".txt"
    report = "\n".join(lines).rstrip() + "\n"
    meta = {
        "version": env["version"],
        "deployment": env["deployment"],
        "os": env["os"],
        "category": cat,
        "category_label": CATEGORIES[cat],
        "note": safe_note,
        "include_logs": bool(include_logs),
        "log_count": len(selected),
        "error_count": error_count,
        "included_error_count": selected_errors,
        "scanned_log_count": len(raw_logs),
        "generated_at": now.isoformat(timespec="seconds"),
        "filename": filename,
        "report_chars": len(report),
    }
    return {"report": report, "meta": meta}