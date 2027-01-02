"""Shared constants for the StreamVault recorder."""
APP_NAME = "StreamVault"
APP_NAME_CN = "星舷录播"
VERSION = "1.1.7"
API_VERSION = 1
PLATFORMS = {
    "bilibili": {"label": "哔哩哔哩", "short": "B站", "color": "#fb7299", "hosts": ["live.bilibili.com", "bilibili.com"]},
    "douyin": {"label": "抖音直播", "short": "抖音", "color": "#25f4ee", "hosts": ["live.douyin.com", "douyin.com", "v.douyin.com", "iesdouyin.com"]},
    "huya": {"label": "虎牙直播", "short": "虎牙", "color": "#ff8a00", "hosts": ["huya.com"]},
    "douyu": {"label": "斗鱼直播", "short": "斗鱼", "color": "#ff6a00", "hosts": ["douyu.com"]},
    "kuaishou": {"label": "快手直播", "short": "快手", "color": "#ff5000", "hosts": ["live.kuaishou.com", "kuaishou.com", "v.kuaishou.com"]},
    "acfun": {"label": "AcFun 直播", "short": "AcFun", "color": "#fd4c5d", "hosts": ["live.acfun.cn", "acfun.cn"]},
    "tiktok": {"label": "TikTok Live", "short": "TikTok", "color": "#fe2c55", "hosts": ["tiktok.com"]},
    "xiaohongshu": {"label": "小红书直播", "short": "小红书", "color": "#ff2442", "hosts": ["xiaohongshu.com", "xhslink.com"]},
    "direct": {"label": "直链 / 通用", "short": "直链", "color": "#36cfc9", "hosts": []},
}
ACTIVE_STATES = {"checking", "live", "recording", "retrying", "starting", "postprocessing"}
QUALITY_LABELS = {"OD": "原画", "UHD": "超清", "HD": "高清", "SD": "标清", "LD": "流畅", "best": "自动最佳"}
