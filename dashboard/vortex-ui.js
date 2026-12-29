/* vortex-ui.js — Nova Cloud Desktop Top-Nav + Native iOS Mobile App Shell & Brand Scrubber */
(function () {
  "use strict";

  /* ===== 0. Real-Time Brand Text Scrubber ===== */
  var BRAND_RE = /\b(Javis\s+Store|Javis\s+Core|Javis\s+OS|NOVA\s+OS|NOVA\s+Media|Vortex\s+AI\s+Suite|NOVA|Nova|JAVIS|Javis|NOVA)\b/gi;

  function cleanText(s) {
    if (!s || !BRAND_RE.test(s)) return s;
    BRAND_RE.lastIndex = 0;
    return s
      .replace(/\bJavis\s+Store\b/gi, "Kho Tiện Ích")
      .replace(/\bJavis\s+Core\b/gi, "Nova Core")
      .replace(/\b(?:Javis|NOVA)\s+OS\b/gi, "Nova Cloud")
      .replace(/\bVortex\s+AI\s+Suite\b/gi, "Nova Cloud")
      .replace(/\bNOVA\s+Media\b/gi, "Nova Studio")
      .replace(/\b(?:NOVA|Nova|NOVA)\b/gi, "Nova")
      .replace(/\bJAVIS\b/g, "NOVA")
      .replace(/\bJavis\b/gi, "Nova");
  }

  var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, INPUT: 1, CODE: 1, PRE: 1, NOSCRIPT: 1 };

  function scrubSubtree(root) {
    if (!root) return;
    if (root.nodeType === 3) {
      var p = root.parentElement;
      if (p && !SKIP_TAGS[p.tagName] && !p.isContentEditable) {
        var nv = cleanText(root.nodeValue);
        if (nv !== root.nodeValue) root.nodeValue = nv;
      }
      return;
    }
    if (root.nodeType !== 1 || SKIP_TAGS[root.tagName]) return;

    ["title", "placeholder", "aria-label", "data-empty-hint"].forEach(function (attr) {
      if (root.hasAttribute && root.hasAttribute(attr)) {
        var oldVal = root.getAttribute(attr);
        var newVal = cleanText(oldVal);
        if (newVal !== oldVal) root.setAttribute(attr, newVal);
      }
    });

    var walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, null, false);
    var node;
    while ((node = walker.nextNode())) {
      if (node.nodeType === 3) {
        var pe = node.parentElement;
        if (pe && !SKIP_TAGS[pe.tagName] && !pe.isContentEditable) {
          var txt = cleanText(node.nodeValue);
          if (txt !== node.nodeValue) node.nodeValue = txt;
        }
      } else if (node.nodeType === 1 && !SKIP_TAGS[node.tagName]) {
        ["title", "placeholder", "aria-label", "data-empty-hint"].forEach(function (a) {
          if (node.hasAttribute(a)) {
            var ov = node.getAttribute(a);
            var uv = cleanText(ov);
            if (uv !== ov) node.setAttribute(a, uv);
          }
        });
      }
    }
  }

  function getNav() {
    try {
      return window.Alpine && window.Alpine.store ? window.Alpine.store("nav") : null;
    } catch (e) {
      return null;
    }
  }

  function greetingByHour() {
    var h = new Date().getHours();
    if (h >= 5 && h < 12) return "Chào buổi sáng, Sếp Linh";
    if (h >= 12 && h < 18) return "Chào buổi chiều, Sếp Linh";
    return "Chào buổi tối, Sếp Linh";
  }

  /* ===== 1. Desktop Top Navigation Bar + Mega-Grid App Launcher ===== */
  function mountTopNav() {
    var host = document.querySelector(".hud-center-title");
    if (!host || document.getElementById("vxTopTabs")) return;

    var wrap = document.createElement("div");
    wrap.className = "vx-nav-wrap";

    /* Mobile Center Brand Pill (shown on <=860px) */
    var mobBrand = document.createElement("div");
    mobBrand.className = "nv-mob-brand";
    mobBrand.innerHTML =
      '<img src="/brand-logo?v=nv5" alt="Nova" class="nv-mob-logo" />' +
      '<span class="nv-mob-title">Nova <i>CLOUD</i></span>';
    mobBrand.addEventListener("click", function () {
      var nav = getNav();
      if (nav && typeof nav.go === "function") nav.go("chat");
    });
    host.appendChild(mobBrand);

    var bar = document.createElement("div");
    bar.id = "vxTopTabs";
    bar.className = "vx-top-tabs";

    var tabs = [
      { id: "chat", label: "Trò chuyện", match: ["chat"] },
      { id: "chatbots", label: "Chatbot & Hộp thư", match: ["chatbots", "conversations"] },
      { id: "agents", label: "Cộng sự AI", match: ["agents", "teams"] },
      { id: "skills", label: "Kỹ năng", match: ["skills", "workflows", "tools"] },
      { id: "channels", label: "Kết nối", match: ["channels"] },
      { id: "settings", label: "Cài đặt", match: ["settings", "models", "usage"] }
    ];

    tabs.forEach(function (t) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.className = "vx-tab-btn";
      btn.dataset.vxTab = t.id;
      btn.dataset.vxMatch = t.match.join(",");
      btn.textContent = t.label;
      btn.addEventListener("click", function () {
        closeLauncher();
        var nav = getNav();
        if (nav && typeof nav.go === "function") {
          nav.go(t.id);
          syncActiveTab();
        }
      });
      bar.appendChild(btn);
    });

    var moreBtn = document.createElement("button");
    moreBtn.type = "button";
    moreBtn.id = "vxLauncherBtn";
    moreBtn.className = "vx-tab-btn vx-launcher-trigger";
    moreBtn.innerHTML =
      '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="vertical-align:-2px;margin-right:5px">' +
      '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/>' +
      '<rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>' +
      '</svg>Tất cả mục';
    moreBtn.addEventListener("click", function (e) {
      e.stopPropagation();
      toggleLauncher();
    });
    bar.appendChild(moreBtn);

    wrap.appendChild(bar);
    host.appendChild(wrap);

    var pop = document.createElement("div");
    pop.id = "vxLauncherPop";
    pop.className = "vx-launcher-pop";
    pop.hidden = true;
    document.body.appendChild(pop);
  }

  function closeLauncher() {
    var pop = document.getElementById("vxLauncherPop");
    var btn = document.getElementById("vxLauncherBtn");
    if (pop) pop.hidden = true;
    if (btn) btn.classList.remove("open");
  }

  function toggleLauncher() {
    var pop = document.getElementById("vxLauncherPop");
    var btn = document.getElementById("vxLauncherBtn");
    if (!pop) return;
    if (!pop.hidden) {
      closeLauncher();
      return;
    }
    renderLauncherGrid(pop);
    pop.hidden = false;
    if (btn) btn.classList.add("open");
  }

  var NAV_FALLBACK = {
    "nav.group.bo_nao": "Bộ não",
    "nav.group.nang_luc": "Năng lực",
    "nav.group.viec": "Công việc",
    "nav.group.ket_noi": "Kết nối",
    "nav.group.he_thong": "Hệ thống",
    "nav.group.khac": "Khác",
    "page.chat.label": "Trò chuyện",
    "page.home.label": "Tổng quan",
    "page.files.label": "Tệp & Tài liệu",
    "page.learn.label": "Tự học",
    "page.workspace.label": "Không gian làm việc",
    "page.teams.label": "Đội ngũ AI",
    "page.conversations.label": "Hộp thư & Chatbot",
    "page.skills.label": "Kỹ năng",
    "page.plugins.label": "Tiện ích (Plugins)",
    "page.terminal.label": "Terminal",
    "page.tasks.label": "Nhiệm vụ",
    "page.webhooks.label": "Webhooks",
    "page.mcp.label": "Công cụ MCP",
    "page.packs.label": "Kho Tiện Ích",
    "page.channels.label": "Kênh Telegram / Zalo",
    "page.logins.label": "Đăng nhập Web",
    "page.models.label": "Mô hình AI (ChatGPT)",
    "page.settings.label": "Cài đặt",
    "page.share.label": "Chia sẻ",
    "page.account.label": "Tài khoản"
  };

  function resolveNavLabel(raw, idFallback) {
    var s = String(raw || "").trim();
    if (NAV_FALLBACK[s]) return NAV_FALLBACK[s];
    if (/^(nav\.group\.|page\.)/i.test(s) && idFallback) {
      var k = "page." + idFallback + ".label";
      if (NAV_FALLBACK[k]) return NAV_FALLBACK[k];
    }
    return cleanText(s || idFallback || "");
  }

  function renderLauncherGrid(pop) {
    var nav = getNav();
    var groups = (nav && nav.groups) ? nav.groups : [];
    var cur = (nav && nav.active) ? nav.active : "chat";
    pop.innerHTML = "";

    var grid = document.createElement("div");
    grid.className = "vx-launcher-grid";

    groups.forEach(function (g) {
      if (!g.items || !g.items.length) return;
      var col = document.createElement("div");
      col.className = "vx-launcher-col";
      var hd = document.createElement("div");
      hd.className = "vx-launcher-hd";
      hd.textContent = g.solo ? "Chính" : resolveNavLabel(g.label || ("nav.group." + (g.id || "")), g.id);
      col.appendChild(hd);

      g.items.forEach(function (it) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "vx-launcher-item" + (it.id === cur ? " active" : "");
        var cleanLbl = resolveNavLabel(it.label, it.id);
        b.innerHTML =
          '<span class="vx-li-ico">' + (it.icon || "") + '</span>' +
          '<span class="vx-li-lbl">' + cleanLbl + '</span>';
        b.addEventListener("click", function () {
          closeLauncher();
          if (nav && typeof nav.go === "function") {
            nav.go(it.id);
            syncActiveTab();
          }
        });
        col.appendChild(b);
      });
      grid.appendChild(col);
    });

    pop.appendChild(grid);
  }

  /* ===== 2. Native iOS Mobile App Shell (Bottom Tab Bar + Control Center Sheet) ===== */
  function mountMobileAppShell() {
    if (document.getElementById("nvMobileTabBar")) return;

    /* Scrim + Rounded Bottom Sheet */
    var scrim = document.createElement("div");
    scrim.id = "nvMobileScrim";
    scrim.className = "nv-mob-scrim";
    scrim.hidden = true;
    scrim.addEventListener("click", closeMobileSheet);
    document.body.appendChild(scrim);

    var sheet = document.createElement("div");
    sheet.id = "nvMobileSheet";
    sheet.className = "nv-mob-sheet";
    sheet.hidden = true;
    document.body.appendChild(sheet);

    /* 5-Tab Native iOS Bottom Navigation Bar */
    var tabbar = document.createElement("nav");
    tabbar.id = "nvMobileTabBar";
    tabbar.className = "nv-mob-tabbar";
    tabbar.setAttribute("aria-label", "Điều hướng chính");

    var mobTabs = [
      {
        id: "chat",
        label: "Chat",
        match: ["chat"],
        svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>'
      },
      {
        id: "chatbots",
        label: "Bot & Hộp thư",
        match: ["chatbots", "conversations"],
        svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="10" rx="2"/><circle cx="12" cy="5" r="2"/><path d="M12 7v4"/><line x1="8" y1="16" x2="8" y2="16"/><line x1="16" y1="16" x2="16" y2="16"/></svg>'
      },
      {
        id: "agents",
        label: "Cộng sự",
        match: ["agents", "teams"],
        svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l1.9 5.8a2 2 0 0 0 1.3 1.3L21 12l-5.8 1.9a2 2 0 0 0-1.3 1.3L12 21l-1.9-5.8a2 2 0 0 0-1.3-1.3L3 12l5.8-1.9a2 2 0 0 0 1.3-1.3L12 3z"/></svg>'
      },
      {
        id: "skills",
        label: "Kỹ năng",
        match: ["skills", "workflows", "tools"],
        svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/></svg>'
      },
      {
        id: "__menu__",
        label: "Tiện ích",
        match: [],
        svg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></svg>'
      }
    ];

    mobTabs.forEach(function (t) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "nv-mtab";
      b.dataset.nvTab = t.id;
      b.dataset.nvMatch = t.match.join(",");
      b.innerHTML = '<span class="nv-mtab-ico">' + t.svg + '</span><span class="nv-mtab-lbl">' + t.label + '</span>';
      b.addEventListener("click", function (e) {
        e.stopPropagation();
        if (t.id === "__menu__") {
          toggleMobileSheet();
          return;
        }
        closeMobileSheet();
        document.body.classList.remove("nav-open");
        var bd = document.getElementById("navBackdrop");
        if (bd) bd.hidden = true;
        var nav = getNav();
        if (nav && typeof nav.go === "function") {
          nav.go(t.id);
          syncActiveTab();
        }
      });
      tabbar.appendChild(b);
    });

    document.body.appendChild(tabbar);

    /* Intercept #navToggle on mobile: instead of opening legacy left rail, open Chat History (on chat) or Control Sheet! */
    var navToggle = document.getElementById("navToggle");
    if (navToggle) {
      navToggle.addEventListener("click", function (e) {
        if (window.innerWidth <= 860) {
          e.stopImmediatePropagation();
          e.preventDefault();
          document.body.classList.remove("nav-open");
          var bd = document.getElementById("navBackdrop");
          if (bd) bd.hidden = true;
          var nav = getNav();
          var cur = nav && nav.active ? nav.active : "chat";
          var chatPage = document.getElementById("chatPage");
          if (cur === "chat" && chatPage) {
            closeMobileSheet();
            chatPage.classList.toggle("side-open");
          } else {
            toggleMobileSheet();
          }
        }
      }, true);
    }
  }

  function closeMobileSheet() {
    var sheet = document.getElementById("nvMobileSheet");
    var scrim = document.getElementById("nvMobileScrim");
    var menuBtn = document.querySelector('.nv-mtab[data-nv-tab="__menu__"]');
    if (sheet) sheet.hidden = true;
    if (scrim) scrim.hidden = true;
    if (menuBtn) menuBtn.classList.remove("sheet-open");
  }

  function toggleMobileSheet() {
    var sheet = document.getElementById("nvMobileSheet");
    if (!sheet) return;
    if (!sheet.hidden) {
      closeMobileSheet();
      return;
    }
    renderMobileSheet(sheet);
    var scrim = document.getElementById("nvMobileScrim");
    var menuBtn = document.querySelector('.nv-mtab[data-nv-tab="__menu__"]');
    if (scrim) scrim.hidden = false;
    sheet.hidden = false;
    if (menuBtn) menuBtn.classList.add("sheet-open");
  }

  function renderMobileSheet(sheet) {
    var nav = getNav();
    var groups = (nav && nav.groups) ? nav.groups : [];
    var cur = (nav && nav.active) ? nav.active : "chat";
    var isLight = document.documentElement.getAttribute("data-theme") === "light";
    var srcSel = document.getElementById("graphSource");

    var brainOpts = "";
    if (srcSel && srcSel.options) {
      for (var i = 0; i < srcSel.options.length; i++) {
        var o = srcSel.options[i];
        var sel = o.value === srcSel.value ? " selected" : "";
        brainOpts += '<option value="' + o.value.replace(/"/g, "&quot;") + '"' + sel + '>' + cleanText(o.textContent) + '</option>';
      }
    }

    var html =
      '<div class="nv-sheet-handle"></div>' +
      '<div class="nv-sheet-top">' +
        '<div class="nv-sheet-brand">' +
          '<img src="/brand-logo?v=nv5" alt="Nova" />' +
          '<div><strong>Nova Cloud</strong><span>Trung tâm điều khiển nhanh</span></div>' +
        '</div>' +
        '<button type="button" class="nv-sheet-close" id="nvSheetCloseBtn" aria-label="Đóng">✕</button>' +
      '</div>' +
      '<div class="nv-sheet-controls">' +
        (brainOpts ? '<div class="nv-ctrl-box"><label>Bộ não đang dùng</label><select id="nvMobBrainSel">' + brainOpts + '</select></div>' : '') +
        '<div class="nv-ctrl-row">' +
          '<button type="button" class="nv-ctrl-pill" id="nvMobThemeBtn">' +
            (isLight ? '🌙 Chế độ Tối' : '☀️ Chế độ Sáng') +
          '</button>' +
          '<button type="button" class="nv-ctrl-pill" id="nvMobHistBtn">🕘 Lịch sử Chat</button>' +
        '</div>' +
        '<button type="button" class="nv-ctrl-pill" id="nvMobReloadBtn" style="width:100%">🔄 Tải lại giao diện mới nhất</button>' +
      '</div>' +
      '<div class="nv-sheet-sections">';

    groups.forEach(function (g) {
      if (!g.items || !g.items.length) return;
      var gTitle = g.solo ? "Không gian chính" : resolveNavLabel(g.label || ("nav.group." + (g.id || "")), g.id);
      html += '<div class="nv-sheet-grp"><div class="nv-sheet-grp-hd">' + gTitle + '</div><div class="nv-sheet-grid">';
      g.items.forEach(function (it) {
        var lbl = resolveNavLabel(it.label, it.id);
        var act = it.id === cur ? " active" : "";
        html +=
          '<button type="button" class="nv-sheet-tile' + act + '" data-go="' + it.id + '">' +
            '<span class="nv-tile-ico">' + (it.icon || "") + '</span>' +
            '<span class="nv-tile-lbl">' + lbl + '</span>' +
          '</button>';
      });
      html += '</div></div>';
    });

    html += '</div>';
    sheet.innerHTML = html;

    var closeB = sheet.querySelector("#nvSheetCloseBtn");
    if (closeB) closeB.addEventListener("click", closeMobileSheet);

    var themeB = sheet.querySelector("#nvMobThemeBtn");
    if (themeB) {
      themeB.addEventListener("click", function () {
        var next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
        try { localStorage.setItem("javis.theme", next); } catch (e) {}
        if (next === "light") document.documentElement.setAttribute("data-theme", "light");
        else document.documentElement.removeAttribute("data-theme");
        try { window.dispatchEvent(new CustomEvent("javis-theme-change", { detail: { theme: next } })); } catch (e) {}
        renderMobileSheet(sheet);
      });
    }

    var histB = sheet.querySelector("#nvMobHistBtn");
    if (histB) {
      histB.addEventListener("click", function () {
        closeMobileSheet();
        if (window.JavisChatStage && typeof window.JavisChatStage.showSide === "function") {
          window.JavisChatStage.showSide();
        }
      });
    }

    var reloadB = sheet.querySelector("#nvMobReloadBtn");
    if (reloadB) {
      reloadB.addEventListener("click", function () {
        try {
          if (window.caches && caches.keys) {
            caches.keys().then(function (ks) {
              return Promise.all(ks.map(function (k) { return caches.delete(k); }));
            }).finally(function () { window.location.reload(); });
            return;
          }
        } catch (e) {}
        window.location.reload();
      });
    }

    var bSel = sheet.querySelector("#nvMobBrainSel");
    if (bSel && srcSel) {
      bSel.addEventListener("change", function () {
        srcSel.value = bSel.value;
        srcSel.dispatchEvent(new Event("change", { bubbles: true }));
        closeMobileSheet();
      });
    }

    sheet.querySelectorAll(".nv-sheet-tile[data-go]").forEach(function (tile) {
      tile.addEventListener("click", function () {
        var id = tile.getAttribute("data-go");
        closeMobileSheet();
        if (nav && typeof nav.go === "function") {
          nav.go(id);
          syncActiveTab();
        }
      });
    });
  }

  function syncActiveTab() {
    var nav = getNav();
    var cur = (nav && nav.active) ? nav.active : "chat";

    document.querySelectorAll("#vxTopTabs .vx-tab-btn[data-vx-tab]").forEach(function (b) {
      var list = (b.dataset.vxMatch || "").split(",");
      b.classList.toggle("active", list.indexOf(cur) !== -1 || b.dataset.vxTab === cur);
    });

    var anyMobMatched = false;
    document.querySelectorAll("#nvMobileTabBar .nv-mtab[data-nv-tab]").forEach(function (b) {
      var tid = b.dataset.nvTab;
      if (tid === "__menu__") return;
      var list = (b.dataset.nvMatch || "").split(",");
      var hit = list.indexOf(cur) !== -1 || tid === cur;
      if (hit) anyMobMatched = true;
      b.classList.toggle("active", hit);
    });
    var menuTab = document.querySelector('#nvMobileTabBar .nv-mtab[data-nv-tab="__menu__"]');
    if (menuTab) {
      menuTab.classList.toggle("active", !anyMobMatched);
    }
  }

  /* ===== 3. Clean High-Contrast Hero Empty State ===== */
  function ensureChatHero() {
    var area = document.getElementById("chatArea");
    if (!area) return;

    var hasMessages = !!area.querySelector(".msg, .chat-turn, .activity-chip");
    var existing = document.getElementById("vxHeroCard");

    if (hasMessages) {
      if (existing) existing.remove();
      return;
    }
    if (existing) return;

    var hero = document.createElement("div");
    hero.id = "vxHeroCard";
    hero.className = "vx-hero";
    hero.innerHTML =
      '<div class="vx-hero-badge">' +
        '<img src="/brand-logo?v=nv5" alt="Nova" class="vx-hero-logo" />' +
        '<span>NOVA CLOUD · ĐIỀU PHỐI AI ĐA KÊNH</span>' +
      '</div>' +
      '<h1 class="vx-hero-title">' + greetingByHour() + '</h1>' +
      '<p class="vx-hero-sub">Không gian làm việc tối giản, rõ nét. Chọn nhanh tác vụ bên dưới hoặc nhập yêu cầu của anh vào khung chat.</p>' +
      '<div class="vx-bento-grid">' +
        '<button type="button" class="vx-bento-card" data-vx-prompt="Kiểm tra trạng thái hoạt động của bot Zalo và Telegram hôm nay, báo cáo ngắn gọn.">' +
          '<span class="vx-card-tag">Trực Kênh 24/7</span>' +
          '<strong>Kiểm tra Bot Zalo &amp; Telegram</strong>' +
          '<span>Rà soát kết nối, trạng thái trực và tin nhắn mới</span>' +
        '</button>' +
        '<button type="button" class="vx-bento-card" data-vx-fill="Hãy lên ý tưởng và viết nội dung chi tiết cho chủ đề: ">' +
          '<span class="vx-card-tag">Nội Dung</span>' +
          '<strong>Soạn bài viết &amp; Kịch bản</strong>' +
          '<span>Viết nội dung tự nhiên, kịch bản video &amp; kế hoạch</span>' +
        '</button>' +
        '<button type="button" class="vx-bento-card" data-vx-nav="chatbots">' +
          '<span class="vx-card-tag">Quản Trị Bot</span>' +
          '<strong>Cấu hình Chatbot &amp; Quyền hạn</strong>' +
          '<span>Tuỳ chỉnh vai trò, chế độ nhóm và tài khoản</span>' +
        '</button>' +
        '<button type="button" class="vx-bento-card" data-vx-nav="channels">' +
          '<span class="vx-card-tag">Tích Hợp</span>' +
          '<strong>Quản lý Kết nối Đa kênh</strong>' +
          '<span>Zalo cá nhân, Telegram, Facebook &amp; công cụ</span>' +
        '</button>' +
      '</div>';

    hero.querySelectorAll(".vx-bento-card").forEach(function (card) {
      card.addEventListener("click", function () {
        var navTarget = card.getAttribute("data-vx-nav");
        var promptText = card.getAttribute("data-vx-prompt");
        var fillText = card.getAttribute("data-vx-fill");
        var inp = document.getElementById("chatInput");
        var sendBtn = document.getElementById("sendBtn");

        if (navTarget) {
          var nav = getNav();
          if (nav && typeof nav.go === "function") nav.go(navTarget);
          return;
        }
        if (inp && fillText) {
          inp.value = fillText;
          inp.dispatchEvent(new Event("input", { bubbles: true }));
          inp.focus();
          return;
        }
        if (inp && promptText) {
          inp.value = promptText;
          inp.dispatchEvent(new Event("input", { bubbles: true }));
          if (sendBtn) sendBtn.click();
        }
      });
    });

    area.appendChild(hero);
  }

  function bootDefaultStudioView() {
    var h = (window.location.hash || "").replace(/^#\/?/, "").trim();
    if (h) return;
    try {
      if (sessionStorage.getItem("nv.booted") === "1") return;
    } catch (e) {}
    var tries = 0;
    var timer = setInterval(function () {
      tries++;
      var nav = getNav();
      if (nav && typeof nav.go === "function") {
        clearInterval(timer);
        try { sessionStorage.setItem("nv.booted", "1"); } catch (e) {}
        if (!window.location.hash && nav.active === "home") {
          try { nav.go("chat"); } catch (e) {}
        }
        syncActiveTab();
        ensureChatHero();
        scrubSubtree(document.body);
      } else if (tries > 40) {
        clearInterval(timer);
      }
    }, 80);
  }

  function boot() {
    try {
      if (window.JavisPet && window.JavisPet.setLogoRieng) {
        window.JavisPet.setLogoRieng(true);
      }
    } catch (e) {}

    mountTopNav();
    mountMobileAppShell();
    bootDefaultStudioView();
    ensureChatHero();
    scrubSubtree(document.body);

    var brandEl = document.querySelector(".hud-top .brand");
    if (brandEl) {
      brandEl.style.cursor = "pointer";
      brandEl.addEventListener("click", function () {
        var nav = getNav();
        if (nav && typeof nav.go === "function") nav.go("chat");
      });
    }

    if (window.MutationObserver && document.body) {
      var scrubbing = false;
      var obs = new MutationObserver(function (mutations) {
        ensureChatHero();
        if (scrubbing) return;
        scrubbing = true;
        try {
          for (var i = 0; i < mutations.length; i++) {
            var m = mutations[i];
            if (m.type === "characterData" && m.target) {
              scrubSubtree(m.target);
            } else if (m.addedNodes && m.addedNodes.length) {
              for (var j = 0; j < m.addedNodes.length; j++) {
                scrubSubtree(m.addedNodes[j]);
              }
            }
          }
        } finally {
          scrubbing = false;
        }
      });
      obs.observe(document.body, { childList: true, subtree: true, characterData: true });
    }

    window.addEventListener("hashchange", function () {
      syncActiveTab();
      setTimeout(function () { scrubSubtree(document.body); }, 60);
    });

    window.addEventListener("javis:i18n", function () {
      var pop = document.getElementById("vxLauncherPop");
      if (pop && !pop.hidden) renderLauncherGrid(pop);
      var sheet = document.getElementById("nvMobileSheet");
      if (sheet && !sheet.hidden) renderMobileSheet(sheet);
      setTimeout(function () { scrubSubtree(document.body); }, 50);
    });

    document.addEventListener("click", function (e) {
      var pop = document.getElementById("vxLauncherPop");
      var btn = document.getElementById("vxLauncherBtn");
      if (pop && !pop.hidden && !pop.contains(e.target) && (!btn || !btn.contains(e.target))) {
        closeLauncher();
      }
      setTimeout(syncActiveTab, 50);
      setTimeout(ensureChatHero, 80);
      setTimeout(function () { scrubSubtree(document.body); }, 100);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }
})();
