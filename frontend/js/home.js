/* ============================================================
   星梦智能助手 · 主页面脚本
   需求：需求文档/主页面需求说明.md
   接口：开发文档/API设计.md 3.3 退出登录、3.4 当前用户
   ============================================================ */
(function () {
  "use strict";

  /* ---------------- 配置 ---------------- */

  // 本地联调：前端 5173、后端 8000。生产由 Nginx 同源托管，自动走 /api/v1。
  var API_BASE = (function () {
    if (location.protocol === "file:") return "http://127.0.0.1:8000/api/v1";
    var devPorts = ["5173", "5500", "8080", "3000"];
    if (devPorts.indexOf(location.port) !== -1) return "http://127.0.0.1:8000/api/v1";
    return "/api/v1";
  })();

  var LOGIN_PAGE = "login.html";
  var REQUEST_TIMEOUT = 8000;

  /* ---------------- 工具 ---------------- */

  function qs(sel, root) { return (root || document).querySelector(sel); }

  var toastTimer = null;
  function toast(msg) {
    var el = qs("#toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("is-show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove("is-show"); }, 2400);
  }

  // 带回超时的 JSON 请求；任何异常交由调用方处理
  function fetchJSON(path, options) {
    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, REQUEST_TIMEOUT);
    var opts = Object.assign({ credentials: "include", signal: ctrl.signal }, options || {});

    return fetch(API_BASE + path, opts)
      .then(function (res) {
        return res.json().catch(function () { return null; });
      })
      .then(function (json) {
        clearTimeout(timer);
        if (!json || typeof json.code === "undefined") {
          throw new Error("服务返回异常");
        }
        return json;
      })
      .catch(function (err) {
        clearTimeout(timer);
        throw err;
      });
  }

  function reveal() {
    document.body.classList.remove("is-checking");
  }

  function goLogin() {
    location.replace(LOGIN_PAGE);
  }

  /* ---------------- 背景星空 ---------------- */

  (function buildStars() {
    var box = qs("#stars");
    if (!box) return;
    for (var i = 0; i < 120; i++) {
      var s = document.createElement("i");
      var size = Math.random() < 0.86 ? 1 : 2;
      s.style.cssText =
        "left:" + (Math.random() * 100).toFixed(2) + "%;top:" + (Math.random() * 100).toFixed(2) + "%;" +
        "width:" + size + "px;height:" + size + "px;" +
        "--d:" + (2.4 + Math.random() * 4).toFixed(2) + "s;" +
        "animation-delay:" + (Math.random() * 7).toFixed(2) + "s;" +
        "opacity:" + (0.12 + Math.random() * 0.45).toFixed(2);
      box.appendChild(s);
    }
  })();

  /* ---------------- 星图轮盘（装饰） ---------------- */

  function wheelSVG(size) {
    var c = size / 2;
    var ticks = "";
    for (var i = 0; i < 72; i++) {
      var a = (i * 5 - 90) * Math.PI / 180;
      var major = i % 6 === 0;
      var r1 = c * 0.94;
      var r2 = major ? c * 0.90 : c * 0.925;
      ticks += '<line x1="' + (c + r1 * Math.cos(a)).toFixed(1) + '" y1="' + (c + r1 * Math.sin(a)).toFixed(1) +
        '" x2="' + (c + r2 * Math.cos(a)).toFixed(1) + '" y2="' + (c + r2 * Math.sin(a)).toFixed(1) +
        '" stroke="currentColor" stroke-width="' + (major ? 1 : 0.6) + '" opacity="' + (major ? 0.55 : 0.28) + '"/>';
    }
    var nodes = [[-0.34, -0.56], [-0.62, -0.30], [-0.58, 0.10], [-0.30, 0.44], [0.04, 0.20], [0.34, -0.10], [0.56, -0.40], [0.30, 0.48], [0.02, 0.62]];
    var pts = nodes.map(function (p) {
      return (c + p[0] * c).toFixed(1) + "," + (c + p[1] * c).toFixed(1);
    }).join(" ");
    var dots = nodes.map(function (p) {
      return '<circle cx="' + (c + p[0] * c).toFixed(1) + '" cy="' + (c + p[1] * c).toFixed(1) +
        '" r="2.2" fill="currentColor" opacity=".65"/>';
    }).join("");
    return '<svg viewBox="0 0 ' + size + ' ' + size + '" width="100%" height="100%" fill="none">' +
      '<circle cx="' + c + '" cy="' + c + '" r="' + (c * 0.945) + '" stroke="currentColor" stroke-width="1" opacity=".45"/>' +
      '<circle cx="' + c + '" cy="' + c + '" r="' + (c * 0.66) + '" stroke="currentColor" stroke-width="1" opacity=".22" stroke-dasharray="3 9"/>' +
      '<circle cx="' + c + '" cy="' + c + '" r="' + (c * 0.33) + '" stroke="currentColor" stroke-width="1" opacity=".18"/>' +
      ticks +
      '<polyline points="' + pts + '" stroke="currentColor" stroke-width="1" opacity=".5"/>' +
      dots +
      '<circle cx="' + c + '" cy="' + c + '" r="1.6" fill="currentColor" opacity=".8"/>' +
      '</svg>';
  }

  (function mountWheel() {
    var box = qs("#homeWheel");
    if (box) box.innerHTML = wheelSVG(1080);
  })();

  /* ---------------- 登录守卫 ---------------- */

  // 前端守卫只做体验优化，权限判定以后端为准（CLAUDE.md 8.6）
  function checkSession() {
    return fetchJSON("/auth/me", { method: "GET" }).then(function (json) {
      if (json.code === 0) {
        reveal();
        return;
      }
      // 40101 / 40102 等：未登录或凭证过期
      goLogin();
    }).catch(function () {
      // 后端不可用、网络异常、超时：无法确认登录态，按未登录处理
      goLogin();
    });
  }

  /* ---------------- 退出登录 ---------------- */

  var logoutBtn = qs("#logoutBtn");
  var logoutPending = false;

  function doLogout() {
    if (logoutPending) return;
    // 需求：二次确认，取消则停留在主页
    if (!window.confirm("确定要退出登录吗？")) return;

    logoutPending = true;
    logoutBtn.disabled = true;
    logoutBtn.textContent = "退出中…";

    fetchJSON("/auth/logout", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (json) {
      if (json.code === 0) {
        // 会话由服务端删除，前端不保存任何凭证，无需额外清理
        toast("已退出登录");
        setTimeout(function () { location.replace(LOGIN_PAGE); }, 700);
        return;
      }
      restoreLogoutBtn();
      toast(json.message || "退出失败，请稍后重试");
    }).catch(function () {
      // 退出接口失败说明会话可能仍有效，不跳转，避免让用户误以为已退出
      restoreLogoutBtn();
      toast("网络异常，退出失败，请稍后重试");
    });
  }

  function restoreLogoutBtn() {
    logoutPending = false;
    logoutBtn.disabled = false;
    logoutBtn.textContent = "退出登录";
  }

  if (logoutBtn) {
    logoutBtn.addEventListener("click", doLogout);
  }

  /* ---------------- 启动 ---------------- */

  checkSession();

})();
