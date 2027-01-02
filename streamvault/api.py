"""Local REST API powering the StreamVault desktop workspace."""
from __future__ import annotations
import json, mimetypes, os, platform, shutil, subprocess, sys, time
from pathlib import Path
from starlette.responses import JSONResponse, FileResponse, Response
from starlette.requests import Request
from . import __version__
from .config import DEFAULTS, RUNTIME_DIR, BASE_DIR, find_ffmpeg, ensure_runtime
from .storage import now_iso
from .feedback import build_feedback_report
from .postprocess import CREATE_NO_WINDOW

def ok(data=None,**extra): return JSONResponse({"ok":True,**(data or {}),**extra})
def err(message,status=400): return JSONResponse({"ok":False,"error":str(message)},status_code=status)
async def body(request):
    try:
        raw=await request.body(); d=json.loads(raw or b"{}")
        if not isinstance(d,dict): raise ValueError("JSON 根必须为对象")
        return d
    except Exception as exc: raise ValueError(f"请求 JSON 无效：{exc}")

class Api:
    def __init__(self,app):
        self.app=app; self.engine=app.engine; self.cfg=app.config; self.repo=app.repo; self.log=app.log; self.auth=app.auth; self.uploader=app.uploader; self.cloud=app.cloud; self.notifier=app.notifier; self.admin_auth=app.admin_auth
        from .auth import LoginRateLimiter
        self.login_limiter=LoginRateLimiter()
    def routes(self):
        from starlette.routing import Route
        return [Route("/api/version",self.version),Route("/api/auth/status",self.auth_status),Route("/api/auth/login",self.auth_login,methods=["POST"]),Route("/api/auth/logout",self.auth_logout,methods=["POST"]),Route("/api/auth/password",self.auth_password,methods=["POST"]),Route("/api/state",self.state),Route("/api/tasks",self.tasks,methods=["GET","POST"]),Route("/api/tasks/{tid}",self.task_item,methods=["GET","PATCH","DELETE"]),Route("/api/tasks/{tid}/{action}",self.task_action,methods=["POST"]),Route("/api/config",self.config,methods=["GET","PUT"]),Route("/api/recordings/{rid}/file",self.record_file),Route("/api/recordings/{rid}/{action}",self.record_action,methods=["POST"]),Route("/api/recordings/{rid}",self.record_item,methods=["DELETE"]),Route("/api/uploads/{uid}/{action}",self.upload_action,methods=["POST"]),Route("/api/uploads/{uid}",self.upload_item,methods=["DELETE"]),Route("/api/bili/status",self.bili_status),Route("/api/bili/qr/start",self.bili_start,methods=["POST"]),Route("/api/bili/qr/poll",self.bili_poll,methods=["POST"]),Route("/api/bili/logout",self.bili_logout,methods=["POST"]),Route("/api/notify/test",self.notify_test,methods=["POST"]),Route("/api/logs",self.logs),Route("/api/diagnostics",self.diagnostics),Route("/api/feedback/report",self.feedback_report,methods=["POST"]),Route("/api/open-folder",self.open_folder,methods=["POST"]),Route("/api/cloud/status",self.cloud_status),Route("/api/cloud/connect",self.cloud_connect,methods=["POST"]),Route("/api/cloud/disconnect",self.cloud_disconnect,methods=["POST"]),Route("/api/cloud/browse",self.cloud_browse),Route("/api/cloud/link",self.cloud_link,methods=["POST"]),Route("/api/cloud/uploads",self.cloud_uploads,methods=["GET","POST"]),Route("/api/cloud/uploads/{uid}/{action}",self.cloud_upload_action,methods=["POST"]),Route("/api/cloud/uploads/{uid}",self.cloud_upload_item,methods=["DELETE"])]
    async def wrap(self,fn,*a,**kw):
        try: return await fn(*a,**kw)
        except KeyError as exc: return err(str(exc).strip("'") or "对象不存在",404)
        except ValueError as exc: return err(exc,400)
        except Exception as exc: self.log.error("API 请求失败",error=f"{type(exc).__name__}: {exc}"); return err(f"{type(exc).__name__}: {exc}",500)
    async def version(self,request): return JSONResponse({"ok":True,"name":"星舷录播 StreamVault","version":__version__,"engine":"streamvault-core","license":"MIT (project sources) + open-source dependencies"})
    @staticmethod
    def _client_key(request): return request.client.host if request.client else "unknown"
    @staticmethod
    def _require_json(request):
        if request.headers.get("content-type","").split(";")[0].strip().lower()!="application/json": raise ValueError("请求必须使用 application/json")
    async def auth_status(self,request):
        user=self.admin_auth.validate_session(request.cookies.get("sv_session")) if self.admin_auth.required else None
        return JSONResponse({"ok":True,"required":self.admin_auth.required,"authenticated":bool(user),"username":user})
    async def auth_login(self,request):
        key=self._client_key(request); wait=self.login_limiter.retry_after(key)
        if wait: return JSONResponse({"ok":False,"error":"登录尝试过于频繁，请稍后再试"},status_code=429,headers={"Retry-After":str(wait)})
        try:
            self._require_json(request); d=await body(request)
        except ValueError as exc: self.login_limiter.failure(key); return err(exc,400)
        username=str(d.get("username") or ""); password=str(d.get("password") or "")
        if not self.admin_auth.login(username,password):
            self.login_limiter.failure(key); self.log.warn("StreamVault 管理员登录失败",client=key); return err("用户名或密码错误",401)
        self.login_limiter.success(key); token,expires=self.admin_auth.issue_session(); response=JSONResponse({"ok":True,"username":self.admin_auth.username,"expires_at":expires})
        response.set_cookie("sv_session",token,max_age=self.admin_auth.session_ttl,path="/",httponly=True,samesite="strict",secure=self.admin_auth.cookie_secure); self.log.info("StreamVault 管理员已登录",client=key); return response
    async def auth_logout(self,request):
        response=JSONResponse({"ok":True}); response.delete_cookie("sv_session",path="/",httponly=True,samesite="strict",secure=self.admin_auth.cookie_secure); return response
    async def auth_password(self,request):
        try:
            self._require_json(request); key=self._client_key(request); wait=self.login_limiter.retry_after(key)
            if wait: return JSONResponse({"ok":False,"error":"操作过于频繁，请稍后再试"},status_code=429,headers={"Retry-After":str(wait)})
            d=await body(request); current=str(d.get("current_password") or ""); new=str(d.get("new_password") or "")
            if not self.admin_auth.change_password(current,new): self.login_limiter.failure(key); return err("当前密码不正确",403)
            self.login_limiter.success(key); token,expires=self.admin_auth.issue_session(); response=JSONResponse({"ok":True,"username":self.admin_auth.username,"expires_at":expires,"message":"管理员密码已更新，其他会话已失效"}); response.set_cookie("sv_session",token,max_age=self.admin_auth.session_ttl,path="/",httponly=True,samesite="strict",secure=self.admin_auth.cookie_secure); self.log.info("StreamVault 管理员密码已更新"); return response
        except ValueError as exc: return err(exc,400)
    async def state(self,request): return JSONResponse({"ok":True,**self.engine.snapshot(),"bili":self.auth.status(False),"cloud":self.cloud.status(False),"cloud_uploads":self.cloud.rows(),"ffmpeg_ready":bool(find_ffmpeg())})
    async def tasks(self,request):
        if request.method=="GET": return JSONResponse({"ok":True,"tasks":[self.engine.snapshot_task(t) for t in self.engine.tasks.values()]})
        async def run():
            d=await body(request); source=str(d.get("url") or d.get("text") or d.get("source") or "").strip()
            if not source: raise ValueError("请粘贴直播间链接、分享文案或直链地址")
            if len(source)>4000: raise ValueError("链接内容过长")
            t,new=self.engine.add_task(source,{"quality":d.get("quality") or ""}); return JSONResponse({"ok":True,"task":t,"created":new},status_code=201 if new else 200)
        return await self.wrap(run)
    async def task_item(self,request):
        tid=request.path_params["tid"]
        if request.method=="GET":
            t=self.engine.get_task(tid); return JSONResponse({"ok":True,"task":t}) if t else err("任务不存在",404)
        if request.method=="PATCH":
            async def run(): return ok({"task":self.engine.update_task(tid,await body(request))})
            return await self.wrap(run)
        removed=self.engine.remove_task(tid); return JSONResponse({"ok":True,"removed":removed}) if removed else err("任务不存在",404)
    async def task_action(self,request):
        tid=request.path_params["tid"]; action=request.path_params["action"]
        async def run():
            if action=="pause": return ok({"task":self.engine.pause_task(tid)})
            if action=="resume": return ok({"task":self.engine.resume_task(tid)})
            if action=="check": return ok({"task":self.engine.check_now(tid)})
            if action=="stop": return JSONResponse(self.engine.stop_segment(tid))
            raise ValueError("未知任务操作")
        return await self.wrap(run)
    async def config(self,request):
        if request.method=="GET": return JSONResponse({"ok":True,"config":self.cfg.snapshot()})
        async def run():
            patch=await body(request); c=self.cfg.update(patch); self.log.info("配置已保存并即时生效"); return JSONResponse({"ok":True,"config":c,"message":"配置已保存，录制与转码设置即时生效"})
        return await self.wrap(run)
    async def record_file(self,request):
        rid=request.path_params["rid"]; rec=self.repo.recording(rid)
        if not rec: return err("录像不存在",404)
        kind=request.query_params.get("kind","auto"); candidates=[]
        if kind in ("processed","auto") and rec.get("processed_path") and Path(rec["processed_path"]).is_file(): candidates=[Path(rec["processed_path"])]
        if not candidates and kind in ("original","auto") and rec.get("path") and Path(rec["path"]).is_file(): candidates=[Path(rec["path"])]
        if not candidates: return err("录像文件尚未生成或已被移动",404)
        p=candidates[0]; media=mimetypes.guess_type(p.name)[0] or "application/octet-stream"; download=request.query_params.get("download") in ("1","true")
        if download: return FileResponse(str(p),media_type=media,filename=p.name,content_disposition_type="attachment")
        return FileResponse(str(p),media_type=media,headers={"Accept-Ranges":"bytes","Cache-Control":"no-store"})
    async def record_action(self,request):
        rid=request.path_params["rid"]; action=request.path_params["action"]
        async def run():
            if action=="process": return JSONResponse(self.engine.process_now(rid))
            if action=="upload":
                rec=self.repo.recording(rid)
                if not rec: raise KeyError("录像不存在")
                if rec.get("status") in ("recording","processing","completed"): raise ValueError("当前录像不是可投稿的就绪状态")
                d=await body(request); row=self.uploader.submit(rec,d); return ok({"upload":row,"message":"已加入上传队列"})
            raise ValueError("未知录像操作")
        return await self.wrap(run)
    async def record_item(self,request):
        rid=request.path_params["rid"]; rec=self.repo.recording(rid)
        if not rec: return err("录像不存在",404)
        if rec.get("status") in ("recording","processing"): return err("录像正在录制或压制中，不能删除",409)
        if request.query_params.get("delete_file") not in ("1","true"): return err("拒绝：必须明确指定 delete_file=true 才会删除磁盘文件",400)
        removed=[]
        for k in ("processed_path","path","danmaku_path","danmaku_ass"):
            raw=rec.get(k)
            if raw:
                p=Path(raw)
                try:
                    if p.is_file():
                        p.unlink(); removed.append(str(p))
                except OSError as exc: return err(f"删除失败：{p}: {exc}",409)
        self.repo.delete_recording(rid); self.log.warn("用户删除录像及关联文件",recording_id=rid,files=removed); return JSONResponse({"ok":True,"removed":removed})
    async def upload_action(self,request):
        uid=request.path_params["uid"]; action=request.path_params["action"]
        async def run():
            if action=="retry": return ok({"upload":self.uploader.retry(uid)})
            raise ValueError("未知上传操作")
        return await self.wrap(run)
    async def upload_item(self,request):
        uid=request.path_params["uid"]
        async def run():
            return ok({"removed":self.uploader.remove(uid)})
        return await self.wrap(run)
    async def cloud_status(self,request):
        async def run():
            refresh=request.query_params.get("refresh") in ("1","true")
            state=self.cloud.status(refresh)
            state["vault_protection"]=self.cloud.vault.protection_label
            return JSONResponse({"ok":True,"cloud":state})
        return await self.wrap(run)
    async def cloud_connect(self,request):
        async def run():
            d=await body(request); st=self.cloud.connect(d)
            return ok({"cloud":st,"message":f"OpenList 已连接，账号密码已使用 {self.cloud.vault.protection_label} 加密保存"})
        return await self.wrap(run)
    async def cloud_disconnect(self,request):
        async def run(): return ok({"cloud":self.cloud.disconnect(),"message":"已断开 OpenList，并清除本机加密凭据"})
        return await self.wrap(run)
    async def cloud_browse(self,request):
        async def run():
            path=request.query_params.get("path",""); refresh=request.query_params.get("refresh") in ("1","true")
            return ok({"listing":self.cloud.browse_path(path,refresh)})
        return await self.wrap(run)
    async def cloud_link(self,request):
        async def run():
            d=await body(request); return ok({"link":self.cloud.link(str(d.get("path") or ""))})
        return await self.wrap(run)
    async def cloud_uploads(self,request):
        if request.method=="GET": return JSONResponse({"ok":True,"uploads":self.cloud.rows()})
        async def run():
            d=await body(request); rid=str(d.get("recording_id") or ""); rec=self.repo.recording(rid)
            if not rec: raise KeyError("录像不存在")
            row=self.cloud.submit_manual(rec); return ok({"upload":row,"message":"已加入百度云归档队列"})
        return await self.wrap(run)
    async def cloud_upload_action(self,request):
        uid=request.path_params["uid"]; action=request.path_params["action"]
        async def run():
            if action in ("retry","resume"): return ok({"upload":self.cloud.retry(uid)})
            if action=="pause": return ok({"upload":self.cloud.pause(uid),"message":"已请求暂停上传"})
            raise ValueError("未知云归档操作")
        return await self.wrap(run)
    async def cloud_upload_item(self,request):
        uid=request.path_params["uid"]
        async def run(): return ok({"removed":self.cloud.remove(uid),"message":"已移除队列记录，本地和云端文件不受影响"})
        return await self.wrap(run)
    async def bili_status(self,request): return JSONResponse({"ok":True,**self.auth.status(request.query_params.get("refresh")=="1")})
    async def bili_start(self,request):
        async def run(): return JSONResponse({"ok":True,**self.auth.qr_start()})
        return await self.wrap(run)
    async def bili_poll(self,request):
        async def run():
            d=await body(request); return JSONResponse({"ok":True,**self.auth.qr_poll(str(d.get("qrcode_key") or ""))})
        return await self.wrap(run)
    async def bili_logout(self,request): return JSONResponse({"ok":True,**self.auth.logout()})
    async def notify_test(self,request):
        async def run(): return JSONResponse(self.notifier.test(str((await body(request)).get("channel") or "all")))
        return await self.wrap(run)
    async def logs(self,request):
        try: n=max(1,min(1000,int(request.query_params.get("limit","240"))))
        except ValueError: n=240
        return JSONResponse({"ok":True,"logs":list(self.log.items)[-n:]})
    def collect_diagnostics(self):
        ff=find_ffmpeg(); info={"os":platform.platform(),"python":sys.version.split()[0],"version":__version__,"runtime_dir":str(RUNTIME_DIR),"data_dir":str(BASE_DIR),"ffmpeg_path":ff or "","ffmpeg_version":"","encoders":{},"yt_dlp":"","streamget":"","biliup":str(self.uploader._find_biliup() or ""),"checks":[]}
        if ff:
            try:
                r=subprocess.run([ff,"-hide_banner","-version"],capture_output=True,text=True,timeout=10,creationflags=CREATE_NO_WINDOW); info["ffmpeg_version"]=(r.stdout.splitlines() or [""])[0]
                r=subprocess.run([ff,"-hide_banner","-encoders"],capture_output=True,text=True,timeout=10,creationflags=CREATE_NO_WINDOW); enc=r.stdout+r.stderr; info["encoders"]={k:(k in enc) for k in ("libx264","libx265","libvpx-vp9","aac")}
            except Exception as exc: info["ffmpeg_version"]=f"探测失败: {exc}"
        try:
            import yt_dlp; info["yt_dlp"]=str(yt_dlp.version.__version__)
        except Exception: pass
        try:
            import streamget; info["streamget"]=str(getattr(streamget,"__version__","installed"))
        except Exception: pass
        info["checks"]=[{"name":"FFmpeg 可执行文件","ok":bool(ff),"detail":ff or "未找到"},{"name":"视频编码器 libx264 / AAC","ok":all(info["encoders"].get(k) for k in ("libx264","aac")),"detail":str(info["encoders"])},{"name":"直播提取器 streamget","ok":bool(info["streamget"]),"detail":info["streamget"]},{"name":"yt-dlp 回退提取器","ok":bool(info["yt_dlp"]),"detail":info["yt_dlp"]},{"name":"B 站扫码会话","ok":bool(self.auth.status(False).get("logged_in")),"detail":self.auth.status(False).get("uname") or "未登录"},{"name":"biliup 上传内核（可选）","ok":bool(info["biliup"]),"detail":info["biliup"] or "未安装：仅影响 B 站稿件上传，不影响录制/弹幕/压制"}]
        return info
    async def diagnostics(self,request):
        return JSONResponse({"ok":True,"diagnostics":self.collect_diagnostics()})
    async def feedback_report(self,request):
        async def run():
            self._require_json(request)
            d=await body(request)
            include_logs=d.get("include_logs",True) is not False
            result=build_feedback_report(
                diag=self.collect_diagnostics(),
                logs=self.log.recent(limit=3000) if include_logs else [],
                note=str(d.get("note") or "")[:2000],
                category=str(d.get("category") or "other")[:40],
                include_logs=include_logs,
                view=str(d.get("view") or "")[:40],
            )
            return JSONResponse({"ok":True,**result})
        return await self.wrap(run)
    async def open_folder(self,request):
        async def run():
            if os.name != "nt": return err("无界面 NAS 版不能打开服务器文件管理器；请从 SMB / SFTP / 文件应用访问录像目录",400)
            d=await body(request); target=d.get("path") or self.cfg.snapshot()["recording"]["save_path"]; p=Path(target).resolve()
            if not p.exists(): return err("目录不存在",404)
            if not any(p==q or q in p.parents for q in (BASE_DIR.resolve(),RUNTIME_DIR.resolve(),Path(self.cfg.snapshot()["recording"]["save_path"]).resolve())): return err("只允许打开本应用或录制保存目录",403)
            if p.is_file(): p=p.parent
            try: os.startfile(str(p))
            except Exception as exc: return err(f"无法打开目录：{exc}")
            return ok({"path":str(p)})
        return await self.wrap(run)
