/* ============================================================
   星梦智能助手 · 周公解梦页脚本
   需求：需求文档/PRD-周公解梦.md
   接口：开发文档/API设计.md 4.1 / 4.3 / 4.4
   ============================================================ */
(function () {
  "use strict";

  /* ---------------- 配置 ---------------- */

  var API_BASE = (function () {
    if (location.protocol === "file:") return "http://127.0.0.1:8000/api/v1";
    var devPorts = ["5173", "5500", "8080", "3000"];
    if (devPorts.indexOf(location.port) !== -1) return "http://127.0.0.1:8000/api/v1";
    return "/api/v1";
  })();

  var LOGIN_PAGE = "login.html";
  var REQUEST_TIMEOUT = 8000;
  var DISPLAY_RATE = 100;        // 前端展示速率：100 字/秒
  var TICK_MS = 50;
  var DREAM_MIN = 10;
  var DREAM_MAX = 500;

  /* ---------------- 工具 ---------------- */

  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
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

  function fetchJSON(path, options) {
    var ctrl = new AbortController();
    var timer = setTimeout(function () { ctrl.abort(); }, REQUEST_TIMEOUT);
    var opts = Object.assign({ credentials: "include", signal: ctrl.signal }, options || {});
    return fetch(API_BASE + path, opts).then(function (res) {
      return res.json().catch(function () { return null; });
    }).then(function (json) {
      clearTimeout(timer);
      if (!json || typeof json.code === "undefined") throw new Error("服务返回异常");
      return json;
    }).catch(function (err) {
      clearTimeout(timer);
      throw err;
    });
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

  /* ---------------- 元素引用 ---------------- */

  var form = qs("#dreamForm");
  var resultBody = qs("#dreamResult");
  var statusEl = qs("#dreamStatus");
  var submitBtn = qs("#dreamSubmit");
  var logoutBtn = qs("#logoutBtn");

  var dreamEl = qs("#dream");
  var counterEl = qs("#dreamCounter");
  var timeEl = qs("#dreamTime");
  var timeOtherEl = qs("#dreamTimeOther");
  var adultEl = qs("#adultConfirmed");

  var stateGroups = {
    recentState: { root: qs('[data-chips="recentState"]'), input: qs("#recentStateOther") },
    focus: { root: qs('[data-chips="focus"]'), input: qs("#focusOther") }
  };

  /* ---------------- 登录守卫 ---------------- */

  function checkSession() {
    fetchJSON("/auth/me", { method: "GET" }).then(function (json) {
      if (json.code === 0) { document.body.classList.remove("is-checking"); return; }
      location.replace(LOGIN_PAGE);
    }).catch(function () {
      location.replace(LOGIN_PAGE);
    });
  }

  /* ---------------- 退出登录 ---------------- */

  var logoutPending = false;

  function doLogout() {
    if (logoutPending) return;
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
        toast("已退出登录");
        setTimeout(function () { location.replace(LOGIN_PAGE); }, 700);
        return;
      }
      restoreLogout();
      toast(json.message || "退出失败，请稍后重试");
    }).catch(function () {
      restoreLogout();
      toast("网络异常，退出失败，请稍后重试");
    });
  }

  function restoreLogout() {
    logoutPending = false;
    logoutBtn.disabled = false;
    logoutBtn.textContent = "退出登录";
  }

  if (logoutBtn) logoutBtn.addEventListener("click", doLogout);

  /* ---------------- 梦境内容：字数计数 ---------------- */

  function refreshCounter() {
    var n = charLen(dreamEl.value);
    counterEl.textContent = n + " / " + DREAM_MAX;
    counterEl.classList.toggle("is-bad", n < DREAM_MIN || n > DREAM_MAX);
  }

  dreamEl.addEventListener("input", refreshCounter);
  refreshCounter();

  /* ---------------- 做梦时间：其他联动 ---------------- */

  timeEl.addEventListener("change", function () {
    var isOther = this.value === "other";
    var wrap = timeOtherEl.closest(".field");
    timeOtherEl.disabled = !isOther;
    if (wrap) wrap.hidden = !isOther;   // 未选「其他」时不展示具体时间输入框
    if (!isOther) {
      timeOtherEl.value = "";
      clearFieldError("dreamTimeOther");
    } else {
      timeOtherEl.focus();
    }
  });

  /* ---------------- 多选标签 ---------------- */

  function initChips(group) {
    var root = group.root;
    var otherInput = group.input;
    var max = Number(root.dataset.max) || 2;
    var maxMsg = root.dataset.maxMsg || "";

    root.addEventListener("click", function (e) {
      var chip = e.target.closest(".chip");
      if (!chip || !root.contains(chip)) return;

      if (chip.hasAttribute("data-other")) {
        var on = !chip.classList.contains("on");
        chip.classList.toggle("on", on);
        otherInput.hidden = !on;
        if (on) otherInput.focus();
        else otherInput.value = "";
      } else {
        if (!chip.classList.contains("on")) {
          var count = qsa(".chip.on:not([data-other])", root).length;
          if (count >= max) {
            // 勾选第 3 个时提示并阻止勾选
            toast(maxMsg);
            return;
          }
        }
        chip.classList.toggle("on");
      }

      var field = root.closest(".field");
      if (field) {
        field.classList.remove("invalid");
        var err = field.querySelector(".err");
        if (err) err.textContent = "";
      }
    });
  }

  initChips(stateGroups.recentState);
  initChips(stateGroups.focus);

  function readChips(group) {
    return {
      tags: qsa(".chip.on:not([data-other])", group.root).map(function (c) { return c.dataset.value; }),
      otherOn: !!qs(".chip.on[data-other]", group.root),
      other: group.input.value.trim()
    };
  }

  /* ---------------- 字段错误 ---------------- */

  function setFieldError(field, msg) {
    var wrap = qs('[data-field="' + field + '"]', form);
    if (!wrap) return;
    wrap.classList.toggle("invalid", !!msg);
    var err = qs('[data-err="' + field + '"]', wrap);
    if (err) err.textContent = msg || "";
  }

  function clearFieldError(field) { setFieldError(field, ""); }

  function clearAllErrors() {
    qsa(".field.invalid", form).forEach(function (f) { f.classList.remove("invalid"); });
    qsa(".err", form).forEach(function (e) { e.textContent = ""; });
  }

  function focusField(field) {
    var wrap = qs('[data-field="' + field + '"]', form);
    if (!wrap) return;
    var target = wrap.querySelector("input, select, textarea, .chip");
    if (target) target.focus({ preventScroll: true });
    wrap.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  /* ---------------- 校验 ---------------- */

  function validate() {
    clearAllErrors();

    var dream = dreamEl.value.trim();
    var dreamTime = timeEl.value;
    var timeOther = timeOtherEl.value.trim();
    var gender = qs("#dreamGender").value;
    var ageRange = qs("#dreamAge").value;
    var occupation = qs("#occupation").value.trim();
    var states = readChips(stateGroups.recentState);
    var concerns = readChips(stateGroups.focus);
    var adult = adultEl.checked;
    var first = null;

    function bad(field, msg) {
      setFieldError(field, msg);
      if (!first) first = field;
    }

    // 梦境内容
    var dreamLen = charLen(dream);
    if (!dream) bad("dream", "请描述你的梦境");
    else if (dreamLen < DREAM_MIN) bad("dream", "梦境内容至少 " + DREAM_MIN + " 个字符");
    else if (dreamLen > DREAM_MAX) bad("dream", "梦境内容不能超过 " + DREAM_MAX + " 个字符");

    // 做梦时间
    if (!dreamTime) {
      bad("dreamTime", "请选择做梦时间");
    } else if (dreamTime === "other") {
      if (!timeOther) bad("dreamTime", "请填写具体时间");
      else if (charLen(timeOther) > 10) bad("dreamTime", "时间描述不能超过 10 个字符");
    }

    if (!gender) bad("gender", "请选择性别");
    if (!ageRange) bad("ageRange", "请选择年龄段");

    // 职业
    if (!occupation) bad("occupation", "请输入职业");
    else if (charLen(occupation) > 20) bad("occupation", "职业不能超过 20 个字符");

    // 近期状态
    if (states.otherOn && !states.other) bad("recentState", "请填写状态内容");
    else if (states.otherOn && charLen(states.other) > 20) bad("recentState", "状态内容不能超过 20 个字符");
    else if (!states.tags.length && !states.otherOn) bad("recentState", "请选择近期状态");

    // 解梦关注点
    if (concerns.otherOn && !concerns.other) bad("focus", "请填写关注点内容");
    else if (concerns.otherOn && charLen(concerns.other) > 20) bad("focus", "关注点内容不能超过 20 个字符");
    else if (!concerns.tags.length && !concerns.otherOn) bad("focus", "请至少选择一个关注点");

    // 年龄确认
    if (!adult) bad("adultConfirmed", "请确认已满 18 周岁");

    if (first) {
      focusField(first);
      return null;
    }

    return {
      dream: dream,
      dreamTime: dreamTime,
      dreamTimeOther: dreamTime === "other" ? timeOther : "",
      gender: gender,
      ageRange: ageRange,
      occupation: occupation,
      recentState: states.tags.concat(states.otherOn ? ["other"] : []),
      recentStateOther: states.otherOn ? states.other : "",
      focus: concerns.tags.concat(concerns.otherOn ? ["other"] : []),
      focusOther: concerns.otherOn ? concerns.other : "",
      adultConfirmed: true
    };
  }

  /* ---------------- 状态与结果区 ---------------- */

  var state = {
    generating: false,
    done: false,
    finalized: false,
    cps: [],
    shown: 0,
    timer: null
  };

  function setStatus(text, name) {
    statusEl.dataset.state = name;
    statusEl.replaceChildren();
    statusEl.appendChild(document.createElement("i"));
    statusEl.appendChild(document.createTextNode(text));
  }

  function setBusy(on) {
    submitBtn.disabled = on;
    submitBtn.textContent = on ? "解读中…" : "开始解梦";
  }

  function showEmpty() { resultBody.replaceChildren(ReportView.buildEmpty("dream")); }
  function showWaiting() { resultBody.replaceChildren(ReportView.buildWaiting("AI 正在为你解读梦境…")); }
  function showError(msg) { resultBody.replaceChildren(ReportView.buildError(msg)); }

  /* ---------------- 伪流式展示 ---------------- */

  function nearBottom() {
    return resultBody.scrollHeight - resultBody.scrollTop - resultBody.clientHeight < 160;
  }

  function renderShown(withCaret) {
    var keep = nearBottom();
    resultBody.replaceChildren(ReportView.buildReport(state.cps.slice(0, state.shown).join("")));
    if (withCaret) {
      var caret = document.createElement("span");
      caret.className = "caret";
      resultBody.appendChild(caret);
    }
    if (keep) resultBody.scrollTop = resultBody.scrollHeight;
  }

  function startDisplay() {
    if (state.timer) return;
    state.timer = setInterval(tick, TICK_MS);
    tick();
  }

  function tick() {
    var step = Math.max(1, Math.round(DISPLAY_RATE * TICK_MS / 1000));
    if (state.shown < state.cps.length) {
      state.shown = Math.min(state.cps.length, state.shown + step);
      renderShown(true);
    }
    if (state.shown >= state.cps.length) {
      clearInterval(state.timer);
      state.timer = null;
      if (state.done) finalize();
    }
  }

  function finalize() {
    if (state.finalized) return;
    state.finalized = true;
    if (state.timer) { clearInterval(state.timer); state.timer = null; }
    state.shown = state.cps.length;
    renderShown(false);
    state.generating = false;
    setBusy(false);
    setStatus("已完成", "已完成");
    toast("解梦完成，已保存至历史记录");
  }

  function fail(msg) {
    if (state.finalized) return;
    state.finalized = true;
    if (state.timer) { clearInterval(state.timer); state.timer = null; }
    state.generating = false;
    state.cps = [];
    state.shown = 0;
    state.done = false;
    setBusy(false);
    setStatus("生成失败", "生成失败");
    showError(msg);
    toast(msg);
  }

  /* ---------------- SSE 解析 ---------------- */

  var FIELD_ALIAS = { recentStateOther: "recentState", focusOther: "focus" };

  function applyServerFields(fields) {
    Object.keys(fields || {}).forEach(function (key) {
      setFieldError(FIELD_ALIAS[key] || key, fields[key]);
    });
    var firstKey = Object.keys(fields || {})[0];
    if (firstKey) focusField(FIELD_ALIAS[firstKey] || firstKey);
  }

  function handleBizError(status, json) {
    var code = json ? json.code : 50001;
    var data = (json && json.data) || {};
    var msg = (json && json.message) || "生成失败，请重试";

    if (status === 401 || code === 40101 || code === 40102) {
      location.replace(LOGIN_PAGE);
      return;
    }
    if (code === 40001 && data.fields) {
      state.generating = false;
      setBusy(false);
      setStatus("待生成", "待生成");
      showEmpty();
      applyServerFields(data.fields);
      return;
    }
    // 自伤倾向：优先展示服务端下发的心理求助提示，不进入生成流程
    if (code === 42201 && data.helpText) { fail(data.helpText); return; }
    fail(msg);
  }

  function handleEventBlock(raw) {
    var eventName = "message";
    var dataLines = [];

    raw.split("\n").forEach(function (line) {
      if (!line || line.charAt(0) === ":") return;   // 心跳注释
      var pos = line.indexOf(":");
      if (pos === -1) return;
      var key = line.slice(0, pos);
      var value = line.slice(pos + 1);
      if (value.charAt(0) === " ") value = value.slice(1);
      if (key === "event") eventName = value;
      else if (key === "data") dataLines.push(value);
    });

    if (!dataLines.length) return;

    var data;
    try { data = JSON.parse(dataLines.join("\n")); }
    catch (e) { return; }

    if (eventName === "chunk") {
      if (typeof data.text === "string" && data.text) {
        state.cps = state.cps.concat(Array.from(data.text));
        startDisplay();
      }
    } else if (eventName === "done") {
      state.done = true;
      if (!state.cps.length) finalize();
      else startDisplay();
    } else if (eventName === "error") {
      fail(data.message || "生成失败，请重试");
    }
  }

  function processBuffer(buffer, force) {
    buffer = buffer.replace(/\r\n/g, "\n");
    var idx;
    while ((idx = buffer.indexOf("\n\n")) !== -1) {
      handleEventBlock(buffer.slice(0, idx));
      buffer = buffer.slice(idx + 2);
    }
    if (force && buffer.trim()) {
      handleEventBlock(buffer);
      buffer = "";
    }
    return buffer;
  }

  function consumeStream(body) {
    var reader = body.getReader();
    var decoder = new TextDecoder("utf-8");
    var buffer = "";

    function pump() {
      return reader.read().then(function (result) {
        if (result.done) {
          processBuffer(buffer + decoder.decode(), true);
          if (!state.done) {
            if (state.cps.length) { state.done = true; startDisplay(); }
            else fail("生成失败，请重试");
          }
          return;
        }
        buffer = processBuffer(buffer + decoder.decode(result.value, { stream: true }), false);
        return pump();
      });
    }

    return pump();
  }

  /* ---------------- 提交 ---------------- */

  function submit(payload) {
    state.generating = true;
    state.finalized = false;
    state.done = false;
    state.cps = [];
    state.shown = 0;
    if (state.timer) { clearInterval(state.timer); state.timer = null; }

    setBusy(true);
    setStatus("生成中", "生成中");
    showWaiting();

    fetch(API_BASE + "/analysis/dream", {
      method: "POST",
      headers: { "Content-Type": "application/json", "Accept": "text/event-stream" },
      credentials: "include",
      body: JSON.stringify(payload)
    }).then(function (res) {
      var contentType = res.headers.get("Content-Type") || "";

      // 拦截阶段失败返回 JSON，不建立 SSE 流
      if (contentType.indexOf("text/event-stream") === -1) {
        return res.json().catch(function () { return null; }).then(function (json) {
          handleBizError(res.status, json);
        });
      }

      // 浏览器不支持流式读取时降级为一次性展示
      if (!res.body || !res.body.getReader) {
        return res.text().then(function (raw) {
          processBuffer(raw.replace(/\r\n/g, "\n"), true);
          if (!state.done) {
            if (state.cps.length) { state.done = true; startDisplay(); }
            else fail("生成失败，请重试");
          }
        });
      }

      return consumeStream(res.body);
    }).catch(function () {
      fail("生成失败，请重试");
    });
  }

  /* ---------------- 事件绑定 ---------------- */

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (state.generating) return;

    var payload = validate();
    if (!payload) return;
    submit(payload);
  });

  form.addEventListener("input", function (e) {
    var wrap = e.target.closest(".field");
    if (!wrap) return;
    wrap.classList.remove("invalid");
    var err = wrap.querySelector(".err");
    if (err) err.textContent = "";
  });

  form.addEventListener("change", function (e) {
    var wrap = e.target.closest(".field");
    if (!wrap) return;
    wrap.classList.remove("invalid");
    var err = wrap.querySelector(".err");
    if (err) err.textContent = "";
  });

  /* ---------------- 启动 ---------------- */

  showEmpty();
  checkSession();

})();
