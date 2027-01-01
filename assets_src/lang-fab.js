(function () {
  var OPEN_SEL = "details.lang-fab[open]";

  function itemsOf(d) {
    return Array.prototype.slice.call(d.querySelectorAll('.lang-fab-menu [role="menuitem"]'));
  }

  function sync(d) {
    var sum = d.querySelector("summary");
    if (sum) sum.setAttribute("aria-expanded", d.hasAttribute("open") ? "true" : "false");
  }

  function closeAll(except) {
    document.querySelectorAll(OPEN_SEL).forEach(function (d) {
      if (d !== except) {
        d.removeAttribute("open");
        sync(d);
      }
    });
  }

  function focusItem(d, idx) {
    var items = itemsOf(d);
    if (!items.length) return;
    items[(idx + items.length) % items.length].focus();
  }

  function init() {
    document.querySelectorAll("details.lang-fab").forEach(function (d) {
      var sum = d.querySelector("summary");
      var menu = d.querySelector(".lang-fab-menu");
      if (menu && !menu.id) menu.id = "lang-fab-menu";
      if (sum) {
        sum.setAttribute("aria-haspopup", "menu");
        sum.setAttribute("aria-expanded", d.hasAttribute("open") ? "true" : "false");
        if (menu) sum.setAttribute("aria-controls", menu.id);
      }
      sync(d);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  document.addEventListener("click", function (e) {
    var current = e.target && e.target.closest ? e.target.closest("details.lang-fab") : null;
    closeAll(current);
    if (current) sync(current);
  });

  document.addEventListener(
    "toggle",
    function (e) {
      var d = e.target;
      if (!d || !d.matches || !d.matches("details.lang-fab")) return;
      if (d.hasAttribute("open")) closeAll(d);
      sync(d);
      if (d.hasAttribute("open")) {
        requestAnimationFrame(function () {
          focusItem(d, 0);
        });
      }
    },
    true
  );

  document.addEventListener("keydown", function (e) {
    var open = document.querySelector(OPEN_SEL);
    if (!open) return;
    var active = document.activeElement;
    var sum = open.querySelector("summary");
    var inMenu = active && active.closest && active.closest(".lang-fab-menu");
    if (e.key === "Escape") {
      e.preventDefault();
      open.removeAttribute("open");
      sync(open);
      if (sum) sum.focus();
      return;
    }
    if (active === sum && (e.key === "ArrowDown" || e.key === "ArrowUp")) {
      e.preventDefault();
      open.setAttribute("open", "");
      sync(open);
      focusItem(open, e.key === "ArrowDown" ? 0 : -1);
      return;
    }
    if (!inMenu) return;
    var items = itemsOf(open);
    var idx = items.indexOf(active);
    if (e.key === "ArrowDown") {
      e.preventDefault();
      focusItem(open, idx + 1);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      focusItem(open, idx - 1);
    } else if (e.key === "Home") {
      e.preventDefault();
      focusItem(open, 0);
    } else if (e.key === "End") {
      e.preventDefault();
      focusItem(open, items.length - 1);
    } else if (e.key === "Tab") {
      open.removeAttribute("open");
      sync(open);
    }
  });
})();
