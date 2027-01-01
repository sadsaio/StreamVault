"""Concurrent live-room monitor and FFmpeg recorder orchestration."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import copy, os, queue, re, shutil, subprocess, threading, time, uuid
from pathlib import Path
from .config import ensure_runtime, find_ffmpeg
from .constants import PLATFORMS
from .platforms import expand_share_url, canonical_url, platform_for, room_hint, probe_stream
from .danmaku import DanmakuRecorder, read_events, write_ass
from .postprocess import build_process_command, expected_output, media_info, CREATE_NO_WINDOW, safe_delete_original
from .storage import now_iso, now_ts

STATE_LABELS = {"idle":"待检测","checking":"检测中","live":"直播中","recording":"录制中","offline":"未开播","retrying":"重连等待","error":"异常","paused":"已暂停"}

def fmt_bytes(n):
    n=float(n or 0)
    for u in ("B","KB","MB","GB","TB"):
        if abs(n)<1024 or u=="TB": return (f"{int(n)} B" if u=="B" else f"{n:.1f} {u}")
        n/=1024

def fmt_duration(sec):
    sec=int(max(0,sec or 0)); h,r=divmod(sec,3600); m,s=divmod(r,60); return f"{h:02d}:{m:02d}:{s:02d}"

def safe_name(text,fallback="live"):
    s=re.sub(r'[<>:"/\\|?*\x00-\x1f]',"_",str(text or "")).strip(" ."); s=re.sub(r"\s+"," ",s); return s[:72] or fallback

def window_allowed(cfg,dt=None):
    wins=cfg.get("recording",{}).get("record_windows") or []
    if not wins: return True
    dt=dt or datetime.now(); minute=dt.hour*60+dt.minute; day=dt.weekday()
    for w in wins:
        try:
            sh,sm=map(int,w["start"].split(":")); eh,em=map(int,w["end"].split(":")); a,b=sh*60+sm,eh*60+em; days=w.get("days",list(range(7)))
            if a<b:
                if day in days and a<=minute<b: return True
            elif a>b:
                if (day in days and minute>=a) or (((day-1)%7) in days and minute<b): return True
        except Exception: continue
    return False

class RecorderHandle:
    def __init__(self,engine,task,rec,stream,cfg):
        self.engine=engine; self.tid=task["id"]; self.rec=rec; self.stream=stream; self.cfg=cfg
        self.stop_event=threading.Event(); self.reason=None; self.proc=None; self._q_sent=False
        self.started_mono=time.monotonic(); self.bytes=0; self.out_time=0; self.speed=""; self.pid=None; self._errs=[]
        self.danmaku=None; cut=cfg.get("recording",{}).get("daily_cut_time","00:00"); now=datetime.now(); self.last_cut_key=now.strftime("%Y%m%d%H:%M") if now.strftime("%H:%M")==cut else ""
        self.thread=threading.Thread(target=self._run,name="record-"+task["id"][:8],daemon=True)
    @property
    def elapsed(self): return max(0,time.monotonic()-self.started_mono)
    def start(self): self.thread.start()
    def request_stop(self,reason):
        if self.reason is None: self.reason=reason
        self.stop_event.set(); proc=self.proc
        if proc is not None and proc.poll() is None and not self._q_sent:
            self._q_sent=True
            try:
                proc.stdin.write("q\n"); proc.stdin.flush()
            except Exception: pass
            threading.Thread(target=self._force_after,args=(proc,),daemon=True).start()
    def _force_after(self,proc):
        try: proc.wait(timeout=8)
        except subprocess.TimeoutExpired:
            try: proc.terminate(); proc.wait(timeout=3)
            except Exception:
                try: proc.kill()
                except Exception: pass
    def _command(self,ffmpeg,output):
        r=self.cfg.get("recording",{}); fmt=r.get("format","ts"); st=self.stream; raw=dict(st.get("headers") or {}); lower={k.lower():v for k,v in raw.items()}
        cookie=str(st.get("cookies") or lower.get("cookie") or ""); ua=lower.get("user-agent","Mozilla/5.0"); referer=lower.get("referer") or st.get("record_url","")
        extra="".join(f"{k}: {v}\r\n" for k,v in raw.items() if k.lower() not in ("cookie","user-agent","referer","host","content-length"))
        if cookie: extra+=f"Cookie: {cookie}\r\n"
        cmd=[ffmpeg,"-hide_banner","-loglevel","warning","-y","-nostats","-progress","pipe:1","-user_agent",ua]
        if referer: cmd+=["-referer",referer]
        if extra: cmd+=["-headers",extra]
        url=st.get("record_url") or st.get("m3u8_url") or st.get("flv_url")
        if url.startswith(("http://","https://")): cmd+=["-reconnect","1","-reconnect_streamed","1","-reconnect_delay_max","5","-rw_timeout","20000000"]
        cmd+=["-i",url,"-map","0:v:0?","-map","0:a:0?","-c","copy"]
        if fmt=="ts": cmd+=["-f","mpegts"]
        elif fmt=="mp4": cmd+=["-movflags","frag_keyframe+empty_moov+default_base_moof","-f","mp4"]
        elif fmt=="mkv": cmd+=["-f","matroska"]
        elif fmt=="flv": cmd+=["-f","flv"]
        return cmd+[output]
    def _run(self):
        rc=-1; out=self.rec["path"]; eng=self.engine; ffmpeg=find_ffmpeg()
        try:
            if not ffmpeg: raise RuntimeError("未找到 FFmpeg，请运行诊断或设置 STREAMVAULT_FFMPEG")
            env=os.environ.copy()
            if self.cfg.get("proxy",{}).get("enabled") and self.cfg["proxy"].get("address"): env["HTTP_PROXY"]=env["HTTPS_PROXY"]=self.cfg["proxy"]["address"]
            env["NO_PROXY"]="127.0.0.1,localhost"
            self.proc=subprocess.Popen(self._command(ffmpeg,out),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace",bufsize=1,env=env,creationflags=CREATE_NO_WINDOW)
            self.pid=self.proc.pid; eng._proc_started(self)
            if (self.cfg["danmaku"].get("record") or self.cfg["danmaku"].get("burn")) and self.stream.get("platform")=="bilibili" and self.rec.get("danmaku_path"):
                self.danmaku=DanmakuRecorder(self.rec.get("room_id") or self.stream.get("room_id") or self.rec.get("room_hint") or "",Path(self.rec["danmaku_path"]),log=eng.log,cookie=str(self.stream.get("cookies") or "")); self.danmaku.start()
            err_t=threading.Thread(target=self._stderr_reader,daemon=True); err_t.start()
            for raw in self.proc.stdout:
                line=raw.strip()
                if line.startswith("out_time_us="):
                    try: self.out_time=max(0,int(line.split("=",1)[1]))/1_000_000
                    except ValueError: pass
                elif line.startswith("total_size="):
                    try:
                        v=int(line.split("=",1)[1])
                        if v>0: self.bytes=v
                    except ValueError: pass
                elif line.startswith("speed="): self.speed=line.split("=",1)[1].strip()
                elif line=="progress=continue":
                    try:
                        if os.path.exists(out): self.bytes=max(self.bytes,os.path.getsize(out))
                    except OSError: pass
            rc=self.proc.wait(); err_t.join(timeout=2)
        except Exception as exc:
            self._append(f"{type(exc).__name__}: {exc}"); rc=-1
        finally:
            if self.danmaku: self.danmaku.stop()
            if self.proc is not None and self.proc.poll() is None:
                try: self.proc.kill()
                except Exception: pass
            eng._finished(self,rc)
    def _append(self,line):
        self._errs.append(line); self._errs[:]=self._errs[-30:]
    def _stderr_reader(self):
        try:
            for raw in self.proc.stderr:
                s=raw.strip()
                if s: self._append(s)
        except Exception: pass

class Engine:
    def __init__(self,config_store,repo,log,uploader=None,cloud=None):
        ensure_runtime(); self.config_store=config_store; self.repo=repo; self.log=log; self.uploader=uploader; self.cloud=cloud; self.notifier=None
        self.lock=threading.RLock(); self.tasks={}; self.recorders={}; self.probes=set(); self._stop=threading.Event(); self._wake=threading.Event()
        self.post_queue=queue.Queue(); self._thread=None; self._post_thread=None; self._pool=None; self.started_ts=now_ts(); self._disk_alert_ts=0
        for t in repo.tasks():
            if t.get("status") in ("recording","checking","retrying","live"): t["status"]="paused" if t.get("paused") else "idle"
            for k in ("pid","current_file","elapsed_seconds","speed"): t.pop(k,None)
            t["recorded_bytes"]=0; self.tasks[t["id"]]=t
    def start(self):
        if self._thread: return
        self._stop.clear(); self._pool=ThreadPoolExecutor(max_workers=max(4,min(24,int(self.cfg()["recording"].get("max_concurrent",10))+2)),thread_name_prefix="probe")
        self._post_thread=threading.Thread(target=self._post_loop,name="postprocess",daemon=True); self._post_thread.start()
        self._thread=threading.Thread(target=self._scheduler,name="scheduler",daemon=True); self._thread.start(); self.log.success("录制引擎已启动",version="1.0.0")
    def cfg(self): return self.config_store.snapshot()
    def add_task(self,source,options=None):
        url=expand_share_url(source,timeout=float(self.cfg()["recording"].get("network_timeout",25))); platform=platform_for(url); key=canonical_url(url); opts=options or {}
        with self.lock:
            for t in self.tasks.values():
                if t.get("url_key")==key: return self.snapshot_task(t),False
            tid=uuid.uuid4().hex[:12]; now=now_ts(); t={"id":tid,"url":key,"url_key":key,"source":str(source)[:500],"platform":platform,"room_id":room_hint(key),"title":"等待首次检测","anchor":"","cover":"","status":"idle","paused":False,"created_at":now,"created_iso":now_iso(),"updated_at":now,"last_checked":0,"next_check_at":0,"live_status":False,"live_since":None,"recording_since":None,"current_recording_id":None,"recorded_bytes":0,"recordings_count":0,"bytes_total":0,"last_error":"","waiting_reason":"","fail_count":0,"retry_count":0,"quality":opts.get("quality") if opts.get("quality") in ("OD","UHD","HD","SD","LD") else ""}
            self.tasks[tid]=t; self.repo.put_task(t); self.log.info("已添加直播间监控",task_id=tid,platform=platform,title=key); self._wake.set(); return self.snapshot_task(t),True
    def snapshot_task(self,t):
        out=dict(t); h=self.recorders.get(t["id"])
        if h:
            out.update(recorded_bytes=h.bytes,elapsed_seconds=round(h.elapsed,1),speed=h.speed,pid=h.pid,status="recording")
        out["platform_label"]=PLATFORMS.get(t.get("platform"),{}).get("label",t.get("platform","通用")); out["status_label"]=STATE_LABELS.get(out.get("status"),out.get("status","未知")); out["recorded_human"]=fmt_bytes(out.get("recorded_bytes",0)); out["elapsed_human"]=fmt_duration(out.get("elapsed_seconds",0)); out["bytes_total_human"]=fmt_bytes(out.get("bytes_total",0)); return out
    def get_task(self,tid):
        with self.lock:
            t=self.tasks.get(tid); return self.snapshot_task(t) if t else None
    def pause_task(self,tid):
        with self.lock:
            t=self.tasks.get(tid)
            if not t: raise KeyError("任务不存在")
            t.update(paused=True,status="paused",next_check_at=0,waiting_reason=""); self.repo.put_task(t); h=self.recorders.get(tid)
        if h: h.request_stop("user_pause")
        self.log.info("已暂停任务",task_id=tid,title=t.get("title")); return self.snapshot_task(t)
    def resume_task(self,tid):
        with self.lock:
            t=self.tasks.get(tid)
            if not t: raise KeyError("任务不存在")
            t.update(paused=False,status="idle",next_check_at=0,retry_count=0,fail_count=0,last_error="",waiting_reason=""); self.repo.put_task(t); self._wake.set(); return self.snapshot_task(t)
    def check_now(self,tid):
        with self.lock:
            t=self.tasks.get(tid)
            if not t: raise KeyError("任务不存在")
            if t.get("paused"): return self.resume_task(tid)
            t.update(next_check_at=0,retry_count=0,last_error="",waiting_reason=""); self._wake.set(); return self.snapshot_task(t)
    def update_task(self,tid,patch):
        with self.lock:
            t=self.tasks.get(tid)
            if not t: raise KeyError("任务不存在")
            if "quality" in patch and patch["quality"] in ("","OD","UHD","HD","SD","LD"): t["quality"]=patch["quality"]
            if "title" in patch and str(patch["title"]).strip(): t["title"]=str(patch["title"]).strip()[:200]
            self.repo.put_task(t); return self.snapshot_task(t)
    def remove_task(self,tid,delete_recordings=False):
        with self.lock:
            t=self.tasks.pop(tid,None); h=self.recorders.get(tid)
            if not t: return False
            self.repo.delete_task(tid)
        if h: h.request_stop("user_delete")
        self.log.info("已移除监控任务，历史录像保留",task_id=tid,title=t.get("title")); return True
    def stop_segment(self,tid):
        with self.lock:
            h=self.recorders.get(tid); t=self.tasks.get(tid)
            if not h: raise KeyError("当前没有正在进行的录制")
            h.request_stop("user_stop")
            if t: t["waiting_reason"]="正在安全收尾当前片段…"
            self.log.info("手动停止当前片段",task_id=tid)
        return {"ok":True,"message":"已请求安全收尾当前片段，下个轮询周期自动恢复监控"}
    def _scheduler(self):
        while not self._stop.is_set():
            try: self._tick()
            except Exception as exc: self.log.error("调度器异常",error=f"{type(exc).__name__}: {exc}")
            self._wake.wait(0.5); self._wake.clear()
    def _tick(self):
        now=time.time(); cfg=self.cfg(); starts=[]
        with self.lock:
            for t in list(self.tasks.values()):
                tid=t["id"]
                if t.get("paused") or tid in self.probes or tid in self.recorders: continue
                if now>=float(t.get("next_check_at") or 0): self.probes.add(tid); starts.append((tid,dict(t),cfg))
            handles=list(self.recorders.values())
        for tid,t,cfg0 in starts:
            if self._stop.is_set(): break
            self._pool.submit(self._probe_worker,tid,t["url"],t["platform"],cfg0,t.get("quality") or "")
        r=cfg["recording"]; dt=datetime.now(); free=None
        try:
            save=Path(r["save_path"]); save.mkdir(parents=True,exist_ok=True); free=shutil.disk_usage(save).free
        except OSError: pass
        for h in handles:
            if h.stop_event.is_set(): continue
            reason=None
            if r.get("split_enabled"):
                if float(r.get("split_duration") or 0)>0 and h.elapsed>=float(r["split_duration"]): reason="split_duration"
                elif float(r.get("split_size_mb") or 0)>0 and h.bytes>=float(r["split_size_mb"])*1024*1024: reason="split_size"
            if not reason and r.get("record_windows") and not window_allowed(cfg,dt): reason="schedule_end"
            if not reason and dt.strftime("%H:%M")==r.get("daily_cut_time") and dt.strftime("%Y%m%d%H:%M")!=h.last_cut_key: h.last_cut_key=dt.strftime("%Y%m%d%H:%M"); reason="daily_cut"
            if not reason and free is not None and free<float(r.get("disk_threshold_gb",5))*1024**3: reason="disk_low"
            if reason:
                self.log.info("触发自动收尾规则",task_id=h.tid,reason=reason); h.request_stop(reason)
    def _probe_worker(self,tid,url,platform,cfg,quality=""):
        try:
            with self.lock:
                t=self.tasks.get(tid)
                if not t or t.get("paused"): return
                old_title=t.get("title"); old_status=t.get("status"); t["status"]="checking"; t["waiting_reason"]=""
                try:
                    c=copy.deepcopy(cfg)
                    if quality: c["recording"]["quality"]=quality
                    result=probe_stream(platform,url,c); err=None
                except Exception as exc: result=None; err=str(exc)[:600] or type(exc).__name__
            now=time.time()
            with self.lock:
                t=self.tasks.get(tid)
                if not t: return
                t["last_checked"]=now
                if err is not None:
                    t["fail_count"]=int(t.get("fail_count") or 0)+1; t.update(last_error=err,live_status=False,status="retrying")
                    poll=float(cfg["recording"]["poll_interval"]); delay=min(max(poll,5)*(2**min(t["fail_count"]-1,4)),900); t["next_check_at"]=now+delay; t["waiting_reason"]=f"解析失败，{int(delay)} 秒后重试"
                    if t["fail_count"]==1 or t["fail_count"]%10==0: self.log.warn("直播间解析失败，稍后自动重试",task_id=tid,title=t.get("title"),error=err)
                    if t["fail_count"]==1 and old_status not in ("retrying","error"): self._notify("task_error","直播间解析失败",f"{t.get('title')}：{err}")
                    self.repo.put_task(t); return
                for k in ("title","anchor","cover"):
                    if result.get(k): t[k]=str(result[k])[:1000 if k=="cover" else 200]
                t.update(live_status=bool(result.get("is_live")),fail_count=0,last_error="",updated_at=now)
                if t["live_status"]:
                    if not t.get("live_since"): t["live_since"]=now_iso()
                    t.update(status="live",retry_count=0,waiting_reason="")
                    if len(self.recorders)>=int(cfg["recording"].get("max_concurrent",10)):
                        t["waiting_reason"]="已达到最大并发录制数，等待空闲槽位"; t["next_check_at"]=now+max(3,float(cfg["recording"]["poll_interval"])/2)
                    else: self._start_recording_locked(t,result,cfg)
                    self.repo.put_task(t)
                    if old_title!=t.get("title"): self.log.info("直播信息已更新",task_id=tid,title=t.get("title"),platform=PLATFORMS.get(platform,{}).get("label",platform))
                else:
                    t.update(status="offline",live_since=None,waiting_reason="",next_check_at=now+max(3,float(cfg["recording"]["poll_interval"])))
                    self.repo.put_task(t)
                    if old_status not in ("offline",) and t.get("title"): self.log.info("主播当前未开播",task_id=tid,title=t["title"])
        finally:
            with self.lock: self.probes.discard(tid)
    def _start_recording_locked(self,t,result,cfg):
        url=result.get("record_url")
        if not url:
            t.update(status="error",last_error="平台返回在线但未提供可用的流转录地址",next_check_at=time.time()+max(5,float(cfg["recording"]["poll_interval"]))); return
        r=cfg["recording"]; save=Path(r["save_path"])
        try: save.mkdir(parents=True,exist_ok=True); free=shutil.disk_usage(save).free
        except OSError as exc: t.update(status="error",last_error=f"保存目录不可用: {exc}",next_check_at=time.time()+30); return
        if free<float(r.get("disk_threshold_gb",5))*1024**3:
            t.update(status="live",last_error=f"磁盘剩余 {fmt_bytes(free)} 低于保护阈值 {r.get('disk_threshold_gb')} GB",waiting_reason="磁盘空间低于保护阈值，已阻止录制",next_check_at=time.time()+30)
            if time.time()-self._disk_alert_ts>1800: self._disk_alert_ts=time.time(); self._notify("disk_low","磁盘剩余空间不足",f"{save} 剩余 {fmt_bytes(free)}，低于阈值 {r.get('disk_threshold_gb')} GB")
            return
        if not window_allowed(cfg):
            t.update(status="live",waiting_reason="当前不在设置的录制时段内",next_check_at=time.time()+min(30,max(3,float(r["poll_interval"])))); return
        ext=r.get("format","ts"); stamp=datetime.now().strftime("%Y%m%d_%H%M%S"); stem=f"{safe_name(result.get('anchor') or t.get('anchor') or 'live')} - {safe_name(result.get('title') or t.get('title') or t['id'],t['id'])} - {stamp}"
        path=save/f"{stem}.{ext}"; n=2
        while path.exists(): path=save/f"{stem} ({n}).{ext}"; n+=1
        rid=uuid.uuid4().hex[:12]; rec={"id":rid,"task_id":t["id"],"platform":t["platform"],"platform_label":PLATFORMS.get(t["platform"],{}).get("label",t["platform"]),"title":result.get("title") or t.get("title") or "直播录像","anchor":result.get("anchor") or t.get("anchor") or "","cover":result.get("cover") or t.get("cover") or "","room_hint":t.get("room_id", ""),"path":str(path),"started_at":now_iso(),"started_ts":time.time(),"ended_at":None,"duration_seconds":0,"size_bytes":0,"status":"recording","processed_path":None,"processed_size":0,"postprocess_error":"","ffmpeg_exit_code":None,"reason":"","error":"","danmaku_path":str(path.with_suffix(".danmaku.jsonl")) if t["platform"]=="bilibili" else None,"danmaku_count":0,"danmaku_ass":None,"quality":result.get("quality") or r.get("quality"),"extractor":result.get("engine","")}
        self.repo.put_recording(rec); h=RecorderHandle(self,t,rec,result,cfg); self.recorders[t["id"]]=h
        t.update(status="recording",recording_since=now_iso(),current_recording_id=rid,current_file=str(path),recorded_bytes=0,elapsed_seconds=0,speed="",waiting_reason="",last_error="")
        self.log.success("开始录制直播",task_id=t["id"],title=rec["title"],anchor=rec["anchor"],path=str(path),extractor=result.get("engine")); self._notify("recording_started","开始录制",f"{rec['anchor']} · {rec['title']}\n保存为 {path.name}")
        try: h.start()
        except Exception as exc:
            self.recorders.pop(t["id"],None); t.update(status="error",last_error=f"无法启动录制线程: {exc}"); self.log.error("启动录制线程失败",task_id=t["id"],error=str(exc))
    def _proc_started(self,h):
        with self.lock:
            t=self.tasks.get(h.tid)
            if t: t["pid"]=h.pid
    def _finished(self,h,rc):
        rec=h.rec; path=Path(rec["path"]); now=time.time()
        try: size=path.stat().st_size if path.is_file() else 0
        except OSError: size=0
        reason=h.reason or ("stream_ended" if rc==0 else "ffmpeg_error"); success=size>40 and (rc==0 or h.reason is not None)
        dur=h.elapsed
        if size>0 and success:
            info=media_info(find_ffmpeg() or "ffmpeg",path) if path.suffix.lower() not in (".m3u8",".mpd") else {}; md=float(info.get("duration") or 0)
            if md>0: dur=md
            elif h.out_time>0: dur=h.out_time
        if not success and path.exists() and size==0:
            try: path.unlink()
            except OSError: pass
        rec.update({"ended_at":now_iso(),"ended_ts":now,"duration_seconds":round(dur,2),"size_bytes":size,"status":"completed" if success else "failed","ffmpeg_exit_code":rc,"reason":reason,"error":"" if success else ("\n".join(h._errs[-8:]) or f"FFmpeg 退出码 {rc}"),"danmaku_count":h.danmaku.count if h.danmaku else 0})
        cfg=self.cfg(); poll=float(cfg["recording"]["poll_interval"]); alert=False; final_fail=False
        with self.lock:
            if self.recorders.get(h.tid) is h: self.recorders.pop(h.tid,None)
            t=self.tasks.get(h.tid)
            if t:
                if t.get("current_recording_id")==rec["id"]: t.update(recording_since=None,current_recording_id=None,current_file=None,recorded_bytes=0,elapsed_seconds=0,speed="",pid=None); t["updated_at"]=now
                if success: t["recordings_count"]=int(t.get("recordings_count") or 0)+1; t["bytes_total"]=int(t.get("bytes_total") or 0)+size
                if reason in ("split_duration","split_size","daily_cut"):
                    t.update(status="live",next_check_at=now,waiting_reason="",retry_count=0)
                elif reason in ("user_pause","user_delete"):
                    if reason=="user_pause": t["status"]="paused"
                elif reason=="user_stop":
                    t.update(status="live",next_check_at=now+max(10,poll),waiting_reason="已手动停止当前片段，下个轮询周期恢复监控")
                elif reason=="disk_low":
                    t.update(status="live",next_check_at=now+60,waiting_reason="磁盘剩余空间不足，录制已自动停止"); alert=True
                elif reason=="schedule_end":
                    t.update(status="live",next_check_at=now+30,waiting_reason="已到录制时段结束边界，已自动收尾")
                elif reason=="shutdown":
                    t.update(status="idle",paused=False)
                elif success:
                    t.update(status="checking",next_check_at=now+max(1,min(5,poll)),retry_count=0,waiting_reason="直播流已结束，正在确认直播状态")
                else:
                    attempts=int(cfg["recording"].get("reconnect_attempts",3)); n=int(t.get("retry_count") or 0)+1
                    if n<=attempts:
                        delay=min(max(poll,5)*(2**min(n-1,3)),180); t.update(retry_count=n,status="retrying",next_check_at=now+delay,waiting_reason=f"录制中断，{int(delay)} 秒后第 {n}/{attempts} 次重连")
                    else:
                        t.update(status="error",last_error=f"连续录制失败：{rec.get('error','')[-300:]}",next_check_at=now+max(60,poll*2),waiting_reason="录制重连次数已用尽，稍后自动重新探测"); final_fail=True
                self.repo.put_task(t)
        if reason=="shutdown" and success: rec["status"]="ready"
        self.repo.put_recording(rec)
        if success:
            self.log.success("录制片段已收尾",recording_id=rec["id"],title=rec["title"],size=fmt_bytes(size),duration=fmt_duration(dur),reason=reason)
            if reason not in ("split_duration","split_size","daily_cut","shutdown","user_delete"): self._notify("recording_finished","录制片段已完成",f"**{rec['anchor']} · {rec['title']}**\n\n时长 {fmt_duration(dur)}，大小 {fmt_bytes(size)}，收尾原因：{reason}")
            if reason!="shutdown": self.post_queue.put(rec["id"])
        else:
            self.log.error("录制失败",recording_id=rec["id"],title=rec["title"],exit_code=rc,error=rec.get("error","")[-300:])
            if final_fail: self._notify("recording_failed","录制连续失败",f"{rec['title']}：重连次数已用尽，请检查网络、画质或 Cookie。\n{rec.get('error','')[-240:]}")
        if alert: self._notify("disk_low","磁盘空间不足，录制已停止",f"剩余空间低于保护阈值，已停止录制 {rec['title']}。清理磁盘后任务会自动恢复。")
    def _post_loop(self):
        while not self._stop.is_set():
            try: rid=self.post_queue.get(timeout=0.4)
            except queue.Empty: continue
            try: self._process_recording(rid)
            except Exception as exc: self.log.error("后期处理异常",recording_id=rid,error=f"{type(exc).__name__}: {exc}")
    def _process_recording(self,rid):
        rec=self.repo.recording(rid); cfg=self.cfg(); e=cfg["encoding"]; d=cfg["danmaku"]
        if not rec or rec.get("status") not in ("completed","ready","processing"): return self._post_upload(rec)
        events=read_events(Path(rec["danmaku_path"])) if rec.get("danmaku_path") and Path(rec["danmaku_path"]).is_file() else []; ass=None
        if events and d.get("burn"):
            try:
                ap=Path(rec["path"]).with_suffix(".ass"); n=write_ass(events,ap,cfg); rec["danmaku_ass"]=str(ap) if n else None
                if n: ass=str(ap); self.log.info("已生成弹幕 ASS 字幕",recording_id=rid,lines=n)
            except Exception as exc: rec["postprocess_error"]=f"ASS 生成失败: {exc}"
        if not e.get("enabled") and not ass:
            rec.update(status="ready",postprocess_error=""); self.repo.put_recording(rec); self.log.success("录像已就绪（保留原始流，不转码）",recording_id=rid,path=rec["path"]); return self._post_upload(rec)
        ffmpeg=find_ffmpeg()
        if not ffmpeg:
            rec.update(status="ready",processed_path=None,postprocess_error="未找到 FFmpeg，已保留原始文件"); self.repo.put_recording(rec); self.log.warn("未找到 FFmpeg，跳过压制并保留原始录像",recording_id=rid); return self._post_upload(rec)
        out=expected_output(rec["path"]); rec.update(status="processing",processed_path=str(out),processed_size=0,postprocess_error=""); self.repo.put_recording(rec); self.log.info("开始视频压制",recording_id=rid,codec=e.get("codec"),resolution=e.get("resolution"),burn=bool(ass)); started=time.monotonic(); temps=[]
        try:
            cmd,temps=build_process_command(ffmpeg,rec["path"],out,cfg,ass_path=ass,work_id=rid)
            proc=subprocess.run(cmd,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=24*3600,creationflags=CREATE_NO_WINDOW)
            ok=proc.returncode==0 and out.is_file() and out.stat().st_size>0
            if not ok:
                rec.update(status="ready",processed_path=None,processed_size=0,postprocess_error="；".join((proc.stderr or "FFmpeg 没有生成输出文件").strip().splitlines()[-4:])[:900]); self.log.warn("压制失败，已保留原始录像",recording_id=rid,error=rec["postprocess_error"][:240])
                if out.exists() and out.stat().st_size==0: out.unlink()
            else:
                rec.update(status="ready",processed_path=str(out),processed_size=out.stat().st_size,postprocess_error="",processing_seconds=round(time.monotonic()-started,2)); self.log.success("视频压制完成",recording_id=rid,output=str(out),size=fmt_bytes(out.stat().st_size),render_seconds=round(time.monotonic()-started,2))
                if cfg["upload"].get("auto_delete_after"): safe_delete_original(rec["path"],rec["processed_path"])
        except Exception as exc:
            rec.update(status="ready",processed_path=None,processed_size=0,postprocess_error=f"{type(exc).__name__}: {exc}"); self.log.warn("压制异常，已保留原始录像",recording_id=rid,error=str(exc)[:240])
        finally:
            for tmp in temps:
                try: tmp.unlink()
                except OSError: pass
        self.repo.put_recording(rec)
        if not self._stop.is_set(): self._post_upload(rec)
    def _post_upload(self,rec):
        if not rec: return
        if self.uploader and self.cfg()["upload"].get("enabled"):
            try: self.uploader.submit_auto(rec)
            except Exception as exc: self.log.warn("加入自动投稿队列失败",recording_id=rec.get("id"),error=str(exc)[:180])
        if self.cloud and self.cfg().get("cloud",{}).get("enabled"):
            try: self.cloud.submit_auto(rec)
            except Exception as exc: self.log.warn("加入百度云自动归档队列失败",recording_id=rec.get("id"),error=str(exc)[:180])
    def process_now(self,rid):
        rec=self.repo.recording(rid)
        if not rec: raise KeyError("录像不存在")
        if rec.get("status") in ("recording","processing"): raise ValueError("录制或压制尚未结束")
        if not Path(rec.get("path") or "").is_file(): raise ValueError("原始录像文件不存在")
        if not find_ffmpeg(): raise ValueError("未找到 FFmpeg，无法重新压制")
        self.log.info("已手动提交压制任务",recording_id=rid)
        if rec.get("status") not in ("completed","processing"): rec["status"]="completed"; self.repo.put_recording(rec)
        self.post_queue.put(rid); return {"ok":True,"message":"已提交后台压制队列"}
    def _notify(self,event,title,text):
        if self.notifier:
            try: self.notifier.notify(event,title,text)
            except Exception as exc: self.log.warn("通知发送异常",event=event,error=str(exc)[:180])
    def snapshot(self):
        with self.lock:
            tasks=sorted([self.snapshot_task(t) for t in self.tasks.values()],key=lambda x:x.get("created_at",0),reverse=True); config=self.config_store.snapshot()
        recs=self.repo.recordings(); uploads=self.uploader.snapshot() if self.uploader else []
        stats={"total":len(tasks),"recording":sum(t["status"]=="recording" for t in tasks),"live":sum(bool(t.get("live_status")) and not t.get("paused") for t in tasks),"offline":sum(t["status"]=="offline" for t in tasks),"error":sum(t["status"] in ("error","retrying") for t in tasks),"paused":sum(t["status"]=="paused" for t in tasks),"total_bytes":sum(int(r.get("processed_size") or r.get("size_bytes") or 0) for r in recs if r.get("status")=="ready"),"total_recordings":sum(r.get("status") in ("ready","completed") for r in recs),"uptime_seconds":int(now_ts()-self.started_ts),"engine_running":bool(self._thread and self._thread.is_alive())}
        try:
            sp=Path(config["recording"]["save_path"]); sp.mkdir(parents=True,exist_ok=True); du=shutil.disk_usage(sp); stats["disk_free_bytes"]=du.free; stats["disk_total_bytes"]=du.total
        except OSError: stats["disk_free_bytes"]=0; stats["disk_total_bytes"]=0
        stats["disk_free_human"]=fmt_bytes(stats["disk_free_bytes"]); stats["total_human"]=fmt_bytes(stats["total_bytes"])
        return {"ok":True,"tasks":tasks,"stats":stats,"recordings":recs[:300],"uploads":uploads[:100],"config":config}
    def shutdown(self):
        self._stop.set(); self._wake.set()
        with self.lock: handles=list(self.recorders.values())
        for h in handles: h.request_stop("shutdown")
        for h in handles: h.thread.join(timeout=10)
        if self._pool: self._pool.shutdown(wait=False,cancel_futures=True)
        self.log.info("录制引擎已停止")

