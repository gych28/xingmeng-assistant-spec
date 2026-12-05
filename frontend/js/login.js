/* ============================================================
   星梦智能助手 · 登录 / 注册页脚本
   接口约定见 开发文档/API设计.md 第三节
   校验文案见 需求文档/用户注册需求说明.md、用户登录需求说明.md
   ============================================================ */
(function () {
  "use strict";

  /* ---------------- 配置 ---------------- */

  // 本地联调：前端 5173、后端 8000，需后端开启 CORS 并允许 credentials。
  // 生产由 Nginx 同源托管，自动走 /api/v1。
  var API_BASE = (function () {
    if (location.protocol === "file:") return "http://127.0.0.1:8000/api/v1";
    var devPorts = ["5173", "5500", "8080", "3000"];
    if (devPorts.indexOf(location.port) !== -1) return "http://127.0.0.1:8000/api/v1";
    return "/api/v1";
  })();

  // 登录成功后进入的页面（后续交付）
  var HOME_PAGE = "home.html";

  // 后端业务错误码
  var CODE = {
    PARAM: 40001,
    LOGIN_FAILED: 40103,
    USERNAME_TAKEN: 40901,
    EMAIL_TAKEN: 40902,
    LOCKED: 42301
  };

  /* ---------------- 工具 ---------------- */

  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  // 按 Unicode 码点计数：一个中文、一个标点、一个 emoji 均为 1
  function charLen(text) { return Array.from(String(text)).length; }

  var toastTimer = null;
  function toast(msg) {
    var el = qs("#toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("is-show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove("is-show"); }, 2400);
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
    var box = qs("#brandWheel");
    if (box) box.innerHTML = wheelSVG(760);
  })();

  /* ---------------- 提示条与字段错误 ---------------- */

  function showNotice(el, msg, isError) {
    if (!el) return;
    el.textContent = msg;
    el.classList.toggle("is-error", !!isError);
    el.hidden = false;
  }

  function hideNotice(el) {
    if (!el) return;
    el.hidden = true;
    el.textContent = "";
    el.classList.remove("is-error");
  }

  // 字段错误按表单作用域查找，避免登录页与注册页的 password 字段互相影响
  function setErr(form, field, msg) {
    var wrap = form.querySelector('[data-field="' + field + '"]');
    if (!wrap) return;
    wrap.classList.toggle("invalid", !!msg);
    var err = wrap.querySelector('[data-err="' + field + '"]');
    if (err) err.textContent = msg || "";
  }

  function clearErrs(form) {
    qsa(".field.invalid", form).forEach(function (f) { f.classList.remove("invalid"); });
    qsa(".err", form).forEach(function (e) { e.textContent = ""; });
  }

  function focusField(form, field) {
    var wrap = form.querySelector('[data-field="' + field + '"]');
    if (!wrap) return;
    var input = wrap.querySelector("input");
    if (!input) return;
    input.focus({ preventScroll: true });
    wrap.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  /* ---------------- Tab 切换 ---------------- */

  var loginPanel = qs("#loginPanel");
  var registerPanel = qs("#registerPanel");
  var loginNotice = qs("#loginNotice");
  var registerNotice = qs("#registerNotice");

  function switchTab(name) {
    qsa(".tab").forEach(function (tab) {
      var on = tab.dataset.tab === name;
      tab.classList.toggle("is-on", on);
      tab.setAttribute("aria-selected", String(on));
    });
    qsa(".auth-panel").forEach(function (panel) {
      panel.classList.toggle("is-on", panel.dataset.panel === name);
    });
    clearErrs(loginPanel);
    clearErrs(registerPanel);
    hideNotice(loginNotice);
    hideNotice(registerNotice);
  }

  qsa("[data-tab]").forEach(function (btn) {
    btn.addEventListener("click", function () { switchTab(btn.dataset.tab); });
  });

  qsa("[data-goto-tab]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      e.preventDefault();
      switchTab(link.dataset.gotoTab);
    });
  });

  /* ---------------- 请求封装 ---------------- */

  function request(path, body) {
    return fetch(API_BASE + path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify(body)
    }).then(function (res) {
      return res.json().catch(function () { return null; });
    }).then(function (json) {
      if (!json || typeof json.code === "undefined") {
        throw new Error("服务返回异常，请稍后重试");
      }
      return json;
    }).catch(function (err) {
      // 网络错误（后端未启动、跨域被拒等）统一提示，不把原始错误抛给用户
      if (err && err.message === "服务返回异常，请稍后重试") throw err;
      throw new Error("网络异常，请检查网络或稍后重试");
    });
  }

  // 服务端返回的字段名与 data-field 一致，直接落位
  function applyFields(form, fields) {
    var first = null;
    Object.keys(fields || {}).forEach(function (name) {
      setErr(form, name, fields[name]);
      if (!first) first = name;
    });
    if (first) focusField(form, first);
  }

  function setBusy(btn, on, label) {
    if (!btn) return;
    if (on) {
      btn.dataset.idleLabel = btn.textContent;
      btn.disabled = true;
      btn.textContent = label;
    } else {
      btn.disabled = false;
      btn.textContent = btn.dataset.idleLabel || "确定";
    }
  }

  /* ---------------- 登录 ---------------- */

  var loginBtn = qs("#loginBtn");
  var loginPending = false;

  function validateLogin(form) {
    clearErrs(form);
    hideNotice(loginNotice);

    var account = qs("#loginAccount").value.trim();
    var password = qs("#loginPassword").value; // 密码不去除首尾空格
    var ok = true;

    if (!account) { setErr(form, "account", "请输入用户名或邮箱"); ok = false; }
    if (!password) { setErr(form, "password", "请输入密码"); ok = false; }

    if (!ok) return null;
    return { account: account, password: password };
  }

  function handleLoginError(res, form) {
    var data = res.data || {};

    if (res.code === CODE.PARAM && data.fields) {
      applyFields(form, data.fields);
      return;
    }
    if (res.code === CODE.LOGIN_FAILED) {
      showNotice(loginNotice, res.message || "用户名或密码错误", true);
      qs("#loginPassword").select();
      return;
    }
    if (res.code === CODE.LOCKED) {
      showNotice(loginNotice, res.message || "账号已锁定，请 5 分钟后重试", true);
      return;
    }
    showNotice(loginNotice, res.message || "登录失败，请稍后重试", true);
  }

  if (loginPanel) {
    loginPanel.addEventListener("submit", function (e) {
      e.preventDefault();
      if (loginPending) return;

      var form = e.currentTarget;
      var payload = validateLogin(form);
      if (!payload) return;

      loginPending = true;
      setBusy(loginBtn, true, "登录中…");

      request("/auth/login", payload).then(function (res) {
        if (res.code === 0) {
          showNotice(loginNotice, "登录成功，正在进入…");
          setTimeout(function () { location.href = HOME_PAGE; }, 500);
          return;
        }
        handleLoginError(res, form);
      }).catch(function (err) {
        showNotice(loginNotice, err.message, true);
      }).then(function () {
        loginPending = false;
        setBusy(loginBtn, false, "登 录");
      });
    });
  }

  /* ---------------- 注册 ---------------- */

  var registerBtn = qs("#registerBtn");
  var registerPending = false;

  function validateRegister(form) {
    clearErrs(form);
    hideNotice(registerNotice);

    var username = qs("#regUsername").value.trim();
    var password = qs("#regPassword").value;
    var confirmPassword = qs("#regConfirm").value;
    var email = qs("#regEmail").value.trim();
    var agreed = qs("#regAgree").checked;
    var firstInvalid = null;

    function bad(field, msg) {
      setErr(form, field, msg);
      if (!firstInvalid) firstInvalid = field;
    }

    // 校验顺序：为空 → 格式 →（唯一性由服务端校验）
    if (!username) {
      bad("username", "请输入用户名");
    } else if (!/^[A-Za-z0-9_]{3,20}$/.test(username)) {
      bad("username", "用户名需为 3-20 个字符，仅可包含字母、数字、下划线");
    }

    if (!password) {
      bad("password", "请输入密码");
    } else if (!/^[A-Za-z0-9]{6,20}$/.test(password)) {
      bad("password", "密码需为 6-20 个字符，仅可包含字母和数字");
    } else if (!/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      bad("password", "密码需同时包含字母和数字");
    }

    if (!confirmPassword) {
      bad("confirmPassword", "请再次输入密码");
    } else if (confirmPassword !== password) {
      bad("confirmPassword", "密码不一致，请重新输入");
    }

    if (!email) {
      bad("email", "请输入邮箱");
    } else if (charLen(email) > 254) {
      bad("email", "邮箱长度不能超过 254 个字符");
    } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)) {
      bad("email", "邮箱格式不正确");
    }

    if (!agreed) {
      bad("agreed", "请阅读并同意用户协议与隐私政策");
    }

    if (firstInvalid) {
      focusField(form, firstInvalid);
      return null;
    }

    return {
      username: username,
      password: password,
      confirmPassword: confirmPassword,
      email: email,
      agreed: agreed
    };
  }

  function handleRegisterError(res, form) {
    var data = res.data || {};

    if (res.code === CODE.PARAM && data.fields) {
      applyFields(form, data.fields);
      return;
    }
    if (res.code === CODE.USERNAME_TAKEN) {
      setErr(form, "username", res.message || "用户名已存在");
      focusField(form, "username");
      return;
    }
    if (res.code === CODE.EMAIL_TAKEN) {
      setErr(form, "email", res.message || "邮箱已被注册");
      focusField(form, "email");
      return;
    }
    showNotice(registerNotice, res.message || "注册失败，请稍后重试", true);
  }

  if (registerPanel) {
    registerPanel.addEventListener("submit", function (e) {
      e.preventDefault();
      if (registerPending) return;

      var form = e.currentTarget;
      var payload = validateRegister(form);
      if (!payload) return;

      registerPending = true;
      setBusy(registerBtn, true, "注册中…");

      request("/auth/register", payload).then(function (res) {
        if (res.code === 0) {
          // 注册成功不自动登录：切到登录页并回填用户名
          switchTab("login");
          qs("#loginAccount").value = payload.username;
          showNotice(loginNotice, "注册成功，请登录");
          toast("注册成功，请登录");

          // 清空注册表单中的密码，避免残留在页面上
          form.reset();
          return;
        }
        handleRegisterError(res, form);
      }).catch(function (err) {
        showNotice(registerNotice, err.message, true);
      }).then(function () {
        registerPending = false;
        setBusy(registerBtn, false, "注 册");
      });
    });
  }

  /* ---------------- 交互细节 ---------------- */

  // 输入时清除该字段的错误
  [loginPanel, registerPanel].forEach(function (form) {
    if (!form) return;
    form.addEventListener("input", function (e) {
      var wrap = e.target.closest(".field");
      if (!wrap) return;
      wrap.classList.remove("invalid");
      var err = wrap.querySelector(".err");
      if (err) err.textContent = "";
    });
  });

  // 协议链接：本期无内容页（与原型一致）
  qsa("[data-agreement]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      e.preventDefault();
      toast("协议内容页不在本次设计范围");
    });
  });

})();
