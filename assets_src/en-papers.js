/* English MacroBiodiv library: client-side search / filters / sort / pagination.
   Reads window.MBD_DATA (papers-data.js) and English labels from window.MBD_EN. */
(function () {
  "use strict";
  var data = Array.isArray(window.MBD_DATA) ? window.MBD_DATA : [];
  var L = (window.MBD_EN && window.MBD_EN.library) || {};
  var PAGE_SIZE = 24;
  var grid = document.getElementById("enPaperGrid");
  var countEl = document.getElementById("enPaperCount");
  var pagerEl = document.getElementById("enPaperPager");
  var searchEl = document.getElementById("enPaperSearch");
  var journalEl = document.getElementById("enPaperJournal");
  var typeEl = document.getElementById("enPaperType");
  var yearEl = document.getElementById("enPaperYear");
  var sortEl = document.getElementById("enPaperSort");
  var resetEl = document.getElementById("enPaperReset");
  if (!grid || !data.length) return;

  var ALL = L.all || "All";
  var state = { q: "", journal: "", type: "", year: "", sort: "newest", page: 1 };
  var SEED_KEY = "mbd-en-rand-seed";
  var randSeed = "";
  function makeSeed() { return Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8); }
  try {
    randSeed = sessionStorage.getItem(SEED_KEY) || "";
    if (!randSeed) { randSeed = makeSeed(); sessionStorage.setItem(SEED_KEY, randSeed); }
  } catch (e) { randSeed = makeSeed(); }
  function refreshSeed() {
    randSeed = makeSeed();
    try { sessionStorage.setItem(SEED_KEY, randSeed); } catch (e) {}
  }
  function hash32(s) {
    var h = 2166136261;
    for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); }
    return h >>> 0;
  }
  function cmpRandom(a, b) {
    var d = hash32(String(a.id) + randSeed) - hash32(String(b.id) + randSeed);
    return d || String(a.id).localeCompare(String(b.id));
  }

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function titleOf(p) { return String(p.te || p.title || p.id || "").trim(); }
  function typeOf(p) { return String(p.pt || p.article_type || "").trim(); }
  function authorsPreview(a, n) {
    if (!a || !a.length) return "";
    if (a.length <= n + 1) return a.join(", ");
    return a.slice(0, n).join(", ") + " et al.";
  }
  function uniqueSorted(values) {
    var seen = {};
    return values.filter(function (v) {
      var k = String(v || "").trim();
      if (!k || seen[k]) return false;
      seen[k] = 1;
      return true;
    }).sort(function (a, b) { return String(a).localeCompare(String(b)); });
  }
  function param(name) {
    try { return new URLSearchParams(location.search).get(name) || ""; } catch (e) { return ""; }
  }
  function syncUrl() {
    try {
      var p = new URLSearchParams();
      if (state.q) p.set("q", state.q);
      if (state.journal) p.set("journal", state.journal);
      if (state.type) p.set("type", state.type);
      if (state.year) p.set("year", state.year);
      if (state.sort && state.sort !== "newest") p.set("sort", state.sort);
      if (state.page > 1) p.set("page", String(state.page));
      var qs = p.toString();
      history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
    } catch (e) {}
  }
  function fillSelect(el, values, initial, allLabel) {
    if (!el) return;
    el.innerHTML = "";
    var o0 = document.createElement("option");
    o0.value = ""; o0.textContent = allLabel || ALL;
    el.appendChild(o0);
    values.forEach(function (v) {
      var o = document.createElement("option");
      o.value = v; o.textContent = v;
      el.appendChild(o);
    });
    el.value = values.indexOf(initial) >= 0 ? initial : "";
  }

  var journals = uniqueSorted(data.map(function (p) { return p.j; }));
  var types = uniqueSorted(data.map(typeOf));
  var years = uniqueSorted(data.map(function (p) { return p.y; })).reverse();
  fillSelect(journalEl, journals, param("journal"), ALL);
  fillSelect(typeEl, types, param("type"), ALL);
  fillSelect(yearEl, years, param("year"), ALL);

  state.q = param("q");
  state.journal = journalEl ? journalEl.value : "";
  state.type = typeEl ? typeEl.value : "";
  state.year = yearEl ? yearEl.value : "";
  state.page = Math.max(1, parseInt(param("page") || "1", 10) || 1);
  if (searchEl) searchEl.value = state.q;
  var requestedSort = param("sort") || "newest";
  var sortValid = false;
  if (sortEl) {
    Array.prototype.forEach.call(sortEl.options, function (o) {
      if (o.value === requestedSort) { sortValid = true; sortEl.value = requestedSort; }
    });
  }
  state.sort = sortValid ? requestedSort : "newest";

  function filtered() {
    var q = state.q.trim().toLowerCase();
    var out = data.filter(function (p) {
      if (state.journal && String(p.j || "").trim() !== state.journal) return false;
      if (state.type && typeOf(p) !== state.type) return false;
      if (state.year && String(p.y || "").trim() !== state.year) return false;
      if (!q) return true;
      var hay = [titleOf(p), p.a, p.j, p.jb, p.doi, p.y, typeOf(p)].join(" ").toLowerCase();
      return q.split(/\s+/).every(function (w) { return hay.indexOf(w) >= 0; });
    });
    if (state.sort === "oldest") {
      out.sort(function (a, b) { return String((a.pd || a.y || "") + " " + a.id).localeCompare(String((b.pd || b.y || "") + " " + b.id)); });
    } else if (state.sort === "title_az") {
      out.sort(function (a, b) { return titleOf(a).localeCompare(titleOf(b)); });
    } else if (state.sort === "journal_az") {
      out.sort(function (a, b) { return String(a.jb || a.j || "").localeCompare(String(b.jb || b.j || "")) || String(b.pd || b.y || "").localeCompare(String(a.pd || a.y || "")); });
    } else if (state.sort === "random") {
      out.sort(cmpRandom);
    } else {
      out.sort(function (a, b) { return String((b.pd || b.y || "") + " " + b.id).localeCompare(String((a.pd || a.y || "") + " " + a.id)); });
    }
    return out;
  }

  function cardHtml(p) {
    var title = titleOf(p);
    var ty = typeOf(p);
    var badge = String(p.jb || p.j || "").replace(/\./g, "");
    var ct = String(p.ct || "").trim();
    var cv = String(p.cv || "").trim();
    var w = parseInt(p.ctw || 0, 10), h = parseInt(p.cth || 0, 10);
    var dims = (w && h) ? ' width="' + w + '" height="' + h + '"' : "";
    var cov;
    if (ct) {
      cov = '<span class="c-covbox"><img class="c-cov" src="' + esc(ct) + '" data-full="' + esc(cv) + '"' + dims + ' alt="' + esc(title) + ' — cover" loading="lazy"></span>';
    } else if (cv) {
      cov = '<span class="c-covbox"><img class="c-cov" src="' + esc(cv) + '" alt="' + esc(title) + ' — cover" loading="lazy"></span>';
    } else {
      cov = '<span class="c-ph">' + esc(badge || "—") + '</span>';
    }
    var tyHtml = ty ? '<span class="c-ty" title="' + esc(ty) + '">' + esc(ty) + "</span>" : "";
    var authors = Array.isArray(p.authors) ? authorsPreview(p.authors, 3) : String(p.a || "").trim();
    var meta = [p.y, p.pd].filter(Boolean).join(" · ");
    var doi = String(p.doi || "").trim();
    var doiLink = doi ? '<a href="' + esc(/^https?:\/\//i.test(doi) ? doi : "https://doi.org/" + doi) + '" target="_blank" rel="noopener">DOI ↗</a>' : "";
    return '<article class="en-paper"><a class="card" href="/en/paper/' + esc(p.id) + '/" title="' + esc(title) + '">' +
      cov +
      '<span class="c-cap"><span class="c-meta">' + tyHtml +
      '<span class="c-j" title="' + esc(p.j || "") + '">' + esc(badge) + "</span></span>" +
      '<span class="c-t">' + esc(title) + "</span>" +
      (authors ? '<span class="c-authors">' + esc(authors) + "</span>" : "") +
      '</span></a><div class="en-paper-meta"><span>' + esc(meta) + "</span>" + doiLink + "</div></article>";
  }

  function render() {
    var list = filtered();
    var total = list.length;
    var pages = Math.max(1, Math.ceil(total / PAGE_SIZE));
    if (state.page > pages) state.page = pages;
    var start = (state.page - 1) * PAGE_SIZE;
    var slice = list.slice(start, start + PAGE_SIZE);
    grid.innerHTML = slice.length ? slice.map(cardHtml).join("") : '<p class="en-lib-empty">' + esc(L.empty || "No papers match the current filters.") + "</p>";
    if (countEl) {
      var word = L.results || "papers";
      countEl.textContent = total
        ? (start + 1) + "–" + (start + slice.length) + " of " + total + " " + word
        : "0 " + word;
    }
    if (pagerEl) {
      var buttons = [];
      buttons.push('<button type="button" class="en-page-btn" data-page="' + (state.page - 1) + '"' + (state.page <= 1 ? " disabled" : "") + ">" + esc(L.previous || "Previous") + "</button>");
      var from = Math.max(1, state.page - 2), to = Math.min(pages, state.page + 2);
      if (from > 1) buttons.push('<button type="button" class="en-page-btn" data-page="1">1</button>' + (from > 2 ? '<span class="en-page-gap">…</span>' : ""));
      for (var i = from; i <= to; i++) buttons.push('<button type="button" class="en-page-btn" data-page="' + i + '"' + (i === state.page ? ' aria-current="page"' : "") + ">" + i + "</button>");
      if (to < pages) buttons.push((to < pages - 1 ? '<span class="en-page-gap">…</span>' : "") + '<button type="button" class="en-page-btn" data-page="' + pages + '">' + pages + "</button>");
      buttons.push('<button type="button" class="en-page-btn" data-page="' + (state.page + 1) + '"' + (state.page >= pages ? " disabled" : "") + ">" + esc(L.next || "Next") + "</button>");
      pagerEl.innerHTML = pages > 1 ? buttons.join("") : "";
    }
    syncUrl();
  }

  function bind() {
    var timer;
    if (searchEl) searchEl.addEventListener("input", function () {
      clearTimeout(timer);
      timer = setTimeout(function () { state.q = searchEl.value; state.page = 1; render(); }, 120);
    });
    if (journalEl) journalEl.addEventListener("change", function () { state.journal = journalEl.value; state.page = 1; render(); });
    if (typeEl) typeEl.addEventListener("change", function () { state.type = typeEl.value; state.page = 1; render(); });
    if (yearEl) yearEl.addEventListener("change", function () { state.year = yearEl.value; state.page = 1; render(); });
    if (sortEl) sortEl.addEventListener("change", function () {
      var prev = state.sort;
      state.sort = sortEl.value;
      if (state.sort === "random" && prev !== "random") refreshSeed();
      state.page = 1;
      render();
    });
    if (resetEl) resetEl.addEventListener("click", function () {
      state = { q: "", journal: "", type: "", year: "", sort: "newest", page: 1 };
      if (searchEl) searchEl.value = "";
      if (journalEl) journalEl.value = "";
      if (typeEl) typeEl.value = "";
      if (yearEl) yearEl.value = "";
      if (sortEl) sortEl.value = "newest";
      render();
    });
    if (pagerEl) pagerEl.addEventListener("click", function (e) {
      var b = e.target.closest("button[data-page]");
      if (!b || b.disabled) return;
      state.page = Math.max(1, parseInt(b.getAttribute("data-page"), 10) || 1);
      render();
      var top = grid.getBoundingClientRect().top + window.scrollY - 90;
      if (window.scrollY > top) window.scrollTo({ top: top, behavior: "smooth" });
    });
  }
  bind();
  render();
})();
