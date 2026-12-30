#!/usr/bin/env python3
"""English (Phase 2) pages for MacroBiodiv: /en/ and /en/about/.

The Chinese library keeps its existing URLs and interface. This module adds an
English landing page (with English paper cards, journals and article types) and
an English About page, reusing the site stylesheet, tokens and static assets.
Copy and UI labels live in ../i18n/en.json for later English interface work.
"""
from __future__ import annotations

from collections import Counter
import hashlib
import json
import re
import time
from urllib.parse import quote

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
I18N_EN = ROOT / "i18n" / "en.json"
CFG_PATH = ROOT / "site.config.json"
_BUILD_VER = str(int(time.time()))
_VERS: dict[str, str] = {}


def _cfg() -> dict:
    cfg = {"title": "MacroBiodiv", "repo": "MacroBiodiv", "owner": "zbhgis",
           "site_url": "https://macrobiodiv.zbhgis.com"}
    if CFG_PATH.exists():
        try:
            cfg.update(json.loads(CFG_PATH.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            pass
    return cfg


def _base(cfg: dict) -> str:
    return (cfg.get("site_url") or "https://macrobiodiv.zbhgis.com").rstrip("/")


def asset_ver(name: str) -> str:
    v = _VERS.get(name)
    if v is None:
        f = SITE / "assets" / name
        v = hashlib.sha1(f.read_bytes()).hexdigest()[:8] if f.is_file() else _BUILD_VER
        _VERS[name] = v
    return v


def esc(s) -> str:
    import html
    return html.escape(str(s if s is not None else ""))


def load_en() -> dict:
    return json.loads(I18N_EN.read_text(encoding="utf-8"))


def _json_ld(obj: dict) -> str:
    return ("<script type=\"application/ld+json\">"
            + json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
            + "</script>")


_AUTHOR_EN = {
    "@type": "Person",
    "@id": "https://www.zbhgis.com/about#person",
    "name": "ZBHGIS",
    "alternateName": "浩瀚地学",
    "url": "https://www.zbhgis.com/en/about",
    "image": "https://www.zbhgis.com/avatar.jpg",
    "description": "Independent developer and geospatial researcher building open browser tools for remote sensing, GIS, procedural graphics, and ecology.",
    "knowsAbout": [
        "Remote sensing", "GIS", "Python", "Java", "AI agents", "Geoscience",
        "ENVI", "SNAP", "Sentinel", "Landsat", "ArcGIS", "ArcPy",
        "Google Earth Engine", "MaxEnt", "Biodiversity", "Geospatial visualization",
        "Machine learning", "Deep learning", "Next.js", "FastAPI",
    ],
    "sameAs": [
        "https://github.com/zbhgis",
        "https://zbhgis.github.io",
        "https://zbhgis.blog.csdn.net",
    ],
    "owns": [
        {"@type": "WebSite", "@id": "https://www.zbhgis.com/en#website", "name": "ZBHGIS", "url": "https://www.zbhgis.com/en"},
        {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website", "name": "浩瀚地学", "url": "https://www.zbhgis.com/"},
        {"@type": "WebSite", "@id": "https://article.zbhgis.com/#website", "name": "ZBHGIS Articles", "url": "https://article.zbhgis.com/"},
        {"@type": "WebSite", "@id": "https://geosciplot.zbhgis.com/#website", "name": "GeoSciPlot", "url": "https://geosciplot.zbhgis.com/"},
        {"@type": "WebSite", "@id": "https://macrobiodiv.zbhgis.com/#website", "name": "MacroBiodiv", "url": "https://macrobiodiv.zbhgis.com/"},
        {"@type": "WebSite", "@id": "https://works.zbhgis.com/#website", "name": "HAN — Work", "url": "https://works.zbhgis.com/"},
    ],
}

_TYPE_FALLBACK = {
    "journal-article": "Article", "book-chapter": "Book Chapter",
    "proceedings-article": "Conference Paper", "preprint": "Preprint",
    "report": "Report", "posted-content": "Preprint",
}


def _display_type(p: dict) -> str:
    at = (p.get("article_type") or "").strip()
    if at:
        return at
    return _TYPE_FALLBACK.get(p.get("type", ""), "")


def _journal_badge(p: dict) -> str:
    s = (p.get("journal_short") or p.get("journal") or "").strip()
    return s.replace(".", "") if s else "—"


def _authors_preview(authors: list, n: int = 3) -> str:
    if not authors:
        return ""
    if len(authors) <= n + 1:
        return ", ".join(str(a) for a in authors)
    return ", ".join(str(a) for a in authors[:n]) + " et al."


def _cover_src(p: dict) -> str:
    c = (p.get("cover") or "").strip()
    if not c:
        return ""
    if c.startswith(("http://", "https://")):
        return c
    return f"/assets/{c}?v={asset_ver(c)}"


def _icon(name: str) -> str:
    p = ('viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
         'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"')
    if name == "home":
        return (f'<svg class="mnav-ico" {p}><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'
                '<path d="M9 22V12h6v10"/></svg>')
    if name == "article":
        return (f'<svg class="mnav-ico" {p}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
                '<path d="M14 2v6h6"/><path d="M8 13h8M8 17h5"/></svg>')
    if name == "tools":
        return (f'<svg class="mnav-ico" {p}><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77'
                'a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>')
    if name == "about":
        return (f'<svg class="mnav-ico" {p}><path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/>'
                '<circle cx="12" cy="7" r="4"/></svg>')
    if name == "menu":
        return (f'<svg {p}><path d="M4 7h16M4 12h16M4 17h16"/></svg>')
    if name == "github":
        return ('<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
                '<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 '
                '0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13'
                '-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66'
                '.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15'
                '-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 '
                '2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 '
                '2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 '
                '2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>')
    return ""


def _en_shell(cfg: dict, en: dict, *, title: str, desc: str, path: str, body: str,
              active: str = "", head_extra: str = "") -> str:
    base = _base(cfg)
    nav = en["nav"]
    site = en["site"]
    url = base + path
    zh_path = {"/en/": "/", "/en/about/": "/about/"}.get(path, "")
    alternates = ""
    if zh_path:
        alternates = (
            f'\n<link rel="alternate" hreflang="en" href="{esc(url)}">'
            f'\n<link rel="alternate" hreflang="zh-CN" href="{esc(base + zh_path)}">'
            f'\n<link rel="alternate" hreflang="x-default" href="{esc(base + zh_path)}">'
        )
    logo = f'{base}/assets/logo.png?v={asset_ver("logo.png")}'
    logo_sm = f'/assets/logo-sm.png?v={asset_ver("logo-sm.png")}'
    favicon = f'/assets/favicon.png?v={asset_ver("favicon.png")}'
    css = f'/assets/style.css?v={asset_ver("style.css")}'
    img_fb = f'/assets/img-fallback.js?v={asset_ver("img-fallback.js")}'
    motion = f'/assets/motion.js?v={asset_ver("motion.js")}'
    home_attr = ' data-active="true" aria-current="page"' if active == "home" else ' data-active="false"'
    about_attr = ' data-active="true" aria-current="page"' if active == "about" else ' data-active="false"'
    more_items = (
        f'<li><a href="https://www.zbhgis.com/en" target="_blank" rel="noopener">{_icon("home")}{esc(nav["more_main"])}</a></li>'
        f'<li><a href="https://article.zbhgis.com/en/" target="_blank" rel="noopener">{_icon("article")}{esc(nav["more_articles"])}</a></li>'
        f'<li><a href="https://www.zbhgis.com/en/tools" target="_blank" rel="noopener">{_icon("tools")}{esc(nav["more_tools"])}</a></li>'
        f'<li><a href="https://www.zbhgis.com/en/about" target="_blank" rel="noopener">{_icon("about")}{esc(nav["more_about"])}</a></li>'
    )
    header = f"""<a class="skip" href="#main">{esc(nav["skip"])}</a>
<header class="mnav">
<nav class="mnav-in" aria-label="Primary">
<a class="mnav-brand" href="/en/" title="{esc(site["title"])} — {esc(site["subtitle"])}" aria-label="{esc(site["title"])} home"><img src="{esc(logo_sm)}" alt="" width="26" height="26">{esc(site["title"])}</a>
<ul class="mnav-links">
<li><a class="mnav-link"{home_attr} href="/en/">{esc(nav["home"])}</a></li>
<li><a class="mnav-link"{about_attr} href="/en/about/">{esc(nav["about"])}</a></li>
<li><a class="mnav-link" href="https://www.zbhgis.com/en" target="_blank" rel="noopener">{esc(nav["main"])}</a></li>
<li><a class="mnav-link" href="/" hreflang="zh-CN" lang="zh-CN">{esc(nav["language_zh"])}</a></li>
<li class="mnav-more" data-open="false"><button type="button" class="mnav-link mnav-more-trigger" aria-haspopup="true" aria-expanded="false">{esc(nav["more"])}<svg class="mnav-more-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M6 9l6 6 6-6"/></svg></button><ul class="mnav-dd mnav-more-dd">{more_items}</ul></li>
</ul>
<details class="mnav-m">
<summary class="mnav-icon" title="{esc(nav["menu"])}" aria-label="{esc(nav["menu"])}">{_icon("menu")}</summary>
<ul class="mnav-dd">
<li><a href="/en/">{esc(nav["home"])}</a></li>
<li><a href="/en/about/">{esc(nav["about"])}</a></li>
<li><a href="/" hreflang="zh-CN" lang="zh-CN">{esc(nav["language_zh"])}</a></li>
<li class="mnav-dd-sep" role="separator"></li>
<li><a href="https://www.zbhgis.com/en" target="_blank" rel="noopener">{esc(nav["more_main"])}</a></li>
<li><a href="https://article.zbhgis.com/en/" target="_blank" rel="noopener">{esc(nav["more_articles"])}</a></li>
<li><a href="https://www.zbhgis.com/en/tools" target="_blank" rel="noopener">{esc(nav["more_tools"])}</a></li>
<li><a href="https://www.zbhgis.com/en/about" target="_blank" rel="noopener">{esc(nav["more_about"])}</a></li>
</ul>
</details>
</nav>
</header>"""
    fab = f"""<div class="fab">
<button type="button" class="tbtn" id="themeBtn" title="{esc(nav["theme"])}" aria-label="{esc(nav["theme"])}"><svg class="ic-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="3.6"/><path stroke-linecap="round" d="M12 2.8v2.2m0 14v2.2M21.2 12H19M5 12H2.8m14.5 6.2-1.6-1.6M8.3 8.3 6.7 6.7m10.8 0-1.6 1.6M8.3 15.7l-1.6 1.6"/></svg><svg class="ic-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.354 15.354A9 9 0 0 1 8.646 3.646 9.003 9.003 0 0 0 12 21a9.003 9.003 0 0 0 8.354-5.646z"/></svg></button>
<button type="button" class="tbtn tbtn-fs" id="fsBtn" title="{esc(nav["font"])}" aria-label="{esc(nav["font"])}">A</button>
<a class="tbtn" href="https://github.com/{esc(cfg.get("owner") or "zbhgis")}/{esc(cfg["repo"])}" target="_blank" rel="noopener" title="{esc(nav["github"])}" aria-label="{esc(nav["github"])}">{_icon("github")}</a>
<button type="button" class="tbtn" id="topBtn" title="{esc(nav["top"])}" aria-label="{esc(nav["top"])}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 13.5v-9M4.5 8 8 4.5 11.5 8"/></svg></button>
</div>"""
    footer = f"""<footer class="site">
  <span>{esc(site["footer"])}</span>
  <span><a href="https://github.com/{esc(cfg.get("owner") or "zbhgis")}/{esc(cfg["repo"])}" rel="noopener">{esc(nav["github"])}</a> · {esc(site["footer_note"])}</span>
</footer>"""
    script = """<script>
(function(){
  var root=document.documentElement;
  var m=document.querySelector(".mnav-more");
  if(m){
    var b=m.querySelector(".mnav-more-trigger");
    function set(open){m.setAttribute("data-open",open?"true":"false");m.classList.toggle("open",open);b.setAttribute("aria-expanded",open?"true":"false");}
    b.addEventListener("click",function(e){e.stopPropagation();set(m.getAttribute("data-open")!=="true");});
    document.addEventListener("click",function(e){if(!m.contains(e.target))set(false);});
    document.addEventListener("keydown",function(e){if(e.key==="Escape")set(false);});
  }
  var tb=document.getElementById("themeBtn");
  if(tb) tb.addEventListener("click",function(){
    var cur=root.getAttribute("data-theme")||"dark";
    var next=cur==="light"?"dark":"light";
    root.setAttribute("data-theme",next);
    try{localStorage.setItem("mbd-theme",next);}catch(e){}
  });
  var fb=document.getElementById("fsBtn");
  if(fb){
    if(root.getAttribute("data-fs")==="lg") fb.classList.add("on");
    fb.addEventListener("click",function(){
      var on=root.getAttribute("data-fs")!=="lg";
      if(on){root.setAttribute("data-fs","lg");fb.classList.add("on");}
      else{root.removeAttribute("data-fs");fb.classList.remove("on");}
      try{localStorage.setItem("mbd-fs",on?"lg":"");}catch(e){}
    });
  }
  var top=document.getElementById("topBtn");
  if(top){
    var sync=function(){top.classList.toggle("show",window.scrollY>600);};
    window.addEventListener("scroll",sync,{passive:true});sync();
    top.addEventListener("click",function(){window.scrollTo({top:0,behavior:"smooth"});});
  }
})();
</script>"""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
<link rel="canonical" href="{esc(url)}">{alternates}
<meta property="og:site_name" content="{esc(site["title"])}">
<meta property="og:type" content="website">
<meta property="og:locale" content="en_US">
<meta property="og:locale:alternate" content="zh_CN">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(logo)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(logo)}">
<link rel="alternate" type="text/plain" href="{base}/llms-en.txt" title="llms-en.txt">
<link rel="alternate" type="text/plain" href="{base}/llms.txt" title="llms.txt">
<link rel="alternate" type="text/plain" href="{base}/llms-full.txt" title="llms-full.txt">
<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
<link rel="dns-prefetch" href="https://raw.githubusercontent.com">
<link rel="stylesheet" href="{esc(css)}">
<link rel="icon" type="image/png" href="{esc(favicon)}">
<script>try{{var t=localStorage.getItem("mbd-theme");if(t)document.documentElement.setAttribute("data-theme",t);var f=localStorage.getItem("mbd-fs");if(f)document.documentElement.setAttribute("data-fs",f);}}catch(e){{}}</script>
<script src="{esc(img_fb)}"></script>
{head_extra}
</head>
<body class="en-page">
{header}
{fab}
<div class="wrap" id="main" tabindex="-1">
{body}
{footer}
</div>
<script defer src="{motion}"></script>
{script}
</body>
</html>
"""


def _fx_ticker(pairs: list[tuple[str, int]], head: str = "INDEX / TOP JOURNALS") -> str:
    """Decorative index marquee for the English landing page (aria-hidden, not indexed)."""
    if not pairs:
        return ""
    cells = "".join(
        f'<span class="fx-ticker-item">{esc(label)}<i>{count}</i></span>'
        f'<span class="fx-ticker-dot" aria-hidden="true"></span>'
        for label, count in pairs
    )
    group = f'<span class="fx-ticker-group">{cells}</span>'
    return (f'<div class="fx-ticker" aria-hidden="true"><span class="fx-ticker-head">{esc(head)}</span>'
            f'<div class="fx-ticker-view"><div class="fx-ticker-track">{group}{group}</div></div></div>\n')


def build_home(cfg: dict, items: list[dict], weekly_index: list[dict] | None) -> str:
    en = load_en()
    site = en["site"]
    home = en["home"]
    ordered = sorted(items, key=lambda p: (str(p.get("published") or p.get("year") or ""),
                                           str(p.get("id") or "")), reverse=True)
    sample = ordered[:12]
    latest = max((str(p.get("added") or "") for p in items), default="")
    journal_ct = Counter(str(p.get("journal")).strip() for p in items if (p.get("journal") or "").strip())
    type_ct = Counter(_display_type(p) for p in items if _display_type(p))
    n_journals = len(journal_ct)
    n_weekly = len(weekly_index or [])

    cards = []
    for p in sample:
        title = (p.get("title") or "").strip()
        journal = (p.get("journal") or "").strip()
        badge = _journal_badge(p)
        ty = _display_type(p)
        ty_html = f'<span class="c-ty" title="{esc(ty)}">{esc(ty)}</span>' if ty else ""
        ctb = (p.get("cover_thumb") or "").strip()
        cov = _cover_src(p)
        ctw, cth = int(p.get("cover_thumb_w") or 0), int(p.get("cover_thumb_h") or 0)
        if ctb:
            dims = f' width="{ctw}" height="{cth}"' if ctw and cth else ""
            cov_html = (f'<span class="c-covbox"><img class="c-cov" src="{esc(ctb)}" data-full="{esc(cov)}"{dims} '
                        f'alt="{esc(title)} — cover" loading="lazy"></span>')
        elif cov:
            cov_html = (f'<span class="c-covbox"><img class="c-cov" src="{esc(cov)}" '
                        f'alt="{esc(title)} — cover" loading="lazy"></span>')
        else:
            cov_html = f'<span class="c-ph">{esc(badge)}</span>'
        authors = _authors_preview(p.get("authors") or [])
        doi = str(p.get("doi") or "").strip()
        doi_link = (f'<a href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI ↗</a>'
                    if doi else "")
        meta = " · ".join(x for x in [str(p.get("year") or ""), str(p.get("published") or "")] if x)
        cards.append(
            f'<article class="en-paper"><a class="card" href="/{esc(p["id"])}/" title="{esc(title)}">'
            f'{cov_html}<span class="c-cap"><span class="c-meta">{ty_html}'
            f'<span class="c-j" title="{esc(journal)}">{esc(badge)}</span></span>'
            f'<span class="c-t">{esc(title)}</span>'
            + (f'<span class="c-authors">{esc(authors)}</span>' if authors else '')
            + f'</span></a><div class="en-paper-meta"><span>{esc(meta)}</span>{doi_link}</div></article>'
        )
    paper_grid = "\n".join(cards)

    def chips(counter: Counter, kind: str) -> str:
        vals = sorted(counter.items(), key=lambda kv: (-kv[1], str(kv[0])))
        return "".join(
            f'<a class="en-chip" href="/?{kind}={esc(quote(str(label), safe=""))}">{esc(str(label))}<b>{n}</b></a>'
            for label, n in vals
        )

    journal_chips = chips(journal_ct, "journal")
    type_chips = chips(type_ct, "type")

    body = f"""<header class="site en-hero">
  <p class="kicker">{esc(home["kicker"])}</p>
  <h1 class="home-title"><img class="logo" src="/assets/logo-sm.png?v={asset_ver('logo-sm.png')}" alt="MacroBiodiv logo">{esc(site["title"])}</h1>
  <p class="lede">{esc(home["lede"])}</p>
  <div class="en-actions">
    <a class="en-btn primary" href="/">{esc(home["cta_primary"])}<span class="arr">→</span></a>
    <a class="en-btn" href="/en/about/">{esc(home["cta_secondary"])}<span class="arr">→</span></a>
  </div>
  <ul class="en-stats">
    <li><b>{len(items)}</b><span>{esc(home["stat_1_label"])}</span></li>
    <li><b>{n_journals}</b><span>{esc(home["stat_2_label"])}</span></li>
    <li><b>{n_weekly}</b><span>{esc(home["stat_3_label"])}</span></li>
    <li><b>2</b><span>{esc(home["stat_4_label"])}</span></li>
  </ul>
  <p style="margin:14px 0 0;font-family:var(--mono);font-size:var(--fs-xs);color:var(--faint)">{esc(home["updated"])} {esc(latest)}</p>
</header>

{_fx_ticker(journal_ct.most_common(8), "INDEX / TOP JOURNALS")}
<section class="en-section" id="papers" aria-labelledby="recent-h">
  <div class="en-sec-head">
    <div><h2 id="recent-h">{esc(home["recent_title"])}</h2></div>
    <p>{esc(home["recent_desc"])}</p>
  </div>
  <div class="en-papers">
{paper_grid}
  </div>
  <p style="margin:22px 0 0"><a class="en-sec-link" href="/">{esc(home["recent_link"])}</a></p>
</section>

<section class="en-section" id="browse" aria-labelledby="browse-h">
  <div class="en-sec-head">
    <div><h2 id="browse-h">{esc(home["taxonomy_title"])}</h2></div>
    <p>{esc(home["taxonomy_desc"])}</p>
  </div>
  <h3 class="en-subhead">{esc(home["journal_heading"])}</h3>
  <div class="en-chips">{journal_chips}</div>
  <h3 class="en-subhead">{esc(home["type_heading"])}</h3>
  <div class="en-chips">{type_chips}</div>
</section>

<section class="en-section" id="inside" aria-labelledby="inside-h">
  <div class="en-sec-head">
    <div><h2 id="inside-h">{esc(home["features_title"])}</h2></div>
    <p>{esc(home["features_desc"])}</p>
  </div>
  <div class="en-features">
    <article class="en-feature"><span class="n">{esc(home["feature_1_no"])}</span><h3>{esc(home["feature_1_title"])}</h3><p>{esc(home["feature_1_text"])}</p></article>
    <article class="en-feature"><span class="n">{esc(home["feature_2_no"])}</span><h3>{esc(home["feature_2_title"])}</h3><p>{esc(home["feature_2_text"])}</p></article>
    <article class="en-feature"><span class="n">{esc(home["feature_3_no"])}</span><h3>{esc(home["feature_3_title"])}</h3><p>{esc(home["feature_3_text"])}</p><a href="/en/about/">{esc(home["feature_3_link"])}</a></article>
  </div>
</section>"""

    base = _base(cfg)
    ld_site = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "@id": base + "/#website",
        "name": cfg.get("title", "MacroBiodiv"),
        "alternateName": "Macroecology & biodiversity literature index",
        "url": base + "/",
        "description": site["meta_description"],
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website",
                     "name": "zbhgis", "url": "https://www.zbhgis.com/en"},
        "publisher": _AUTHOR_EN,
    }
    ld_col = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "@id": base + "/en/#page",
        "name": "MacroBiodiv — literature index",
        "description": site["home_description"],
        "url": base + "/en/",
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                     "name": "MacroBiodiv", "url": base + "/"},
        "hasPart": {
            "@type": "ItemList",
            "name": "All papers in MacroBiodiv",
            "numberOfItems": len(ordered),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1,
                 "name": (p.get("title") or "").strip() or p.get("id"),
                 "url": f"{base}/{p['id']}/"}
                for i, p in enumerate(ordered)
            ],
        },
    }
    return _en_shell(cfg, en, title=site["title_tag"], desc=site["meta_description"],
                     path="/en/", body=body, active="home",
                     head_extra=_json_ld(ld_site) + _json_ld(ld_col))


def build_about(cfg: dict) -> str:
    en = load_en()
    site = en["site"]
    about = en["about"]
    base = _base(cfg)
    src = ROOT / "content" / "about.en.md"
    doc = ""
    if src.exists():
        try:
            from render_md import parse_md
            _, doc, _, _ = parse_md(src.read_text(encoding="utf-8"))
        except ImportError:
            print("· English About: scripts/render_md.py missing, body skipped")
    doc = re.sub(r'<h2 id="doc-1" class="md-h1">.*?</h2>\n*', "", doc, count=1)
    updated = time.strftime("%Y-%m-%d", time.localtime(src.stat().st_mtime)) if src.exists() else ""
    body = f"""<header class="site en-hero en-about-hero">
  <p class="kicker">{esc(about["kicker"])}</p>
  <h1 class="spage-title">{esc(about["title"])}</h1>
  <p class="lede">{esc(about["lede"])}</p>
</header>
<div class="about-wrap">
<article class="about-body">{doc}</article>
<p class="en-updated">Last updated {esc(updated)}</p>
</div>"""
    ld_about = {
        "@context": "https://schema.org", "@type": "AboutPage",
        "name": "About MacroBiodiv",
        "url": base + "/en/about/",
        "description": site["about_description"],
        "inLanguage": "en",
        "mainEntity": _AUTHOR_EN,
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                     "name": "MacroBiodiv", "url": base + "/"},
    }
    ld_bc = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
            {"@type": "ListItem", "position": 2, "name": "About", "item": base + "/en/about/"},
        ],
    }
    return _en_shell(cfg, en, title=f'{about["title"]} — {site["subtitle"]}',
                     desc=site["about_description"], path="/en/about/", body=body,
                     active="about", head_extra=_json_ld(ld_about) + _json_ld(ld_bc))


def build_en_pages(cfg: dict, items: list[dict], weekly_index: list[dict] | None = None) -> None:
    """Write site/en/index.html and site/en/about/index.html."""
    en_dir = SITE / "en"
    about_dir = en_dir / "about"
    about_dir.mkdir(parents=True, exist_ok=True)
    (en_dir / "index.html").write_text(build_home(cfg, items, weekly_index), encoding="utf-8")
    (about_dir / "index.html").write_text(build_about(cfg), encoding="utf-8")
    print("· English pages: /en/ + /en/about/")
