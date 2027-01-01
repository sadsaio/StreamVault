"""ASGI application composition and desktop entry point."""
from __future__ import annotations
from contextlib import asynccontextmanager
import argparse, asyncio, json, os, sys, threading, time, webbrowser
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent
if str(ROOT/"vendor") not in sys.path: sys.path.insert(0,str(ROOT/"vendor"))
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

WEB_DIR=ROOT/"web"

class StreamVaultApp:
    def __init__(self):
        ensure_runtime(); self.config=ConfigStore(); self.log=AppLog(); self.repo=Repository(); self.get_config=self.config.snapshot
        self.auth=BiliAuth(self.log); self.notifier=Notifier(self.log,self.get_config); self.uploader=UploadManager(self.repo,self.get_config,self.log,self.auth); self.cloud=CloudArchive(self.repo,self.config,self.log,RUNTIME_DIR); self.engine=Engine(self.config,self.repo,self.log,self.uploader,self.cloud); self.engine.notifier=self.notifier; self.api=Api(self)
        self.server=None
    def build(self):
        routes=self.api.routes()+[Route("/",self.index),Route("/assets/{name}",self.asset),Route("/favicon.ico",self.favicon),Route("/{path:path}",self.notfound)]
        @asynccontextmanager
        async def lifespan(app): self.log.info("星舷录播后端启动",version=__version__,runtime=str(RUNTIME_DIR)); self.uploader.start(); self.cloud.start(); self.engine.start(); yield; self.engine.shutdown(); self.uploader.shutdown(); self.cloud.shutdown()
        return Starlette(routes=routes,lifespan=lifespan)
    async def index(self,request): return FileResponse(str(WEB_DIR/"index.html"),media_type="text/html; charset=utf-8",headers={"Cache-Control":"no-cache"})
    async def asset(self,request):
        name=request.path_params["name"]; p=(WEB_DIR/"assets"/name).resolve()
        if (WEB_DIR/"assets").resolve() not in p.parents or not p.is_file(): return Response("Not found",status_code=404)
        mt={".css":"text/css; charset=utf-8",".js":"text/javascript; charset=utf-8",".svg":"image/svg+xml"}.get(p.suffix,"application/octet-stream")
        return FileResponse(str(p),media_type=mt,headers={"Cache-Control":"no-cache"})
    async def favicon(self,request): return FileResponse(str(WEB_DIR/"favicon.ico"),media_type="image/x-icon",headers={"Cache-Control":"public, max-age=86400"})
    async def notfound(self,request):
        if request.url.path.startswith("/api/"): return JSONResponse({"ok":False,"error":"接口不存在"},status_code=404)
        return FileResponse(str(WEB_DIR/"index.html"),media_type="text/html; charset=utf-8")

def serve(app,port,headless=True):
    import uvicorn
    config=uvicorn.Config(app.build(),host="127.0.0.1",port=port,log_level="warning",access_log=False,timeout_graceful_shutdown=3); server=uvicorn.Server(config); app.server=server
    if headless: server.run(); return
    t=threading.Thread(target=server.run,name="uvicorn",daemon=True); t.start()
    deadline=time.time()+15
    while not server.started and time.time()<deadline and t.is_alive(): time.sleep(.08)
    if not server.started: raise RuntimeError(f"后端未能在端口 {port} 启动，可能端口被占用")
    url=f"http://127.0.0.1:{port}/"; launch_gui(app,url,port)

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
    parser=argparse.ArgumentParser(prog="streamvault",description="星舷录播 StreamVault · 独立开源的直播录制与创作工作台"); parser.add_argument("--version",action="store_true"); parser.add_argument("--headless",action="store_true",help="只启动本地后端，不打开桌面窗口"); parser.add_argument("--browser",action="store_true",help="使用默认浏览器代替 WebView2 原生窗口"); parser.add_argument("--port",type=int,default=int(os.environ.get("STREAMVAULT_PORT","8765"))); parser.add_argument("--diagnose",action="store_true",help="运行环境自检")
    a=parser.parse_args(argv)
    if a.version: print(f"星舷录播 StreamVault {__version__}"); return 0
    app=StreamVaultApp()
    if a.diagnose:
        ff=find_ffmpeg(); print(json.dumps({"version":__version__,"runtime":str(RUNTIME_DIR),"ffmpeg":ff,"config":str(app.config.path),"db":str(app.repo.path)},ensure_ascii=False,indent=2)); return 0
    if not (1<=a.port<=65535): print("端口必须在 1–65535 之间",file=sys.stderr); return 2
    if a.headless or a.browser:
        if a.browser:
            threading.Timer(1.5,lambda:webbrowser.open(f"http://127.0.0.1:{a.port}/")).start(); print(f"星舷录播 {__version__} → http://127.0.0.1:{a.port}/")
        serve(app,a.port,headless=True)
    else:
        print(f"星舷录播 {__version__} 正在启动桌面工作台…"); serve(app,a.port,headless=False)
    return 0
