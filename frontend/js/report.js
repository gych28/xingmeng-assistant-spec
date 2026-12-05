/* ============================================================
   星梦智能助手 · 报告渲染公共模块
   使用方：星座分析页、周公解梦页、历史详情页（待建）
   规则：AI 输出一律用 textContent 写入，禁止拼 innerHTML
   ============================================================ */
(function (global) {
  "use strict";

  var GLYPH =
    '<svg class="glyph" viewBox="0 0 120 120" aria-hidden="true">' +
      '<circle cx="60" cy="60" r="52" fill="none" stroke="currentColor" stroke-width="1" opacity=".25"/>' +
      '<circle cx="60" cy="60" r="38" fill="none" stroke="currentColor" stroke-width="1" opacity=".4" stroke-dasharray="2 7"/>' +
      '<path d="M60 18 L63.8 56.2 L102 60 L63.8 63.8 L60 102 L56.2 63.8 L18 60 L56.2 56.2 Z" fill="currentColor" opacity=".75"/>' +
    '</svg>';

  var EMPTY_CONF = {
    constellation: {
      title: "等待你的星象输入",
      text: "填写左侧出生信息后开始分析，报告将按板块逐段呈现。",
      tags: ["星座类型", "性格特点", "近期运势", "幸运色 / 数字", "建议和提醒"]
    },
    dream: {
      title: "等待一段梦境描述",
      text: "写下你记得的梦境，AI 会从情绪与现实处境两个层面重新理解它。",
      tags: ["梦境核心寓意", "不同角度解读", "现实生活建议", "整体评价"]
    }
  };

  function pad2(n) { return String(n).padStart(2, "0"); }

  /* ---------------- 报告正文 ---------------- */

  function buildReport(raw) {
    var frag = document.createDocumentFragment();
    var text = String(raw == null ? "" : raw).replace(/\r/g, "");

    // 解析不出板块标题时整段纯文本展示，不报错、不阻断
    if (!/^##\s/m.test(text)) {
      var plain = document.createElement("div");
      plain.className = "plain-text";
      plain.textContent = text;
      frag.appendChild(plain);
      return frag;
    }

    text.split(/\n(?=##\s)/).filter(function (block) { return block.trim() !== ""; })
      .forEach(function (block, index) {
        var nl = block.indexOf("\n");
        var title, rest;
        if (nl === -1) {
          title = block.replace(/^##\s*/, "");
          rest = "";
        } else {
          title = block.slice(0, nl).replace(/^##\s*/, "");
          rest = block.slice(nl + 1);
        }

        var article = document.createElement("article");
        article.className = "sec";

        var head = document.createElement("div");
        head.className = "sec-head";

        var num = document.createElement("span");
        num.className = "sec-num";
        num.textContent = pad2(index + 1);

        var h4 = document.createElement("h4");
        h4.textContent = title;

        var rule = document.createElement("span");
        rule.className = "sec-rule";

        head.appendChild(num);
        head.appendChild(h4);
        head.appendChild(rule);

        var body = document.createElement("div");
        body.className = "sec-body";
        appendBody(body, rest);

        article.appendChild(head);
        article.appendChild(body);
        frag.appendChild(article);
      });

    return frag;
  }

  function appendBody(container, text) {
    var list = null;

    function flush() {
      if (list) { container.appendChild(list); list = null; }
    }

    text.split("\n").filter(function (line) { return line.trim() !== ""; })
      .forEach(function (line) {
        // 识别 "1." / "1、" 开头的编号条目，转成列表
        var matched = line.match(/^(\d+)[.、]\s*(.+)$/);
        if (matched) {
          if (!list) list = document.createElement("ul");
          var li = document.createElement("li");
          li.textContent = matched[2];
          list.appendChild(li);
        } else {
          flush();
          var p = document.createElement("p");
          p.textContent = line;
          container.appendChild(p);
        }
      });

    flush();
  }

  /* ---------------- 占位状态 ---------------- */

  function buildEmpty(kind) {
    var conf = EMPTY_CONF[kind] || EMPTY_CONF.constellation;

    var box = document.createElement("div");
    box.className = "empty";
    box.innerHTML = GLYPH;

    var h3 = document.createElement("h3");
    h3.textContent = conf.title;

    var p = document.createElement("p");
    p.textContent = conf.text;

    var tags = document.createElement("div");
    tags.className = "empty-tags";
    conf.tags.forEach(function (name) {
      var span = document.createElement("span");
      span.textContent = name;
      tags.appendChild(span);
    });

    box.appendChild(h3);
    box.appendChild(p);
    box.appendChild(tags);
    return box;
  }

  function buildWaiting(text) {
    var box = document.createElement("div");
    box.className = "waiting";

    var ring = document.createElement("div");
    ring.className = "ring";

    var p = document.createElement("p");
    p.textContent = text || "AI 正在生成…";

    var skeleton = document.createElement("div");
    skeleton.className = "skeleton";
    for (var i = 0; i < 4; i++) skeleton.appendChild(document.createElement("span"));

    box.appendChild(ring);
    box.appendChild(p);
    box.appendChild(skeleton);
    return box;
  }

  function buildError(msg) {
    var box = document.createElement("div");
    box.className = "result-error";
    var p = document.createElement("p");
    p.textContent = msg;
    box.appendChild(p);
    return box;
  }

  global.ReportView = {
    buildReport: buildReport,
    buildEmpty: buildEmpty,
    buildWaiting: buildWaiting,
    buildError: buildError
  };

})(window);
