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
import html
import json
import re
import time
from urllib.parse import quote

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
I18N_EN = ROOT / "i18n" / "en.json"
from img_dims import cover_size  # noqa: E402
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
    "alternateName": "ZBHGIS Geoscience",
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
        {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website", "name": "ZBHGIS", "url": "https://www.zbhgis.com/"},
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


def _local_cover_dims(p: dict) -> tuple[int, int]:
    cov = (p.get("cover") or "").strip()
    return cover_size(cov, ROOT) or (0, 0)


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
              active: str = "", head_extra: str = "", zh_path: str = "",
              body_class: str = "en-page", scripts: str = "",
              og_image: str = "", og_image_alt: str = "", og_type: str = "website",
              og_image_dims: tuple[int, int] | None = None,
              robots: str = "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1",
              canonical: bool = True) -> str:
    base = _base(cfg)
    nav = en["nav"]
    site = en["site"]
    url = base + path
    zh_path = zh_path or {"/en/": "/", "/en/about/": "/about/", "/en/weekly/": "/weekly/"}.get(path, "")
    zh_href = zh_path or "/"
    alternates = ""
    if zh_path:
        alternates = (
            f'\n<link rel="alternate" hreflang="en" href="{esc(url)}">'
            f'\n<link rel="alternate" hreflang="zh-CN" href="{esc(base + zh_path)}">'
            f'\n<link rel="alternate" hreflang="x-default" href="{esc(base + zh_path)}">'
        )
    logo = f'{base}/assets/logo.png?v={asset_ver("logo.png")}'
    og_img = og_image or logo
    og_img_alt = og_image_alt or title
    og_dims = ""
    if og_image_dims and og_image_dims[0] and og_image_dims[1]:
        og_dims = (f'\n<meta property="og:image:width" content="{int(og_image_dims[0])}">'
                   f'\n<meta property="og:image:height" content="{int(og_image_dims[1])}">')
    locale_alt = '\n<meta property="og:locale:alternate" content="zh_CN">' if zh_path else ""
    canonical_tag = f'<link rel="canonical" href="{esc(url)}">' if canonical else ""
    logo_sm = f'/assets/logo-sm.png?v={asset_ver("logo-sm.png")}'
    favicon = f'/assets/favicon.png?v={asset_ver("favicon.png")}'
    css = f'/assets/style.css?v={asset_ver("style.css")}'
    img_fb = f'/assets/img-fallback.js?v={asset_ver("img-fallback.js")}'
    motion = f'/assets/motion.js?v={asset_ver("motion.js")}'
    home_attr = ' data-active="true" aria-current="page"' if active == "home" else ' data-active="false"'
    lib_attr = ' data-active="true" aria-current="page"' if active in ("library", "paper") else ' data-active="false"'
    weekly_attr = ' data-active="true" aria-current="page"' if active in ("weekly", "week") else ' data-active="false"'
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
<li><a class="mnav-link"{lib_attr} href="/en/papers/">{esc(nav.get("library", "Library"))}</a></li>
<li><a class="mnav-link"{weekly_attr} href="/en/weekly/">{esc(nav.get("weekly", "Weekly"))}</a></li>
<li><a class="mnav-link"{about_attr} href="/en/about/">{esc(nav["about"])}</a></li>
<li><a class="mnav-link" href="https://www.zbhgis.com/en" target="_blank" rel="noopener">{esc(nav["main"])}</a></li>
<li><a class="mnav-link" href="{esc(zh_href)}" hreflang="zh-CN" lang="zh-CN">{esc(nav["language_zh"])}</a></li>
<li class="mnav-more" data-open="false"><button type="button" class="mnav-link mnav-more-trigger" aria-haspopup="true" aria-expanded="false">{esc(nav["more"])}<svg class="mnav-more-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" d="M6 9l6 6 6-6"/></svg></button><ul class="mnav-dd mnav-more-dd">{more_items}</ul></li>
</ul>
<details class="mnav-m">
<summary class="mnav-icon" title="{esc(nav["menu"])}" aria-label="{esc(nav["menu"])}">{_icon("menu")}</summary>
<ul class="mnav-dd">
<li><a href="/en/">{esc(nav["home"])}</a></li>
<li><a href="/en/papers/">{esc(nav.get("library", "Library"))}</a></li>
<li><a href="/en/weekly/">{esc(nav.get("weekly", "Weekly"))}</a></li>
<li><a href="/en/about/">{esc(nav["about"])}</a></li>
<li><a href="{esc(zh_href)}" hreflang="zh-CN" lang="zh-CN">{esc(nav["language_zh"])}</a></li>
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
<a class="tbtn" href="/en/search/" title="Search the site" aria-label="Search the site"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2 14 14"/></svg></a>
<a class="tbtn" href="/en/" title="{esc(nav["home"])}" aria-label="{esc(nav["home"])}"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 8 8 3l5.5 5M4 7v6h8V7"/></svg></a>
<a class="tbtn" href="https://github.com/{esc(cfg.get("owner") or "zbhgis")}/{esc(cfg["repo"])}" target="_blank" rel="noopener" title="{esc(nav["github"])}" aria-label="{esc(nav["github"])}">{_icon("github")}</a>
<button type="button" class="tbtn tbtn-fs" id="fsBtn" title="{esc(nav["font"])}" aria-label="{esc(nav["font"])}">A</button>
<button type="button" class="tbtn" id="themeBtn" title="{esc(nav["theme"])}" aria-label="{esc(nav["theme"])}"><svg class="ic-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true"><circle cx="12" cy="12" r="3.6"/><path stroke-linecap="round" d="M12 2.8v2.2m0 14v2.2M21.2 12H19M5 12H2.8m14.5 6.2-1.6-1.6M8.3 8.3 6.7 6.7m10.8 0-1.6 1.6M8.3 15.7l-1.6 1.6"/></svg><svg class="ic-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M20.354 15.354A9 9 0 0 1 8.646 3.646 9.003 9.003 0 0 0 12 21a9.003 9.003 0 0 0 8.354-5.646z"/></svg></button>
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
<meta name="robots" content="{esc(robots)}">
{canonical_tag}{alternates}
<meta property="og:site_name" content="{esc(site["title"])}">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:locale" content="en_US">{locale_alt}
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(url)}">
<meta property="og:image" content="{esc(og_img)}">{og_dims}
<meta property="og:image:alt" content="{esc(og_img_alt)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_img)}">
<meta name="twitter:image:alt" content="{esc(og_img_alt)}">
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
<body class="{esc(body_class)}">
{header}
{fab}
<div class="wrap" id="main" tabindex="-1">
{body}
{footer}
</div>
<script defer src="{motion}"></script>
{scripts}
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


def _full_gallery_card(p: dict) -> str:
    title = (p.get("title") or "").strip() or str(p.get("id") or "")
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
        lw, lh = _local_cover_dims(p)
        cdims = f' width="{lw}" height="{lh}"' if lw and lh else ""
        cov_html = (f'<span class="c-covbox"><img class="c-cov" src="{esc(cov)}"{cdims} '
                    f'alt="{esc(title)} — cover" loading="lazy" decoding="async"></span>')
    else:
        cov_html = f'<span class="c-ph">{esc(badge or "—")}</span>'
    return (f'<a class="card" href="/en/paper/{esc(p["id"])}/" title="{esc(title)}">{cov_html}\n'
            f'  <span class="c-cap"><span class="c-meta">{ty_html}'
            f'<span class="c-j" title="{esc(journal)}">{esc(badge)}</span></span>\n'
            f'  <span class="c-t">{esc(title)}</span></span>\n</a>')


def _full_gallery_chips(values: Counter, key: str) -> str:
    items = []
    for name, n in sorted(values.items(), key=lambda kv: (-kv[1], str(kv[0]))):
        items.append(f'<button type="button" class="chip" data-v="{esc(name)}" aria-pressed="false">'
                     f'{esc(str(name))}<i class="n">{n}</i></button>')
    return (f'<div class="chips" data-key="{key}">\n'
            f'  <div class="chips-row">\n    ' + "\n    ".join(items) + '\n  </div>\n'
            f'  <div class="chips-row chips-act-row">\n'
            f'    <button type="button" class="chip chip-act" data-act="all">All</button>\n'
            f'    <button type="button" class="chip chip-act" data-act="invert">Invert</button>\n'
            f'  </div>\n'
            f'</div>')


def build_full_gallery_home(cfg: dict, items: list[dict], weekly_index: list[dict] | None = None) -> str:
    """English homepage with the same interactive gallery as the Chinese root."""
    en = load_en()
    site = en["site"]
    base = _base(cfg)
    ordered = sorted(items, key=lambda p: (str(p.get("published") or p.get("year") or ""),
                                           str(p.get("id") or "")), reverse=True)
    journal_counter: Counter = Counter()
    type_counter: Counter = Counter()
    tag_counter: Counter = Counter()
    for p in ordered:
        j = p.get("journal") or ""
        if j:
            journal_counter[j] += 1
        ty = _display_type(p)
        if ty:
            type_counter[ty] += 1
        for t in p.get("tags") or []:
            tag_counter[str(t)] += 1
    first_page = ordered[:30]
    cards = "\n".join(_full_gallery_card(p) for p in first_page)
    pg_ico_l = ('<svg class="ico ico-l" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M10 3 5 8l5 5"/></svg>')
    pg_ico_r = ('<svg class="ico ico-r" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
                'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<path d="M6 3l5 5-5 5"/></svg>')
    ghsvg = ('<svg viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
             '<path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg>')
    tag_row = (f'<div class="fgroup"><span class="flabel">Tags</span>{_full_gallery_chips(tag_counter, "tag")}</div>\n'
               if tag_counter else '')
    ticker = _fx_ticker(journal_counter.most_common(8), "INDEX / JOURNAL INDEX")
    body = f"""<header class="site">
  <p class="kicker">TOOLS · MACROBIODIV</p>
  <h1 class="home-title"><img class="logo" src="/assets/logo-sm.png?v={asset_ver('logo-sm.png')}" alt="MacroBiodiv logo">{esc(site["title"])}</h1>
  <a class="gh-note" href="https://github.com/{esc(cfg.get('owner') or 'zbhgis')}/{esc(cfg['repo'])}" rel="noopener" target="_blank" title="View data and index on GitHub">{ghsvg}<span>Literature data is stored on <b>GitHub</b>; <b>GitHub</b> access is required to view it (open the repository).</span></a>
  <p class="lede">{esc(site["meta_description"])}</p>
</header>

{ticker}
<div class="toolbar">
  <span class="searchbox"><svg class="sic" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true"><circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2 14 14"/></svg><input id="q" class="search" type="search" placeholder="Search title / author / DOI / journal / keyword…" autocomplete="off"><button id="qBtn" type="button" title="Search" aria-label="Search">Search</button></span>
  <select id="perpage" aria-label="Items per page">
    <option value="20">20 per page</option>
    <option value="30" selected>30 per page</option>
    <option value="50">50 per page</option>
  </select>
  <button id="filterBtn" class="reset" aria-expanded="true" aria-controls="filters">Filters ▴</button>
  <button id="reset" class="reset">Reset filters</button>
</div>

<div id="filters">
{tag_row}<div class="fgroup"><span class="flabel">Journal</span>{_full_gallery_chips(journal_counter, "journal")}</div>
<div class="fgroup"><span class="flabel">Type</span>{_full_gallery_chips(type_counter, "type")}</div>
<div class="fgroup"><span class="flabel">Date</span><input type="date" id="f-from" class="dateinp" title="Filter by online publication date">
 <span class="flabel" style="min-width:auto">to</span>
<input type="date" id="f-to" class="dateinp" title="Filter by online publication date">
 <span class="flabel" style="min-width:auto;margin-left:18px">Sort</span>
 <span class="sorter" id="sortseg" role="group" aria-label="Sort" style="vertical-align:middle"><button type="button" data-sort="pub" aria-pressed="true" title="Publication date new → old"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 2.5v8M4.8 7.3 8 10.5l3.2-3.2M3 13.5h10"/></svg><span>Newest</span></button><button type="button" data-sort="pub_asc" aria-pressed="false" title="Publication date old → new"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M8 13.5v-8M4.8 8.7 8 5.5l3.2 3.2M3 2.5h10"/></svg><span>Oldest</span></button><button type="button" data-sort="rand" aria-pressed="false" title="Random order (reshuffled on each click)"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2.5 4.5h2.4l6.2 7h2.4M2.5 11.5h2.4l2-2.3M9.6 6.8l1.5-2.3h2.4M12.3 2.9l2.2 1.6-2.2 1.6M12.3 9.9l2.2 1.6-2.2 1.6"/></svg><span>Random</span></button></span></div>
</div>

<main class="grid" id="grid">
{cards}
</main>
<p class="empty" id="empty"{' style="display:block"' if not items else ''}>{'The library has no papers yet' if not items else 'No papers match the current filters'}</p>

<div class="pgbar">
  <button id="prev" type="button" title="Previous page">{pg_ico_l}Previous</button>
  <span id="pgnums"></span>
  <button id="next" type="button" title="Next page">Next{pg_ico_r}</button>
  <span class="info" id="pageinfo">{max(1, -(-len(ordered) // 30))} pages</span>
</div>

<script>window.MBD_PAGE = 30;</script>"""
    ld_site = {
        "@context": "https://schema.org", "@type": "WebSite",
        "@id": base + "/#website", "name": site["title"], "alternateName": "Macroecology & Biodiversity Literature",
        "url": base + "/en/", "description": site["home_description"], "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": "https://www.zbhgis.com/#website",
                     "name": "zbhgis", "url": "https://www.zbhgis.com/en"},
    }
    ld_col = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "@id": base + "/en/#page", "name": "All papers in MacroBiodiv",
        "description": site["home_description"], "url": base + "/en/", "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website", "name": "MacroBiodiv", "url": base + "/"},
        "hasPart": {"@type": "ItemList", "name": "All papers in MacroBiodiv",
                    "numberOfItems": len(ordered),
                    "itemListElement": [
                        {"@type": "ListItem", "position": i + 1,
                         "name": (p.get("title") or "").strip() or p.get("id"),
                         "url": f"{base}/en/paper/{p['id']}/"}
                        for i, p in enumerate(ordered)]},
    }
    scripts = (
        f'<script src="/assets/papers-data.js?v={asset_ver("papers-data.js")}"></script>\n'
        f'<script defer src="/assets/papers.en.js?v={asset_ver("papers.en.js")}"></script>'
    )
    return _en_shell(cfg, en, title=site["title_tag"], desc=site["meta_description"],
                     path="/en/", body=body, active="home", body_class="",
                     head_extra=_json_ld(ld_site) + _json_ld(ld_col), scripts=scripts)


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
            lw, lh = _local_cover_dims(p)
            cdims = f' width="{lw}" height="{lh}"' if lw and lh else ""
            cov_html = (f'<span class="c-covbox"><img class="c-cov" src="{esc(cov)}"{cdims} '
                f'alt="{esc(title)} — cover" loading="lazy" decoding="async"></span>')
        else:
            cov_html = f'<span class="c-ph">{esc(badge)}</span>'
        authors = _authors_preview(p.get("authors") or [])
        doi = str(p.get("doi") or "").strip()
        doi_link = (f'<a href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI ↗</a>'
                    if doi else "")
        meta = " · ".join(x for x in [str(p.get("year") or ""), str(p.get("published") or "")] if x)
        cards.append(
            f'<article class="en-paper"><a class="card" href="/en/paper/{esc(p["id"])}/" title="{esc(title)}">'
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
            f'<a class="en-chip" href="/en/papers/?{kind}={esc(quote(str(label), safe=""))}">{esc(str(label))}<b>{n}</b></a>'
            for label, n in vals
        )

    journal_chips = chips(journal_ct, "journal")
    type_chips = chips(type_ct, "type")

    body = f"""<header class="site en-hero">
  <p class="kicker">{esc(home["kicker"])}</p>
  <h1 class="home-title"><img class="logo" src="/assets/logo-sm.png?v={asset_ver('logo-sm.png')}" alt="MacroBiodiv logo">{esc(site["title"])}</h1>
  <p class="lede">{esc(home["lede"])}</p>
  <div class="en-actions">
    <a class="en-btn primary" href="/en/papers/">{esc(home["cta_primary"])}<span class="arr">→</span></a>
    <a class="en-btn" href="/en/about/">{esc(home["cta_secondary"])}<span class="arr">→</span></a>
    <a class="en-btn" href="/en/statistics/">Library Statistics<span class="arr">→</span></a>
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
  <p style="margin:22px 0 0"><a class="en-sec-link" href="/en/papers/">{esc(home["recent_link"])}</a></p>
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
                 "url": f"{base}/en/paper/{p['id']}/"}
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


def build_stats_en(cfg: dict, items: list[dict]) -> str:
    """Static English statistics overview (/en/statistics/), no Chinese copy."""
    en = load_en()
    base = _base(cfg)
    journal_ct = Counter(str(p.get("journal") or "").strip() for p in items if (p.get("journal") or "").strip())
    type_ct = Counter(_display_type(p) for p in items if _display_type(p))
    year_ct = Counter(str(p.get("year") or "").strip() for p in items if str(p.get("year") or "").strip())
    kw_ct = Counter(str(k).strip() for p in items for k in (p.get("keywords") or []) if str(k).strip())
    weekly_dir = ROOT / "content" / "en" / "weekly"
    n_weekly = len(list(weekly_dir.glob("*.md"))) if weekly_dir.is_dir() else 0

    def chips(items_, param, top=None, sort_counts=True):
        rows = sorted(items_, key=lambda kv: (-kv[1] if sort_counts else str(kv[0]).lower()))
        if top:
            rows = rows[:top]
        return "".join(
            f'<a class="en-chip" href="/en/papers/?{param}={esc(quote(str(k), safe=""))}">'
            f'{esc(str(k))}<b>{v}</b></a>' for k, v in rows
        )

    year_rows = sorted(year_ct.items(), key=lambda kv: kv[0], reverse=True)
    year_html = "".join(
        f'<span class="en-chip" style="cursor:default">{esc(y)}<b>{n}</b></span>' for y, n in year_rows
    )
    body = f"""<header class="site en-hero">
  <p class="kicker">MACROBIODIV · STATISTICS</p>
  <h1 class="spage-title">Library Statistics</h1>
  <p class="lede">A statistical overview of the MacroBiodiv corpus: {len(items)} papers, {len(journal_ct)} journals, {len(year_ct)} publication years and {len(kw_ct)} keywords.</p>
</header>

<section class="en-section" aria-labelledby="st-overview">
  <div class="en-sec-head"><div><h2 id="st-overview">Overview</h2></div>
    <p>All figures are computed from the current English paper metadata at build time.</p></div>
  <div class="st-hero">
    <div class="st-tile st-tc1"><b>{len(items)}</b><span>papers</span></div>
    <div class="st-tile st-tc2"><b>{len(journal_ct)}</b><span>journals</span></div>
    <div class="st-tile st-tc3"><b>{len(kw_ct)}</b><span>keywords</span></div>
    <div class="st-tile st-tc4"><b>{n_weekly}</b><span>weekly issues</span></div>
  </div>
</section>

<section class="en-section" aria-labelledby="st-journals">
  <div class="en-sec-head"><div><h2 id="st-journals">Top journals</h2></div>
    <p>Click a journal to filter the English library.</p></div>
  <div class="en-chips">{chips(journal_ct.items(), "journal", top=15)}</div>
</section>

<section class="en-section" aria-labelledby="st-types">
  <div class="en-sec-head"><div><h2 id="st-types">Article types</h2></div></div>
  <div class="en-chips">{chips(type_ct.items(), "type")}</div>
</section>

<section class="en-section" aria-labelledby="st-years">
  <div class="en-sec-head"><div><h2 id="st-years">Publication years</h2></div></div>
  <div class="en-chips">{year_html}</div>
</section>

<section class="en-section" aria-labelledby="st-keywords">
  <div class="en-sec-head"><div><h2 id="st-keywords">Frequent keywords</h2></div>
    <p>Top keywords assigned by the source databases.</p></div>
  <div class="en-chips">{chips(kw_ct.items(), "q", top=40, sort_counts=True)}</div>
</section>

<p class="en-source-note">Looking for a specific paper? <a href="/en/papers/">Search the English library</a> or browse the <a href="/en/weekly/">weekly digest archive</a>.</p>"""
    ld = {
        "@context": "https://schema.org", "@type": "WebPage",
        "@id": base + "/en/statistics/#webpage", "url": base + "/en/statistics/",
        "name": "Library Statistics — MacroBiodiv",
        "description": f"Statistics for {len(items)} macroecology and biodiversity papers: journals, article types, years and keywords.",
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website", "name": cfg["title"], "url": base + "/"},
    }
    bc = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
            {"@type": "ListItem", "position": 2, "name": "Statistics", "item": base + "/en/statistics/"},
        ],
    }
    return _en_shell(cfg, en, title="Library Statistics — Macroecology & Biodiversity Literature | MacroBiodiv",
                     desc=f"Statistics for {len(items)} macroecology and biodiversity papers: journals, article types, years and keywords.",
                     path="/en/statistics/", body=body, active="stats",
                     zh_path="/statistics/", head_extra=_json_ld(ld) + _json_ld(bc))


def build_search_en(cfg: dict) -> str:
    """English full-library search page (/en/search/), noindex like /search/."""
    en = load_en()
    body = """<header class="site en-hero">
  <p class="kicker">MACROBIODIV · SEARCH</p>
  <h1 class="spage-title">Search the Library</h1>
  <p class="lede">Search all 421 English-indexed papers by title, author, journal, article type, year or DOI.</p>
</header>
<section class="en-section" aria-label="Library search">
  <form class="en-search-form" role="search" onsubmit="return false">
    <label class="sr-only" for="enSearchQ">Search papers</label>
    <input id="enSearchQ" class="search" type="search" placeholder="Search title, author, journal, DOI…" autocomplete="off">
  </form>
  <p class="en-lib-count" id="enSearchCount" aria-live="polite">Start typing to search the library.</p>
  <div class="en-record-grid" id="enSearchResults"></div>
</section>
<script src="/assets/papers-data.js?v=__V__"></script>
<script>
(function(){
  var data = Array.isArray(window.MBD_DATA) ? window.MBD_DATA : [];
  var q = document.getElementById('enSearchQ');
  var count = document.getElementById('enSearchCount');
  var box = document.getElementById('enSearchResults');
  if (!q || !box || !data.length) return;
  function esc(s){ return String(s == null ? '' : s).replace(/[&<>"']/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]; }); }
  function run(){
    var terms = q.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
    var hits = terms.length ? data.filter(function(p){
      var hay = [p.te, p.t || '', p.a, p.j, p.pt, p.y, p.doi].join(' ').toLowerCase();
      return terms.every(function(t){ return hay.indexOf(t) >= 0; });
    }) : [];
    if (!terms.length) { count.textContent = 'Start typing to search the library.'; box.innerHTML = ''; return; }
    count.textContent = hits.length + ' result' + (hits.length === 1 ? '' : 's');
    box.innerHTML = hits.slice(0, 60).map(function(p){
      return '<a class="en-record" href="/en/paper/' + encodeURIComponent(p.id) + '/">' +
        '<p class="en-record-meta">' + esc(p.j || '') + ' · ' + esc(p.y || '') + ' · ' + esc(p.pt || '') + '</p>' +
        '<h3>' + esc(p.te || p.t || '') + '</h3>' +
        '<p class="en-record-authors">' + esc(p.a || '') + '</p></a>';
    }).join('') + (hits.length > 60 ? '<p class="en-source-note">Showing the first 60 results; refine your query to narrow them down.</p>' : '');
  }
  q.addEventListener('input', run);
  run();
})();
</script>"""
    body = body.replace("__V__", asset_ver("papers-data.js"))
    return _en_shell(cfg, en, title="Search — MacroBiodiv",
                     desc="Search all macroecology and biodiversity papers in the English MacroBiodiv library.",
                     path="/en/search/", body=body, active="library",
                     robots="noindex, follow", canonical=False)


def _library_card(p: dict) -> str:
    """Server-rendered fallback card for the English library (same markup as JS cards)."""
    title = (p.get("title") or "").strip() or p.get("id", "")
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
        lw, lh = _local_cover_dims(p)
        cdims = f' width="{lw}" height="{lh}"' if lw and lh else ""
        cov_html = (f'<span class="c-covbox"><img class="c-cov" src="{esc(cov)}"{cdims} '
                    f'alt="{esc(title)} — cover" loading="lazy" decoding="async"></span>')
    else:
        cov_html = f'<span class="c-ph">{esc(badge)}</span>'
    authors = _authors_preview(p.get("authors") or [])
    doi = str(p.get("doi") or "").strip()
    doi_link = (f'<a href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">DOI ↗</a>'
                if doi else "")
    meta = " · ".join(x for x in [str(p.get("year") or ""), str(p.get("published") or "")] if x)
    return (
        f'<article class="en-paper"><a class="card" href="/en/paper/{esc(p["id"])}/" title="{esc(title)}">'
        f'{cov_html}<span class="c-cap"><span class="c-meta">{ty_html}'
        f'<span class="c-j" title="{esc(journal)}">{esc(badge)}</span></span>'
        f'<span class="c-t">{esc(title)}</span>'
        + (f'<span class="c-authors">{esc(authors)}</span>' if authors else "")
        + f'</span></a><div class="en-paper-meta"><span>{esc(meta)}</span>{doi_link}</div></article>'
    )


def build_library(cfg: dict, items: list[dict]) -> str:
    en = load_en()
    site = en["site"]
    lib = en["library"]
    base = _base(cfg)
    ordered = sorted(items, key=lambda p: (str(p.get("published") or p.get("year") or ""),
                                           str(p.get("id") or "")), reverse=True)
    initial = "\n".join(_library_card(p) for p in ordered[:24])
    body = f"""<header class="site en-lib-hero">
  <p class="kicker">{esc(lib["kicker"])}</p>
  <h1 class="spage-title">{esc(lib["title"])}</h1>
  <p class="lede">{esc(lib["lede"])}</p>
</header>
<section class="en-lib" aria-labelledby="en-lib-tools-title">
  <h2 id="en-lib-tools-title" class="skip">{esc(lib["search"])}</h2>
  <div class="en-lib-tools" role="search">
    <div class="en-field en-field-q"><label for="enPaperSearch">{esc(lib["search"])}</label>
      <input id="enPaperSearch" type="search" placeholder="{esc(lib["search_placeholder"])}" autocomplete="off" spellcheck="false"></div>
    <div class="en-field"><label for="enPaperJournal">{esc(lib["journal"])}</label><select id="enPaperJournal"><option value="">{esc(lib["all"])}</option></select></div>
    <div class="en-field"><label for="enPaperType">{esc(lib["type"])}</label><select id="enPaperType"><option value="">{esc(lib["all"])}</option></select></div>
    <div class="en-field"><label for="enPaperYear">{esc(lib["year"])}</label><select id="enPaperYear"><option value="">{esc(lib["all"])}</option></select></div>
    <div class="en-field"><label for="enPaperSort">{esc(lib["sort"])}</label><select id="enPaperSort">
      <option value="newest">{esc(lib["newest"])}</option><option value="oldest">{esc(lib["oldest"])}</option>
      <option value="title_az">{esc(lib["title_az"])}</option><option value="journal_az">{esc(lib["journal_az"])}</option>
      <option value="random">{esc(lib["random"])}</option></select></div>
    <button type="button" id="enPaperReset" class="en-btn en-lib-reset">{esc(lib["reset"])}</button>
  </div>
  <p class="en-lib-count" id="enPaperCount" aria-live="polite">{len(items)} {esc(lib["results"])}</p>
  <div id="enPaperGrid" class="en-papers en-lib-grid">{initial}</div>
  <nav id="enPaperPager" class="en-pager" aria-label="Pagination"></nav>
  <p class="en-source-note">{esc(en["paper"]["source_note"])}</p>
</section>"""
    ld_col = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "@id": base + "/en/papers/#page",
        "name": "MacroBiodiv — English paper library",
        "description": site["home_description"],
        "url": base + "/en/papers/",
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website", "name": "MacroBiodiv", "url": base + "/"},
        "mainEntity": {
            "@type": "ItemList", "name": "All papers in MacroBiodiv (English)",
            "numberOfItems": len(ordered),
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1,
                 "name": (p.get("title") or "").strip() or p.get("id"),
                 "url": f"{base}/en/paper/{p['id']}/"}
                for i, p in enumerate(ordered)
            ],
        },
    }
    ld_bc = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
            {"@type": "ListItem", "position": 2, "name": "Library", "item": base + "/en/papers/"},
        ],
    }
    cfg_json = json.dumps({"library": lib}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    scripts = (
        f'<script>window.MBD_EN = {cfg_json};</script>\n'
        f'<script src="/assets/papers-data.js?v={asset_ver("papers-data.js")}"></script>\n'
        f'<script defer src="/assets/en-papers.js?v={asset_ver("en-papers.js")}"></script>'
    )
    return _en_shell(cfg, en,
                     title=f'Paper Library — Macroecology & Biodiversity Literature | {site["title"]}',
                     desc=lib["lede"], path="/en/papers/", body=body, active="library",
                     head_extra=_json_ld(ld_col) + _json_ld(ld_bc), scripts=scripts)


def _paper_desc(p: dict) -> str:
    title = (p.get("title") or "").strip()
    ab = re.sub(r"\s+", " ", str(p.get("abstract") or "")).strip()
    if ab:
        return ab[:155].rsplit(" ", 1)[0] + "…" if len(ab) > 155 else ab
    bits = [title]
    if p.get("journal"):
        bits.append(str(p["journal"]).strip())
    if p.get("year"):
        bits.append(str(p["year"]))
    return " — ".join(bits) + " — MacroBiodiv English record"


def _paper_citation_html(p: dict, url: str, lang: str) -> str:
    """Highwire/Google Scholar citation meta tags for a paper record."""
    title = (p.get("title") or "").strip()
    authors = [str(a).strip() for a in (p.get("authors") or []) if str(a).strip()]
    rows: list[tuple[str, str]] = [("citation_title", title)]
    rows += [("citation_author", a) for a in authors]
    journal = (p.get("journal") or "").strip()
    if journal:
        rows.append(("citation_journal_title", journal))
    pub = str(p.get("published") or p.get("year") or "").strip()
    if pub:
        rows.append(("citation_publication_date", pub[:10].replace("-", "/")))
    doi = str(p.get("doi") or "").strip()
    if doi:
        rows.append(("citation_doi", doi))
    ab = re.sub(r"\s+", " ", str(p.get("abstract") or "")).strip()
    if ab:
        rows.append(("citation_abstract", ab))
    rows += [("citation_fulltext_html_url", url), ("citation_language", lang)]
    return "\n".join(f'<meta name="{esc(k)}" content="{esc(v)}">' for k, v in rows if v)


def build_paper_detail(cfg: dict, p: dict) -> str:
    en = load_en()
    site = en["site"]
    paper = en["paper"]
    base = _base(cfg)
    pid = str(p["id"])
    title = (p.get("title") or "").strip() or pid
    journal = (p.get("journal") or "").strip()
    badge = _journal_badge(p)
    ty = _display_type(p)
    year = str(p.get("year") or "").strip()
    authors = [str(a).strip() for a in (p.get("authors") or []) if str(a).strip()]
    authors_text = ", ".join(authors)
    abstract = re.sub(r"\s+", " ", str(p.get("abstract") or "")).strip()
    keywords = [str(k).strip() for k in (p.get("keywords") or []) if str(k).strip()]
    doi = str(p.get("doi") or "").strip()
    cov = _cover_src(p)
    cover_abs = cov if cov.startswith(("http://", "https://")) else (base + cov if cov else "")
    pub = str(p.get("published") or "").strip()
    online = str(p.get("published_online") or "").strip()
    added = str(p.get("added") or "").strip()
    volume = str(p.get("volume") or "").strip()
    issue = str(p.get("issue") or "").strip()
    pages = str(p.get("pages") or "").strip()
    vol_issue = " / ".join(x for x in [volume, issue] if x)
    cite_year = f" ({year})." if year else "."
    citation = f"{authors_text or '—'}{cite_year} {title}. {journal or '—'}." + (f" https://doi.org/{doi}" if doi else "")

    meta_rows = []
    def row(label, val, raw=False):
        if not val:
            return
        meta_rows.append(f'<div class="en-meta-row"><dt>{esc(label)}</dt><dd>{val if raw else esc(val)}</dd></div>')
    row(paper["journal"], journal)
    row(paper["type"], ty)
    row(paper["published"], pub)
    row(paper["online"], online)
    row(paper["added"], added)
    row(paper["volume"], vol_issue)
    row(paper["pages"], pages)
    row(paper["doi"], f'<a href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">{esc(doi)} ↗</a>' if doi else "", raw=True)

    kw_html = "".join(f'<span class="en-kw">{esc(k)}</span>' for k in keywords)
    cov_disp = (p.get("cover_disp") or "").strip()
    cdw, cdh = int(p.get("cover_disp_w") or 0), int(p.get("cover_disp_h") or 0)
    if cov_disp and cdw and cdh:
        cover_img = (f'<img src="{esc(cov_disp)}" width="{cdw}" height="{cdh}" '
                     f'data-lightbox-src="{esc(cov)}" alt="{esc(title)} — cover or graphical abstract" '
                     f'loading="eager" decoding="async">')
    else:
        lw, lh = _local_cover_dims(p)
        if not (lw and lh):
            lw = int(p.get("cover_thumb_w") or 0)
            lh = int(p.get("cover_thumb_h") or 0)
        cdims = f' width="{lw}" height="{lh}"' if lw and lh else ""
        cover_img = (f'<img src="{esc(cov)}"{cdims} '
                     f'alt="{esc(title)} — cover or graphical abstract" loading="eager" decoding="async">')
    cover_html = (f'<figure class="en-record-cover">{cover_img}'
                  f'<figcaption>{esc(badge)} · {esc(journal)}</figcaption></figure>') if cov else ""
    actions = []
    if doi:
        actions.append(f'<a class="en-btn primary" href="https://doi.org/{esc(doi)}" target="_blank" rel="noopener">{esc(paper["open_doi"])}</a>')
    actions.append(f'<a class="en-btn" href="{esc("/en/papers/?journal=" + quote(journal, safe=""))}">{esc(paper["more_journal"])}</a>')
    actions.append(f'<a class="en-btn" href="/en/papers/">{esc(paper["back"])}</a>')

    body = f"""<article class="en-record">
  <header class="en-record-head">
    <p class="kicker">{esc(paper["kicker"])}</p>
    <p class="en-record-back"><a href="/en/papers/">{esc(paper["back"])}</a></p>
    <h1>{esc(title)}</h1>
    <p class="en-record-authors">{esc(authors_text)}</p>
    <p class="en-record-meta"><span class="c-ty">{esc(ty)}</span><span>{esc(journal)}</span><span>{esc(year)}</span></p>
    <div class="en-actions">{''.join(actions)}</div>
  </header>
  <div class="en-record-grid">
    {cover_html}
    <div class="en-record-body">
      <section class="en-record-sec"><h2>{esc(paper["abstract"])}</h2>
        <p class="en-abstract">{esc(abstract or paper["no_abstract"])}</p></section>
      {f'<section class="en-record-sec"><h2>{esc(paper["keywords"])}</h2><div class="en-kws">{kw_html}</div></section>' if kw_html else ''}
      <section class="en-record-sec"><h2>{esc(paper["metadata"])}</h2><dl class="en-meta">{''.join(meta_rows)}</dl></section>
      <section class="en-record-sec"><h2>{esc(paper["citation"])}</h2><p class="en-citation">{esc(citation)}</p></section>
      <p class="en-source-note">{esc(paper["source_note"])}</p>
    </div>
  </div>
</article>"""

    ld_article = {
        "@context": "https://schema.org", "@type": "ScholarlyArticle",
        "headline": title, "name": title,
        "url": f"{base}/en/paper/{pid}/",
        "inLanguage": "en",
        "mainEntityOfPage": f"{base}/en/paper/{pid}/",
        "author": [{"@type": "Person", "name": a} for a in authors] or None,
        "datePublished": pub or year or None,
        "isPartOf": {"@type": "Periodical", "name": journal} if journal else None,
        "identifier": {"@type": "PropertyValue", "propertyID": "DOI", "value": doi} if doi else None,
        "sameAs": f"https://doi.org/{doi}" if doi else None,
        "image": cover_abs or None,
        "description": abstract or None,
        "publisher": _AUTHOR_EN,
    }
    ld_article = {k: v for k, v in ld_article.items() if v is not None}
    ld_bc = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
            {"@type": "ListItem", "position": 2, "name": "Library", "item": base + "/en/papers/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": f"{base}/en/paper/{pid}/"},
        ],
    }
    title_tag = f"{title} — {journal} ({year}) | MacroBiodiv" if journal and year else f"{title} | MacroBiodiv"
    paper_url = f"{base}/en/paper/{pid}/"
    lb_scripts = (
        f'<script src="/assets/image-lightbox.js?v={asset_ver("image-lightbox.js")}"></script>\n'
        '<script>document.addEventListener("DOMContentLoaded",function(){'
        'try{if(window.ImageLightbox)window.ImageLightbox.attachImageLightbox('
        'document.body,{exclude:".mnav-brand img"})}catch(e){}});</script>'
    )
    return _en_shell(cfg, en, title=title_tag, desc=_paper_desc(p),
                     path=f"/en/paper/{pid}/", body=body, active="paper",
                     zh_path=f"/{pid}/",
                     og_type="article",
                     og_image=cover_abs,
                     og_image_alt=f"{title} — cover or graphical abstract" if cover_abs else "",
                     scripts=lb_scripts,
                     head_extra=_json_ld(ld_article) + _json_ld(ld_bc)
                     + "\n" + _paper_citation_html(p, paper_url, "en"))


_WK_ICO_LEFT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>'
_WK_ICO_RIGHT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18l6-6-6-6"/></svg>'
_WK_ICO_DOC = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>'
_WK_ICO_CLOCK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>'
_WK_ICO_USER = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>'


def build_weekly_en(cfg: dict, en: dict) -> list[str]:
    """Build English weekly digests (/en/weekly/ + /en/weekly/<slug>/) from
    translated Markdown under content/en/weekly/*.md."""
    import shutil
    from render_md import parse_md

    src = ROOT / "content" / "en" / "weekly"
    if not src.is_dir():
        return []
    base = _base(cfg)
    wk_dims = {}
    wk_dims_path = ROOT / "meta" / "wk-img-dims.json"
    if wk_dims_path.exists():
        try:
            raw = json.loads(wk_dims_path.read_text(encoding="utf-8"))
            wk_dims = {k: v for k, v in raw.items() if v and v[0] and v[1]}
        except Exception:
            wk_dims = {}
    posts: list[dict] = []
    for md in sorted(src.glob("*.md")):
        text = md.read_text(encoding="utf-8")
        meta, doc, toc, plain = parse_md(text, alt_ctx=str(md.stem), dims=wk_dims)
        doc = doc.replace(" · 图 ", " · Figure ")
        h1 = next((txt for lv, hid, txt in toc if hid == "doc-1"), "")
        title = str(meta.get("title") or "").strip() or h1 or md.stem
        slug = str(meta.get("slug") or "").strip() or md.stem
        date = str(meta.get("date") or "")[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            date = ""
        month = str(meta.get("month") or "").strip()
        period = str(meta.get("period") or date).strip()
        summary = str(meta.get("summary") or "").strip()
        doc = re.sub(r'<h2 id="doc-1" class="md-h1">.*?</h2>\n*', "", doc, count=1)
        toc = [t for t in toc if t[1] != "doc-1"]
        words = len(plain)
        reading = max(1, -(-words // 200))
        first_img = re.search(r'<p class="wk-img"><img src="([^"]+)"', doc)
        og_image = html.unescape(first_img.group(1)) if first_img else ""
        posts.append({
            "slug": slug, "title": title, "date": date, "month": month,
            "period": period, "doc": doc, "toc": toc, "words": words,
            "reading": reading, "summary": summary, "og_image": og_image,
        })
    if not posts:
        return []
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)

    def side_nav(cur: str) -> str:
        rows = "".join(
            f'<a class="wk-side-link" data-active="{str(q["slug"] == cur).lower()}" '
            f'href="../{q["slug"]}/">{esc(q["title"])}</a>' for q in posts)
        return (f'<aside class="wk-side"><div class="wk-side-in"><nav class="wk-side-nav">'
                f'<div class="wk-side-hd">Issues</div>{rows}</nav></div></aside>')

    def pn_cell(pn: dict | None, to_next: bool) -> str:
        if not pn:
            return '<span class="wk-pn-empty" aria-hidden="true"></span>'
        cls = "wk-pn wk-pn-to-next" if to_next else "wk-pn"
        ico, lbl = ((_WK_ICO_RIGHT, "Next issue") if to_next else (_WK_ICO_LEFT, "Previous issue"))
        return (f'<a class="{cls}" href="../{pn["slug"]}/"><span class="wk-pn-dir">'
                f'{lbl}{ico}</span><span class="wk-pn-ttl">{esc(pn["title"])}</span></a>')

    scripts = (
        f'<script defer src="/assets/image-lightbox.js?v={asset_ver("image-lightbox.js")}"></script>\n'
        f'<script defer src="/assets/article-toc.js?v={asset_ver("article-toc.js")}"></script>\n'
        '<script>document.addEventListener("DOMContentLoaded",function(){'
        'try{if(window.ImageLightbox)window.ImageLightbox.attachImageLightbox('
        'document.body,{exclude:".mnav-brand img"})}catch(e){}});</script>'
    )
    detail_root = SITE / "en" / "weekly"
    shutil.rmtree(detail_root, ignore_errors=True)
    (detail_root).mkdir(parents=True, exist_ok=True)

    for i, p in enumerate(posts):
        tags = f'<span class="wk-tag">{esc(p["month"])}</span>' if p["month"] else ""
        prev_p = posts[i - 1] if i > 0 else None
        next_p = posts[i + 1] if i + 1 < len(posts) else None
        toc_rows = "".join(
            f'<a class="wk-toc-link" data-lv="{lv}" href="#{hid}">{esc(txt)}</a>'
            for lv, hid, txt in p["toc"])
        body = f"""<div class="wk-shell">
{side_nav(p["slug"])}
<main class="wk-main"><article>
<h1 class="wk-deco wk-h1">{esc(p["title"])}</h1>
<div class="wk-tagsrow">{tags}</div>
<div class="wk-meta"><a href="https://github.com/zbhgis" target="_blank" rel="noopener" title="Author on GitHub">{_WK_ICO_USER}ZBHGIS</a><span>{_WK_ICO_DOC}{p["words"]} words</span><span>{_WK_ICO_CLOCK}about {p["reading"]} min read</span></div>
<div class="wk-dates"><span>Issue period <time datetime="{esc(p["date"])}">{esc(p["period"])}</time></span></div>
<div class="wk-content">{p["doc"]}</div>
<nav class="wk-prevnext" aria-label="Issue navigation">{pn_cell(prev_p, False)}{pn_cell(next_p, True)}</nav>
</article></main>
<aside class="wk-toc"><div class="wk-toc-in"><h4 class="wk-side-hd">On this page</h4><nav>{toc_rows}</nav></div></aside>
</div>"""
        issue_no = p["slug"].rsplit("-", 1)[-1]
        week_desc = (f"{p['summary']} — issue #{issue_no}, {p['period']}." if p["summary"]
                     else f"{p['title']} — issue #{issue_no}, {p['period']}.")
        ld_w = {
            "@context": "https://schema.org", "@type": "BlogPosting",
            "@id": base + f"/en/weekly/{p['slug']}/#article",
            "headline": p["title"], "description": week_desc,
            "datePublished": p["date"] or None, "dateModified": p["date"] or None,
            "inLanguage": "en",
            "url": base + f"/en/weekly/{p['slug']}/",
            "mainEntityOfPage": {"@type": "WebPage", "@id": base + f"/en/weekly/{p['slug']}/"},
            "author": _AUTHOR_EN,
            "publisher": {"@type": "Organization", "name": cfg["title"], "url": base,
                          "logo": {"@type": "ImageObject", "url": base + "/assets/logo.png"},
                          "founder": _AUTHOR_EN},
            "isPartOf": {"@type": "WebSite", "@id": base + "/#website",
                         "name": cfg["title"], "url": base + "/"},
            "image": p["og_image"] or None,
            "articleSection": "Weekly Digest",
            "keywords": "macroecology, biodiversity, weekly digest, Nature, Science, Cell",
        }
        ld_w = {k: v for k, v in ld_w.items() if v is not None}
        ld_bc = {
            "@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
                {"@type": "ListItem", "position": 2, "name": "Weekly Digest", "item": base + "/en/weekly/"},
                {"@type": "ListItem", "position": 3, "name": p["title"], "item": base + f"/en/weekly/{p['slug']}/"},
            ],
        }
        html_txt = _en_shell(cfg, en, title=f'{p["title"]} — MacroBiodiv Weekly Digest',
                             desc=week_desc, path=f"/en/weekly/{p['slug']}/",
                             body=body, active="week", zh_path=f"/weekly/{p['slug']}/",
                             og_type="article", og_image=p["og_image"] or "",
                             og_image_alt=p["title"],
                             head_extra=_json_ld(ld_w) + _json_ld(ld_bc), scripts=scripts)
        d = detail_root / p["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(html_txt, encoding="utf-8")

    groups: dict[str, dict] = {}
    for p in posts:
        key = p["date"][:7] or "0000-00"
        groups.setdefault(key, {"label": p["month"] or p["date"][:7] or "Undated", "items": []})
        groups[key]["items"].append(p)
    ordered = sorted(groups.items(), key=lambda kv: kv[0], reverse=True)
    chips = "".join(
        f'<a class="wk-btn" href="#m-{key}">{esc(g["label"])} <span class="n">{len(g["items"])}</span></a>'
        for key, g in ordered)
    sections = ""
    for key, g in ordered:
        rows = ""
        for p in g["items"]:
            rows += (f'<a class="wk-line" href="{p["slug"]}/"><span class="wk-line-in">'
                     f'<span class="wk-line-main"><h3 class="wk-line-ttl">{esc(p["title"])}</h3>'
                     f'<p class="wk-line-sum">{esc(p["summary"])}</p></span>'
                     f'<span class="wk-line-side"><span class="wk-line-tags">'
                     f'<span class="wk-tag">{esc(p["month"])}</span></span>'
                     f'<span class="wk-line-date">{esc(p["date"])}</span></span></span></a>')
        sections += (f'<section class="wk-group" id="m-{key}">'
                     f'<div class="wk-label"><span>{esc(g["label"])}</span>'
                     f'<span class="wk-label-right">{len(g["items"])} issues</span></div>{rows}</section>')
    n_week = len(posts)
    body = f"""<header class="site">
  <p class="kicker">MACROBIODIV · WEEKLY</p>
  <h1 class="spage-title">Weekly Digest</h1>
  <p class="lede">Weekly picks from Nature, Science and Cell on large-scale biodiversity research — {n_week} issues in English. Click an issue to read the full digest.</p>
</header>

<div class="wk-quicknav">{chips}</div>
<div class="wk-groups">{sections}</div>"""
    col = {
        "@context": "https://schema.org", "@type": "CollectionPage",
        "@id": base + "/en/weekly/#page", "name": "MacroBiodiv Weekly Digest",
        "headline": "Weekly Digest — MacroBiodiv", "url": base + "/en/weekly/",
        "description": f"Weekly picks from Nature, Science and Cell on large-scale biodiversity research — {n_week} issues in English.",
        "inLanguage": "en",
        "isPartOf": {"@type": "WebSite", "@id": base + "/#website", "name": cfg["title"], "url": base + "/"},
        "hasPart": {"@type": "ItemList", "name": "Weekly Digest issues", "numberOfItems": n_week,
                    "itemListElement": [
                        {"@type": "ListItem", "position": j + 1, "name": p["title"],
                         "url": base + f"/en/weekly/{p['slug']}/"} for j, p in enumerate(posts)]},
    }
    bc = {
        "@context": "https://schema.org", "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": base + "/en/"},
            {"@type": "ListItem", "position": 2, "name": "Weekly Digest", "item": base + "/en/weekly/"},
        ],
    }
    (detail_root / "index.html").write_text(
        _en_shell(cfg, en, title=f"Weekly Digest — Macroecology & Biodiversity Literature | {en['site']['title']}",
                  desc=f"Weekly picks from Nature, Science and Cell on large-scale biodiversity research — {n_week} issues in English.",
                  path="/en/weekly/", body=body, active="weekly",
                  zh_path="/weekly/", head_extra=_json_ld(col) + _json_ld(bc)),
        encoding="utf-8")
    print(f"· English weekly digest: /en/weekly/ + {n_week} issues")
    return [f"/en/weekly/{p['slug']}/" for p in posts]


def build_404_en(cfg: dict) -> str:
    """English 404 page (/en/404.html); root 404.html hands /en/* misses here."""
    en = load_en()
    body = """<header class="site en-hero">
  <p class="kicker">404 · PAGE NOT FOUND</p>
  <h1 class="spage-title">Page not found</h1>
  <p class="lede">The address may have changed or never existed.</p>
  <p class="lede"><a href="/en/">Back to library home</a> · <a href="/en/search/">Search papers</a> · <a href="/en/papers/">Browse papers</a></p>
</header>"""
    return _en_shell(cfg, en, title="Page not found — MacroBiodiv", desc="The requested page could not be found.",
                     path="/en/404.html", body=body, robots="noindex, follow", canonical=False)


def build_en_pages(cfg: dict, items: list[dict], weekly_index: list[dict] | None = None) -> None:
    """Write English pages: /en/, /en/about/, /en/papers/ and /en/paper/<id>/."""
    import shutil
    en_dir = SITE / "en"
    about_dir = en_dir / "about"
    papers_dir = en_dir / "papers"
    about_dir.mkdir(parents=True, exist_ok=True)
    papers_dir.mkdir(parents=True, exist_ok=True)
    (en_dir / "index.html").write_text(build_full_gallery_home(cfg, items, weekly_index), encoding="utf-8")
    (about_dir / "index.html").write_text(build_about(cfg), encoding="utf-8")
    (papers_dir / "index.html").write_text(build_library(cfg, items), encoding="utf-8")
    weekly_urls = build_weekly_en(cfg, load_en())
    stats_dir = en_dir / "statistics"
    stats_dir.mkdir(parents=True, exist_ok=True)
    (stats_dir / "index.html").write_text(build_stats_en(cfg, items), encoding="utf-8")
    search_dir = en_dir / "search"
    search_dir.mkdir(parents=True, exist_ok=True)
    (search_dir / "index.html").write_text(build_search_en(cfg), encoding="utf-8")
    (en_dir / "404.html").write_text(build_404_en(cfg), encoding="utf-8")
    detail_root = en_dir / "paper"
    shutil.rmtree(detail_root, ignore_errors=True)
    for p in items:
        d = detail_root / str(p["id"])
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(build_paper_detail(cfg, p), encoding="utf-8")
    print(f"· English pages: /en/ + /en/about/ + /en/papers/ + /en/statistics/ + /en/weekly/ + {len(items)} paper records")
