"""Structured event log and durable task/recording/upload repositories."""
from __future__ import annotations
from collections import deque
from datetime import datetime, timezone
import json, sqlite3, sys, threading, traceback, uuid
from pathlib import Path
from typing import Any

from .config import RUNTIME_DIR, ensure_runtime

def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")

def now_ts() -> float:
    return datetime.now().timestamp()

class AppLog:
    def __init__(self, capacity: int = 3000):
        ensure_runtime(); self.path = RUNTIME_DIR / "logs" / "streamvault.log"
        self.items: deque[dict] = deque(maxlen=capacity); self.lock = threading.RLock()
        self._listeners: list = []
    def emit(self, level: str, message: str, **fields: Any) -> dict:
        if level == "error":
            fields.setdefault("error_id", uuid.uuid4().hex[:8])
            if "traceback" not in fields:
                exc = sys.exc_info()[1]
                if exc is not None:
                    try:
                        tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
                        fields["traceback"] = tb.strip()[-12000:]
                    except Exception:
                        pass
        item = {"time": now_iso(), "level": level, "message": str(message)}
        if fields: item.update(fields)
        with self.lock:
            self.items.append(item); self._listeners[:] = [cb for cb in self._listeners if not cb(item)]
            try:
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
            except OSError: pass
        return item
    def info(self, message: str, **fields): return self.emit("info", message, **fields)
    def success(self, message: str, **fields): return self.emit("success", message, **fields)
    def warn(self, message: str, **fields): return self.emit("warning", message, **fields)
    def error(self, message: str, **fields): return self.emit("error", message, **fields)
    def debug(self, message: str, **fields): return self.emit("debug", message, **fields)
    def recent(self, limit: int = 200, level: str | None = None) -> list[dict]:
        with self.lock:
            items = list(self.items)
        if level and level != "all": items = [i for i in items if i["level"] == level]
        return items[-max(1, min(limit, 3000)):]
    def clear(self):
        with self.lock: self.items.clear()

class Repository:
    """Small repository layer; all dynamic state is JSON in SQLite and survives restart."""
    def __init__(self, path: Path | None = None):
        ensure_runtime(); self.path = Path(path or (RUNTIME_DIR / "streamvault.db")); self.lock = threading.RLock()
        with self.lock, self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS tasks (id TEXT PRIMARY KEY, created_at REAL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS recordings (id TEXT PRIMARY KEY, created_at REAL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS uploads (id TEXT PRIMARY KEY, created_at REAL, data TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS archive_uploads (id TEXT PRIMARY KEY, created_at REAL, data TEXT NOT NULL);
            """)
    def _connect(self):
        db = sqlite3.connect(self.path, timeout=15); db.row_factory = sqlite3.Row; return db
    def _put(self, table: str, item: dict):
        with self.lock, self._connect() as db:
            db.execute(f"INSERT OR REPLACE INTO {table}(id,created_at,data) VALUES(?,?,?)", (item["id"], item.get("_created", now_ts()), json.dumps(item, ensure_ascii=False)))
    def _all(self, table: str) -> list[dict]:
        with self.lock, self._connect() as db:
            return [json.loads(r["data"]) for r in db.execute(f"SELECT data FROM {table} ORDER BY created_at DESC")]
    def _get(self, table: str, item_id: str) -> dict | None:
        with self.lock, self._connect() as db:
            r = db.execute(f"SELECT data FROM {table} WHERE id=?", (item_id,)).fetchone()
            return json.loads(r["data"]) if r else None
    def _delete(self, table: str, item_id: str) -> bool:
        with self.lock, self._connect() as db:
            return db.execute(f"DELETE FROM {table} WHERE id=?", (item_id,)).rowcount > 0
    def put_task(self, x): self._put("tasks", x)
    def tasks(self): return self._all("tasks")
    def delete_task(self, tid): return self._delete("tasks", tid)
    def put_recording(self, x): self._put("recordings", x)
    def recordings(self): return self._all("recordings")
    def recording(self, rid): return self._get("recordings", rid)
    def delete_recording(self, rid): return self._delete("recordings", rid)
    def put_upload(self, x): self._put("uploads", x)
    def uploads(self): return self._all("uploads")
    def upload(self, uid): return self._get("uploads", uid)
    def delete_upload(self, uid): return self._delete("uploads", uid)
    def put_archive_upload(self, x): self._put("archive_uploads", x)
    def archive_uploads(self): return self._all("archive_uploads")
    def archive_upload(self, uid): return self._get("archive_uploads", uid)
    def delete_archive_upload(self, uid): return self._delete("archive_uploads", uid)

