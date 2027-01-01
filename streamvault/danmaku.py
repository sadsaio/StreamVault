"""Own danmaku sidecar recorder (Bilibili public chat history) and ASS renderer."""
from __future__ import annotations
import json, re, threading, time, unicodedata
from datetime import datetime
from pathlib import Path
import httpx
from .config import DEFAULT_FONT

class DanmakuRecorder:
    """Polls public room history while a Bilibili recording runs, stores JSONL events."""
    def __init__(self, room_id: str, path: Path, log=None, cookie: str = ""):
        self.room_id = str(room_id); self.path = Path(path); self.log = log; self.cookie = cookie
        self.stop_event = threading.Event(); self.thread: threading.Thread | None = None
        self.started_mono = 0.0; self.seen: set[str] = set(); self.count = 0; self.last_error = ""
    def start(self):
        if not self.room_id.isdigit(): return
        self.path.parent.mkdir(parents=True, exist_ok=True); self.started_mono = time.monotonic()
        self.thread = threading.Thread(target=self._run, name=f"danmaku-{self.room_id}", daemon=True); self.thread.start()
    def stop(self, timeout: float = 4):
        self.stop_event.set()
        if self.thread and self.thread.is_alive(): self.thread.join(timeout)
    def _fetch(self):
        params = {"roomid": self.room_id, "room_type": 0}
        headers = {"User-Agent": "Mozilla/5.0", "Referer": f"https://live.bilibili.com/{self.room_id}"}
        if self.cookie: headers["Cookie"] = self.cookie
        with httpx.Client(timeout=6, headers=headers) as client:
            r = client.get("https://api.live.bilibili.com/xlive/web-room/v1/dM/gethistory", params=params); r.raise_for_status(); payload = r.json()
        if payload.get("code") != 0: raise RuntimeError(payload.get("message") or "弹幕接口返回错误")
        data = payload.get("data") or {}; return list(data.get("room") or []) + list(data.get("admin") or [])
    def _run(self):
        first = True
        while not self.stop_event.is_set():
            try:
                rows = self._fetch()
                # History is newest first. Save oldest first on bootstrap, then only new IDs.
                for m in reversed(rows) if first else rows:
                    mid = str(m.get("id_str") or m.get("id") or f"{m.get('timeline')}|{m.get('uid')}|{m.get('text')}")
                    if mid in self.seen: continue
                    self.seen.add(mid)
                    if len(self.seen) > 12000: self.seen = set(list(self.seen)[-6000:])
                    ev = {"t": round(max(0.0, time.monotonic() - self.started_mono), 3), "time": str(m.get("timeline") or ""), "user": str(m.get("nickname") or ""), "uid": str(m.get("uid") or ""), "text": str(m.get("text") or ""), "kind": "chat"}
                    with self.path.open("a", encoding="utf-8") as fh: fh.write(json.dumps(ev, ensure_ascii=False) + "\n")
                    self.count += 1
                first = False; self.last_error = ""
            except Exception as exc:
                msg = f"{type(exc).__name__}: {str(exc)[:120]}"
                if msg != self.last_error and self.log: self.log.debug("弹幕采集暂时不可用，将自动重试", error=msg)
                self.last_error = msg
            # A room that is offline may still answer with stale history. Stop polling
            # once the parent recording signals completion.
            self.stop_event.wait(2.0)

def _is_pure_emoji(text: str) -> bool:
    s = re.sub(r"\s+", "", text)
    if not s: return True
    return not any(ch.isalnum() for ch in s)

def filter_events(events: list[dict], cfg: dict) -> list[dict]:
    d = cfg.get("danmaku", {}); keywords = [k.lower() for k in d.get("filter_keywords", []) if k]
    out = []; seen_users: dict[str, float] = {}; last_global = -1e9; bucket: dict[int, int] = {}
    for ev in events:
        text = str(ev.get("text") or "").strip(); user = str(ev.get("uid") or ev.get("user") or ""); t = float(ev.get("t") or 0)
        if not text: continue
        if any(k in text.lower() for k in keywords): continue
        if d.get("filter_pure_emoji") and _is_pure_emoji(text): continue
        if d.get("filter_short_msg") and len(text) < int(d.get("filter_short_len", 2)): continue
        if d.get("filter_repeat_char") and len(text) >= 3 and len(set(text)) <= 2: continue
        if t - last_global < float(d.get("cooldown", 0)): continue
        if t - seen_users.get(user, -1e9) < float(d.get("user_cooldown", 0)): continue
        sec = int(t)
        if bucket.get(sec, 0) >= int(d.get("max_per_second", 30)): continue
        bucket[sec] = bucket.get(sec, 0) + 1; seen_users[user] = t; last_global = t; out.append(ev)
    return out

def _ass_time(seconds: float) -> str:
    cs = max(0, int(round(seconds * 100))); h, cs = divmod(cs, 360000); m, cs = divmod(cs, 6000); s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def write_ass(events: list[dict], path: Path, cfg: dict, width: int = 1920, height: int = 1080) -> int:
    """Render filtered chat into a styled ASS file. Returns rendered line count."""
    d = cfg.get("danmaku", {}); path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    events = filter_events(events, cfg); font = str(d.get("font") or DEFAULT_FONT).replace(",", " ")
    size = int(d.get("font_size", 41)); alpha = int(round((1 - max(0, min(100, int(d.get("opacity", 80))) / 100)) * 255))
    primary = f"&H{alpha:02X}FFFFFF"; bold = -1 if d.get("bold") else 0; margin = int(d.get("top_margin", 12)); spacing = int(d.get("line_spacing", 3)); dur = float(d.get("duration", 20))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Chat,{font},{size},{primary},&H000000FF,&H00141414,&H80000000,{bold},0,0,0,100,100,0,0,1,2.6,0.8,8,24,24,{margin},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lane_h = max(10, size + spacing); max_lanes = max(1, int((height * float(d.get("max_screen_ratio", 40)) / 100) / lane_h)); lanes = [-1e9] * max_lanes
    lines = []; rendered = 0
    for ev in sorted(events, key=lambda x: float(x.get("t") or 0)):
        t = float(ev.get("t") or 0); text = str(ev.get("text") or "").strip().replace("\r", " ").replace("\n", " ").replace("{", "｛").replace("}", "｝")
        if not text: continue
        if d.get("show_username") and ev.get("user"): text = f"{ev.get('user')}：{text}"
        if d.get("anti_overlap"):
            lane = next((i for i, until in enumerate(lanes) if until <= t), None)
            if lane is None: continue
            lanes[lane] = t + min(float(d.get("cooldown", 0)) + 1.5, dur); y = margin + lane * lane_h
        else: y = margin
        lines.append(f"Dialogue: 0,{_ass_time(t)},{_ass_time(t + dur)},Chat,,0,0,0,,{{\\an8\\pos({width // 2},{y})}}{text}")
        rendered += 1
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8-sig"); return rendered

def read_events(path: Path) -> list[dict]:
    out = []
    try:
        with Path(path).open(encoding="utf-8") as fh:
            for line in fh:
                try: out.append(json.loads(line))
                except Exception: continue
    except OSError: pass
    return out
