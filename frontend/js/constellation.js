/* ============================================================
   星梦智能助手 · 星座分析页脚本
   需求：需求文档/PRD-星座分析.md
   接口：开发文档/API设计.md 4.1 / 4.2 / 4.4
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
  var TICK_MS = 50;              // 每 50ms 推进一次
  var MAX_FOCUS = 3;

  /* ---------------- 工具 ---------------- */

  function qs(sel, root) { return (root || document).querySelector(sel); }
  function qsa(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function charLen(text) { return Array.from(String(text)).length; }
  function pad2(n) { return String(n).padStart(2, "0"); }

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

  var form = qs("#conForm");
  var resultBody = qs("#conResult");
  var statusEl = qs("#conStatus");
  var submitBtn = qs("#conSubmit");
  var logoutBtn = qs("#logoutBtn");
  var chipsGroup = qs('[data-chips="focus"]');
  var focusOther = qs("#focusOther");

  var yearEl = qs("#birthYear");
  var monthEl = qs("#birthMonth");
  var dayEl = qs("#birthDay");
  var hourEl = qs("#birthHour");
  var minuteEl = qs("#birthMinute");
  var unknownEl = qs("#birthTimeUnknown");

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

  /* ---------------- 下拉初始化与联动 ---------------- */

  function fillSelect(el, items, placeholder) {
    var html = '<option value="">' + placeholder + "</option>";
    items.forEach(function (item) {
      html += '<option value="' + item.value + '">' + item.label + "</option>";
    });
    el.innerHTML = html;
  }

  (function initSelects() {
    var years = [];
    for (var y = 2008; y >= 1991; y--) years.push({ value: y, label: y + " 年" });
    fillSelect(yearEl, years, "年");

    var months = [];
    for (var m = 1; m <= 12; m++) months.push({ value: m, label: m + " 月" });
    fillSelect(monthEl, months, "月");

    var hours = [];
    for (var h = 0; h < 24; h++) hours.push({ value: h, label: pad2(h) + " 时" });
    fillSelect(hourEl, hours, "时");

    var minutes = [];
    for (var n = 0; n < 60; n++) minutes.push({ value: n, label: pad2(n) + " 分" });
    fillSelect(minuteEl, minutes, "分");
  })();

  // 日下拉随年月变化，含闰年
  function refreshDays() {
    var y = Number(yearEl.value);
    var m = Number(monthEl.value);
    var max = (y && m) ? new Date(y, m, 0).getDate() : 31;
    var current = dayEl.value;

    var html = '<option value="">日</option>';
    for (var d = 1; d <= max; d++) {
      html += '<option value="' + d + '"' + (String(d) === current ? " selected" : "") + ">" + d + " 日</option>";
    }
    dayEl.innerHTML = html;
  }

  refreshDays();
  yearEl.addEventListener("change", refreshDays);
  monthEl.addEventListener("change", refreshDays);

  unknownEl.addEventListener("change", function () {
    hourEl.disabled = this.checked;
    minuteEl.disabled = this.checked;
    if (this.checked) {
      hourEl.value = "";
      minuteEl.value = "";
      clearFieldError("birthTime");
    }
  });

  /* ---------------- 多选标签 ---------------- */

  chipsGroup.addEventListener("click", function (e) {
    var chip = e.target.closest(".chip");
    if (!chip || !chipsGroup.contains(chip)) return;

    if (chip.hasAttribute("data-other")) {
      var on = !chip.classList.contains("on");
      chip.classList.toggle("on", on);
      focusOther.hidden = !on;
      if (on) focusOther.focus();
      else focusOther.value = "";
    } else {
      if (!chip.classList.contains("on")) {
        var count = qsa(".chip.on:not([data-other])", chipsGroup).length;
        if (count >= MAX_FOCUS) {
          // 勾选第 4 个时提示并阻止勾选
          toast("最多选择 3 个关注点");
          return;
        }
      }
      chip.classList.toggle("on");
    }
    clearFieldError("focus");
  });

  function getFocus() {
    return {
      tags: qsa(".chip.on:not([data-other])", chipsGroup).map(function (c) { return c.dataset.value; }),
      otherOn: !!qs(".chip.on[data-other]", chipsGroup),
      other: focusOther.value.trim()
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

  function clearFieldError(field) {
    setFieldError(field, "");
  }

  function clearAllErrors() {
    qsa(".field.invalid", form).forEach(function (f) { f.classList.remove("invalid"); });
    qsa(".err", form).forEach(function (e) { e.textContent = ""; });
  }

  function focusField(field) {
    var wrap = qs('[data-field="' + field + '"]', form);
    if (!wrap) return;
    var input = wrap.querySelector("input, select, .chip");
    if (input) input.focus({ preventScroll: true });
    wrap.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  /* ---------------- 校验 ---------------- */

  function validate() {
    clearAllErrors();

    var y = yearEl.value, m = monthEl.value, d = dayEl.value;
    var hour = hourEl.value, minute = minuteEl.value;
    var unknown = unknownEl.checked;
    var place = qs("#birthPlace").value.trim();
    var gender = qs("#gender").value;
    var relationship = qs("#relationship").value;
    var occupation = qs("#occupation").value.trim();
    var focus = getFocus();
    var first = null;

    function bad(field, msg) {
      setFieldError(field, msg);
      if (!first) first = field;
    }

    // 出生日期
    if (!y || !m || !d) {
      bad("birthDate", "请选择出生日期");
    } else {
      var date = new Date(Number(y), Number(m) - 1, Number(d));
      var min = new Date(1991, 0, 1);
      var max = new Date(2008, 11, 31);
      if (date < min || date > max) bad("birthDate", "出生日期需在 1991-2008 年之间");
    }

    // 出生时间
    if (!unknown && (hour === "" || minute === "")) {
      bad("birthTime", '请选择出生时间，或勾选"不确定"');
    }

    // 出生地点
    if (!place) bad("birthPlace", "请输入出生地点");
    else if (charLen(place) > 20) bad("birthPlace", "出生地点不能超过 20 个字符");

    if (!gender) bad("gender", "请选择性别");
    if (!relationship) bad("relationship", "请选择情感状态");

    // 职业身份
    if (!occupation) bad("occupation", "请输入职业身份");
    else if (charLen(occupation) > 20) bad("occupation", "职业身份不能超过 20 个字符");

    // 关注点
    if (focus.otherOn && !focus.other) bad("focus", "请填写关注点内容");
    else if (focus.otherOn && charLen(focus.other) > 20) bad("focus", "关注点内容不能超过 20 个字符");
    else if (!focus.tags.length && !focus.otherOn) bad("focus", "请至少选择一个关注点");

    if (first) {
      focusField(first);
      return null;
    }

    return {
      birthDate: y + "-" + pad2(m) + "-" + pad2(d),
      birthTime: unknown ? "" : pad2(hour) + ":" + pad2(minute),
      birthTimeUnknown: unknown,
      birthPlace: place,
      gender: gender,
      relationship: relationship,
      occupation: occupation,
      focus: focus.tags.concat(focus.otherOn ? ["other"] : []),
      focusOther: focus.otherOn ? focus.other : ""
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
    var dot = document.createElement("i");
    statusEl.appendChild(dot);
    statusEl.appendChild(document.createTextNode(text));
  }

  function setBusy(on) {
    submitBtn.disabled = on;
    submitBtn.textContent = on ? "解读中…" : "开始分析";
  }

  function showEmpty() { resultBody.replaceChildren(ReportView.buildEmpty("constellation")); }
  function showWaiting() { resultBody.replaceChildren(ReportView.buildWaiting("AI 正在为你解读星空…")); }
  function showError(msg) { resultBody.replaceChildren(ReportView.buildError(msg)); }

  /* ---------------- 报告渲染（公共模块 js/report.js） ---------------- */

  function buildReport(raw) { return ReportView.buildReport(raw); }

  function nearBottom() {
    return resultBody.scrollHeight - resultBody.scrollTop - resultBody.clientHeight < 160;
  }

  function renderShown(withCaret) {
    var keep = nearBottom();
    resultBody.replaceChildren(buildReport(state.cps.slice(0, state.shown).join("")));
    if (withCaret) {
      var caret = document.createElement("span");
      caret.className = "caret";
      resultBody.appendChild(caret);
    }
    if (keep) resultBody.scrollTop = resultBody.scrollHeight;
  }

  /* ---------------- 伪流式展示 ---------------- */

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
    toast("解读完成，已保存至历史记录");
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

  var FIELD_ALIAS = { focusOther: "focus", birthTimeUnknown: "birthTime" };

  function applyServerFields(fields) {
    Object.keys(fields || {}).forEach(function (key) {
      var field = FIELD_ALIAS[key] || key;
      setFieldError(field, fields[key]);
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
          buffer = processBuffer(buffer + decoder.decode(), true);
          if (!state.done) {
            // 连接结束却没有 done 事件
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

    fetch(API_BASE + "/analysis/constellation", {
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

      // 浏览器不支持流式读取时降级：等待完整结果后一次性展示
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
    if (state.generating) return;      // 生成中不可重复提交

    var payload = validate();
    if (!payload) return;
    submit(payload);
  });

  // 输入时清除对应字段的错误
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
