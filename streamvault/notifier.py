"""Asynchronous notification fan-out (DingTalk robot and Telegram Bot API)."""
from __future__ import annotations
import threading
from datetime import datetime
import httpx

class Notifier:
    def __init__(self, log, config_getter):
        self.log = log; self.config_getter = config_getter
    def notify(self, event: str, title: str, text: str, **fields):
        cfg = self.config_getter(); threading.Thread(target=self._deliver, args=(cfg, event, title, text, fields), daemon=True, name="notify").start()
    def _deliver(self, cfg: dict, event: str, title: str, text: str, fields: dict):
        n = cfg.get("notification", {}); proxy = cfg.get("proxy", {}).get("address") if cfg.get("proxy", {}).get("enabled") else None
        detail = f"**{title}**\n\n{text}\n\n- 事件：`{event}`\n- 时间：{datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S')}"
        dt = n.get("dingtalk", {})
        if dt.get("enabled") and dt.get("webhook_url"):
            try:
                with httpx.Client(timeout=10, proxy=proxy) as c:
                    r = c.post(dt["webhook_url"], json={"msgtype": "markdown", "markdown": {"title": title, "text": detail}}); r.raise_for_status(); payload = r.json()
                if payload.get("errcode", 0) != 0: raise RuntimeError(payload.get("errmsg") or "DingTalk error")
                self.log.info("钉钉通知已发送", event=event)
            except Exception as exc: self.log.warn("钉钉通知发送失败", event=event, error=str(exc)[:180])
        tg = n.get("telegram", {})
        if tg.get("enabled") and tg.get("bot_token") and tg.get("chat_id"):
            try:
                url = f"https://api.telegram.org/bot{tg['bot_token']}/sendMessage"
                with httpx.Client(timeout=10, proxy=proxy) as c:
                    r = c.post(url, json={"chat_id": tg["chat_id"], "text": f"{title}\n\n{text}\n\n[{event}] {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S')}"}); r.raise_for_status()
                self.log.info("Telegram 通知已发送", event=event)
            except Exception as exc: self.log.warn("Telegram 通知发送失败", event=event, error=str(exc)[:180])
    def test(self, channel: str = "all"):
        cfg = self.config_getter(); n = cfg.get("notification", {}); checks = []
        if channel in ("all", "dingtalk"): checks.append(("dingtalk", n.get("dingtalk", {}).get("enabled") and bool(n.get("dingtalk", {}).get("webhook_url"))))
        if channel in ("all", "telegram"): checks.append(("telegram", n.get("telegram", {}).get("enabled") and bool(n.get("telegram", {}).get("bot_token"))))
        enabled = [name for name, ok in checks if ok]
        if not enabled: return {"ok": False, "message": "没有已启用的通知渠道，请先填写并开启钉钉或 Telegram"}
        self._deliver(cfg, "test", "StreamVault 通知测试", "这是一条来自 StreamVault 录播工作台的测试消息。", {})
        return {"ok": True, "message": "测试通知已提交：" + "、".join(enabled)}
