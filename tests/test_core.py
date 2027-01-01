"""Offline regression checks for StreamVault's core logic (no network required)."""
from __future__ import annotations
import copy
import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "vendor"))
sys.path.insert(0, str(ROOT))

from streamvault import config, danmaku, engine, platforms, postprocess


class ConfigurationTests(unittest.TestCase):
    def test_untrusted_config_is_coerced_onto_schema(self):
        cfg = config.sanitize({
            "recording": {"poll_interval": 1, "split_duration": 9_999_999, "max_concurrent": 500, "save_path": ""},
            "encoding": {"codec": "bogus", "crf": 100, "resolution": "480p", "enabled": 1},
            "danmaku": {"font_size": 5, "filter_keywords": "广告, 刷屏，666", "opacity": 900},
            "upload": {"tid": 99_999, "copyright": 9},
            "unknown": {"must": "not leak"},
        })
        self.assertEqual(cfg["recording"]["poll_interval"], 3)
        self.assertEqual(cfg["recording"]["split_duration"], 604800)
        self.assertEqual(cfg["recording"]["max_concurrent"], 50)
        self.assertEqual(cfg["recording"]["save_path"], str(config.RECORDINGS_DIR))
        self.assertEqual(cfg["encoding"]["codec"], "auto")
        self.assertEqual(cfg["encoding"]["crf"], 51)
        self.assertEqual(cfg["encoding"]["resolution"], "480p")
        self.assertTrue(cfg["encoding"]["enabled"])
        self.assertEqual(cfg["danmaku"]["font_size"], 12)
        self.assertEqual(cfg["danmaku"]["opacity"], 100)
        self.assertEqual(cfg["danmaku"]["filter_keywords"], ["广告", "刷屏", "666"])
        self.assertEqual(cfg["upload"]["tid"], 10000)
        self.assertEqual(cfg["upload"]["copyright"], 2)
        self.assertNotIn("unknown", cfg)

    def test_defaults_are_relative_to_application_directory(self):
        expected = ROOT / "recordings" if sys.platform == "win32" else config.RUNTIME_DIR / "recordings"
        self.assertEqual(config.RECORDINGS_DIR, expected)
        self.assertEqual(str(config.RECORDINGS_DIR), config.DEFAULTS["recording"]["save_path"])


class DanmakuTests(unittest.TestCase):
    def test_filter_keyword_emoji_cooldown_and_rate(self):
        cfg = copy.deepcopy(config.DEFAULTS)
        cfg["danmaku"].update({"cooldown": 1, "user_cooldown": 2, "max_per_second": 1,
                               "filter_keywords": ["广告"], "filter_pure_emoji": True})
        events = [
            {"t": 0.0, "uid": "u1", "text": "第一"},
            {"t": 0.1, "uid": "u2", "text": "全局冷却内"},
            {"t": 1.1, "uid": "u3", "text": "这是广告666"},
            {"t": 1.15, "uid": "u4", "text": "😀😃"},
            {"t": 1.2, "uid": "u5", "text": "第二"},
            {"t": 1.3, "uid": "u6", "text": "同秒超额"},
            {"t": 2.3, "uid": "u1", "text": "第三"},
        ]
        self.assertEqual([x["text"] for x in danmaku.filter_events(events, cfg)], ["第一", "第二", "第三"])

    def test_ass_timestamp_rounding(self):
        self.assertEqual(danmaku._ass_time(0), "0:00:00.00")
        self.assertEqual(danmaku._ass_time(3661.237), "1:01:01.24")
        self.assertEqual(danmaku._ass_time(-3), "0:00:00.00")

    def test_ass_rendering_escapes_override_blocks_and_allocates_lanes(self):
        cfg = copy.deepcopy(config.DEFAULTS)
        cfg["danmaku"].update({"anti_overlap": True, "cooldown": 1, "duration": 20, "filter_keywords": [], "filter_pure_emoji": False})
        events = [{"t": 0, "text": "正常弹幕"}, {"t": 1.1, "text": "第二条{\\p1}"}, {"t": 2.2, "text": "第三条"}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.ass"
            rendered = danmaku.write_ass(events, path, cfg)
            text = path.read_text(encoding="utf-8-sig")
        self.assertEqual(rendered, 3)
        lines = [x for x in text.splitlines() if x.startswith("Dialogue:")]
        self.assertEqual(len(lines), 3)
        self.assertIn("正常弹幕", lines[0])
        self.assertIn("第二条｛\\p1｝", lines[1])
        self.assertNotIn("第二条{\\p1}", text)
        positions = [line.split("\\pos(")[1].split(")")[0] for line in lines]
        self.assertEqual(len(set(positions)), 3)  # no overlapping lane in this synthetic burst


class PlatformAndPostProcessTests(unittest.TestCase):
    def test_url_canonicalization_and_room_detection(self):
        cases = {
            "https://live.bilibili.com/123?x=1": ("https://live.bilibili.com/123", "123", "bilibili"),
            "https://www.douyu.com/456?a=b": ("https://www.douyu.com/456", "456", "douyu"),
            "https://www.huya.com/789": ("https://www.huya.com/789", "789", "huya"),
            "https://live.douyin.com/12345": ("https://live.douyin.com/12345", "12345", "douyin"),
        }
        for raw, expected in cases.items():
            self.assertEqual((platforms.canonical_url(raw), platforms.room_hint(raw), platforms.platform_for(raw)), expected)

    def test_expected_output_name(self):
        self.assertEqual(postprocess.expected_output("/tmp/live - 20270101_120000.ts").name, "live - 20270101_120000.final.mp4")

    def test_h264_command_contains_expected_flags(self):
        cfg = copy.deepcopy(config.DEFAULTS)
        cfg["encoding"].update({"codec": "h264", "preset": "veryfast", "crf": 28, "resolution": "480p", "watermark": "", "enable_timestamp": False})
        cmd, _ = postprocess.build_process_command("ffmpeg", "/input.ts", "/output.final.mp4", cfg, work_id="unit-test")
        joined = " ".join(cmd)
        for flag in ("-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "scale=w='min(iw,854)':h='min(ih,480)'", "+faststart"):
            self.assertIn(flag, joined)
        self.assertIn("aac", cmd)


class EngineHelperTests(unittest.TestCase):
    def test_byte_format_and_safe_name(self):
        self.assertEqual([engine.fmt_bytes(x) for x in (0, 1023, 1024, 1048576, 1073741824)], ["0 B", "1023 B", "1.0 KB", "1.0 MB", "1.0 GB"])
        self.assertEqual(engine.safe_name("测试 / live:*?"), "测试 _ live___")
        self.assertEqual(engine.safe_name("***", "live"), "___")

    def test_recording_window_crosses_midnight(self):
        cfg = {"recording": {"record_windows": [{"start": "22:00", "end": "02:00", "days": [0, 1]}]}}
        self.assertTrue(engine.window_allowed(cfg, dt.datetime(2027, 1, 4, 23, 0)))   # Monday night
        self.assertTrue(engine.window_allowed(cfg, dt.datetime(2027, 1, 5, 1, 0)))    # Tuesday spill-over
        self.assertFalse(engine.window_allowed(cfg, dt.datetime(2027, 1, 5, 2, 0)))   # end is exclusive


if __name__ == "__main__":
    unittest.main(verbosity=2)
