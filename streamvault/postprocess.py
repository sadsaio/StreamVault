"""Open-FFmpeg post-processing: remux policy lives in Engine; this module builds filters."""
from __future__ import annotations
import os, re, shutil, subprocess, threading
from pathlib import Path
from .config import RUNTIME_DIR

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

def _filter_quote(path: str | Path) -> str:
    # Single-quoted FFmpeg option; escape backslashes and the Windows drive colon.
    s = str(Path(path).resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    return f"'{s}'"

def resolve_font(name: str) -> str | None:
    """Resolve a configured family to a real font file for FFmpeg drawtext."""
    name = str(name or "").strip()
    if not name: return None
    p = Path(name).expanduser()
    if p.is_file(): return str(p.resolve())
    aliases = {"microsoft yahei": ["msyh.ttc", "msyhbd.ttc"], "微软雅黑": ["msyh.ttc", "msyhbd.ttc"], "simhei": ["simhei.ttf"], "黑体": ["simhei.ttf"], "simsun": ["simsun.ttc"], "arial": ["arial.ttf"]}
    if os.name == "nt":
        fonts = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for filename in aliases.get(name.lower(), [name if "." in name else name + ".ttf"]):
            if (fonts / filename).is_file(): return str(fonts / filename)
        return None
    # Linux/NAS: fontconfig substitutes installed CJK fonts when a Windows family is configured.
    query = {"microsoft yahei": "Noto Sans CJK SC", "微软雅黑": "Noto Sans CJK SC", "simhei": "Noto Sans CJK SC", "黑体": "Noto Sans CJK SC", "simsun": "Noto Serif CJK SC"}.get(name.lower(), name)
    fc_match = shutil.which("fc-match")
    if fc_match:
        try:
            result = subprocess.run([fc_match, "-f", "%{file}", query], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=6, creationflags=CREATE_NO_WINDOW)
            found = result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ""
            if result.returncode == 0 and found and Path(found).is_file(): return str(Path(found).resolve())
        except (OSError, subprocess.SubprocessError):
            pass
    files = {"microsoft yahei": ["NotoSansCJK-Regular.ttc", "NotoSansCJKsc-Regular.otf", "wqy-zenhei.ttc", "DejaVuSans.ttf"], "微软雅黑": ["NotoSansCJK-Regular.ttc", "wqy-zenhei.ttc"], "simhei": ["NotoSansCJK-Regular.ttc", "wqy-zenhei.ttc"], "黑体": ["NotoSansCJK-Regular.ttc", "wqy-zenhei.ttc"], "simsun": ["NotoSerifCJK-Regular.ttc", "NotoSansCJK-Regular.ttc"], "noto sans cjk sc": ["NotoSansCJK-Regular.ttc", "NotoSansCJKsc-Regular.otf"], "noto sans cjk": ["NotoSansCJK-Regular.ttc", "NotoSansCJKsc-Regular.otf"], "arial": ["LiberationSans-Regular.ttf", "DejaVuSans.ttf"]}.get(name.lower(), [name if "." in name else name.replace(" ", "") + ".ttf"])
    roots = [Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path.home() / ".local/share/fonts", Path.home() / ".fonts"]
    for root in roots:
        if not root.is_dir(): continue
        for filename in files:
            direct = root / filename
            if direct.is_file(): return str(direct.resolve())
            try:
                match = next(root.rglob(filename), None)
            except OSError:
                match = None
            if match and match.is_file(): return str(match.resolve())
    return None

def expected_output(input_path: str | Path) -> Path:
    src = Path(input_path); return src.with_name(src.stem + ".final.mp4")

def build_process_command(ffmpeg: str, input_path: str | Path, output_path: str | Path, cfg: dict, *, ass_path: str | Path | None = None, work_id: str = "job") -> tuple[list[str], list[Path]]:
    e = cfg.get("encoding", {}); d = cfg.get("danmaku", {}); temp_files: list[Path] = []
    filters: list[str] = []
    max_dims = {"smart1080": (1920, 1080), "1080p": (1920, 1080), "720p": (1280, 720), "480p": (854, 480)}
    if e.get("resolution", "smart1080") in max_dims:
        w, h = max_dims[e.get("resolution", "smart1080")]
        filters.append(f"scale=w='min(iw,{w})':h='min(ih,{h})':force_original_aspect_ratio=decrease:force_divisible_by=2")
    if float(e.get("fps") or 0) > 0: filters.append(f"fps={e.get('fps')}")
    font = resolve_font(str(e.get("font") or "Microsoft YaHei"))
    if e.get("watermark") and font:
        cache = RUNTIME_DIR / "cache"; cache.mkdir(parents=True, exist_ok=True)
        txt = cache / (re.sub(r"[^A-Za-z0-9_.-]", "_", work_id) + ".watermark.txt"); txt.write_text(str(e["watermark"]), encoding="utf-8"); temp_files.append(txt)
        positions = {"top_left": ("x=32", "y=32"), "top_right": ("x=w-tw-32", "y=32"), "bottom_left": ("x=32", "y=h-th-32"), "bottom_right": ("x=w-tw-32", "y=h-th-32")}
        x, y = positions.get(e.get("watermark_position"), positions["top_left"])
        filters.append(f"drawtext=fontfile={_filter_quote(font)}:textfile={_filter_quote(txt)}:reload=0:{x}:{y}:fontsize=32:fontcolor=white@0.82:borderw=1.5:bordercolor=black@0.55")
    if e.get("enable_timestamp") and font:
        # Put the timestamp opposite the configured watermark to avoid drawing both in the same corner.
        wx, wy = positions.get(e.get("watermark_position"), positions["top_left"]) if e.get("watermark") else (None, None)
        tx, ty = ("w-tw-32", "h-th-32")
        if wx is not None: tx, ty = ("w-tw-32", 32) if "h-th-32" in wy else ("w-tw-32", "h-th-32")
        filters.append(f"drawtext=fontfile={_filter_quote(font)}:text='%{{localtime}}':x={tx}:y={ty}:fontsize=26:fontcolor=white@0.82:borderw=1.5:bordercolor=black@0.55")
    if ass_path and Path(ass_path).is_file(): filters.append(f"ass={_filter_quote(ass_path)}")
    codec = e.get("codec", "auto"); vcodec = {"auto": "libx264", "h264": "libx264", "h265": "libx265", "vp9": "libvpx-vp9"}.get(codec, "libx264")
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "warning", "-nostdin", "-i", str(input_path)]
    if filters: cmd += ["-vf", ",".join(filters)]
    cmd += ["-map", "0:v:0", "-map", "0:a:0?", "-c:v", vcodec]
    if vcodec == "libx265": cmd += ["-tag:v", "hvc1", "-pix_fmt", "yuv420p"]
    if float(e.get("video_max_kbps") or 0) > 0:
        k = int(e["video_max_kbps"]); cmd += ["-b:v", f"{k}k", "-maxrate", f"{k}k", "-bufsize", f"{2*k}k"]
    else: cmd += ["-crf", str(int(e.get("crf", 23)))]
    if vcodec != "libvpx-vp9": cmd += ["-preset", str(e.get("preset", "fast"))]
    if vcodec == "libx264": cmd += ["-pix_fmt", "yuv420p"]
    cmd += ["-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-max_muxing_queue_size", "2048", str(output_path)]
    return cmd, temp_files

def media_info(ffmpeg: str, path: str | Path) -> dict:
    """Parse FFmpeg banner for duration/streams without requiring ffprobe."""
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, creationflags=CREATE_NO_WINDOW)
        text = r.stderr; dur = 0.0; m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", text)
        if m: dur = int(m.group(1))*3600 + int(m.group(2))*60 + float(m.group(3))
        return {"duration": dur, "video": "Video:" in text, "audio": "Audio:" in text, "size_bytes": Path(path).stat().st_size if Path(path).is_file() else 0}
    except Exception: return {"duration": 0.0, "video": False, "audio": False, "size_bytes": 0}

def safe_delete_original(original: str | Path, processed: str | Path) -> bool:
    """Keep sources by default. Deletion only used when explicit auto-delete is set."""
    try:
        a, b = Path(original).resolve(), Path(processed).resolve()
        if a != b and a.is_file() and b.is_file() and b.stat().st_size > 0: a.unlink(); return True
    except OSError: pass
    return False
