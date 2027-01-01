"""Durable OpenList -> Baidu Netdisk archive queue integrated into StreamVault."""
from __future__ import annotations
import hashlib, posixpath, re, threading, time, unicodedata, uuid
from datetime import datetime
from pathlib import Path, PurePosixPath

from .openlist import CredentialError, CredentialVault, OpenListClient, OpenListError, UploadCancelled
from .storage import now_ts

TOKENS = ("platform", "anchor", "date", "filename", "title", "recording_id")
ALLOWED_ROOTS = ("/",)


def _truncate_utf8(text: str, limit: int = 180) -> str:
    out = []
    for ch in text:
        if len(("".join(out) + ch).encode("utf-8")) > limit: break
        out.append(ch)
    return "".join(out)


def safe_segment(value, fallback: str = "未命名") -> str:
    """Baidu-safe component: NFKC folds mathematical alphanumerics, no separators/traversal."""
    s = unicodedata.normalize("NFKC", str(value or ""))
    s = "".join(ch for ch in s if unicodedata.category(ch) not in ("Cc", "Cf") and ch not in "\u200b\u200c\u200d\u2060\ufeff")
    s = re.sub(r"[<>:\"/\\\\|?*]", "_", s)
    s = re.sub(r"\s+", " ", s).strip(" .")
    s = _truncate_utf8(s or str(fallback), 180).strip(" .")
    if not s or s in (".", ".."): s = fallback
    return s


def _render_relative(template: str, values: dict) -> list[str]:
    unknown = re.findall(r"\{\{\s*([^{}]+?)\s*\}\}", template)
    for key in unknown:
        if key not in TOKENS: raise ValueError(f"路径模板含未知变量 {{{{{key}}}}}")
    if "{{" in re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", "", template): raise ValueError("路径模板花括号不完整")
    if "filename" not in unknown: raise ValueError("路径模板必须包含 {{filename}}，避免同名覆盖")
    text = template.replace("\\", "/")
    def repl(m):
        key = m.group(1).strip()
        return safe_segment(values.get(key, ""), "")
    rendered = re.sub(r"\{\{\s*([^{}]+?)\s*\}\}", repl, text)
    parts = [safe_segment(x, "目录") for x in rendered.split("/") if x.strip() and x.strip() != "."]
    if not parts or any(x in (".", "..") for x in parts): raise ValueError("路径模板无法生成安全路径")
    return parts


def render_remote_path(row: dict, cloud_cfg: dict, filename: str | None = None) -> str:
    values = {k: row.get(k, "") for k in TOKENS}
    if filename: values["filename"] = filename
    root = str(cloud_cfg.get("remote_root") or "/").strip("/")
    rel = _render_relative(str(cloud_cfg.get("path_template") or "{{platform}}/{{anchor}}/{{date}}/{{filename}}"), values)
    bits = [str(cloud_cfg.get("storage_name") or "baidu").strip("/")] + ([root] if root else []) + rel
    return "/" + "/".join(bits)


class CloudArchive:
    """OpenList connection state and one-at-a-time durable archive worker."""
    def __init__(self, repo, config_store, log, runtime_dir: Path):
        self.repo, self.config_store, self.log = repo, config_store, log
        self.vault = CredentialVault(Path(runtime_dir) / "openlist_secret.dat")
        self._lock = threading.RLock(); self._stop = threading.Event(); self._wake = threading.Event()
        self._cancel_events: dict[str, threading.Event] = {}; self._thread: threading.Thread | None = None
        self._client: OpenListClient | None = None; self._client_key = None
        self._state: dict = {"connected": False, "configured": False, "error": "", "checked_at": ""}

    def _cfg(self) -> dict:
        return self.config_store.snapshot().get("cloud", {})

    def _creds(self) -> dict | None:
        try: return self.vault.load()
        except CredentialError: return None

    def is_configured(self) -> bool:
        cfg = self._cfg(); creds = self._creds()
        return bool(cfg.get("url") and creds and creds.get("password") and creds.get("username") == cfg.get("username"))

    def _key(self, cfg: dict | None = None, creds: dict | None = None):
        cf = cfg or self._cfg(); cr = creds if creds is not None else self._creds()
        if not cf.get("url") or not cr or not cr.get("password") or cr.get("username") != cf.get("username"):
            raise OpenListError("尚未连接 OpenList，请先填写账号和密码并点击连接", transient=False)
        digest = hashlib.sha256(cr["password"].encode("utf-8")).hexdigest()
        return (cf["url"], cf["username"], digest, cf.get("storage_name", "baidu"))

    def _ensure_client(self, force: bool = False) -> OpenListClient:
        with self._lock:
            cfg = self._cfg(); creds = self._creds()
            key = self._key(cfg, creds)
            if force or self._client is None or self._client_key != key:
                client = OpenListClient(cfg["url"], creds["username"], creds["password"])
                client.login()
                self._client, self._client_key = client, key
            return self._client

    def status(self, refresh: bool = False) -> dict:
        if refresh: self.refresh_status()
        with self._lock:
            cfg = self._cfg(); creds = self._creds()
            base = {"enabled": bool(cfg.get("enabled")), "url": cfg.get("url", ""), "username": cfg.get("username", ""), "storage_name": cfg.get("storage_name", "baidu"), "remote_root": cfg.get("remote_root", "/"), "path_template": cfg.get("path_template", ""), "upload_ass": bool(cfg.get("upload_ass")), "max_retries": int(cfg.get("max_retries") or 3), "configured": bool(cfg.get("url") and creds and creds.get("password") and creds.get("username") == cfg.get("username"))}
            same = self._client_key is not None and self._key_quiet(cfg, creds) == self._client_key
            state = dict(self._state) if same else {"connected": False, "configured": base["configured"], "error": "" if base["configured"] else "尚未连接 OpenList", "checked_at": ""}
            if not base["configured"]: state["error"] = "尚未连接 OpenList"
            base.update(state); base["configured"] = bool(cfg.get("url") and creds and creds.get("password") and creds.get("username") == cfg.get("username"))
            return base

    def _key_quiet(self, cfg, creds):
        try: return self._key(cfg, creds)
        except OpenListError: return None

    def refresh_status(self) -> dict:
        cfg = self._cfg()
        base = {"configured": False, "connected": False, "error": "", "checked_at": datetime.now().astimezone().isoformat(timespec="seconds")}
        try:
            client = self._ensure_client(force=True); me = client.me()
            storages = client.list_storages(); name = cfg.get("storage_name", "baidu"); mount = "/" + name
            found = next((x for x in storages if x.get("mount_path", "").rstrip("/") == mount), None)
            if not found: raise OpenListError(f"OpenList 中找不到挂载 {mount}", transient=False)
            info = dict(found); mount_error = ""; mount_ok = False
            if not found.get("disabled") and found.get("status") == "work":
                try:
                    listing = client.list_dir(mount, refresh=False, per_page=1); mount_ok = True
                    info["root_total"] = int(listing.get("total") or 0)
                except OpenListError as exc: mount_error = str(exc)
            else: mount_error = f"挂载状态：{found.get('status')} / disabled={found.get('disabled')}"
            pub = {}
            try: pub = client.public_settings()
            except Exception: pass
            base.update({"configured": True, "connected": True, "username": me.get("username", cfg.get("username")), "role": me.get("role"), "site_title": pub.get("site_title", "OpenList"), "version": pub.get("version", ""), "storage": info, "storages": storages, "mount_ok": mount_ok, "mount_error": mount_error, "error": mount_error})
        except CredentialError as exc:
            base["error"] = str(exc)
        except OpenListError as exc:
            base["configured"] = self.is_configured(); base["error"] = str(exc)
        except Exception as exc:
            base["error"] = f"OpenList 检测失败：{type(exc).__name__}"
        with self._lock:
            self._state = base
            if not base.get("connected"): self._client = None; self._client_key = None
        return self.status(False)

    def connect(self, payload: dict) -> dict:
        if not isinstance(payload, dict): raise ValueError("缺少 OpenList 连接参数")
        cfg = self._cfg(); old = self._creds() or {}
        url = str(payload.get("url") or cfg.get("url") or "").strip().rstrip("/")
        username = str(payload.get("username") or cfg.get("username") or "").strip()[:128]
        password = str(payload.get("password") or "")
        if not password and old.get("username") == username: password = old.get("password", "")
        storage = str(payload.get("storage_name") or cfg.get("storage_name") or "baidu").strip().strip("/")
        if not username or not password: raise ValueError("请填写 OpenList 管理员账号和密码")
        if not storage or "/" in storage or "\\" in storage or storage in (".", ".."): raise ValueError("OpenList 存储挂载名无效")
        client = OpenListClient(url, username, password)
        try:
            client.login(); me = client.me(); storages = client.list_storages()
            mount = "/" + storage; found = next((x for x in storages if x.get("mount_path", "").rstrip("/") == mount), None)
            if not found: raise ValueError(f"找不到挂载 {mount}；现有挂载：{', '.join(x.get('mount_path', '') for x in storages) or '无'}")
            if found.get("disabled") or found.get("status") != "work": raise ValueError(f"挂载 {mount} 当前不可用（status={found.get('status')}, disabled={found.get('disabled')}）")
            client.list_dir(mount, refresh=False, per_page=1)
        except OpenListError as exc:
            raise ValueError(f"OpenList 连接失败：{exc}") from exc
        self.vault.save(username, password)
        self.config_store.update({"cloud": {"url": client.base_url, "username": username, "storage_name": storage}})
        try: pub = client.public_settings()
        except Exception: pub = {}
        with self._lock:
            self._client, self._client_key = client, self._key(self._cfg(), {"username": username, "password": password})
            self._state = {"configured": True, "connected": True, "checked_at": datetime.now().astimezone().isoformat(timespec="seconds"), "error": "", "username": me.get("username", username), "role": me.get("role"), "site_title": pub.get("site_title", "OpenList"), "version": pub.get("version", ""), "storage": dict(found), "storages": storages, "mount_ok": True, "mount_error": ""}
        self.log.success("OpenList 已连接并保存加密凭据", url=client.base_url, storage=storage, driver=found.get("driver", ""))
        return self.status(False)

    def disconnect(self) -> dict:
        with self._lock:
            self._client = None; self._client_key = None; self.vault.clear()
            self._state = {"configured": False, "connected": False, "error": "已断开 OpenList", "checked_at": datetime.now().astimezone().isoformat(timespec="seconds")}
        self.log.info("OpenList 连接已断开，加密密码已清除")
        return self.status(False)

    def _mount(self, cfg: dict | None = None) -> str:
        return "/" + str((cfg or self._cfg()).get("storage_name") or "baidu").strip("/")

    def _safe_path(self, raw: str) -> str:
        text = str(raw or "").strip()
        if not text.startswith("/") or "\\" in text or "\x00" in text: raise ValueError("云端路径必须是挂载内的绝对路径")
        if any(x == ".." for x in text.split("/")): raise ValueError("云端路径不允许包含 ..")
        path = posixpath.normpath(text); mount = self._mount()
        if path != mount and not path.startswith(mount + "/"): raise ValueError("只能在已配置的 OpenList 挂载内浏览")
        return path

    def browse_path(self, raw: str | None = None, refresh: bool = False) -> dict:
        cfg = self._cfg(); mount = self._mount(cfg)
        if not raw: raw = mount + ("/" + cfg.get("remote_root", "").strip("/") if cfg.get("remote_root", "").strip("/") else "")
        path = self._safe_path(raw); client = self._ensure_client()
        try: data = client.list_dir(path, refresh=bool(refresh))
        except OpenListError: raise
        entries = []
        for x in data.get("content") or []:
            if not isinstance(x, dict): continue
            try: size = int(x.get("size") or 0)
            except (TypeError, ValueError): size = 0
            entries.append({"name": str(x.get("name") or ""), "is_dir": bool(x.get("is_dir")), "size": size, "modified": str(x.get("modified") or ""), "created": str(x.get("created") or "")})
        entries.sort(key=lambda x: (not x["is_dir"], x["name"].casefold()))
        return {"path": path, "parent": posixpath.dirname(path) if path != mount else "", "mount": mount, "total": int(data.get("total") or len(entries)), "read_only": bool(data.get("read_only")), "entries": entries}

    def link(self, raw: str) -> dict:
        path = self._safe_path(raw)
        if path == self._mount(): raise ValueError("请选择云端文件")
        return self._ensure_client().link(path)

    def _patch(self, uid: str, **fields) -> dict | None:
        with self._lock:
            row = self.repo.archive_upload(uid)
            if not row: return None
            row.update(fields); row["updated_at"] = now_ts(); self.repo.put_archive_upload(row); return row

    def _new_row(self, rec: dict) -> dict:
        if not rec or rec.get("status") != "ready": raise ValueError("只有处理完成的录像才能归档到百度云")
        original = Path(str(rec.get("path") or "")); source = original
        processed = str(rec.get("processed_path") or "")
        if processed and Path(processed).is_file(): source = Path(processed)
        if not str(source) or not source.is_file(): raise ValueError("待归档的录像文件不存在或尚未落盘")
        try: vsize = source.stat().st_size
        except OSError as exc: raise ValueError(f"无法读取录像文件大小：{type(exc).__name__}") from exc
        if vsize <= 0: raise ValueError("待归档的录像文件是空文件")
        cfg = self._cfg(); ass = None
        if cfg.get("upload_ass"):
            candidates = []
            if rec.get("danmaku_ass"): candidates.append(Path(str(rec["danmaku_ass"])))
            candidates += [original.with_suffix(".ass"), source.with_suffix(".ass")]
            seen = set()
            for p in candidates:
                key = str(p)
                if key in seen: continue
                seen.add(key)
                try:
                    if p.is_file() and p.stat().st_size > 0: ass = p; break
                except OSError: continue
        now = now_ts()
        return {"id": "arc-" + uuid.uuid4().hex[:12], "recording_id": str(rec.get("id") or ""), "source_path": str(source), "ass_path": str(ass) if ass else "", "filename": source.name, "title": str(rec.get("title") or source.stem), "anchor": str(rec.get("anchor") or "未知主播"), "platform": str(rec.get("platform_label") or rec.get("platform") or "直播"), "started_at": str(rec.get("started_at") or ""), "status": "queued", "progress": 0, "uploaded_bytes": 0, "total_bytes": vsize + (ass.stat().st_size if ass else 0), "attempts": 0, "next_attempt_at": 0, "error": "", "message": "等待上传到百度云", "remote_path": "", "remote_ass_path": "", "automatic": False, "_created": now, "updated_at": now}

    def submit_auto(self, rec: dict) -> dict | None:
        if not self._cfg().get("enabled") or not self.is_configured(): return None
        rid = str(rec.get("id") or "")
        with self._lock:
            if any(x.get("recording_id") == rid for x in self.repo.archive_uploads()): return None
            try: row = self._new_row(rec)
            except ValueError as exc:
                self.log.warn("未加入自动云归档", recording_id=rid, reason=str(exc)); return None
            row["automatic"] = True; self.repo.put_archive_upload(row)
        self.log.info("已加入百度云自动归档队列", upload_id=row["id"], recording_id=rid, filename=row["filename"])
        self._wake.set(); return dict(row)

    def submit_manual(self, rec: dict) -> dict:
        if not self.is_configured(): raise ValueError("请先在「云归档」页面连接 OpenList 管理员账号")
        rid = str(rec.get("id") or "")
        with self._lock:
            existing = next((x for x in self.repo.archive_uploads() if x.get("recording_id") == rid), None)
            if existing:
                if existing["status"] in ("queued", "uploading"): raise ValueError("该录像已在云归档队列或上传中")
                if existing["status"] == "uploaded": raise ValueError("该录像已归档到百度云；如需重传，请到「云归档」页面重试")
                row = self._retry_locked(existing["id"], "等待重新归档")
                self.log.info("百度云归档已重新入队", upload_id=row["id"], recording_id=rid)
                return row
            row = self._new_row(rec); self.repo.put_archive_upload(row)
        self.log.info("已加入百度云手动归档队列", upload_id=row["id"], recording_id=rid, filename=row["filename"])
        self._wake.set(); return dict(row)

    def _retry_locked(self, uid: str, message: str = "等待重新上传") -> dict:
        row = self.repo.archive_upload(uid)
        if not row: raise KeyError(uid)
        if row["status"] in ("uploading", "queued"): raise ValueError("归档任务正在进行，无需重复重试")
        # Keep a previously reserved remote path so an explicit re-upload updates that same archive object.
        row.update(status="queued", progress=0, uploaded_bytes=0, attempts=0, next_attempt_at=0, error="", message=message, updated_at=now_ts())
        self.repo.put_archive_upload(row); self._wake.set(); return dict(row)

    def retry(self, uid: str) -> dict:
        with self._lock: return self._retry_locked(uid)

    def pause(self, uid: str) -> dict:
        with self._lock:
            row = self.repo.archive_upload(uid)
            if not row: raise KeyError(uid)
            if row["status"] == "paused": return dict(row)
            if row["status"] in ("uploaded", "failed"): raise ValueError("任务当前未在上传")
            ev = self._cancel_events.get(uid)
            if row["status"] == "uploading" and ev is not None:
                ev.set(); return dict(row)
            if row["status"] == "queued":
                row = self._patch(uid, status="paused", next_attempt_at=0, message="已暂停，可点击重试继续"); return dict(row)
            raise ValueError("任务当前未在上传")

    def remove(self, uid: str) -> bool:
        with self._lock:
            row = self.repo.archive_upload(uid)
            if not row: raise KeyError(uid)
            if row["status"] == "uploading": raise ValueError("上传进行中，请先暂停再移除记录")
            ok = self.repo.delete_archive_upload(uid)
            if ok: self.log.info("已从云归档列表移除队列记录（本地与云端文件均保留）", upload_id=uid)
            return ok

    def rows(self) -> list[dict]:
        return [dict(x) for x in self.repo.archive_uploads()]

    def start(self) -> None:
        if self._thread and self._thread.is_alive(): return
        self._stop.clear()
        with self._lock:
            for row in self.repo.archive_uploads():
                if row.get("status") == "uploading":
                    # An interrupted HTTP request may have partially uploaded; restart safely from byte 0.
                    row.update(status="queued", progress=0, uploaded_bytes=0, next_attempt_at=0, error="", message="上次退出中断，已自动恢复排队", attempts=min(int(row.get("attempts") or 0), 0), updated_at=now_ts())
                    self.repo.put_archive_upload(row)
        self._thread = threading.Thread(target=self._worker, name="streamvault-openlist", daemon=True); self._thread.start()

    def shutdown(self) -> None:
        self._stop.set(); self._wake.set()
        with self._lock:
            for ev in self._cancel_events.values(): ev.set()
        if self._thread and self._thread.is_alive(): self._thread.join(timeout=6)

    def _worker(self) -> None:
        while not self._stop.is_set():
            try:
                now = time.time()
                rows = [x for x in self.repo.archive_uploads() if x.get("status") == "queued" and float(x.get("next_attempt_at") or 0) <= now]
                rows.sort(key=lambda x: (float(x.get("next_attempt_at") or 0), float(x.get("_created") or 0)))
                if rows: self._process(rows[0]["id"]); continue
                self._wake.clear()
                if self._stop.is_set(): break
                self._wake.wait(0.4)
            except Exception as exc:
                self.log.error("云归档工作线程异常", error=f"{type(exc).__name__}: {str(exc)[:200]}")
                self._stop.wait(1)

    def _process(self, uid: str) -> None:
        with self._lock:
            row = self.repo.archive_upload(uid)
            if not row or row.get("status") != "queued": return
            attempts = int(row.get("attempts") or 0) + 1
            row.update(status="uploading", progress=0, uploaded_bytes=0, attempts=attempts, next_attempt_at=0, error="", message="正在上传到百度云", updated_at=now_ts())
            self.repo.put_archive_upload(row); cancel = threading.Event(); self._cancel_events[uid] = cancel
        self.log.info("开始云归档上传", upload_id=uid, attempt=attempts, filename=row.get("filename", ""))
        try: self._upload_assets(row, cancel)
        except UploadCancelled:
            self._patch(uid, status="paused", message="应用退出，上传已暂停，可点击重试继续" if self._stop.is_set() else "已暂停，可点击重试继续", error="")
            self.log.info("云归档上传已暂停", upload_id=uid)
        except Exception as exc:
            msg = str(exc).strip()[:500] or type(exc).__name__
            permanent_types = (FileNotFoundError, ValueError, CredentialError)
            transient = isinstance(exc, OpenListError) and exc.transient
            max_tries = int(self._cfg().get("max_retries") or 3)
            if transient and attempts < max_tries and not self._stop.is_set():
                delay = min(300, 15 * (3 ** (attempts - 1)))
                self._patch(uid, status="queued", progress=0, uploaded_bytes=0, next_attempt_at=time.time() + delay, error=msg, message=f"第 {attempts} 次尝试失败，{delay} 秒后自动重试")
                self.log.warn("云归档暂时失败，将自动重试", upload_id=uid, attempt=attempts, retry_in=delay, error=msg)
            else:
                self._patch(uid, status="failed", error=msg, message="上传失败，可点击重试")
                self.log.error("云归档上传失败", upload_id=uid, attempt=attempts, error=msg)
        else:
            done = self.repo.archive_upload(uid) or row; total = int(done.get("total_bytes") or 0)
            self._patch(uid, status="uploaded", progress=100, uploaded_bytes=total, error="", message="已归档到百度云", remote_path=done.get("remote_path", ""), remote_ass_path=done.get("remote_ass_path", ""))
            self.log.success("录像已归档到百度云", upload_id=uid, filename=done.get("filename", ""), remote_path=done.get("remote_path", ""))
        finally:
            with self._lock: self._cancel_events.pop(uid, None)

    def _plan_paths(self, row: dict, cfg: dict, client: OpenListClient) -> dict:
        desired = render_remote_path(row, cfg); parent = posixpath.dirname(desired); leaf = posixpath.basename(desired)
        client.ensure_dirs(parent)
        listing = client.list_dir(parent, refresh=False)
        existing = {str(x.get("name", "")).casefold() for x in listing.get("content") or [] if isinstance(x, dict)}
        reserved = {str(x.get("remote_path", "")).casefold() for x in self.repo.archive_uploads() if x.get("id") != row["id"] and x.get("remote_path")}
        stem, suffix = PurePosixPath(leaf).stem, PurePosixPath(leaf).suffix
        candidate, n = desired, 1
        while candidate.casefold() in existing or candidate.casefold() in reserved:
            n += 1
            if n > 9999: raise ValueError("云端同名文件过多，无法分配归档文件名")
            candidate = parent + "/" + stem + f" ({n})" + suffix
        remote_ass = str(PurePosixPath(candidate).with_suffix(".ass")) if row.get("ass_path") else ""
        return self._patch(row["id"], remote_path=candidate, remote_ass_path=remote_ass)

    def _upload_assets(self, row: dict, cancel: threading.Event) -> None:
        uid = row["id"]; cfg = self._cfg(); client = self._ensure_client()
        if not row.get("remote_path"):
            row = self._plan_paths(row, cfg, client)
            self.log.info("已分配云归档路径", upload_id=uid, remote_path=row["remote_path"])
        remote = row["remote_path"]; parent = posixpath.dirname(remote); client.ensure_dirs(parent)
        total = int(row.get("total_bytes") or 0); base = 0; last = [0.0]
        def report(sent: int, force: bool = False):
            overall = base + int(sent); nonlocal total
            pct = min(99, int(overall * 100 / total)) if total > 0 else 0
            mono = time.monotonic()
            if force or mono - last[0] >= 0.2 or sent <= 0 or sent >= Path(row["source_path"]).stat().st_size:
                last[0] = mono; self._patch(uid, uploaded_bytes=overall, progress=pct)
        video = Path(row["source_path"])
        if not video.is_file(): raise FileNotFoundError("本地录像文件已不存在：" + str(video))
        vsize = video.stat().st_size; report(0, True)
        client.put_file(video, remote, lambda n: report(n, n <= 0), cancel); base = vsize; report(0, True)
        ass_raw = row.get("ass_path") or ""
        if ass_raw:
            ap = Path(ass_raw)
            if ap.is_file() and ap.stat().st_size > 0:
                if not row.get("remote_ass_path"): raise ValueError("缺少字幕云端路径")
                client.put_file(ap, row["remote_ass_path"], lambda n: report(n, n <= 0), cancel); report(ap.stat().st_size, True)
            else:
                # Subtitles are optional sidecars: the primary recording is still safely archived.
                total = vsize; self._patch(uid, total_bytes=total); self.log.warn("字幕文件已不存在，继续归档主录像", upload_id=uid)
