(function () {
  function closeAll(except) {
    document.querySelectorAll("details.lang-fab[open]").forEach(function (d) {
      if (d !== except) d.removeAttribute("open");
    });
  }
  document.addEventListener("click", function (e) {
    var current = e.target && e.target.closest ? e.target.closest("details.lang-fab") : null;
    closeAll(current);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    var open = document.querySelector("details.lang-fab[open]");
    if (!open) return;
    open.removeAttribute("open");
    var sum = open.querySelector("summary");
    if (sum) sum.focus();
  });
})();
