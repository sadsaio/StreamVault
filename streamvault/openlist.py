"""OpenList client with a local encrypted credential vault (Windows DPAPI / Linux AES-256-GCM)."""
from __future__ import annotations
import base64, ctypes, json, os, secrets, threading
from pathlib import Path
from urllib.parse import quote, urlsplit
import requests


class OpenListError(RuntimeError):
    def __init__(self, message: str, code: int | None = None, transient: bool = False, http_status: int | None = None):
        super().__init__(message)
        self.code, self.transient, self.http_status = code, bool(transient), http_status


class UploadCancelled(Exception):
    pass


class CredentialError(RuntimeError):
    pass


def _dpapi(data: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise CredentialError("OpenList 凭据加密仅支持 Windows DPAPI")
    from ctypes import wintypes
    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    fn = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(BLOB), ctypes.c_void_p, ctypes.POINTER(BLOB), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(BLOB)]
    fn.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]; kernel32.LocalFree.restype = ctypes.c_void_p
    buf = ctypes.create_string_buffer(data, len(data))
    entropy = ctypes.create_string_buffer(b"StreamVault.OpenList.v1")
    blob_in = BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_ent = BLOB(len(entropy.raw) - 1, ctypes.cast(entropy, ctypes.POINTER(ctypes.c_char)))
    blob_out = BLOB()
    ok = fn(ctypes.byref(blob_in), None if protect else None, ctypes.byref(blob_ent), None, None, 1, ctypes.byref(blob_out))
    if not ok:
        raise CredentialError(f"Windows DPAPI 调用失败：{ctypes.get_last_error()}")
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(blob_out.pbData, ctypes.c_void_p))


class CredentialVault:
    """Protect OpenList credentials locally; never fall back to plaintext.

    Windows keeps the existing DPAPI format bound to the current Windows user.
    NAS/Linux uses AES-256-GCM with a per-data-volume 256-bit key file (0600).
    The Linux key is stored beside the ciphertext; it protects against accidental
    disclosure of config/database copies and casual disk inspection, not against
    a process running as the same NAS account or root. Protect the data volume.
    """
    AAD = b"StreamVault.OpenList.v2"

    def __init__(self, path: Path):
        self.path = Path(path)

    @property
    def protection_label(self) -> str:
        return "Windows DPAPI（仅当前 Windows 用户可解密）" if os.name == "nt" else "AES-256-GCM（密钥仅保存在本机数据卷）"

    @property
    def _key_path(self) -> Path:
        return self.path.with_name(self.path.name + ".key")

    def _linux_key(self, create: bool) -> bytes:
        if self._key_path.exists():
            try:
                raw = base64.urlsafe_b64decode(self._key_path.read_text(encoding="ascii").strip() + "===")
                if len(raw) == 32: return raw
            except Exception:
                pass
            raise CredentialError("OpenList 凭据密钥文件损坏，请重新连接以生成新的加密凭据")
        if not create:
            raise CredentialError("OpenList 凭据密钥缺失，请重新连接以生成新的加密凭据")
        raw = secrets.token_bytes(32)
        self._key_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._key_path.with_name(self._key_path.name + ".tmp-" + secrets.token_hex(4))
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as fh: fh.write(base64.urlsafe_b64encode(raw))
            try: os.chmod(tmp, 0o600)
            except OSError: pass
            os.replace(tmp, self._key_path)
        finally:
            try: tmp.unlink()
            except FileNotFoundError: pass
        return raw

    def save(self, username: str, password: str):
        payload = json.dumps({"username": username, "password": password}, ensure_ascii=False).encode("utf-8")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                sealed = _dpapi(payload, True)
                doc = json.dumps({"version": 1, "scheme": "windows-dpapi", "blob": base64.b64encode(sealed).decode("ascii")}).encode("ascii")
            else:
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                nonce = secrets.token_bytes(12)
                sealed = AESGCM(self._linux_key(True)).encrypt(nonce, payload, self.AAD)
                doc = json.dumps({"version": 2, "scheme": "posix-aes-256-gcm", "nonce": base64.urlsafe_b64encode(nonce).decode("ascii"), "ciphertext": base64.urlsafe_b64encode(sealed).decode("ascii")}).encode("ascii")
            tmp = self.path.with_name(self.path.name + ".tmp-" + secrets.token_hex(4))
            fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as fh: fh.write(doc)
                try: os.chmod(tmp, 0o600)
                except OSError: pass
                os.replace(tmp, self.path)
            finally:
                try: tmp.unlink()
                except FileNotFoundError: pass
        except CredentialError:
            raise
        except Exception as exc:
            raise CredentialError("无法加密保存 OpenList 凭据") from exc

    def load(self) -> dict | None:
        if not self.path.exists(): return None
        try:
            doc = json.loads(self.path.read_text(encoding="ascii"))
            if os.name == "nt":
                if doc.get("version") != 1 or doc.get("scheme") != "windows-dpapi": raise ValueError("unsupported vault format")
                raw = _dpapi(base64.b64decode(doc["blob"]), False)
            else:
                if doc.get("version") != 2 or doc.get("scheme") != "posix-aes-256-gcm": raise ValueError("unsupported vault format")
                from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                nonce = base64.urlsafe_b64decode(doc["nonce"]); sealed = base64.urlsafe_b64decode(doc["ciphertext"])
                if len(nonce) != 12: raise ValueError("invalid nonce")
                raw = AESGCM(self._linux_key(False)).decrypt(nonce, sealed, self.AAD)
            obj = json.loads(raw.decode("utf-8"))
            if not isinstance(obj.get("username"), str) or not isinstance(obj.get("password"), str): raise ValueError("invalid vault payload")
            return {"username": obj["username"], "password": obj["password"]}
        except CredentialError:
            raise
        except Exception as exc:
            raise CredentialError("本地 OpenList 凭据无法解密，请重新连接") from exc

    def clear(self):
        try: self.path.unlink()
        except FileNotFoundError: pass
        except OSError as exc: raise CredentialError(f"无法清除 OpenList 凭据：{exc}") from exc
        try: self._key_path.unlink()
        except FileNotFoundError: pass
        except OSError: pass


class _ProgressReader:
    def __init__(self, fh, total: int, callback, cancel_event):
        self.fh, self.total, self.callback, self.cancel_event, self.sent = fh, total, callback, cancel_event, 0
        self.total_length = total
    def __len__(self): return self.total
    def read(self, size: int = -1):
        if self.cancel_event is not None and self.cancel_event.is_set(): raise UploadCancelled()
        chunk = self.fh.read(size)
        if chunk:
            self.sent += len(chunk)
            if self.callback: self.callback(self.sent)
        return chunk
    def close(self):
        try: self.fh.close()
        except Exception: pass


class OpenListClient:
    """Direct-LAN OpenList v4 JSON client. Passwords and JWTs stay in memory."""
    def __init__(self, base_url: str, username: str = "", password: str = "", timeout: float = 12):
        url = str(base_url or "").strip().rstrip("/"); parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.username or parts.password or parts.query or parts.fragment:
            raise OpenListError("OpenList 地址无效，需要 http:// 或 https:// 地址", transient=False)
        self.base_url, self.username, self.password, self.timeout, self.token = url, username, password, timeout, ""
        self.session = requests.Session(); self.session.trust_env = False  # never send LAN credentials through a system proxy
        self._ensured: set[str] = set()

    def _failure(self, message: str, code=None, http_status=None, auth=False, transient=False) -> OpenListError:
        low = str(message).lower()
        # Network/upload paths already know the failure is retryable; HTTP/code hints can add it too.
        transient = bool(transient) or http_status in (429, 500, 502, 503, 504) or (code is not None and int(code) >= 500)
        if any(x in low for x in ("timeout", "timed out", "connection", "temporarily", "too many", "rate limit", "busy")):
            transient = True
        return OpenListError(str(message)[:300] or "OpenList 请求失败", code=code, transient=transient and not auth, http_status=http_status)

    def _request(self, method: str, path: str, payload: dict | None = None, auth: bool = True, retry_auth: bool = True, timeout: float | None = None) -> dict:
        headers = {"Accept": "application/json"}
        if auth:
            if not self.token: self.login()
            headers["Authorization"] = self.token
        try:
            r = self.session.request(method, self.base_url + path, json=payload, headers=headers, timeout=timeout or self.timeout)
        except requests.Timeout as exc:
            raise self._failure("连接 OpenList 超时，请检查 NAS 与端口", transient=True) from exc
        except requests.RequestException as exc:
            raise self._failure(f"无法连接 OpenList：{type(exc).__name__}", transient=True) from exc
        try: body = r.json()
        except Exception as exc:
            if r.status_code in (401, 403) and auth and retry_auth and self.password:
                self.login(); return self._request(method, path, payload, auth, False, timeout)
            raise self._failure("OpenList 返回了非 JSON 响应，请检查服务地址", http_status=r.status_code) from exc
        if not isinstance(body, dict): raise self._failure("OpenList 响应格式无效", http_status=r.status_code)
        code = body.get("code")
        if r.status_code >= 400 or code != 200:
            if r.status_code in (401, 403) and auth and retry_auth and self.password:
                self.login(); return self._request(method, path, payload, auth, False, timeout)
            msg = str(body.get("message") or body.get("msg") or f"HTTP {r.status_code}")[:300]
            # OpenList mirrors its JSON code into HTTP status for many failures; trust the JSON code when present.
            try: cnum = int(code)
            except (TypeError, ValueError): cnum = None
            err = self._failure(msg, code=cnum if cnum is not None else r.status_code, http_status=r.status_code)
            if cnum in (401, 403): err.transient = False
            raise err
        return body

    def login(self) -> str:
        if not self.username or not self.password: raise OpenListError("请先设置 OpenList 用户名和密码", transient=False)
        body = self._request("POST", "/api/auth/login", {"username": self.username, "password": self.password}, auth=False, timeout=min(self.timeout, 12))
        token = (body.get("data") or {}).get("token") if isinstance(body.get("data"), dict) else None
        if not token: raise OpenListError("OpenList 登录未返回访问令牌", transient=False)
        self.token = str(token); self._ensured.clear(); return self.token

    def me(self) -> dict:
        d = self._request("GET", "/api/me").get("data") or {}
        return {"username": d.get("username", self.username), "role": d.get("role"), "disabled": bool(d.get("disabled"))}

    def public_settings(self) -> dict:
        d = self._request("GET", "/api/public/settings", auth=False).get("data") or {}
        return {"version": str(d.get("version") or "")[:200], "site_title": str(d.get("site_title") or "OpenList")[:100]}

    def list_storages(self) -> list[dict]:
        d = self._request("GET", "/api/admin/storage/list").get("data") or {}
        out = []
        for x in (d.get("content") or []) if isinstance(d, dict) else []:
            if not isinstance(x, dict): continue
            out.append({"id": x.get("id"), "mount_path": str(x.get("mount_path") or ""), "driver": str(x.get("driver") or ""), "status": str(x.get("status") or "unknown"), "disabled": bool(x.get("disabled"))})
        return out

    def list_dir(self, path: str, refresh: bool = False, per_page: int = 200) -> dict:
        b = self._request("POST", "/api/fs/list", {"path": path, "refresh": bool(refresh), "page": 1, "per_page": int(per_page)}, timeout=35)
        d = b.get("data") or {}
        if not isinstance(d, dict): d = {}
        return {"content": d.get("content") or [], "total": d.get("total", len(d.get("content") or [])), "read_only": bool(d.get("read_only")), "provider": d.get("provider", "")}

    def mkdir(self, path: str) -> None:
        try: self._request("POST", "/api/fs/mkdir", {"path": path}, timeout=35)
        except OpenListError as exc:
            if "exist" in str(exc).lower() or "已存在" in str(exc): return
            raise

    def ensure_dirs(self, dir_path: str) -> None:
        parts = [x for x in dir_path.split("/") if x]
        cur = ""
        for part in parts:
            cur += "/" + part
            if cur in self._ensured: continue
            self.mkdir(cur); self._ensured.add(cur)

    def link(self, path: str) -> dict:
        d = self._request("POST", "/api/fs/get", {"path": path, "password": ""}).get("data") or {}
        url = d.get("raw_url") or d.get("url") or ""
        if not isinstance(url, str) or not url.startswith(("http://", "https://")): raise OpenListError("OpenList 未返回可用的文件链接", transient=False)
        return {"url": url, "name": str(d.get("name") or ""), "size": int(d.get("size") or 0), "sign": bool(d.get("sign"))}

    def put_file(self, local_path: str | Path, remote_path: str, progress_cb=None, cancel_event: threading.Event | None = None) -> int:
        p = Path(local_path); total = p.stat().st_size
        if not p.is_file(): raise FileNotFoundError(str(p))
        for auth_try in range(2):
            if cancel_event is not None and cancel_event.is_set(): raise UploadCancelled()
            if not self.token: self.login()
            headers = {"Authorization": self.token, "Content-Type": "application/octet-stream", "Content-Length": str(total), "File-Path": quote(remote_path, safe="/")}
            fh = p.open("rb"); reader = _ProgressReader(fh, total, progress_cb, cancel_event)
            try:
                if progress_cb: progress_cb(0)
                r = self.session.put(self.base_url + "/api/fs/put", data=reader, headers=headers, timeout=(12, 600))
            except UploadCancelled:
                reader.close(); raise
            except requests.Timeout as exc:
                reader.close()
                if cancel_event is not None and cancel_event.is_set(): raise UploadCancelled() from exc
                raise self._failure("上传 OpenList 超时，网络可能中断", transient=True) from exc
            except requests.RequestException as exc:
                reader.close()
                if cancel_event is not None and cancel_event.is_set(): raise UploadCancelled() from exc
                raise self._failure(f"上传连接中断：{type(exc).__name__}", transient=True) from exc
            finally:
                reader.close()
            try: body = r.json()
            except Exception as exc:
                if r.status_code in (401, 403) and auth_try == 0 and self.password:
                    self.login(); continue
                raise self._failure("上传返回了非 JSON 响应，远端结果未知", http_status=r.status_code) from exc
            code = body.get("code") if isinstance(body, dict) else None
            if r.status_code in (401, 403) and auth_try == 0 and self.password:
                self.login(); continue
            if r.status_code == 200 and code == 200: return total
            msg = str(body.get("message") or body.get("msg") or f"HTTP {r.status_code}") if isinstance(body, dict) else "响应格式无效"
            try: cnum = int(code)
            except (TypeError, ValueError): cnum = None
            raise self._failure(msg, code=cnum if cnum is not None else r.status_code, http_status=r.status_code)
        raise OpenListError("OpenList 身份验证失效", transient=False)
