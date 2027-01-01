"""ASGI application composition and desktop entry point."""
from __future__ import annotations
from contextlib import asynccontextmanager
import argparse, asyncio, json, os, sys, threading, time, webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
# The bundled vendor tree contains Windows binaries. Never shadow Linux packages with it.
if os.name == "nt":
    vendor_dir=ROOT/"vendor"
    if vendor_dir.is_dir() and str(vendor_dir) not in sys.path: sys.path.insert(0,str(vendor_dir))
from starlette.applications import Starlette
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Route
from . import __version__
from .config import ConfigStore, RUNTIME_DIR, ensure_runtime, find_ffmpeg
from .storage import AppLog, Repository
from .notifier import Notifier
from .engine import Engine
from .uploader import BiliAuth, UploadManager
from .cloud_archive import CloudArchive
from .api import Api
from .auth import AdminAuth, AdminAuthMiddleware, AuthConfigError, auth_required_for_host, is_loopback_host

WEB_DIR=ROOT/"web"

class StreamVaultApp:
    def __init__(self):
        ensure_runtime(); self.config=ConfigStore(); self.log=AppLog(); self.repo=Repository(); self.get_config=self.config.snapshot
        self.host=os.environ.get("STREAMVAULT_HOST","127.0.0.1").strip() or "127.0.0.1"
        self.auth_required=auth_required_for_host(self.host)
        self.admin_auth=AdminAuth(RUNTIME_DIR,required=self.auth_required)
        if os.name != "nt" and not self.admin_auth.required:
            self.log.warn("NAS 管理员登录已显式关闭，请勿将服务暴露到不可信网络")
        if self.admin_auth.initial_generated:
            self.log.warn("首次启动已生成管理员凭据，请查看私有认证目录中的首次登录文件",path=str(self.admin_auth.initial_path))
        self.auth=BiliAuth(self.log); self.notifier=Notifier(self.log,self.get_config); self.uploader=UploadManager(self.repo,self.get_config,self.log,self.auth); self.cloud=CloudArchive(self.repo,self.config,self.log,RUNTIME_DIR); self.engine=Engine(self.config,self.repo,self.log,self.uploader,self.cloud); self.engine.notifier=self.notifier; self.api=Api(self)
        self.server=None
    def build(self):
        routes=self.api.routes()+[Route("/",self.index),Route("/login",self.login_page),Route("/assets/{name}",self.asset),Route("/favicon.ico",self.favicon),Route("/api/health",self.health),Route("/{path:path}",self.notfound)]
        @asynccontextmanager
        async def lifespan(app):
            self.log.info("星舷录播后端启动",version=__version__,runtime=str(RUNTIME_DIR),host=self.host,admin_auth=self.admin_auth.required)
            self.uploader.start(); self.cloud.start(); self.engine.start()
            try: yield
            finally: self.engine.shutdown(); self.uploader.shutdown(); self.cloud.shutdown()
        application=Starlette(routes=routes,lifespan=lifespan)
        return AdminAuthMiddleware(application,auth=self.admin_auth)
    async def login_page(self,request): return FileResponse(str(WEB_DIR/"login.html"),media_type="text/html; charset=utf-8",headers={"Cache-Control":"no-store"})
    async def index(self,request): return FileResponse(str(WEB_DIR/"index.html"),media_type="text/html; charset=utf-8",headers={"Cache-Control":"no-cache"})
    async def asset(self,request):
        name=request.path_params["name"]; p=(WEB_DIR/"assets"/name).resolve()
        if (WEB_DIR/"assets").resolve() not in p.parents or not p.is_file(): return Response("Not found",status_code=404)
        mt={".css":"text/css; charset=utf-8",".js":"text/javascript; charset=utf-8",".svg":"image/svg+xml"}.get(p.suffix,"application/octet-stream")
        return FileResponse(str(p),media_type=mt,headers={"Cache-Control":"no-cache"})
    async def favicon(self,request): return FileResponse(str(WEB_DIR/"favicon.ico"),media_type="image/x-icon",headers={"Cache-Control":"public, max-age=86400"})
    async def health(self,request): return JSONResponse({"ok":True,"status":"ok","service":"streamvault","version":__version__,"auth_required":self.admin_auth.required},headers={"Cache-Control":"no-store"})
    async def notfound(self,request):
        if request.url.path.startswith("/api/"): return JSONResponse({"ok":False,"error":"接口不存在"},status_code=404)
        return FileResponse(str(WEB_DIR/"index.html"),media_type="text/html; charset=utf-8")

def serve(app,port,headless=True,host=None):
    import uvicorn
    bind=host or app.host
    config=uvicorn.Config(app.build(),host=bind,port=port,log_level="warning",access_log=False,timeout_graceful_shutdown=10,server_header=False); server=uvicorn.Server(config); app.server=server
    if headless: server.run(); return
    t=threading.Thread(target=server.run,name="uvicorn",daemon=True); t.start()
    deadline=time.time()+15
    while not server.started and time.time()<deadline and t.is_alive(): time.sleep(.08)
    if not server.started: raise RuntimeError(f"后端未能在端口 {port} 启动，可能端口被占用")
    browser_host="127.0.0.1" if bind in ("0.0.0.0","::","") else bind
    url=f"http://{browser_host}:{port}/"; launch_gui(app,url,port)

def launch_gui(app,url,port):
    try:
        import webview
        window=webview.create_window("星舷录播 · StreamVault",url,width=1460,height=940,min_size=(1080,700),background_color="#182328",confirm_close=False)
        webview.start(gui="edgechromium",private_mode=False,debug=False,icon=str(WEB_DIR/"favicon.ico"))
    except Exception as exc:
        app.log.warn("WebView2 原生窗口不可用，已切换默认浏览器",error=str(exc)[:220]); webbrowser.open(url)
        try:
            while getattr(app.server,"should_exit",False)==False: time.sleep(.4)
        except KeyboardInterrupt: pass

def main(argv=None):
    try: sys.stdout.reconfigure(encoding="utf-8",errors="replace"); sys.stderr.reconfigure(encoding="utf-8",errors="replace")
    except Exception: pass
    parser=argparse.ArgumentParser(prog="streamvault",description="星舷录播 StreamVault · 独立开源的直播录制与创作工作台")
    parser.add_argument("--version",action="store_true"); parser.add_argument("--headless",action="store_true",help="只启动无界面服务（Linux / NAS / 容器）"); parser.add_argument("--browser",action="store_true",help="使用默认浏览器代替 WebView2 原生窗口")
    parser.add_argument("--host",default=os.environ.get("STREAMVAULT_HOST","127.0.0.1"),help="监听地址；NAS 容器内使用 0.0.0.0 并启用管理员登录")
    parser.add_argument("--port",type=int,default=int(os.environ.get("STREAMVAULT_PORT","8765"))); parser.add_argument("--diagnose",action="store_true",help="运行环境自检")
    a=parser.parse_args(argv)
    if a.version: print(f"星舷录播 StreamVault {__version__}"); return 0
    if not (1<=a.port<=65535): print("端口必须在 1–65535 之间",file=sys.stderr); return 2
    a.host=str(a.host or "").strip()
    if not a.host or any(ch.isspace() or ord(ch)<32 for ch in a.host): print("监听地址无效",file=sys.stderr); return 2
    os.environ["STREAMVAULT_HOST"]=a.host
    try: app=StreamVaultApp()
    except AuthConfigError as exc: print(f"登录配置错误：{exc}",file=sys.stderr); return 2
    if a.diagnose:
        ff=find_ffmpeg(); print(json.dumps({"version":__version__,"platform":sys.platform,"runtime":str(RUNTIME_DIR),"ffmpeg":ff,"config":str(app.config.path),"db":str(app.repo.path),"bind":a.host,"admin_auth":app.admin_auth.required,"credential_vault":app.cloud.vault.protection_label},ensure_ascii=False,indent=2)); return 0
    if a.headless or a.browser:
        if a.browser:
            browser_host="127.0.0.1" if a.host in ("0.0.0.0","::") else a.host
            threading.Timer(1.5,lambda:webbrowser.open(f"http://{browser_host}:{a.port}/")).start(); print(f"星舷录播 {__version__} → http://{browser_host}:{a.port}/")
        serve(app,a.port,headless=True,host=a.host)
    else:
        if os.name != "nt": print("桌面 WebView2 模式仅支持 Windows；Linux / NAS 请使用 --headless 或 Docker 部署",file=sys.stderr); return 2
        print(f"星舷录播 {__version__} 正在启动桌面工作台…"); serve(app,a.port,headless=False,host=a.host)
    return 0
