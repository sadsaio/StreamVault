/* StreamVault · OpenList cloud archive panel. Native DOM only; the server keeps credentials and tokens. */
(() => {
  "use strict";
  const root = document.getElementById("view-cloud");
  if (!root) return;
  const S = window.STATE || {};
  const $ = (sel, el = root) => el.querySelector(sel);
  const h = (value) => String(value == null ? "" : value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const ICONS = {
    cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9" />',
    folder: '<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z" />',
    file: '<path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z" /><path d="M14 2v5a1 1 0 0 0 1 1h5" /><path d="M10 9H8" /><path d="M16 13H8" /><path d="M16 17H8" />',
    film: '<rect width="18" height="18" x="3" y="3" rx="2" /><path d="M7 3v18" /><path d="M3 7.5h4" /><path d="M3 12h18" /><path d="M3 16.5h4" /><path d="M17 3v18" /><path d="M17 7.5h4" /><path d="M17 16.5h4" />',
    ass: '<rect width="18" height="14" x="3" y="5" rx="2" ry="2" /><path d="M7 15h4m4 0h2M7 11h2m4 0h4" />',
    refresh: '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8" /><path d="M21 3v5h-5" /><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16" /><path d="M8 16H3v5" />',
    link: '<path d="m11 6 1.5-1.5a5 5 0 0 1 8.415 3.51A5 5 0 0 1 19.5 11.5L18 13" /><path d="m13 18-1.5 1.5a5 5 0 0 1-8.415-3.51A5 5 0 0 1 4.5 12.5L6 11" /><path d="m9 15 6-6" />',
    lock: '<circle cx="12" cy="16" r="1" /><rect x="3" y="10" width="18" height="12" rx="2" /><path d="M7 10V7a5 5 0 0 1 10 0v3" />',
    shield: '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z" /><path d="m9 12 2 2 4-4" />',
    upload: '<path d="M12 3v12" /><path d="m17 8-5-5-5 5" /><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />',
    up: '<path d="m18 15-6-6-6 6" />',
    check: '<path d="M20 6 9 17l-5-5" />',
    eye: '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0" /><circle cx="12" cy="12" r="3" />',
    arrow: '<path d="M5 12h14" /><path d="m12 5 7 7-7 7" />',
    alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" /><path d="M12 9v4" /><path d="M12 17h.01" />',
    server: '<rect width="20" height="8" x="2" y="2" rx="2" ry="2" /><rect width="20" height="8" x="2" y="14" rx="2" ry="2" /><line x1="6" x2="6.01" y1="6" y2="6" /><line x1="6" x2="6.01" y1="18" y2="18" />',
    clock: '<circle cx="12" cy="12" r="10" /><path d="M12 6v6h4" />'
  };
  const svg = (name, cls = "") => `<svg${cls ? ` class="${cls}"` : ""} viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ""}</svg>`;
  function toast(message, kind = "success", ms = 4500) {
    try { if (typeof window.toast === "function") { window.toast(message, kind, ms); return; } } catch (_) {}
    let box = document.getElementById("cloud-local-toasts");
    if (!box) { box = document.createElement("div"); box.id = "cloud-local-toasts"; box.className = "cl-hidden"; document.body.appendChild(box); }
    const line = document.createElement("div"); line.textContent = message; box.appendChild(line); setTimeout(() => line.remove(), ms);
  }
  const C = { active: false, initialized: false, status: null, uploads: [], uploadsError: "", listing: null, mode: "", statusBusy: false, uploadsBusy: false, browseBusy: false, error: "", formOpen: false, formError: "", connecting: false, saving: false, dirty: false, busy: {}, browseSeq: 0, timer: null, linkBusy: {}, disconnectBusy: false };
  const connectArea = $("#cloudConnectArea");
  const workspace = $("#cloudWorkspace");
  if (!connectArea || !workspace) return;

  workspace.innerHTML = `
    <div id="cloudOverview"></div>
    <div class="cl-grid">
      <section class="panel cl-files" aria-label="云端文件">
        <div class="cl-panel-head"><div class="cl-title-line"><span class="cl-picon">${svg("cloud")}</span><div><h3>云端文件</h3><p>浏览 OpenList 中的文件，或复制文件的临时直链。</p></div></div><button type="button" class="cl-iconbtn" id="cloudBrowseRefresh" data-cact="browseRefresh" title="刷新当前文件夹" aria-label="刷新当前文件夹">${svg("refresh")}</button></div>
        <div class="cl-browserbar"><button type="button" class="cl-up" id="cloudUp" data-cact="browseUp" title="上一级" aria-label="返回上一级">${svg("up")}</button><div class="cl-crumbs" id="cloudCrumbs" aria-label="当前路径"></div><span class="cl-ro cl-hidden" id="cloudRO">只读</span></div>
        <div class="cl-entries" id="cloudEntries" aria-live="polite"></div>
        <div class="cl-browser-foot"><span id="cloudBrowserFoot">等待浏览</span><code id="cloudMountLabel"></code></div>
      </section>
      <form class="panel cl-prefs" id="cloudSettingsForm" autocomplete="off" novalidate>
        <div class="cl-prefs-head"><span class="cl-picon">${svg("server")}</span><div><h3>归档偏好</h3><p>决定录制完成后，文件如何进入云端。</p></div></div>
        <div class="cl-toggles">
          <label class="cl-toggle" for="cloudEnabled"><span><b>自动归档</b><small>新录制完成后自动加入上传队列</small></span><span class="cl-switch"><input type="checkbox" id="cloudEnabled"><i></i></span></label>
          <label class="cl-toggle" for="cloudSub"><span><b>同时上传 ASS 字幕</b><small>保留字幕、字体与屏幕位置</small></span><span class="cl-switch"><input type="checkbox" id="cloudSub"><i></i></span></label>
        </div>
        <div class="cl-field"><label for="cloudRoot">云端保存目录</label><input class="cl-input" id="cloudRoot" type="text" spellcheck="false" autocomplete="off" placeholder="/录播归档"><span class="cl-hint">所有归档都保存在挂载目录内的这个路径下。</span></div>
        <div class="cl-field"><label for="cloudTemplate">文件夹模板</label><input class="cl-input" id="cloudTemplate" type="text" spellcheck="false" autocomplete="off" placeholder="{{platform}}/{{anchor}}/{{date}}/{{filename}}"><span class="cl-hint">可用变量：<code>{{platform}}</code> 平台 · <code>{{anchor}}</code> 主播名 · <code>{{date}}</code> 日期 · <code>{{filename}}</code> 文件名</span></div>
        <div class="cl-prefs-actions"><span class="cl-dirty clean" id="cloudDirty">${svg("check")} 已与运行配置同步</span><button class="btn primary" type="submit" id="cloudSaveSettings">${svg("check")}<span>保存设置</span></button></div>
        <p class="cl-footnote">${svg("lock")} <span>管理员密码由 Windows DPAPI 加密保存，仅当前 Windows 用户可解密。网页只保存连接地址，不保存密码或令牌。</span></p>
      </form>
    </div>
    <div class="section-head cl-queue-head"><div><h2>归档队列</h2><span id="cloudQueueLabel">0 条记录</span></div><button type="button" class="btn ghost small" data-cact="refreshQueue">${svg("refresh")} 刷新队列</button></div>
    <div class="cl-queue" id="cloudQueue" aria-live="polite"></div>`;

  function updateDirty() {
    const el = $("#cloudDirty");
    if (!el) return;
    el.classList.toggle("clean", !C.dirty);
    el.innerHTML = C.dirty ? `${svg("alert")} 有未保存的修改` : `${svg("check")} 已与运行配置同步`;
  }
  function syncPrefs(force = false) {
    if (!C.status) return;
    if (C.dirty && !force) return;
    const st = C.status;
    const values = { "#cloudEnabled": !!st.enabled, "#cloudSub": !!st.upload_ass, "#cloudRoot": st.remote_root || "", "#cloudTemplate": st.path_template || "" };
    Object.keys(values).forEach(id => { const el = $(id); if (!el) return; if (el.type === "checkbox") el.checked = values[id]; else el.value = values[id]; });
    C.dirty = false;
    updateDirty();
  }
  function renderStatusError() {
    C.mode = "error";
    workspace.classList.add("cl-hidden");
    connectArea.classList.remove("cl-hidden");
    connectArea.innerHTML = `<div class="panel cl-loaderror"><div class="cl-browsererror">${svg("alert")}<h4>暂时读不到云归档状态</h4><p>${h(C.error || "后台服务尚未就绪，请稍后再试。")}</p><button type="button" class="btn ghost small" data-cact="retryStatus">${svg("refresh")} 重新读取</button></div></div>`;
  }
  async function refreshStatus(force = false) {
    if (C.statusBusy) return;
    C.statusBusy = true;
    try {
      const j = await api("/api/cloud/status" + (force ? "?refresh=1" : ""));
      C.status = j.cloud;
      C.error = "";
      if (C.status && C.status.configured && C.status.connected) { if (!C.dirty) syncPrefs(true); }
    } catch (err) {
      C.error = err && err.message ? err.message : String(err);
      if (!C.status) { C.statusBusy = false; renderStatusError(); return; }
      if (force) toast(C.error, "error", 6500);
    } finally { C.statusBusy = false; }
    if (C.status) updateUI();
  }
  function renderConnect(st, error) {
    const saved = !!(st && st.configured);
    const editing = saved && st && st.connected;
    const cfg = (S.config && S.config.cloud) || {};
    const url = st && st.url || cfg.url || "";
    const username = st && st.username || cfg.username || "";
    const storage = st && st.storage_name || cfg.storage_name || "baidu";
    connectArea.classList.remove("cl-hidden");
    connectArea.innerHTML = `
      <section class="cl-welcome">
        <div class="cl-welcome-copy"><span class="cl-eyebrow">STREAMVAULT · CLOUD ARCHIVE</span><span class="cl-orb">${svg("cloud")}</span><h2>让每一场直播，<br><em>都在云端留档。</em></h2><p>连接你的 OpenList，把录制的视频与 ASS 字幕直接归档到百度云。文件从这台电脑直接上传，不绕行第三方服务器。</p>
          <ul class="cl-feature-list"><li>${svg("shield")}<span><b>一次登录，自动续期</b><small>你只管输入账号密码，令牌交给软件管理。</small></span></li><li>${svg("upload")}<span><b>录制完成，自动入队</b><small>可选连同 ASS 字幕一起上传，支持暂停与失败重试。</small></span></li><li>${svg("folder")}<span><b>按平台、主播、日期整理</b><small>在 OpenList 中按你自己的模板归档。</small></span></li></ul>
        </div>
        <form class="cl-connect-form" id="cloudConnectForm" autocomplete="off"><div class="cl-form-head"><div><h3>${editing ? "连接设置" : (saved ? "重新连接 OpenList" : "连接 OpenList")}</h3><p>${editing ? "查看当前实例与存储，或更换连接账号。" : (saved ? "凭据仍安全保存在本机。如果 OpenList 暂时离线，可以直接重试。" : "只需填写一次，剩下的交给 StreamVault。")}</p></div>${saved ? '<span class="cl-saved-pill">本机已保存凭据</span>' : ""}</div>
          <div class="cl-form-grid"><label class="cl-field full"><span>OpenList 地址</span><input class="cl-input" id="cloudUrl" name="cloud-url" type="url" inputmode="url" spellcheck="false" placeholder="http://127.0.0.1:5244" value="${h(url)}" required></label>
            <label class="cl-field"><span>管理员账号</span><input class="cl-input" id="cloudUser" name="cloud-user" type="text" spellcheck="false" autocomplete="off" placeholder="admin" value="${h(username)}" required></label>
            <label class="cl-field"><span>管理员密码</span><span class="cl-input-wrap"><input class="cl-input" id="cloudPass" name="cloud-pass" type="password" autocomplete="off" placeholder="${saved ? "留空则沿用已保存密码" : "只保存在这台电脑上"}"><button type="button" class="cl-eye" data-cact="togglePass" aria-label="显示或隐藏密码" title="显示或隐藏密码">${svg("eye")}</button></span></label>
            <label class="cl-field full"><span>存储名称 <small>OpenList 后台挂载的存储名</small></span><input class="cl-input" id="cloudStorage" name="cloud-storage" type="text" spellcheck="false" autocomplete="off" placeholder="baidu" value="${h(storage)}" required></label></div>
          <p class="cl-form-note">${svg("lock")} 密码使用 Windows DPAPI 加密，仅当前 Windows 用户可解密；不会写入日志，也不会发送到非 OpenList 的地址。</p><div class="cl-form-error${error ? "" : " cl-hidden"}" id="cloudConnectError" role="alert">${h(error || "")}</div>
          <div class="cl-form-actions"><button type="submit" class="btn primary" id="cloudConnectBtn" data-label="${editing ? "保存并重新连接" : (saved ? "重新连接" : "连接并开始使用")}">${svg("link")}<span>${editing ? "保存并重新连接" : (saved ? "重新连接" : "连接并开始使用")}</span></button>${editing ? '<button type="button" class="btn ghost cl-cancel" data-cact="cancelConnect">返回云归档</button>' : ""}</div>
          <p class="cl-form-sign">${saved ? "凭据已加密保存" : "兼容 OpenList 4.x"} · ${svg("shield")} 令牌由本机后台自动获取与续期</p>
        </form>
      </section>`;
  }
  function updateUI() {
    if (!C.status) return;
    const st = C.status;
    const desired = st.configured && st.connected && !C.formOpen ? "workspace" : "connect";
    if (desired !== C.mode) {
      C.mode = desired;
      connectArea.classList.toggle("cl-hidden", desired === "workspace");
      workspace.classList.toggle("cl-hidden", desired !== "workspace");
      if (desired === "connect") { renderConnect(st, C.formError); }
      else { C.formError = ""; C.formOpen = false; C.dirty = false; syncPrefs(true); if (!C.listing && !C.browseBusy) loadBrowse(""); }
    }
    if (desired === "workspace") { renderOverview(); renderQueue(); }
  }

  function renderOverview() {
    const st = C.status || {};
    const rows = Array.isArray(C.uploads) ? C.uploads : [];
    const uploading = rows.filter(r => r.status === "uploading").length;
    const active = rows.filter(r => r.status === "queued" || r.status === "uploading").length;
    const uploaded = rows.filter(r => r.status === "uploaded");
    const uploadedBytes = uploaded.reduce((sum, r) => sum + Number(r.uploaded_bytes || r.total_bytes || 0), 0);
    const failed = rows.filter(r => r.status === "failed").length;
    const paused = rows.filter(r => r.status === "paused").length;
    const enabled = !!st.enabled;
    const mountOK = st.mount_ok !== false;
    const statusText = !enabled ? "已连接 · 自动归档关闭" : !mountOK ? "已连接 · 挂载待检查" : "OpenList 已连接";
    const storage = st.storage && typeof st.storage === "object" ? st.storage : {};
    const storageBits = [st.storage_name || storage.mount_path || storage.name, storage.driver].filter(Boolean).map(String);
    const storageText = storageBits.length ? storageBits.join(" · ") : "云端存储已就绪";
    const rawVersion = String(st.version || "").trim();
    const shortVersion = (rawVersion.match(/v?\d+\.\d+\.\d+/) || ["OpenList"])[0];
    const version = rawVersion ? `<span class="cl-build" title="${h(rawVersion)}">${h(shortVersion)}</span>` : "";
    const disabled = C.statusBusy ? " disabled" : "";
    $("#cloudOverview").innerHTML = `
      <section class="cl-hero"><div class="cl-hero-main"><span class="cl-hero-icon">${svg("cloud")}</span><div><span class="cl-kicker">OPENLIST · PRIVATE CLOUD</span><h2>${h(st.site_title || "OpenList")}${version}<span class="cl-ver">${svg("shield")} 已授权</span></h2><p class="cl-hero-sub">以 <b>${h(st.username || "管理员")}</b> 身份连接 · 令牌由软件自动续期 · 凭据加密保存在本机</p><div class="cl-hero-chips"><span class="cl-chip ok">${svg("check")} ${h(statusText)}</span><span class="cl-chip">${svg("server")} ${h(storageText)}</span><span class="cl-chip${enabled ? "" : " warn"}">${svg(enabled ? "upload" : "clock")} ${enabled ? "新录像自动归档" : "自动归档已关闭"}</span></div></div></div>
        <div class="cl-hero-actions"><button type="button" class="btn ghost small" data-cact="refreshStatus"${disabled}>${svg("refresh", C.statusBusy ? "cl-spin" : "")} 检测连接</button><button type="button" class="btn ghost small" data-cact="editConnection">${svg("link")} 连接设置</button><button type="button" class="btn ghost small" data-cact="disconnect"${C.disconnectBusy ? " disabled" : ""}>${svg(C.disconnectBusy ? "refresh" : "lock", C.disconnectBusy ? "cl-spin" : "")} 断开</button></div></section>
      ${st.connected && (st.mount_ok === false || st.error) ? `<div class="cl-alert" role="status">${svg("alert")}<span><b>云存储暂时不可用：</b>${h(st.error || st.mount_error || "挂载状态异常")}。可以检查 OpenList 后重新检测，或进入连接设置。</span></div>` : ""}
      <div class="cl-metrics"><div class="cl-metric"><span>待处理队列</span><b>${active}${active ? "<small> 条</small>" : ""}</b><em>${uploading} 个正在上传 · ${Math.max(0, active - uploading)} 个等待中</em></div><div class="cl-metric"><span>已归档</span><b>${uploaded.length}${uploaded.length ? "<small> 条</small>" : ""}</b><em>${uploaded.length ? `累计上传 ${h(fmtBytes(uploadedBytes))}` : "还没有完成的归档"}</em></div><div class="cl-metric"><span>需要关注</span><b>${failed}${failed ? "<small> 条</small>" : ""}</b><em>${paused ? `${paused} 条已暂停，可继续上传` : (failed ? "请查看错误信息后重试" : "上传队列运行正常")}</em></div><div class="cl-metric"><span>自动归档</span><b>${enabled ? "开启" : "关闭"}</b><em>${enabled ? "新录制完成时自动安排上传" : "仍可在录像库手动提交归档"}</em></div></div>`;
  }
  const QUEUE_LABEL = { queued: "排队中", uploading: "正在上传", uploaded: "已归档", failed: "上传失败", paused: "已暂停" };
  async function refreshUploads() {
    if (C.uploadsBusy || !C.active) return;
    C.uploadsBusy = true;
    try {
      const j = await api("/api/cloud/uploads");
      C.uploads = Array.isArray(j.uploads) ? j.uploads : [];
      C.uploadsError = "";
    } catch (err) {
      C.uploadsError = err && err.message ? err.message : String(err);
    } finally { C.uploadsBusy = false; }
    if (C.active && C.mode === "workspace") { renderOverview(); renderQueue(); }
  }
  function queueActions(row) {
    const id = h(row.id);
    const busy = C.busy[row.id] || "";
    const dis = busy ? " disabled" : "";
    const icon = (key) => svg(key === "pause" ? "clock" : key === "remove" ? "alert" : "refresh", busy === key ? "cl-spin" : "");
    const btn = (key, act, label, cls = "ghost") => `<button type="button" class="btn tiny ${cls}" data-cact="queue" data-act="${act}" data-uid="${id}"${dis}>${busy === key ? icon(key) : ""}${busy === key ? "处理中…" : label}</button>`;
    let actions = "";
    if (row.status === "uploading" || row.status === "queued") actions += btn("pause", "pause", "暂停");
    if (row.status === "paused" || row.status === "failed") actions += btn("retry", "retry", row.status === "paused" ? "继续上传" : "重试", "primary");
    if (row.status !== "uploading") actions += btn("remove", "remove", "移除记录");
    return actions;
  }
  function renderQueue() {
    const box = $("#cloudQueue");
    const label = $("#cloudQueueLabel");
    const rows = (Array.isArray(C.uploads) ? C.uploads : []).slice().sort((a, b) => Number(b._created || 0) - Number(a._created || 0));
    if (label) label.textContent = `${rows.length} 条记录`;
    if (!box) return;
    let html = C.uploadsError ? `<div class="cl-alert" role="alert">${svg("alert")}<span>队列刷新失败：${h(C.uploadsError)}</span></div>` : "";
    if (!rows.length) {
      html += `<div class="cl-qempty"><span>${svg("cloud")}</span><div><b>归档队列还是空的</b><p>${C.status && C.status.enabled ? "新录像处理完成后会自动出现在这里；也可以前往“录像库”手动归档已有录像。" : "自动归档已关闭。你仍然可以在“录像库”手动提交录像。"}</p></div></div>`;
    } else {
      html += rows.map(row => {
        const status = Object.prototype.hasOwnProperty.call(QUEUE_LABEL, row.status) ? row.status : "queued";
        const progress = Math.max(0, Math.min(100, Number(row.progress || 0)));
        const total = Number(row.total_bytes || 0);
        const sent = Math.min(total || Number(row.uploaded_bytes || 0), Number(row.uploaded_bytes || 0));
        const remote = row.remote_path ? `<span class="cl-qremote" title="${h(row.remote_path)}">${svg("cloud")} ${h(row.remote_path)}${row.remote_ass_path ? " · 含 ASS 字幕" : ""}</span>` : `<span class="cl-qremote">${svg(row.automatic ? "upload" : "file")} ${row.automatic ? "自动归档" : "手动归档"}${Number(row.attempts || 0) > 0 ? ` · 已尝试 ${Number(row.attempts)} 次` : ""}</span>`;
        const message = row.error ? `<div class="cl-qerror" role="status">${svg("alert")} <span>${h(row.error)}</span></div>` : (row.message ? `<div class="cl-qmsg">${h(row.message)}</div>` : "");
        const showProgress = status === "uploading" || (status === "paused" && progress > 0);
        return `<article class="cl-qitem"><div class="cl-qtop"><div class="cl-qtitle">${svg(status === "uploaded" ? "check" : status === "failed" ? "alert" : "film")}<div><b title="${h(row.title || row.filename || "未命名录像")}">${h(row.title || row.filename || "未命名录像")}</b><span>${h([row.platform, row.anchor, row.filename].filter(Boolean).join(" · ") || "尚未生成归档文件")}</span></div></div><span class="badge ${status}">${QUEUE_LABEL[status]}</span></div><div class="cl-qmeta"><code>${h(fmtBytes(total ? sent : 0))} / ${h(fmtBytes(total))}</code><span>${total ? h(total === sent && status === "uploaded" ? "全部已写入云端" : "云端归档进度") : "大小统计中"}</span></div>${showProgress ? `<div class="cl-qprogress" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(progress)}"><span class="progress"><i style="width:${progress}%"></i></span><span>${Math.round(progress)}%</span></div>` : ""}${message}<div class="cl-qbottom">${remote}<div class="cl-qactions">${queueActions(row)}</div></div></article>`;
      }).join("");
    }
    box.innerHTML = html;
  }

  function modifiedLabel(value) {
    const text = String(value || "").replace("T", " ").replace(/\.\d+.*$/, "").replace(/(Z|[+-]\d\d:?\d\d)$/, "");
    return text ? text.slice(0, 16) : "";
  }
  function loadingRows() { return `<div class="cl-loading">${svg("refresh", "cl-spin")} 正在读取云端目录…</div><div class="cl-skeleton"><div class="cl-skel-line w75"></div><div class="cl-skel-line w40"></div><div class="cl-skel-line tall"></div></div>`; }
  function renderBrowser() {
    const entries = $("#cloudEntries"), crumbs = $("#cloudCrumbs"), up = $("#cloudUp"), ro = $("#cloudRO"), foot = $("#cloudBrowserFoot"), mountLabel = $("#cloudMountLabel"), refresh = $("#cloudBrowseRefresh");
    const listing = C.listing;
    if (refresh) refresh.classList.toggle("cl-spin", C.browseBusy);
    if (refresh) refresh.disabled = C.browseBusy;
    if (up) up.disabled = !listing || !listing.parent || C.browseBusy;
    const parts = listing ? String(listing.path || "").split("/").filter(Boolean) : [];
    let pathSoFar = "";
    if (crumbs) crumbs.innerHTML = listing ? (parts.length ? parts.map((part, i) => { pathSoFar += "/" + part; return `<button type="button" class="cl-crumb${i === parts.length - 1 ? " current" : ""}" data-cact="openCrumb" data-path="${h(pathSoFar)}"${C.browseBusy ? " disabled" : ""}>${h(i === 0 && C.status && C.status.storage_name === part ? part : part)}</button>`; }).join(`<span class="cl-sep">/</span>`) : `<button type="button" class="cl-crumb current" disabled>/</button>`) : `<span class="cl-crumb current">正在定位…</span>`;
    if (ro) ro.classList.toggle("cl-hidden", !(listing && listing.read_only));
    if (mountLabel) mountLabel.textContent = listing && listing.mount ? `OpenList · ${listing.mount}` : "";
    if (!entries) return;
    if (!listing) {
      if (foot) foot.textContent = C.browseError ? "目录读取失败" : C.browseBusy ? "正在读取…" : "等待浏览";
      entries.innerHTML = C.browseError && !C.browseBusy ? `<div class="cl-browsererror">${svg("alert")}<h4>这个文件夹暂时打不开</h4><p>${h(C.browseError)}</p><button type="button" class="btn ghost small" data-cact="browseRefresh">${svg("refresh")} 再试一次</button></div>` : loadingRows();
      return;
    }
    const items = Array.isArray(listing.entries) ? listing.entries : [];
    if (foot) {
      const dirs = items.filter(item => item.is_dir).length;
      foot.textContent = `${Number(listing.total || items.length)} 项 · ${dirs} 个文件夹 · ${items.length - dirs} 个文件`;
    }
    const alert = C.browseError ? `<div class="cl-alert" role="alert">${svg("alert")}<span>刷新失败：${h(C.browseError)}，当前显示的是上次读取的内容。</span></div>` : "";
    if (!items.length) { entries.innerHTML = `${alert}<div class="cl-browserempty"><span class="cl-orb">${svg("folder")}</span><h4>这个文件夹是空的</h4><p>上传完成的录像会出现在这里。也可以返回上一级，或刷新目录再试一次。</p></div>`; return; }
    entries.innerHTML = alert + items.map(item => {
      const name = String(item.name || "");
      const base = String(listing.path || "").replace(/\/+$/, "");
      const full = base + "/" + name;
      if (item.is_dir) return `<button type="button" class="cl-entry" data-cact="openDir" data-path="${h(full)}"${C.browseBusy ? " disabled" : ""}><span class="cl-ficon dir">${svg("folder")}</span><span class="cl-ename" title="${h(name)}">${h(name)}</span><span class="cl-emeta"><span class="cl-dirhint">文件夹</span><span class="cl-fileaction">打开 ${svg("arrow")}</span></span></button>`;
      const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
      const kind = ext === "ass" ? "ass" : ["mp4", "flv", "ts", "mkv", "mov", "webm", "m4v", "avi"].includes(ext) ? "video" : "";
      const icon = kind === "ass" ? "ass" : kind === "video" ? "film" : "file";
      const when = modifiedLabel(item.modified);
      const busy = !!C.linkBusy[full];
      return `<div class="cl-entry"><span class="cl-ficon${kind ? " " + kind : ""}">${svg(icon)}</span><span class="cl-ename" title="${h(name)}">${h(name)}</span><span class="cl-emeta"><span>${h(fmtBytes(Number(item.size || 0)))}</span>${when ? `<span>${h(when)}</span>` : ""}<button type="button" class="cl-fileaction" data-cact="copyLink" data-path="${h(full)}"${busy ? " disabled" : ""} title="复制云端临时直链">${busy ? `${svg("refresh", "cl-spin")} 正在生成…` : `${svg("link")} 复制直链`}</button></span></div>`;
    }).join("");
  }
  async function loadBrowse(path = "", refresh = false) {
    if (!C.status || !C.status.connected) { C.listing = null; C.browseBusy = false; renderBrowser(); return; }
    const seq = ++C.browseSeq;
    const params = new URLSearchParams();
    if (path) params.set("path", path);
    if (refresh) params.set("refresh", "1");
    if (refresh && C.listing) { C.browseBusy = true; C.browseError = ""; renderBrowser(); }
    else { C.listing = null; C.browseBusy = true; C.browseError = ""; renderBrowser(); }
    try {
      const query = params.toString();
      const j = await api("/api/cloud/browse" + (query ? "?" + query : ""));
      if (seq !== C.browseSeq) return;
      C.listing = j.listing;
      C.browseError = "";
    } catch (err) {
      if (seq !== C.browseSeq) return;
      C.browseError = err && err.message ? err.message : String(err);
    } finally { if (seq === C.browseSeq) C.browseBusy = false; }
    if (seq === C.browseSeq && C.active) renderBrowser();
  }
  async function copyText(text) {
    try { if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; } } catch (_) {}
    const ta = document.createElement("textarea"); ta.value = text; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;left:-9999px;top:0;opacity:0"; document.body.appendChild(ta); ta.select();
    let ok = false; try { ok = document.execCommand("copy"); } catch (_) {} ta.remove(); return ok;
  }
  async function copyCloudLink(path) {
    if (C.linkBusy[path]) return;
    C.linkBusy[path] = true; renderBrowser();
    try {
      const j = await api("/api/cloud/link", { method: "POST", body: { path } });
      const url = j.link && j.link.url;
      if (!url) throw new Error("OpenList 没有返回可用的下载地址");
      if (!(await copyText(url))) throw new Error("浏览器不允许写入剪贴板，请检查剪贴板权限");
      toast(j.link.sign ? "已复制云端直链（带签名，请勿外传）" : "云端直链已复制到剪贴板", "success", 4800);
    } catch (err) { toast("获取直链失败：" + (err && err.message ? err.message : String(err)), "error", 6500); }
    finally { delete C.linkBusy[path]; renderBrowser(); }
  }

  function setConnectError(message) {
    const box = $("#cloudConnectError");
    if (box) { box.textContent = message; box.classList.toggle("cl-hidden", !message); }
  }
  async function connectCloud() {
    if (C.connecting) return;
    const form = $("#cloudConnectForm");
    if (!form) return;
    const url = $("#cloudUrl").value.trim(), username = $("#cloudUser").value.trim(), password = $("#cloudPass").value, storage = $("#cloudStorage").value.trim();
    if (!url || !username || !storage) { setConnectError("请填写 OpenList 地址、管理员账号和存储名称。"); return; }
    if (!/^https?:\/\//i.test(url)) { setConnectError("地址需要以 http:// 或 https:// 开头，例如 http://127.0.0.1:5244。"); return; }
    const saved = !!(C.status && C.status.configured);
    if (!password && !(saved && String(C.status.username || "").toLowerCase() === username.toLowerCase())) { setConnectError("请输入管理员密码。软件不会把密码发送到其他位置。"); return; }
    C.connecting = true; setConnectError("");
    const btn = $("#cloudConnectBtn"), label = btn.dataset.label || "连接并使用";
    btn.disabled = true; btn.innerHTML = `${svg("refresh", "cl-spin")}<span>${saved ? "正在连接 OpenList…" : "正在握手并检测存储…"}</span>`;
    try {
      const j = await api("/api/cloud/connect", { method: "POST", body: { url, username, password, storage_name: storage } });
      C.status = j.cloud; C.error = ""; C.mode = ""; C.formOpen = false; C.formError = ""; C.dirty = false; C.listing = null; C.browseBusy = false; C.browseSeq++; C.lastBrowsePath = ""; C.uploads = []; C.uploadsError = "";
      C.connecting = false; syncPrefs(true); updateUI(); refreshUploads();
      toast(j.message || "OpenList 已连接，令牌将由软件自动续期。", "success", 5000);
      if (typeof window.refreshState === "function") Promise.resolve(window.refreshState(true)).catch(() => {});
    } catch (err) {
      C.connecting = false; C.formError = err && err.message ? err.message : String(err); setConnectError(C.formError);
      btn.disabled = false; btn.innerHTML = `${svg("link")}<span>${h(label)}</span>`;
      toast("连接失败：" + C.formError, "error", 7000);
    }
  }
  async function saveSettings() {
    if (C.saving || !C.status) return;
    const remoteRoot = $("#cloudRoot").value.trim(), template = $("#cloudTemplate").value.trim();
    if (!remoteRoot || remoteRoot.charAt(0) !== "/") { toast("云端保存目录需要是以 / 开头的绝对路径。", "error", 5500); return; }
    if (!template) { toast("请填写归档文件夹模板。", "error", 5500); return; }
    const btn = $("#cloudSaveSettings"); C.saving = true; btn.disabled = true; btn.innerHTML = `${svg("refresh", "cl-spin")}<span>正在保存…</span>`;
    try {
      const patch = { cloud: { enabled: !!$("#cloudEnabled").checked, remote_root: remoteRoot, path_template: template, upload_ass: !!$("#cloudSub").checked, max_retries: Number(C.status.max_retries == null ? 3 : C.status.max_retries) } };
      const j = await api("/api/config", { method: "PUT", body: patch });
      if (j.config && j.config.cloud) Object.assign(C.status, { enabled: !!j.config.cloud.enabled, remote_root: j.config.cloud.remote_root, path_template: j.config.cloud.path_template, upload_ass: !!j.config.cloud.upload_ass, max_retries: j.config.cloud.max_retries });
      C.saving = false; btn.disabled = false; btn.innerHTML = `${svg("check")}<span>保存设置</span>`; C.dirty = false; syncPrefs(true); updateUI();
      toast("归档设置已保存并即时生效。", "success", 4200);
      if (typeof window.refreshState === "function") Promise.resolve(window.refreshState(true)).catch(() => {});
      refreshStatus(false);
    } catch (err) {
      C.saving = false; btn.disabled = false; btn.innerHTML = `${svg("check")}<span>保存设置</span>`;
      toast("保存失败：" + (err && err.message ? err.message : String(err)), "error", 6500);
    }
  }
  async function disconnectCloud() {
    if (C.disconnectBusy) return;
    if (!window.confirm("断开 OpenList 连接并清除本机保存的加密凭据？\n\n已上传的云端文件不会被删除，本地录像和归档队列保留。")) return;
    C.disconnectBusy = true; renderOverview();
    try {
      const j = await api("/api/cloud/disconnect", { method: "POST" });
      C.status = j.cloud; C.error = ""; C.disconnectBusy = false; C.formOpen = false; C.formError = ""; C.formError = ""; C.mode = ""; C.listing = null; C.browseBusy = false; C.browseSeq++; C.lastBrowsePath = "";
      updateUI(); toast("已断开连接并清除本机保存的 OpenList 凭据。", "success", 5200);
      if (typeof window.refreshState === "function") Promise.resolve(window.refreshState(true)).catch(() => {});
    } catch (err) {
      C.disconnectBusy = false; renderOverview(); toast("断开失败：" + (err && err.message ? err.message : String(err)), "error", 6500);
    }
  }
  async function queueAction(uid, act) {
    if (C.busy[uid] || !["pause", "retry", "remove"].includes(act)) return;
    if (act === "remove" && !window.confirm("只从归档队列移除这条记录？\n\n这不会删除云端已上传的文件，也不会删除本地录像。")) return;
    C.busy[uid] = act; renderQueue();
    try {
      const id = encodeURIComponent(uid);
      if (act === "remove") await api(`/api/cloud/uploads/${id}`, { method: "DELETE" });
      else await api(`/api/cloud/uploads/${id}/${act}`, { method: "POST" });
      toast(act === "pause" ? "已请求暂停，正在结束当前分片。" : act === "retry" ? "已重新安排上传，后台会继续处理。" : "已移除这条上传记录。", "success", 4200);
    } catch (err) { toast("队列操作失败：" + (err && err.message ? err.message : String(err)), "error", 6500); }
    finally { delete C.busy[uid]; await refreshUploads(); renderQueue(); }
  }
  root.addEventListener("submit", (event) => {
    if (event.target && event.target.id === "cloudConnectForm") { event.preventDefault(); connectCloud(); }
    else if (event.target && event.target.id === "cloudSettingsForm") { event.preventDefault(); saveSettings(); }
  });
  const settingsForm = $("#cloudSettingsForm");
  if (settingsForm) settingsForm.addEventListener("input", () => { if (C.status) { C.dirty = true; updateDirty(); } });
  root.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-cact]");
    if (!btn || !root.contains(btn) || btn.disabled) return;
    const act = btn.dataset.cact;
    if (act === "togglePass") {
      const input = $("#cloudPass"); if (!input) return; const show = input.type === "password"; input.type = show ? "text" : "password"; btn.setAttribute("aria-label", show ? "隐藏密码" : "显示密码"); btn.title = show ? "隐藏密码" : "显示密码";
    } else if (act === "cancelConnect") { C.formOpen = false; C.formError = ""; updateUI(); }
    else if (act === "editConnection") { C.formOpen = true; C.formError = ""; updateUI(); }
    else if (act === "refreshStatus") { await refreshStatus(true); if (C.status && C.status.connected && C.mode === "workspace") toast(C.status.mount_ok === false ? "已登录 OpenList，但云存储挂载暂不可用。" : "OpenList 连接与云端存储工作正常。", C.status.mount_ok === false ? "error" : "success", 4200); }
    else if (act === "retryStatus") { C.error = ""; refreshStatus(true); }
    else if (act === "disconnect") { await disconnectCloud(); }
    else if (act === "refreshQueue") { await refreshUploads(); if (!C.uploadsError) toast("归档队列已刷新。", "success", 2300); }
    else if (act === "browseRefresh") { await loadBrowse(C.listing ? C.listing.path : (C.lastBrowsePath || ""), true); }
    else if (act === "openDir") { await loadBrowse(btn.dataset.path || "", false); }
    else if (act === "openCrumb") { await loadBrowse(btn.dataset.path || "", false); }
    else if (act === "browseUp") { if (C.listing && C.listing.parent) await loadBrowse(C.listing.parent, false); }
    else if (act === "copyLink") { await copyCloudLink(btn.dataset.path || ""); }
    else if (act === "queue") { await queueAction(btn.dataset.uid || "", btn.dataset.act || ""); }
  });
  function activate(on) {
    on = !!on;
    if (!on) { C.active = false; if (C.timer) { clearInterval(C.timer); C.timer = null; } return; }
    if (C.active) return;
    C.active = true;
    if (!C.initialized) { C.initialized = true; refreshStatus(true); refreshUploads(); }
    else { refreshStatus(false); refreshUploads(); }
    if (!C.timer) C.timer = setInterval(() => { if (!C.active || document.hidden) return; if (!C.formOpen || !C.status || !C.status.connected) refreshStatus(false); refreshUploads(); }, 2400);
  }
  window.StreamCloud = Object.freeze({ activate });
})();
