"""Offline tests for the local feedback report, redaction and traceback capture."""
from __future__ import annotations
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from streamvault import feedback as fb
from streamvault.api import Api


def sample_diag():
    return {
        "version": "1.1.6",
        "os": "Windows-11-10.0.26100-SP0",
        "python": "3.13.1",
        "ffmpeg_version": "ffmpeg version 7.1 Copyright (c) 2000-2025",
        "streamget": "4.0.10",
        "yt_dlp": "2026.12.12",
        "biliup": "C:\\Users\\Alice\\biliup.exe",
        "encoders": {"libx264": True, "aac": True},
        "checks": [
            {"name": "FFmpeg 可执行文件", "ok": True, "detail": "C:\\Users\\Alice\\ffmpeg.exe"},
            {"name": "B 站扫码会话", "ok": False, "detail": "未登录"},
        ],
    }


class FeedbackRedactionTests(unittest.TestCase):
    def test_secret_path_url_ip_and_note_are_redacted(self):
        logs = []
        for i in range(12):
            logs.append({"time": f"2027-01-02T11:00:{i:02d}+08:00", "level": "info", "message": f"步骤 {i}", "task_id": "task-safe", "url": "https://live.example/room?token=SECRET_QUERY"})
        logs.insert(7, {
            "time": "2027-01-02T11:00:07+08:00", "level": "error",
            "message": "录制失败 https://cdn.example/x.m3u8?sign=SECRET_SIG C:\\Users\\Alice Smith\\Videos\\SecretStreamer\\clip.mp4",
            "task_id": "task-safe", "recording_id": "rec-safe", "title": "秘密主播标题",
            "filename": "秘密文件.mp4", "path": "C:\\Users\\Alice\\Videos\\x.mp4",
            "exit_code": 255, "error": "HTTP 403: token=SECRET_ERROR", "cookie": "SECRET_COOKIE",
            "error_id": "abcd1234", "traceback": "File \"C:\\Users\\Alice\\repo\\streamvault\\engine.py\", line 345, in run\nRuntimeError: boom",
        })
        out = fb.build_feedback_report(
            diag=sample_diag(), logs=logs,
            note="点了开始监控后一直未开播 token=SECRET_NOTE 13800138000 alice@example.com",
            category="recording", include_logs=True, view="dashboard",
        )
        report, meta = out["report"], out["meta"]
        for secret in ("SECRET_QUERY", "SECRET_SIG", "SECRET_ERROR", "SECRET_COOKIE", "SECRET_NOTE",
                       "Alice", "SecretStreamer", "clip.mp4", "秘密主播标题", "秘密文件.mp4",
                       "alice@example.com", "13800138000", "biliup.exe", "ffmpeg.exe"):
            self.assertNotIn(secret, report)
        self.assertIn("<链接已隐藏>", report)
        self.assertIn("<本地路径>", report)
        self.assertIn("<已隐藏>", report)
        self.assertIn("task-safe", report)
        self.assertIn("rec-safe", report)
        self.assertIn("exit_code", report)
        self.assertIn("error_id", report)
        self.assertIn("RuntimeError: boom", report)
        self.assertIn(r'File \"<本地路径>\", line 345', report)
        self.assertEqual(meta["error_count"], 1)
        self.assertEqual(meta["included_error_count"], 1)
        self.assertGreaterEqual(meta["log_count"], 9)  # error plus 4 context entries either side
        self.assertEqual(meta["category_label"], "录制 / 开播检测")
        self.assertEqual(meta["version"], "1.1.6")

    def test_paths_with_spaces_are_fully_redacted(self):
        text = fb._safe_text("failed: C:\\Users\\Alice\\My Videos\\streamer name clip.mp4: Permission denied")
        self.assertIn("<本地路径>", text)
        for leaked in ("Alice", "My Videos", "streamer name", "clip.mp4"):
            self.assertNotIn(leaked, text)
        self.assertIn("Permission denied", text)
        text2 = fb._safe_text("failed: /data/recordings/streamer name/clip one.mp4: Permission denied")
        self.assertNotIn("streamer name", text2)
        self.assertNotIn("clip one.mp4", text2)
        self.assertIn("Permission denied", text2)

    def test_structured_allow_list_drops_private_fields(self):
        entry = fb.sanitize_log_entry({
            "time": "t", "level": "error", "message": "boom",
            "title": "private title", "anchor": "private anchor", "filename": "private.mp4",
            "url": "https://example.invalid/x?token=private", "path": "C:\\Users\\Alice\\private",
            "client": "192.168.1.9", "access_token": "private-token", "task_id": "t-1",
            "exit_code": 1, "error_id": "deadbeef", "traceback": "File \"C:\\Users\\Alice\\a.py\", line 1, in x",
            "_unknown": {"nested": "private"},
        })
        self.assertEqual(entry["task_id"], "t-1")
        self.assertEqual(entry["exit_code"], 1)
        self.assertEqual(entry["error_id"], "deadbeef")
        self.assertNotIn("title", entry)
        self.assertNotIn("url", entry)
        self.assertNotIn("path", entry)
        self.assertNotIn("client", entry)
        self.assertEqual(entry["access_token"], "<已隐藏>")
        self.assertEqual(entry["_unknown"], "<复杂内容已省略>")
        self.assertNotIn("Alice", entry["traceback"])

    def test_include_logs_false_keeps_report_empty_of_runtime_details(self):
        logs = [{"time": "t", "level": "error", "message": "SECRET_RUNTIME_DETAIL", "error": "SECRET_ERROR"}]
        out = fb.build_feedback_report(diag=sample_diag(), logs=logs, note="只有文字", category="other", include_logs=False)
        self.assertNotIn("SECRET_RUNTIME_DETAIL", out["report"])
        self.assertNotIn("SECRET_ERROR", out["report"])
        self.assertEqual(out["meta"]["log_count"], 0)
        self.assertEqual(out["meta"]["error_count"], 0)
        self.assertIn("未附带运行日志", out["report"])

    def test_no_errors_falls_back_to_recent_logs(self):
        logs = [{"time": "t", "level": "info", "message": f"运行 {i}"} for i in range(40)]
        out = fb.build_feedback_report(diag=sample_diag(), logs=logs, include_logs=True)
        self.assertEqual(out["meta"]["error_count"], 0)
        self.assertEqual(out["meta"]["log_count"], 20)
        self.assertIn("运行 39", out["report"])
        self.assertNotIn("运行 19", out["report"])


class FeedbackRouteTests(unittest.TestCase):
    def test_post_feedback_report_uses_current_request_parameters(self):
        from starlette.applications import Starlette
        from starlette.testclient import TestClient

        class FakeLog:
            def __init__(self): self.calls = []
            def recent(self, limit=3000):
                self.calls.append(limit)
                return [{"time": "t", "level": "error", "message": "boom https://x.invalid/p?token=SECRET_ROUTE", "error_id": "routeerror"}]

        api = object.__new__(Api)
        api.log = FakeLog()
        api.collect_diagnostics = sample_diag
        app = Starlette(routes=api.routes())
        with TestClient(app) as client:
            response = client.post("/api/feedback/report", json={"note": "点击后报错", "category": "cloud", "include_logs": True, "view": "cloud"})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertTrue(body["ok"])
        self.assertIn("点击后报错", body["report"])
        self.assertIn("云归档", body["report"])
        self.assertIn("当前界面：云归档", body["report"])
        self.assertNotIn("SECRET_ROUTE", body["report"])
        self.assertEqual(body["meta"]["error_count"], 1)
        self.assertEqual(api.log.calls, [3000])


class AppLogTracebackTests(unittest.TestCase):
    def test_error_log_gets_error_id_and_traceback_without_touching_live_runtime(self):
        import streamvault.storage as storage
        old_dir, old_ensure = storage.RUNTIME_DIR, storage.ensure_runtime
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp) / "runtime"
            (runtime / "logs").mkdir(parents=True)
            storage.RUNTIME_DIR = runtime
            storage.ensure_runtime = lambda: None
            try:
                log = storage.AppLog(capacity=10)
                try:
                    raise RuntimeError("synthetic-boom")
                except RuntimeError:
                    item = log.error("boom", error="RuntimeError: synthetic-boom")
                self.assertRegex(item["error_id"], r"^[0-9a-f]{8}$")
                self.assertIn("RuntimeError: synthetic-boom", item["traceback"])
                self.assertEqual(log.recent(10)[-1]["error_id"], item["error_id"])
                self.assertIn("synthetic-boom", (runtime / "logs" / "streamvault.log").read_text(encoding="utf-8"))
                # A plain info line does not need an error id.
                self.assertNotIn("error_id", log.info("ok"))
            finally:
                storage.RUNTIME_DIR, storage.ensure_runtime = old_dir, old_ensure


if __name__ == "__main__":
    unittest.main(verbosity=2)