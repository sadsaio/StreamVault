(() => {
  "use strict";
  const form = document.getElementById("loginForm");
  const username = document.getElementById("username");
  const password = document.getElementById("password");
  const submit = document.getElementById("loginBtn");
  const errorBox = document.getElementById("loginError");
  const toggle = document.getElementById("togglePassword");
  const helpToggle = document.getElementById("helpToggle");
  const helpBody = document.getElementById("helpBody");
  const subtitle = document.getElementById("loginSubtitle");
  if (!form) return;

  function safeNext() {
    const next = new URLSearchParams(location.search).get("next") || "/";
    return next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login") ? next : "/";
  }
  function showError(text) {
    errorBox.textContent = text || "登录失败，请稍后重试";
    errorBox.hidden = false;
  }
  function clearError() { errorBox.hidden = true; errorBox.textContent = ""; }
  function setBusy(busy) {
    submit.disabled = busy;
    submit.classList.toggle("is-busy", busy);
    submit.querySelector("span").textContent = busy ? "正在验证…" : "进入工作台";
  }

  toggle.addEventListener("click", () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    toggle.textContent = show ? "隐藏" : "显示";
    toggle.setAttribute("aria-label", show ? "隐藏密码" : "显示密码");
    toggle.setAttribute("aria-pressed", String(show));
    if (!show) password.focus();
  });
  helpToggle.addEventListener("click", () => {
    const open = helpBody.hidden;
    helpBody.hidden = !open;
    helpToggle.setAttribute("aria-expanded", String(open));
    helpToggle.querySelector("b").textContent = open ? "收起说明" : "查看初始密码说明";
  });
  [username, password].forEach(input => input.addEventListener("input", clearError));
  password.addEventListener("keydown", event => {
    if (event.key === "Enter" && submit.disabled) event.preventDefault();
  });

  form.addEventListener("submit", async event => {
    event.preventDefault();
    clearError();
    const name = username.value.trim();
    const pass = password.value;
    if (!name) { showError("请输入管理员账号"); username.focus(); return; }
    if (!pass) { showError("请输入管理员密码"); password.focus(); return; }
    setBusy(true);
    try {
      const response = await fetch("/api/auth/login", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json", "Accept": "application/json" }, body: JSON.stringify({ username: name, password: pass }) });
      let data = null;
      try { data = await response.json(); } catch (_) { throw new Error("服务响应异常，请稍后重试"); }
      if (!response.ok || !data.ok) {
        if (response.status === 429) throw new Error(data.error || "登录尝试过于频繁，请稍后再试");
        throw new Error(data.error || "用户名或密码错误");
      }
      password.value = "";
      location.replace(safeNext());
    } catch (error) {
      setBusy(false);
      showError(error && error.message ? error.message : "无法连接到 StreamVault，请检查 NAS 地址与容器状态");
      password.select();
    }
  });

  (async () => {
    try {
      const response = await fetch("/api/auth/status", { credentials: "same-origin", headers: { "Accept": "application/json" }, cache: "no-store" });
      const data = await response.json();
      if (!data.required) { location.replace("/"); return; }
      if (data.authenticated) { location.replace(safeNext()); return; }
      if (data.username) {
        username.value = data.username;
        subtitle.textContent = "请输入管理员密码，继续访问你的录制工作台。";
        password.focus();
      } else { username.focus(); }
    } catch (_) {
      subtitle.textContent = "无法确认服务状态，请检查 NAS 地址或稍后重试。";
    }
  })();
})();