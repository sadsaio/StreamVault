"""Platform resolution and live-room extraction.

StreamGet and yt-dlp are used as libraries for public stream resolution.
Platform routing, task persistence, recording and post-processing are
orchestrated by StreamVault.
"""
from __future__ import annotations
import asyncio, html, re, time
from urllib.parse import urlparse, urlunparse
import httpx
from .constants import PLATFORMS

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DIRECT_EXT = (".m3u8", ".flv", ".mp4", ".ts", ".mkv", ".webm", ".mpd")

class ExtractorError(RuntimeError):
    pass

def extract_url(text: str) -> str:
    text = html.unescape(str(text or "").strip())
    m = re.search(r"https?://[^\s<>\"']+", text)
    if m: return m.group(0).rstrip(".,;)）】]}")
    if re.match(r"^[A-Za-z0-9.-]+\.[A-Za-z]{2,}/", text): return "https://" + text
    return ""

def platform_for(url: str) -> str:
    try:
        u = urlparse(url); host = (u.hostname or "").lower(); path = u.path.lower()
    except Exception:
        return "generic"
    if path.endswith(DIRECT_EXT): return "direct"
    for key, info in PLATFORMS.items():
        if key == "direct": continue
        if any(host == h or host.endswith("." + h) for h in info["hosts"]): return key
    return "generic"

def canonical_url(url: str) -> str:
    u = urlparse(url); host = (u.hostname or "").lower()
    path = re.sub(r"/+$", "", u.path or "/")
    # Live-room URLs are identity by host and path. Drop tracking queries.
    if platform_for(url) not in ("direct", "generic"):
        keep = {k: v for k, v in [x.split("=", 1) for x in (u.query or "").split("&") if "=" in x] if k in ("room_id", "rid")}
        query = "&".join(f"{k}={v}" for k, v in keep.items())
    else: query = u.query
    # Preserve http/https: LAN relays and direct media fixtures may not serve TLS.
    scheme = u.scheme.lower() if u.scheme.lower() in ("http", "https") else "https"
    return urlunparse((scheme, u.netloc.lower(), path, "", query, ""))

def room_hint(url: str) -> str:
    u = urlparse(url); m = re.search(r"/(?:live/)?(\d{3,})", u.path)
    if m: return m.group(1)
    m = re.search(r"/(?:u|room|live)/([A-Za-z0-9_-]{3,})", u.path)
    return m.group(1) if m else (u.hostname or "live")

def expand_share_url(text: str, timeout: float = 10) -> str:
    url = extract_url(text)
    if not url: raise ValueError("没有找到有效的直播间链接")
    host = (urlparse(url).hostname or "").lower()
    short_hosts = ("v.douyin.com", "v.kuaishou.com", "xhslink.com", "b23.tv", "bili2233.cn", "vm.tiktok.com")
    if any(host == h or host.endswith("." + h) for h in short_hosts):
        try:
            with httpx.Client(follow_redirects=True, timeout=timeout, headers={"User-Agent": UA}) as client:
                r = client.get(url)
                final = str(r.url)
                if final and final != url: url = final
        except Exception:
            # The extraction worker will retry unresolved short links through its adapter.
            pass
    return url

ADAPTERS = {
    "bilibili": ("BilibiliLiveStream", "哔哩哔哩"), "douyin": ("DouyinLiveStream", "抖音"),
    "huya": ("HuyaLiveStream", "虎牙"), "douyu": ("DouyuLiveStream", "斗鱼"),
    "kuaishou": ("KwaiLiveStream", "快手"), "acfun": ("AcfunLiveStream", "AcFun"),
    "tiktok": ("TikTokLiveStream", "TikTok"), "xiaohongshu": ("RedNoteLiveStream", "小红书"),
}

def _streamget_instance(key: str, cfg: dict):
    import streamget
    cls_name, _ = ADAPTERS[key]; cls = getattr(streamget, cls_name)
    proxy = cfg.get("proxy", {}).get("address") if cfg.get("proxy", {}).get("enabled") else None
    cookie = (cfg.get("cookies", {}).get(key) or "").strip() or None
    try: return cls(proxy_addr=proxy, cookies=cookie)
    except TypeError: return cls(proxy_addr=proxy)

async def _extract_streamget(key: str, url: str, cfg: dict) -> dict:
    timeout = float(cfg.get("recording", {}).get("network_timeout", 25))
    adapter = _streamget_instance(key, cfg)
    meta = await asyncio.wait_for(adapter.fetch_web_stream_data(url), timeout)
    if not meta or not isinstance(meta, dict): raise ExtractorError("平台返回了空的直播间信息")
    # Different adapters name the live flag differently in metadata. The wrapped
    # StreamData from fetch_stream_url normalizes it for us.
    quality = str(cfg.get("recording", {}).get("quality", "OD"))
    data = await asyncio.wait_for(adapter.fetch_stream_url(meta, quality), timeout)
    d = dict(getattr(data, "__dict__", {}) or {})
    live = bool(d.get("is_live"))
    record = d.get("record_url") or d.get("m3u8_url") or d.get("flv_url")
    cover = meta.get("room_cover") or meta.get("cover") or meta.get("avatar") or meta.get("anchor_avatar") or ""
    return {"is_live": live, "title": d.get("title") or meta.get("title") or "", "anchor": d.get("anchor_name") or meta.get("anchor_name") or "", "cover": str(cover), "platform": key, "record_url": record if live else None, "m3u8_url": d.get("m3u8_url"), "flv_url": d.get("flv_url"), "quality": d.get("quality") or quality, "cookies": d.get("new_cookies") or cfg.get("cookies", {}).get(key) or "", "headers": {"User-Agent": UA, "Referer": url}, "engine": "streamget"}

def _extract_ytdlp(url: str, cfg: dict, timeout: float) -> dict:
    import yt_dlp
    proxy = cfg.get("proxy", {}).get("address") if cfg.get("proxy", {}).get("enabled") else None
    proxy_url = proxy or ""
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": timeout, "noplaylist": True, "playlistend": 1, "retries": 1, "extractor_retries": 1, "http_headers": {"User-Agent": UA}}
    if proxy_url: opts["proxy"] = proxy_url
    cookie = (cfg.get("cookies", {}).get(platform_for(url)) or "").strip()
    if cookie: opts["http_headers"]["Cookie"] = cookie
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=False)
    if isinstance(info, dict) and info.get("_type") in ("playlist", "multi_video"):
        entries = [e for e in (info.get("entries") or []) if isinstance(e, dict)]
        if entries: info = entries[0]
    if not isinstance(info, dict): raise ExtractorError("通用解析器未返回媒体信息")
    status = str(info.get("live_status") or "")
    live = bool(info.get("is_live")) or status == "is_live"
    direct = info.get("url")
    if not direct:
        formats = [f for f in (info.get("formats") or []) if isinstance(f, dict) and f.get("url")]
        if formats:
            formats.sort(key=lambda f: (f.get("height") or 0, f.get("tbr") or 0), reverse=True)
            direct = formats[0]["url"]
    return {"is_live": live, "title": str(info.get("title") or ""), "anchor": str(info.get("uploader") or info.get("channel") or info.get("creator") or ""), "cover": str(info.get("thumbnail") or ""), "platform": platform_for(url), "record_url": direct if live else None, "m3u8_url": info.get("manifest_url"), "flv_url": None, "quality": str(info.get("format_note") or "best"), "cookies": cookie, "headers": {"User-Agent": UA, "Referer": url}, "engine": "yt-dlp", "webpage_url": info.get("webpage_url") or url}

def probe_stream(platform: str, url: str, cfg: dict) -> dict:
    """Synchronous worker entry. Never called on the event loop / UI thread."""
    if platform == "direct":
        return {"is_live": True, "title": PathName(url).stem or "直接媒体流", "anchor": urlparse(url).hostname or "direct", "cover": "", "platform": "direct", "record_url": url, "m3u8_url": url if ".m3u8" in url.lower() else None, "flv_url": None, "quality": "source", "cookies": "", "headers": {"User-Agent": UA}, "engine": "ffmpeg"}
    timeout = float(cfg.get("recording", {}).get("network_timeout", 25)); errors = []
    if platform in ADAPTERS:
        try:
            return asyncio.run(_extract_streamget(platform, url, cfg))
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {str(exc)[:260]}")
    try:
        # yt-dlp is blocking and owns its timeout. Bound it in a helper thread so a
        # broken upstream cannot wedge a probe worker indefinitely.
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
            fut = ex.submit(_extract_ytdlp, url, cfg, timeout)
            return fut.result(timeout=timeout + 12)
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {str(exc)[:260]}")
    raise ExtractorError("无法解析直播间：" + "；".join(errors))

def PathName(url: str):
    from pathlib import PurePosixPath
    return PurePosixPath(urlparse(url).path)

