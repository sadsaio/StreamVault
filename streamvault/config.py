"""Configuration store: strict schema, atomic writes, no external config dependency."""
from __future__ import annotations
import copy, json, os, shutil, sys, threading
from pathlib import Path
from typing import Any

from .constants import VERSION

BASE_DIR = Path(__file__).resolve().parent.parent
RUNTIME_DIR = Path(os.environ.get("STREAMVAULT_HOME") or (BASE_DIR / "runtime")).resolve()
CONFIG_FILE = RUNTIME_DIR / "config.json"
DEFAULT_FONT = "Microsoft YaHei" if os.name == "nt" else "Noto Sans CJK SC"
RECORDINGS_DIR = Path(os.environ.get("STREAMVAULT_RECORDINGS_DIR") or (BASE_DIR / "recordings" if os.name == "nt" else RUNTIME_DIR / "recordings")).resolve()

DEFAULTS: dict[str, Any] = {
    "schema": 1,
    "recording": {
        "save_path": str(RECORDINGS_DIR), "format": "ts", "quality": "OD",
        "split_enabled": False, "split_duration": 3600, "split_size_mb": 0,
        "poll_interval": 15, "max_concurrent": 10, "disk_threshold_gb": 5,
        "daily_cut_time": "00:00", "record_windows": [], "network_timeout": 25,
        "reconnect_attempts": 3,
    },
    "encoding": {
        "enabled": False, "codec": "auto", "crf": 23, "preset": "fast",
        "resolution": "smart1080", "fps": 0, "video_max_kbps": 0,
        "watermark": "", "watermark_position": "top_left", "font": DEFAULT_FONT,
        "enable_timestamp": False,
    },
    "danmaku": {
        "record": True, "burn": False, "font": DEFAULT_FONT, "font_size": 41,
        "bold": True, "opacity": 80, "top_margin": 12, "duration": 20,
        "max_screen_ratio": 40, "line_spacing": 3, "cooldown": 2,
        "show_username": False, "filter_keywords": ["666", "关注"],
        "max_per_second": 30, "anti_overlap": True, "filter_short_msg": False,
        "filter_short_len": 2, "filter_repeat_char": False, "filter_pure_emoji": True,
        "user_cooldown": 0,
    },
    "upload": {
        "enabled": False, "tid": 0, "tags": "录播,直播录像", "copyright": 2,
        "desc": "本视频由 StreamVault 录播工作台自动录制与投稿。",
        "line": "auto", "biliup_path": "", "auto_delete_after": False,
    },
    "cloud": {
        "enabled": True, "url": "http://127.0.0.1:5244", "username": "admin",
        "storage_name": "baidu", "remote_root": "/录播归档",
        "path_template": "{{platform}}/{{anchor}}/{{date}}/{{filename}}",
        "upload_ass": True, "max_retries": 3,
    },
    "notification": {
        "dingtalk": {"enabled": False, "webhook_url": ""},
        "telegram": {"enabled": False, "bot_token": "", "chat_id": ""},
    },
    "proxy": {"enabled": False, "address": ""},
    "cookies": {"bilibili": "", "douyin": "", "huya": "", "douyu": "", "kuaishou": "", "acfun": "", "tiktok": "", "xiaohongshu": ""},
}

def _merge(base: dict, incoming: dict) -> dict:
    out = copy.deepcopy(base)
    for key, value in incoming.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _merge(out[key], value)
        elif key in out:
            out[key] = copy.deepcopy(value)
    return out

def _clamp(value: Any, lo: float, hi: float, default: float) -> int | float:
    try:
        n = float(value)
        if n != n or n in (float("inf"), float("-inf")):
            return default
        n = max(lo, min(hi, n))
        return int(n) if float(n).is_integer() else n
    except (TypeError, ValueError):
        return default

def _valid_time(value: Any, default: str = "00:00") -> str:
    try:
        h, m = str(value).split(":"); h, m = int(h), int(m)
        return f"{h:02d}:{m:02d}" if 0 <= h <= 23 and 0 <= m <= 59 else default
    except Exception:
        return default

def sanitize(raw: dict, current: dict | None = None) -> dict:
    """Coerce an untrusted submitted dictionary onto the known schema."""
    cfg = _merge(current or DEFAULTS, raw if isinstance(raw, dict) else {})
    r, e, d, u, p = cfg["recording"], cfg["encoding"], cfg["danmaku"], cfg["upload"], cfg["proxy"]
    r["format"] = r.get("format") if r.get("format") in ("ts", "mkv", "flv", "mp4") else "ts"
    r["quality"] = r.get("quality") if r.get("quality") in ("OD", "UHD", "HD", "SD", "LD") else "OD"
    r["poll_interval"] = _clamp(r.get("poll_interval"), 3, 3600, 15)
    r["max_concurrent"] = int(_clamp(r.get("max_concurrent"), 1, 50, 10))
    r["disk_threshold_gb"] = _clamp(r.get("disk_threshold_gb"), 0, 100000, 5)
    r["split_duration"] = _clamp(r.get("split_duration"), 10, 604800, 3600)
    r["split_size_mb"] = _clamp(r.get("split_size_mb"), 0, 10_000_000, 0)
    r["network_timeout"] = _clamp(r.get("network_timeout"), 5, 180, 25)
    r["reconnect_attempts"] = int(_clamp(r.get("reconnect_attempts"), 0, 50, 3))
    r["daily_cut_time"] = _valid_time(r.get("daily_cut_time"))
    r["save_path"] = str(r.get("save_path") or RECORDINGS_DIR).strip()
    if not r["save_path"] or "\x00" in r["save_path"]:
        r["save_path"] = str(RECORDINGS_DIR)
    r["split_enabled"] = bool(r.get("split_enabled"))
    # Normalize user-editable time windows. Each window is {start,end,days:[0..6]}.
    windows = []
    for w in r.get("record_windows") or []:
        if not isinstance(w, dict): continue
        days = [int(x) for x in (w.get("days") or list(range(7))) if str(x).isdigit() and 0 <= int(x) <= 6]
        windows.append({"start": _valid_time(w.get("start"), "00:00"), "end": _valid_time(w.get("end"), "23:59"), "days": sorted(set(days))})
    r["record_windows"] = windows[:14]
    e["codec"] = e.get("codec") if e.get("codec") in ("auto", "h264", "h265", "vp9") else "auto"
    e["preset"] = e.get("preset") if e.get("preset") in ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow") else "fast"
    e["resolution"] = e.get("resolution") if e.get("resolution") in ("original", "smart1080", "1080p", "720p", "480p") else "smart1080"
    e["watermark_position"] = e.get("watermark_position") if e.get("watermark_position") in ("top_left", "top_right", "bottom_left", "bottom_right") else "top_left"
    e["crf"] = int(_clamp(e.get("crf"), 0, 51, 23)); e["fps"] = _clamp(e.get("fps"), 0, 240, 0); e["video_max_kbps"] = _clamp(e.get("video_max_kbps"), 0, 200000, 0)
    e["enabled"] = bool(e.get("enabled")); e["enable_timestamp"] = bool(e.get("enable_timestamp"))
    for k in ("font", "watermark"): e[k] = str(e.get(k) or "")
    d["font_size"] = int(_clamp(d.get("font_size"), 12, 160, 41)); d["opacity"] = int(_clamp(d.get("opacity"), 0, 100, 80))
    d["top_margin"] = int(_clamp(d.get("top_margin"), 0, 300, 12)); d["duration"] = _clamp(d.get("duration"), 1, 120, 20)
    d["max_screen_ratio"] = _clamp(d.get("max_screen_ratio"), 5, 100, 40); d["line_spacing"] = _clamp(d.get("line_spacing"), 0, 40, 3)
    d["cooldown"] = _clamp(d.get("cooldown"), 0, 120, 2); d["max_per_second"] = int(_clamp(d.get("max_per_second"), 1, 500, 30))
    d["filter_short_len"] = int(_clamp(d.get("filter_short_len"), 0, 20, 2)); d["user_cooldown"] = _clamp(d.get("user_cooldown"), 0, 3600, 0)
    for k in ("record", "burn", "bold", "show_username", "anti_overlap", "filter_short_msg", "filter_repeat_char", "filter_pure_emoji"): d[k] = bool(d.get(k))
    kws = d.get("filter_keywords") or []
    if isinstance(kws, str): kws = [x.strip() for x in kws.replace("，", ",").split(",") if x.strip()]
    d["filter_keywords"] = [str(x).strip() for x in kws if str(x).strip()][:200]
    u["tid"] = int(_clamp(u.get("tid"), 0, 10000, 0)); u["copyright"] = int(_clamp(u.get("copyright"), 1, 2, 2))
    for k in ("tags", "desc", "biliup_path", "line"): u[k] = str(u.get(k) or "")
    for k in ("enabled", "auto_delete_after"): u[k] = bool(u.get(k))
    # OpenList archive. Credentials are stored separately in the local encrypted vault, never here.
    c = cfg["cloud"]
    from urllib.parse import urlsplit
    url = str(c.get("url") or "").strip().rstrip("/")
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.username or parts.password or parts.query or parts.fragment:
            url = ""
    except Exception:
        url = ""
    c["url"] = url[:500]
    c["username"] = str(c.get("username") or "admin").strip()[:128] or "admin"
    storage = str(c.get("storage_name") or "baidu").strip().strip("/")
    if not storage or "/" in storage or "\\" in storage or storage in (".", "..") or any(ord(ch) < 32 for ch in storage):
        storage = "baidu"
    c["storage_name"] = storage[:64]
    root = str(c.get("remote_root") or "/录播归档").strip().replace("\\", "/")
    bits = [x for x in root.split("/") if x and x != "."]
    if any(x == ".." or any(ord(ch) < 32 for ch in x) for x in bits): bits = ["录播归档"]
    c["remote_root"] = "/" + "/".join(bits) if bits else "/"
    template = str(c.get("path_template") or "{{platform}}/{{anchor}}/{{date}}/{{filename}}").strip()[:500]
    c["path_template"] = template or "{{platform}}/{{anchor}}/{{date}}/{{filename}}"
    c["enabled"] = bool(c.get("enabled")); c["upload_ass"] = bool(c.get("upload_ass"))
    c["max_retries"] = int(_clamp(c.get("max_retries"), 1, 10, 3))
    for group in ("dingtalk", "telegram"):
        n = cfg["notification"][group]; n["enabled"] = bool(n.get("enabled"))
        for k in list(n):
            if k != "enabled": n[k] = str(n.get(k) or "").strip()
    p["enabled"] = bool(p.get("enabled")); p["address"] = str(p.get("address") or "").strip()
    if p["enabled"] and not p["address"].startswith(("http://", "socks5://", "socks5h://", "socks4://", "https://")): p["enabled"] = False
    for k in list(cfg["cookies"]): cfg["cookies"][k] = str(cfg["cookies"].get(k) or "").strip()
    cfg["schema"] = 1
    return cfg

class ConfigStore:
    def __init__(self, path: Path = CONFIG_FILE):
        self.path = Path(path); self._lock = threading.RLock(); self._data: dict = {}
        self.load()
    def load(self) -> dict:
        with self._lock:
            raw = {}
            if self.path.exists():
                try: raw = json.loads(self.path.read_text(encoding="utf-8"))
                except Exception: raw = {}
            self._data = sanitize(raw)
            self._save_locked()
            return copy.deepcopy(self._data)
    def snapshot(self) -> dict:
        with self._lock: return copy.deepcopy(self._data)
    def update(self, patch: dict) -> dict:
        with self._lock:
            self._data = sanitize(patch, self._data); self._save_locked(); return copy.deepcopy(self._data)
    def _save_locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

def ensure_runtime() -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    for sub in ("logs", "cache", "auth"): (RUNTIME_DIR / sub).mkdir(exist_ok=True)

def find_ffmpeg() -> str | None:
    env = os.environ.get("STREAMVAULT_FFMPEG")
    candidates = [env] if env else []
    candidates += [shutil.which("ffmpeg"), "/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg"]
    # Prefer the bundled Windows imageio build; Linux images install ffmpeg from distro packages.
    if os.name == "nt":
        binary_dir = BASE_DIR / "vendor" / "imageio_ffmpeg" / "binaries"
        if binary_dir.exists():
            candidates = [str(p) for p in binary_dir.glob("ffmpeg*.exe")] + candidates
    for c in candidates:
        if not c: continue
        candidate = Path(c)
        if candidate.is_file() and (os.name == "nt" or os.access(candidate, os.X_OK)):
            return str(candidate.resolve())
        found = shutil.which(str(c))
        if found: return str(Path(found).resolve())
    return None
