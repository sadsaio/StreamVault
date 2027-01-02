"""Offline regression checks for NAS administrator authentication and POSIX secrets."""
from __future__ import annotations
import os
import stat
import sys
import tempfile
import unittest
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamvault import auth, openlist


class AdminAuthTests(unittest.TestCase):
    def _password(self, directory):
        lines = (Path(directory) / "auth" / "initial_admin_password.txt").read_text(encoding="utf-8").splitlines()
        return lines[2].split("：", 1)[1].strip()

    def test_generated_login_signed_session_and_rotation(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = {k: os.environ.pop(k, None) for k in ("STREAMVAULT_ADMIN_PASSWORD", "STREAMVAULT_ADMIN_PASSWORD_FILE", "STREAMVAULT_ADMIN_USER")}
            try:
                # A fresh install is locked to the documented bootstrap password;
                # legacy environment overrides must not replace it or reset an existing admin.
                os.environ["STREAMVAULT_ADMIN_PASSWORD"] = "Attempted-env-override-2027!"
                os.environ["STREAMVAULT_ADMIN_PASSWORD_FILE"] = str(Path(tmp) / "unused-secret")
                a = auth.AdminAuth(Path(tmp), required=True, iterations=10_000)
                self.assertTrue(a.initial_generated)
                initial = self._password(tmp)
                self.assertEqual(initial, "admin123")
                self.assertEqual(initial, auth.INITIAL_ADMIN_PASSWORD)
                self.assertTrue(a.login("admin", initial))
                self.assertFalse(a.login("admin", "Attempted-env-override-2027!"))
                self.assertTrue(self._password(tmp) == initial)
                state = json.loads(a.state_path.read_text(encoding="utf-8")); self.assertNotIn(initial, state["verifier"])
                self.assertFalse(a.login(a.username, "wrong"))
                old_token, expires = a.issue_session()
                self.assertEqual(a.validate_session(old_token), a.username)
                self.assertIsNone(a.validate_session(old_token + "x"))
                self.assertIsNone(a.validate_session(old_token[:-1] + ("A" if old_token[-1] != "A" else "B")))
                self.assertIsNone(a.validate_session(old_token, now=expires))
                self.assertFalse(a.change_password("wrong", "another sufficiently long password"))
                with self.assertRaises(ValueError): a.change_password(initial, "short")
                with self.assertRaises(ValueError): a.change_password(initial, initial)
                replacement = "Correct-horse-battery-2027!"
                self.assertTrue(a.change_password(initial, replacement))
                self.assertFalse(a.initial_path.exists())
                self.assertIsNone(a.validate_session(old_token))
                self.assertFalse(a.login(a.username, initial))
                new_token, _ = a.issue_session()
                self.assertEqual(a.validate_session(new_token), a.username)
                state = a.state_path.read_text(encoding="utf-8")
                self.assertNotIn(replacement, state); self.assertNotIn(initial, state)
                # A restart loads the verifier and does not reset the UI-chosen password.
                b = auth.AdminAuth(Path(tmp), required=True, iterations=10_000)
                self.assertFalse(b.initial_generated)
                self.assertTrue(b.login(b.username, replacement))
                self.assertFalse(b.login(b.username, initial))
            finally:
                for key, value in saved.items():
                    if value is not None: os.environ[key] = value

    def test_rate_limiter_window_and_reset(self):
        limiter = auth.LoginRateLimiter(max_failures=3, window=60, lockout=120)
        for i in range(3): limiter.failure("lan-client", now=100.0 + i)
        self.assertGreater(limiter.retry_after("lan-client", now=103.0), 0)
        self.assertEqual(limiter.retry_after("other-client", now=103.0), 0)
        limiter.success("lan-client")
        self.assertEqual(limiter.retry_after("lan-client", now=103.0), 0)
        limiter.failure("lan-client", now=104.0)
        self.assertEqual(limiter.retry_after("lan-client", now=104.0), 0)

    def test_non_loopback_defaults_require_auth(self):
        self.assertTrue(auth.auth_required_for_host("0.0.0.0", {}))
        self.assertTrue(auth.auth_required_for_host("192.168.1.5", {}))
        self.assertFalse(auth.auth_required_for_host("127.0.0.1", {}))
        self.assertFalse(auth.auth_required_for_host("127.0.0.1", {"STREAMVAULT_AUTH": "disabled"}))
        self.assertTrue(auth.auth_required_for_host("127.0.0.1", {"STREAMVAULT_AUTH": "required"}))


@unittest.skipIf(os.name == "nt", "POSIX AES-GCM branch runs on the Linux CI runner / NAS image")
class PosixVaultTests(unittest.TestCase):
    def test_aes_gcm_roundtrip_tamper_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = openlist.CredentialVault(Path(tmp) / "openlist_secret.dat")
            password = "synthetic-test-password-not-a-real-credential"
            vault.save("test-admin", password)
            raw = vault.path.read_bytes()
            self.assertNotIn(password.encode(), raw)
            self.assertNotIn(b"test-admin", raw)
            self.assertEqual(vault.load(), {"username": "test-admin", "password": password})
            self.assertIn("AES-256-GCM", vault.protection_label)
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(vault._key_path.stat().st_mode), 0o600)
            doc = raw.decode("ascii")
            # Flipping the first ciphertext character preserves JSON shape but must fail GCM authentication.
            marker = '"ciphertext": "'; pos = doc.index(marker) + len(marker)
            changed = doc[:pos] + ("A" if doc[pos] != "A" else "B") + doc[pos + 1:]
            vault.path.write_text(changed, encoding="ascii")
            with self.assertRaises(Exception): vault.load()
            vault.clear()
            self.assertFalse(vault.path.exists())
            self.assertFalse(vault._key_path.exists())


class RouteRegistrationTests(unittest.TestCase):
    """Regression: POST /api/bili/qr/poll was registered GET-only and answered 405.

    The login page posts the JSON body {"qrcode_key": ...}; Starlette's default
    Route allows GET only, so the frontend's api() could not parse the
    plain-text 405 and the dialog showed the generic
    "网络波动，稍后自动重试…" message even though the QR code was valid.
    """

    def test_frontend_post_to_qr_poll_reaches_handler(self):
        from types import SimpleNamespace
        from starlette.applications import Starlette
        from starlette.testclient import TestClient
        from streamvault.api import Api

        seen = {}

        class FakeBili:
            def qr_poll(self, key):
                seen["key"] = key
                return {"status": "waiting", "message": "请使用 B 站手机客户端扫码"}

        stub = SimpleNamespace(engine=None, config=None, repo=None, log=None, auth=FakeBili(), uploader=None, cloud=None, notifier=None, admin_auth=None)
        app = Starlette(routes=Api(stub).routes())
        with TestClient(app) as client:
            r = client.post("/api/bili/qr/poll", json={"qrcode_key": "synthetic-key"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"ok": True, "status": "waiting", "message": "请使用 B 站手机客户端扫码"})
        self.assertEqual(seen["key"], "synthetic-key")


if __name__ == "__main__":
    unittest.main()
