"""Bilibili QR login and optional biliup CLI upload queue. No credentials are logged."""
from __future__ import annotations
import base64, io, json, os, queue, re, shutil, subprocess, sys, threading, time, uuid
from pathlib import Path
import httpx, qrcode
from .config import RUNTIME_DIR, ensure_runtime
from .storage import now_iso, now_ts
from .postprocess import CREATE_NO_WINDOW

UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"
COOKIE_NAMES=("SESSDATA","bili_jct","DedeUserID","DedeUserID__ckMd5","sid")

class BiliAuth:
    def __init__(self,log):
        ensure_runtime(); self.log=log; self.path=RUNTIME_DIR/"bili_session.json"; self.lock=threading.RLock(); self.pending={}; self.data=self._load()
    def _load(self):
        try:
            d=json.loads(self.path.read_text(encoding="utf-8")); d["cookies"]={k:str(v) for k,v in (d.get("cookies") or {}).items() if k in COOKIE_NAMES and v}; return d
        except Exception: return {"cookies":{},"logged_in":False,"mid":"","uname":""}
    def _save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True); tmp=self.path.with_suffix(".tmp"); tmp.write_text(json.dumps(self.data,ensure_ascii=False),encoding="utf-8"); os.replace(tmp,self.path)
    def _client(self,cookies=None):
        jar=httpx.Cookies(); src=self.data.get("cookies",{}) if cookies is None else cookies
        for k,v in src.items():
            if k in COOKIE_NAMES: jar.set(k,str(v),domain=".bilibili.com",path="/")
        return httpx.Client(timeout=15,follow_redirects=True,headers={"User-Agent":UA,"Referer":"https://www.bilibili.com/"},cookies=jar)
    def status(self,refresh=False):
        with self.lock:
            if refresh and self.data.get("cookies"):
                try:
                    with self._client() as c:
                        j=c.get("https://api.bilibili.com/x/web-interface/nav").json()
                    if j.get("code")==0 and (j.get("data") or {}).get("isLogin"):
                        d=j["data"]; self.data.update(logged_in=True,mid=str(d.get("mid","")),uname=str(d.get("uname","")),checked_at=now_iso()); self._save()
                    elif j.get("code")==-101: self.data.update(logged_in=False,uname="",mid=""); self._save()
                except Exception as exc: return {"logged_in":bool(self.data.get("logged_in")),"uname":self.data.get("uname",""),"mid":self.data.get("mid",""),"warning":f"在线校验失败：{exc}"}
            return {"logged_in":bool(self.data.get("logged_in")),"uname":self.data.get("uname",""),"mid":self.data.get("mid",""),"checked_at":self.data.get("checked_at","")}
    def qr_start(self):
        c=httpx.Client(timeout=15,follow_redirects=True,headers={"User-Agent":UA,"Referer":"https://www.bilibili.com/"}); r=c.get("https://passport.bilibili.com/x/passport-login/web/qrcode/generate"); j=r.json()
        if j.get("code")!=0 or not (j.get("data") or {}).get("url"): c.close(); raise RuntimeError(j.get("message") or "无法获取 B 站登录二维码")
        key=j["data"]["qrcode_key"]; url=j["data"]["url"]; qr=qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M,box_size=7,border=3); qr.add_data(url); qr.make(fit=True); img=qr.make_image(fill_color="#111827",back_color="#ffffff"); buf=io.BytesIO(); img.save(buf,format="PNG")
        with self.lock:
            now=time.time(); self.pending={k:v for k,v in self.pending.items() if now-v[2]<200}; self.pending[key]=(c,url,now)
        self.log.info("已生成 B 站扫码登录二维码",expires_in=180); return {"qrcode_key":key,"url":url,"image":"data:image/png;base64,"+base64.b64encode(buf.getvalue()).decode(),"expires_in":180}
    def qr_poll(self,key):
        with self.lock:
            item=self.pending.get(key)
            if not item: return {"status":"expired","message":"二维码不存在或已过期，请重新获取"}
            client,url,ts=item
            if time.time()-ts>200:
                self.pending.pop(key,None); client.close(); return {"status":"expired","message":"二维码已过期"}
            try:
                resp=client.get("https://passport.bilibili.com/x/passport-login/web/qrcode/poll",params={"qrcode_key":key,"source":"main-feature"}); j=resp.json()
            except Exception as exc: return {"status":"waiting","message":f"网络波动，稍后自动重试：{exc}"}
            data=j.get("data") or {}; code=str(data.get("code",j.get("code")))
            if code=="86101": return {"status":"waiting","message":"请使用 B 站手机客户端扫码"}
            if code=="86090": return {"status":"scanned","message":"已扫码，请在手机上确认登录"}
            if code in ("86038","86102"): self.pending.pop(key,None); client.close(); return {"status":"expired","message":"二维码已过期或已取消，请重新获取"}
            if code!="0": return {"status":"waiting","message":data.get("message") or j.get("message") or "等待确认"}
            jar=httpx.Cookies(); jar.update(resp.cookies); jar.update(client.cookies)
            vals={ck:str(next((v for k,v in jar.items() if k.lower()==ck.lower()),"")) for ck in COOKIE_NAMES}
            if not vals.get("SESSDATA") or not vals.get("bili_jct"): return {"status":"error","message":"登录响应缺少必要 Cookie，请重试"}
            # Verify identity with the same authenticated session before persisting.
            client.cookies.update(jar)
            try:
                nav=client.get("https://api.bilibili.com/x/web-interface/nav").json(); nd=nav.get("data") or {}
            except Exception: nd={}
            if not nd.get("isLogin"):
                return {"status":"error","message":"Cookie 已获取但登录校验未通过，请重新扫码"}
            self.data={"cookies":vals,"logged_in":True,"mid":str(nd.get("mid","")),"uname":str(nd.get("uname","")),"checked_at":now_iso(),"updated_at":now_iso()}; self._save(); self.pending.pop(key,None); client.close(); self.log.success("B 站扫码登录成功",uname=self.data["uname"],mid=self.data["mid"]); return {"status":"success","message":f"登录成功：{self.data['uname']}","uname":self.data["uname"],"mid":self.data["mid"]}
    def logout(self):
        with self.lock:
            for c,_,_ in self.pending.values():
                try: c.close()
                except Exception: pass
            self.pending={}; self.data={"cookies":{},"logged_in":False,"mid":"","uname":""}; self._save(); self.log.info("已退出 B 站登录并清除本地会话"); return {"ok":True}
    def cookie_file(self):
        return self.data.get("cookies",{})

class UploadManager:
    def __init__(self,repo,config_getter,log,auth):
        self.repo=repo; self.cfg=config_getter; self.log=log; self.auth=auth; self.q=queue.Queue(); self.lock=threading.RLock(); self._proc=None; self._stop=threading.Event(); self.thread=None
        for u in repo.uploads():
            if u.get("status") in ("uploading","queued"): u["status"]="paused"; u["error"]="上次程序退出时上传被中断，可点击重试"; repo.put_upload(u)
    def start(self):
        if not self.thread: self.thread=threading.Thread(target=self._loop,name="bili-uploader",daemon=True); self.thread.start()
    def snapshot(self):
        with self.lock: return sorted(self.repo.uploads(),key=lambda x:x.get("created_ts",0),reverse=True)
    def submit_auto(self,rec):
        if not self.cfg()["upload"].get("enabled"): return None
        for u in self.repo.uploads():
            if u.get("recording_id")==rec["id"] and u.get("status") in ("queued","uploading","uploaded"): return None
        c=self.cfg()["upload"]; tags=c.get("tags") or []; tags=tags if isinstance(tags,list) else re.split(r"[,，;；\s]+",str(tags))
        meta={"title":str(rec.get("title") or "直播录像")[:80],"desc":str(c.get("desc") or rec.get("anchor") or ""),"tags":tags,"tid":c.get("tid",21),"copyright":c.get("copyright",2),"line":c.get("line","bldsa")}; return self.submit(rec,meta,automatic=True)
    def submit(self,rec,meta,automatic=False):
        src=Path(rec.get("processed_path") or rec["path"])
        if not src.is_file(): raise ValueError("待上传的视频文件不存在")
        title=str(meta.get("title") or rec.get("title") or "直播录像").strip()[:80]
        if not title: raise ValueError("投稿标题不能为空")
        tags=meta.get("tags") or []; tags=[str(x).strip()[:20] for x in tags if str(x).strip()] if isinstance(tags,list) else [x for x in re.split(r"[,，;；\s]+",str(tags)) if x]
        if not tags: tags=["直播录像","录播"]
        uid=uuid.uuid4().hex[:12]; c=self.cfg()["upload"]; row={"id":uid,"recording_id":rec["id"],"title":title,"desc":str(meta.get("desc") or "")[:2000],"tags":tags[:12],"tid":int(meta.get("tid") or 21),"copyright":int(meta.get("copyright") or 2),"line":str(meta.get("line") or c.get("line") or "bldsa"),"source_path":str(src),"status":"queued","progress":0.0,"message":"等待上传内核","error":"","bvid":"","cid":"","automatic":bool(automatic),"created_at":now_iso(),"created_ts":now_ts(),"updated_ts":now_ts()}
        with self.lock: self.repo.put_upload(row)
        self.log.info("已加入 B 站投稿队列",upload_id=uid,title=title,source=str(src)); self.q.put(uid); return row
    def retry(self,uid):
        with self.lock:
            u=self.repo.upload(uid)
            if not u: raise KeyError("投稿任务不存在")
            if u["status"]=="uploading": raise ValueError("正在上传中")
            if not Path(u["source_path"]).is_file(): raise ValueError("源视频已不存在")
            u.update(status="queued",progress=0.0,error="",message="等待重试",updated_ts=now_ts()); self.repo.put_upload(u)
        self.log.info("已重新提交投稿任务",upload_id=uid); self.q.put(uid); return u
    def remove(self,uid):
        with self.lock:
            u=self.repo.upload(uid)
            if not u: return False
            if u["status"]=="uploading": raise ValueError("上传进行中，不能移除记录")
            self.repo.delete_upload(uid); return True
    def _find_biliup(self):
        cfg=self.cfg(); custom=str(cfg["upload"].get("biliup_path") or "").strip().strip('"'); cand=[Path(custom)] if custom else []
        cand += [Path(os.environ.get("STREAMVAULT_BILIUP",""))] if os.environ.get("STREAMVAULT_BILIUP") else []
        here=Path(__file__).resolve().parent.parent; cand += [here/"vendor"/"biliup.exe",here/"vendor"/"biliup"/"biliup.exe"]
        w=shutil.which("biliup"); cand += [Path(w)] if w else []
        for c in cand:
            if c.is_file(): return c
        return None
    def _loop(self):
        while not self._stop.is_set():
            try: uid=self.q.get(timeout=0.5)
            except queue.Empty: continue
            try: self._run_one(uid)
            except Exception as exc: self._finish(uid,"failed",str(exc)[:700],0)
    def _finish(self,uid,status,error="",progress=None):
        with self.lock:
            u=self.repo.upload(uid)
            if not u: return
            u.update(status=status,error=error,updated_ts=now_ts())
            if progress is not None: u["progress"]=progress
            if status=="uploaded": u["message"]="投稿成功"
            elif status=="failed": u["message"]="上传失败"
            self.repo.put_upload(u)
    def _run_one(self,uid):
        with self.lock: u=self.repo.upload(uid)
        if not u or u["status"]!="queued": return
        src=Path(u["source_path"])
        if not src.is_file(): return self._finish(uid,"failed","源视频文件不存在")
        auth=self.auth.status(refresh=True)
        if not auth.get("logged_in"): return self._finish(uid,"failed","请先在「B 站投稿」页面扫码登录")
        exe=self._find_biliup()
        if not exe:
            self._finish(uid,"failed","未找到 biliup 上传内核。请将 biliup 可执行文件放入 vendor 目录，或在设置→B 站投稿填写 biliup_path。扫码登录与上传队列已就绪。"); self.log.warn("未找到 biliup 上传内核",upload_id=uid); return
        self._finish(uid,"uploading","",0.0)
        # biliup reads its own cookies.json. Persist only into runtime, never into project config.
        cookie_doc={"cookie_info":{"cookies":[{"name":k,"value":v,"http_only":0,"expires":0,"secure":1} for k,v in self.auth.cookie_file().items()],"domains":[".bilibili.com"]},"sso":[self.auth.cookie_file().get("SESSDATA","")],"token_info":{"access_token":"","expires_in":0,"mid":int(self.auth.data.get("mid") or 0),"refresh_token":""},"platform":"BiliPlus","csrf":self.auth.cookie_file().get("bili_jct","")}
        ck=RUNTIME_DIR/"cookies.json"; ck.write_text(json.dumps(cookie_doc,ensure_ascii=False),encoding="utf-8")
        cmd=[str(exe),"upload",str(src),"--title",u["title"],"--desc",u["desc"],"--tid",str(u["tid"]),"--tag",",".join(u["tags"]),"--copyright",str(u["copyright"]),"--line",u["line"]]
        self.log.info("开始上传 B 站投稿",upload_id=uid,title=u["title"],bytes=src.stat().st_size)
        try:
            self._proc=subprocess.Popen(cmd,cwd=str(RUNTIME_DIR),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",creationflags=CREATE_NO_WINDOW)
            tail=[]
            for line in self._proc.stdout:
                s=line.strip()
                if not s: continue
                tail.append(s); tail=tail[-25:]; m=re.search(r"(\d+(?:\.\d+)?)\s*%",s)
                if m:
                    with self.lock:
                        fresh=self.repo.upload(uid)
                        if fresh: fresh["progress"]=min(99.0,float(m.group(1))); fresh["message"]=s[:160]; fresh["updated_ts"]=now_ts(); self.repo.put_upload(fresh)
            rc=self._proc.wait(); out="\n".join(tail)
        finally: self._proc=None
        if rc==0:
            bv=re.search(r"BV[0-9A-Za-z]{10}",out); bvid=bv.group(0) if bv else ""
            with self.lock:
                f=self.repo.upload(uid)
                if f: f.update(bvid=bvid,status="uploaded",progress=100.0,error="",message="投稿成功"+(f" · {bvid}" if bvid else ""),updated_ts=now_ts()); self.repo.put_upload(f)
            self.log.success("B 站投稿成功",upload_id=uid,title=u["title"],bvid=bvid)
        else:
            self._finish(uid,"failed",(out[-500:] or f"biliup 退出码 {rc}")); self.log.warn("B 站上传失败",upload_id=uid,exit_code=rc,error=out[-200:])
    def shutdown(self):
        self._stop.set()
        if self._proc is not None and self._proc.poll() is None:
            try: self._proc.terminate()
            except Exception: pass
