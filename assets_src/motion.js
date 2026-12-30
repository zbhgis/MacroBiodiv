/* 全站设计与动效层（2026-12-27）：滚动进度线、页头指针微光、滚动揭示与卡片进场。
   纯渐进增强：禁用脚本或 prefers-reduced-motion 时页面保持原样，不隐藏任何内容。
   不触碰搜索/筛选/统计/灯箱等既有交互，只用 fx- 前缀与独立属性。 */
(function () {
  "use strict";
  var root = document.documentElement;
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) return;
  var raf = window.requestAnimationFrame || function (fn) { return setTimeout(fn, 16); };
  var revealSel = [
    ".toolbar", ".wk-quicknav", ".wk-group", ".wk-line",
    ".st-tile", ".st-card", ".st-filter", ".rscp > .rscp-sec",
    ".about-wrap > *", ".pbody .sec", ".pbody .a-end", ".pbody .pager",
    ".wk-main article > *:not(.wk-h1)", ".pgbar", "footer.site",
    ".en-sec-head", ".en-subhead", ".en-chips", ".en-paper", ".en-feature", ".en-updated"
  ].join(",");

  function init() {
    root.classList.add("fx-ready");

    /* 顶部滚动进度线（无该元素时创建，不占文档流） */
    if (!document.querySelector(".fx-progress")) {
      var bar = document.createElement("div");
      bar.className = "fx-progress";
      bar.setAttribute("aria-hidden", "true");
      bar.innerHTML = '<span class="fx-progress-bar"></span><span class="fx-progress-dot"></span>';
      document.body.appendChild(bar);
    }

    /* 页头跟随指针的柔光（只更新 CSS 变量，无布局读取） */
    var head = document.querySelector("header.site");
    if (head) {
      var hp = false, hmx = 0, hmy = 0;
      head.addEventListener("pointermove", function (e) {
        var r = head.getBoundingClientRect();
        hmx = ((e.clientX - r.left) / Math.max(1, r.width) - 0.5).toFixed(3);
        hmy = ((e.clientY - r.top) / Math.max(1, r.height) - 0.5).toFixed(3);
        if (!hp) {
          hp = true;
          raf(function () {
            head.style.setProperty("--fx-mx", hmx);
            head.style.setProperty("--fx-my", hmy);
            hp = false;
          });
        }
      }, { passive: true });
      head.addEventListener("pointerleave", function () {
        head.style.setProperty("--fx-mx", "0");
        head.style.setProperty("--fx-my", "0");
      });
    }

    /* 滚动进度：--fx-p 0~1，供进度线/游标读取 */
    var lastY = window.pageYOffset || 0;
    var ticking = false;
    function passReveal() {
      var pending = document.querySelectorAll(".fx-reveal:not(.fx-in)");
      if (!pending.length) return;
      var vh = window.innerHeight || 800;
      for (var i = 0; i < pending.length; i++) {
        if (pending[i].getBoundingClientRect().top < vh * 0.96) {
          pending[i].classList.add("fx-in");
          if (io) io.unobserve(pending[i]);
        }
      }
    }
    function updateProgress() {
      ticking = false;
      var doc = document.documentElement;
      var max = Math.max(1, doc.scrollHeight - window.innerHeight);
      var y = window.pageYOffset || doc.scrollTop || 0;
      var p = Math.min(1, Math.max(0, y / max));
      root.style.setProperty("--fx-p", p.toFixed(4));
      root.style.setProperty("--fx-v", Math.max(-80, Math.min(80, y - lastY)).toFixed(0));
      root.classList.toggle("fx-scrolled", y > 8);
      lastY = y;
      passReveal();
    }
    function onScroll() {
      if (!ticking) {
        ticking = true;
        raf(updateProgress);
      }
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    updateProgress();

    /* 卡片交错进场：按当前 DOM 顺序写入 --fx-i（动态重渲后由 MutationObserver 刷新） */
    function staggerCards() {
      var cards = document.querySelectorAll(".card");
      var i;
      for (i = 0; i < cards.length; i++) {
        cards[i].style.setProperty("--fx-i", String(i % 12));
      }
    }

    /* 滚动揭示：只对首屏外元素启用，首屏内容保持即时可见，避免闪烁 */
    var io = null;
    if ("IntersectionObserver" in window) {
      io = new IntersectionObserver(function (entries) {
        entries.forEach(function (en) {
          if (en.isIntersecting) {
            en.target.classList.add("fx-in");
            io.unobserve(en.target);
          }
        });
      }, { threshold: 0.06, rootMargin: "0px 0px -5% 0px" });
    }
    function scanReveal() {
      var els;
      try { els = document.querySelectorAll(revealSel); } catch (e) { return; }
      var vh = window.innerHeight || 800;
      for (var i = 0; i < els.length; i++) {
        var el = els[i];
        if (el.classList.contains("fx-reveal") || el.classList.contains("fx-in")) continue;
        var r = el.getBoundingClientRect();
        if (r.top > vh * 0.9) {
          var sib = el.parentElement ? Array.prototype.indexOf.call(el.parentElement.children, el) : 0;
          el.style.setProperty("--fx-d", String(Math.min(Math.max(sib, 0), 4)));
          el.classList.add("fx-reveal");
          if (io) io.observe(el); else el.classList.add("fx-in");
        }
      }
    }
    staggerCards();
    scanReveal();

    /* 筛选/翻页后新插入的卡片与分组：自动接上交错与揭示 */
    var moTimer = 0;
    if ("MutationObserver" in window) {
      var mo = new MutationObserver(function (muts) {
        for (var i = 0; i < muts.length; i++) {
          if (muts[i].addedNodes && muts[i].addedNodes.length) {
            clearTimeout(moTimer);
            moTimer = setTimeout(function () {
              staggerCards();
              scanReveal();
            }, 80);
            break;
          }
        }
      });
      mo.observe(document.body, { childList: true, subtree: true });
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();