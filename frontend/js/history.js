/* ============================================================
   星梦智能助手 · 历史记录页脚本
   需求：需求文档/历史记录查看需求说明.md
   接口：开发文档/API设计.md 5.1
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
  var PAGE_SIZE = 10;              // 固定每页 10 条，服务端不接受其他值
  var SUMMARY_MAX = 30;            // 摘要超过 30 个字符截断
  var DETAIL_PAGE = "history-detail.html";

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

  var tabsEl = qs("#historyTabs");
  var listEl = qs("#historyList");
  var stateEl = qs("#historyState");
  var scrollEl = qs("#historyScroll");
  var pagerEl = qs("#historyPager");
  var pageInfoEl = qs("#pageInfo");
  var prevBtn = qs("#prevPage");
  var nextBtn = qs("#nextPage");
  var clearBtn = qs("#clearHistory");
  var logoutBtn = qs("#logoutBtn");

  // 清空只作用于当前 Tab
  var CLEAR_LABEL = { all: "全部", constellation: "星座分析", dream: "周公解梦" };

  var view = {
    type: "all",
    page: 1,
    total: 0,
    count: 0,
    loading: false,
    seq: 0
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

  /* ---------------- 渲染 ---------------- */

  function truncate(text, max) {
    var chars = Array.from(String(text || ""));
    if (chars.length <= max) return chars.join("");
    return chars.slice(0, max).join("") + "…";
  }

  function buildState(kind, message) {
    var box = document.createElement("div");
    box.className = "list-state";

    var glyph = document.createElement("div");
    glyph.className = "state-glyph";
    glyph.textContent = kind === "error" ? "!" : "·  ·  ·";
    box.appendChild(glyph);

    var text = document.createElement("p");
    text.textContent = message;
    box.appendChild(text);

    if (kind === "empty-all") {
      // 全部为空时提供「去分析」入口
      var go = document.createElement("a");
      go.className = "primary";
      go.href = "constellation.html";
      go.textContent = "去分析";
      box.appendChild(go);
    } else if (kind === "error") {
      var retry = document.createElement("button");
      retry.type = "button";
      retry.className = "state-btn";
      retry.textContent = "重新加载";
      retry.addEventListener("click", function () { load(); });
      box.appendChild(retry);
    }

    return box;
  }

  function updateClearBtn(total) {
    clearBtn.hidden = total <= 0;
    clearBtn.disabled = view.loading;
    clearBtn.textContent = "清空" + (CLEAR_LABEL[view.type] || "全部");
  }

  function showState(kind, message) {
    listEl.replaceChildren();
    stateEl.hidden = false;
    stateEl.replaceChildren(buildState(kind, message));
    pagerEl.hidden = true;
    view.count = 0;
    if (kind === "error") updateClearBtn(0);
  }

  function buildRow(item) {
    var li = document.createElement("li");
    li.className = "record";
    li.dataset.id = String(item.id);
    li.tabIndex = 0;
    li.setAttribute("role", "button");

    var tag = document.createElement("span");
    tag.className = "record__tag record__tag--" + (item.type === "dream" ? "dream" : "constellation");
    tag.textContent = item.typeLabel || (item.type === "dream" ? "周公解梦" : "星座分析");
    li.appendChild(tag);

    var summary = document.createElement("p");
    summary.className = "record__summary";
    summary.textContent = truncate(item.summary, SUMMARY_MAX);
    summary.title = item.summary || "";
    li.appendChild(summary);

    var time = document.createElement("time");
    time.className = "record__time";
    time.textContent = item.createdAt || "";
    li.appendChild(time);

    var del = document.createElement("button");
    del.type = "button";
    del.className = "record__del";
    del.dataset.delId = String(item.id);
    del.textContent = "删除";
    del.setAttribute("aria-label", "删除这条记录");
    li.appendChild(del);

    var go = document.createElement("span");
    go.className = "record__go";
    go.setAttribute("aria-hidden", "true");
    go.textContent = "→";
    li.appendChild(go);

    return li;
  }

  function renderList(items, total) {
    listEl.replaceChildren();
    view.count = items.length;
    updateClearBtn(total);

    if (!items.length) {
      stateEl.hidden = false;
      stateEl.replaceChildren(
        buildState(total === 0 && view.type === "all" ? "empty-all" : "empty-tab", "暂无历史记录")
      );
      pagerEl.hidden = true;
      return;
    }

    stateEl.hidden = true;
    items.forEach(function (item) { listEl.appendChild(buildRow(item)); });

    var totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    pageInfoEl.textContent = "第 " + view.page + " / " + totalPages + " 页";
    prevBtn.disabled = view.page <= 1;
    nextBtn.disabled = view.page >= totalPages;
    pagerEl.hidden = totalPages <= 1;

    scrollEl.scrollTop = 0;
  }

  /* ---------------- 数据加载 ---------------- */

  function load() {
    var seq = ++view.seq;
    view.loading = true;
    clearBtn.disabled = true;

    showState("loading", "加载中…");

    var query = "?type=" + encodeURIComponent(view.type) + "&page=" + view.page + "&pageSize=" + PAGE_SIZE;

    fetchJSON("/history" + query, { method: "GET" }).then(function (json) {
      if (seq !== view.seq) return;   // 快速切换 Tab 时丢弃过期响应
      view.loading = false;

      if (json.code === 0) {
        var data = json.data || {};
        view.total = Number(data.total) || 0;
        if (data.page) view.page = Number(data.page) || view.page;
        renderList(data.items || [], view.total);
        return;
      }

      if (json.code === 40101 || json.code === 40102) { location.replace(LOGIN_PAGE); return; }
      showState("error", json.message || "加载失败，请稍后重试");
    }).catch(function () {
      if (seq !== view.seq) return;
      view.loading = false;
      showState("error", "网络异常，请稍后重试");
    });
  }

  /* ---------------- 删除 / 清空 ---------------- */

  function handleAuthFail(json) {
    if (json && (json.code === 40101 || json.code === 40102)) {
      location.replace(LOGIN_PAGE);
      return true;
    }
    return false;
  }

  function deleteRecord(id, btn) {
    if (view.loading) return;
    if (!window.confirm("确定删除这条记录吗？")) return;

    btn.disabled = true;
    fetchJSON("/history/" + encodeURIComponent(id), { method: "DELETE" }).then(function (json) {
      if (json.code === 0) {
        toast("已删除");
        // 当前页只剩这一条且不在第 1 页时，回退一页
        if (view.count <= 1 && view.page > 1) view.page -= 1;
        load();
        return;
      }
      if (handleAuthFail(json)) return;
      btn.disabled = false;
      toast(json.message || "删除失败，请稍后重试");
    }).catch(function () {
      btn.disabled = false;
      toast("网络异常，删除失败，请稍后重试");
    });
  }

  function clearHistory() {
    if (view.loading) return;
    var label = CLEAR_LABEL[view.type] || "全部";
    if (!window.confirm("确定清空" + label + "记录吗？操作不可恢复")) return;

    clearBtn.disabled = true;
    fetchJSON("/history?type=" + encodeURIComponent(view.type), { method: "DELETE" }).then(function (json) {
      if (json.code === 0) {
        view.page = 1;
        load();
        toast("已清空" + label + "记录");
        return;
      }
      if (handleAuthFail(json)) return;
      clearBtn.disabled = false;
      toast(json.message || "清空失败，请稍后重试");
    }).catch(function () {
      clearBtn.disabled = false;
      toast("网络异常，清空失败，请稍后重试");
    });
  }

  if (clearBtn) clearBtn.addEventListener("click", clearHistory);

  /* ---------------- 事件绑定 ---------------- */

  tabsEl.addEventListener("click", function (e) {
    var tab = e.target.closest("button.tab");
    if (!tab || !tabsEl.contains(tab) || view.loading) return;

    var type = tab.dataset.type;
    if (type === view.type) return;

    qsa(".tab", tabsEl).forEach(function (t) {
      var on = t === tab;
      t.classList.toggle("is-active", on);
      t.setAttribute("aria-selected", on ? "true" : "false");
    });

    view.type = type;
    view.page = 1;      // 切换 Tab 后回到第 1 页
    load();
  });

  listEl.addEventListener("click", function (e) {
    var del = e.target.closest(".record__del");
    if (del) {
      e.stopPropagation();
      deleteRecord(del.dataset.delId, del);
      return;
    }
    var row = e.target.closest(".record");
    if (row) openDetail(row.dataset.id);
  });

  listEl.addEventListener("keydown", function (e) {
    if (e.key !== "Enter" && e.key !== " ") return;
    if (e.target.closest(".record__del")) return;   // 按钮自身回车交给 click
    var row = e.target.closest(".record");
    if (!row) return;
    e.preventDefault();
    openDetail(row.dataset.id);
  });

  function openDetail(id) {
    // TODO 历史详情页（P4）尚未开发，页面就位后改为：
    // location.href = DETAIL_PAGE + "?id=" + encodeURIComponent(id);
    toast("历史详情页尚未开发");
    void id;
    void DETAIL_PAGE;
  }

  prevBtn.addEventListener("click", function () {
    if (view.loading || view.page <= 1) return;
    view.page -= 1;
    load();
  });

  nextBtn.addEventListener("click", function () {
    if (view.loading) return;
    view.page += 1;
    load();
  });

  /* ---------------- 启动 ---------------- */

  checkSession();
  load();

})();
