#!/usr/bin/env python3
"""Inject the fixed language switcher at the top of every .fab rail (zh/en/es/fr)."""
from __future__ import annotations

import gzip
import hashlib
import html
import re
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SRC = ROOT / "assets_src"
DETAIL_SEG = "paper"  # zh /<id>/  <->  /<loc>/paper/<id>/

LOCALES = ("zh", "en", "es", "fr")
HREFLANG = {"zh": "zh-CN", "en": "en", "es": "es", "fr": "fr"}
NAMES = {"zh": "中文", "en": "English", "es": "Español", "fr": "Français"}
LABELS = {
    "zh": ("切换语言", "选择页面语言"),
    "en": ("Switch language", "Choose page language"),
    "es": ("Cambiar idioma", "Elegir idioma de la página"),
    "fr": ("Changer de langue", "Choisir la langue de la page"),
}
HOME = {"zh": "/", "en": "/en/", "es": "/es/", "fr": "/fr/"}
ICON = (
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" aria-hidden="true">'
    '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.7 2.7 4 6 4 9s-1.3 6.3-4 9'
    'c-2.7-2.7-4-6-4-9s1.3-6.3 4-9z"/></svg>'
)


def url_exists(loc: str, url: str) -> bool:
    if not url or not url.startswith("/") or ".." in url:
        return False
    path = urllib.parse.unquote(urllib.parse.urlsplit(url).path)
    inner = path.lstrip("/")
    base = SITE if loc == "zh" else SITE / loc
    if loc != "zh":
        if inner == loc or inner == loc + "/":
            inner = ""
        elif inner.startswith(loc + "/"):
            inner = inner[len(loc) + 1:]
        else:
            return False
    inner = inner.strip("/")
    if not inner:
        return (base / "index.html").is_file()
    cands = [base / inner]
    if path.endswith("/") or (base / inner).is_dir():
        cands.append(base / inner / "index.html")
    return any(c.is_file() for c in cands)


def file_url(path: Path) -> tuple[str, str]:
    rel = path.relative_to(SITE)
    parts = list(rel.parts)
    loc = parts[0] if parts and parts[0] in ("en", "es", "fr") else "zh"
    if loc != "zh":
        parts = parts[1:]
    if parts and parts[-1] == "index.html":
        parts = parts[:-1]
    inner = "/".join(parts)
    if parts and parts[-1] == "404.html":
        return loc, (f"/404.html" if loc == "zh" else f"/{loc}/404.html")
    if loc == "zh":
        return loc, "/" + inner + "/" if inner else "/"
    return loc, f"/{loc}/" + inner + "/" if inner else f"/{loc}/"


def alternate_links(html_text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for tag in re.findall(r"<link\b[^>]*>", html_text, flags=re.I):
        if not re.search(r"\brel=[\"'][^\"']*\balternate\b", tag, flags=re.I):
            continue
        mh = re.search(r"\bhreflang=[\"']([^\"']+)[\"']", tag, flags=re.I)
        mu = re.search(r"\bhref=[\"']([^\"']+)[\"']", tag, flags=re.I)
        if not mh or not mu:
            continue
        lang = mh.group(1).strip().lower()
        code = "zh" if lang.startswith("zh") else lang.split("-")[0]
        if code not in LOCALES or code in out:
            continue
        href = mu.group(1).strip()
        if not href:
            continue
        parsed = urllib.parse.urlsplit(href)
        path = parsed.path or "/"
        if parsed.scheme and not path.startswith("/"):
            continue
        out[code] = path
    return out


def split_local(loc: str, url: str) -> list[str]:
    inner = urllib.parse.unquote(urllib.parse.urlsplit(url).path).strip("/")
    if loc != "zh":
        if inner == loc:
            inner = ""
        elif inner.startswith(loc + "/"):
            inner = inner[len(loc) + 1:]
    return [x for x in inner.split("/") if x]


def fallback_links(loc: str, url: str) -> dict[str, str]:
    segs = split_local(loc, url)
    # 404 -> locale home
    if segs and segs[-1] == "404.html":
        return {code: HOME[code] for code in LOCALES}
    # detail page: zh /<id>/ <-> /<loc>/figure/<id>/
    detail_id = ""
    if loc == "zh" and len(segs) == 1 and re.fullmatch(r"[0-9a-f]{6,16}", segs[0]):
        detail_id = segs[0]
    elif loc != "zh" and len(segs) == 2 and segs[0] == DETAIL_SEG and segs[1]:
        detail_id = segs[1]
    inner = "/".join(segs)
    out: dict[str, str] = {}
    for code in LOCALES:
        if detail_id:
            out[code] = f"/{detail_id}/" if code == "zh" else f"/{code}/{DETAIL_SEG}/{detail_id}/"
        elif code == "zh":
            out[code] = "/" + inner + "/" if inner else "/"
        else:
            out[code] = f"/{code}/" + inner + "/" if inner else f"/{code}/"
    return out


def page_lang_links(html_text: str, loc: str, url: str) -> dict[str, str]:
    alts = alternate_links(html_text)
    fb = fallback_links(loc, url)
    out: dict[str, str] = {}
    for code in LOCALES:
        cand = alts.get(code)
        if cand and url_exists(code, cand):
            out[code] = cand
        else:
            cand = fb.get(code) or HOME[code]
            if not url_exists(code, cand):
                cand = HOME[code]
            out[code] = cand
    out[loc] = url
    return out


def widget_html(loc: str, links: dict[str, str]) -> str:
    title, menu_label = LABELS[loc]
    items = []
    for code in LOCALES:
        cur = ' aria-current="true"' if code == loc else ""
        href = html.escape(links[code], quote=True)
        items.append(
            f'<a role="menuitem" href="{href}" hreflang="{HREFLANG[code]}" lang="{HREFLANG[code]}"{cur}>'
            f'<span>{NAMES[code]}</span><span class="lang-fab-code" aria-hidden="true">{code.upper()}</span></a>'
        )
    return (
        '<details class="lang-fab" data-lang-fab>'
        f'<summary class="tbtn lang-fab-btn" title="{title}" aria-label="{title}" aria-haspopup="menu" aria-controls="lang-fab-menu" aria-expanded="false">{ICON}</summary>'
        f'<div class="lang-fab-menu" id="lang-fab-menu" role="menu" aria-label="{menu_label}">{"".join(items)}</div>'
        "</details>"
    )


RAIL_SEARCH_LABEL = {
    "zh": "全站搜索",
    "en": "Search the site",
    "es": "Buscar en el sitio",
    "fr": "Rechercher sur le site",
}
RAIL_HOME_LABEL = {
    "zh": "返回首页",
    "en": "Home",
    "es": "Inicio",
    "fr": "Accueil",
}
SEARCH_ICON = (
    '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" aria-hidden="true">'
    '<circle cx="7" cy="7" r="4.2"/><path d="M10.2 10.2 14 14"/></svg>'
)
HOME_ICON = (
    '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2.5 8 8 3l5.5 5M4 7v6h8V7"/></svg>'
)


def _rail_kind(el: str) -> str:
    head = el[: el.find(">") + 1]
    cls = re.search(r'class="([^"]*)"', head)
    cls = cls.group(1) if cls else ""
    ident = re.search(r'id="([^"]*)"', head)
    ident = ident.group(1) if ident else ""
    href = re.search(r'href="([^"]*)"', head)
    href = href.group(1) if href else ""
    if "lang-fab" in cls:
        return "lang"
    if "tbtn-fs" in cls or ident == "fsBtn":
        return "fs"
    if ident == "themeBtn":
        return "theme"
    if ident == "topBtn":
        return "top"
    if "github.com" in href:
        return "github"
    if href and "search" in href:
        return "search"
    if href and re.fullmatch(r"/(?:(?:en|es|fr)/)?", href):
        return "home"
    return "other"


def normalize_rail(text: str, loc: str) -> str:
    """Unify every .fab rail to the same item set and order across zh/en/es/fr:
    lang (injected separately) -> search -> home -> github -> A -> theme -> top."""
    m = re.search(r'<div class="fab"[^>]*>', text)
    if not m:
        return text
    end = text.find("</div>", m.end())
    if end == -1:
        return text
    inner = text[m.end():end]
    buckets: dict[str, list[str]] = {k: [] for k in ("lang", "search", "home", "github", "fs", "theme", "top", "other")}
    for match in re.finditer(r"<(a|button)\b[^>]*>[\s\S]*?</\1>", inner, flags=re.I):
        el = match.group(0)
        buckets[_rail_kind(el)].append(el)
    if not buckets["search"]:
        prefix = "" if loc == "zh" else f"/{loc}"
        label = html.escape(RAIL_SEARCH_LABEL[loc], quote=True)
        buckets["search"].append(
            f'<a class="tbtn" href="{prefix}/search/" title="{label}" aria-label="{label}">{SEARCH_ICON}</a>'
        )
    if not buckets["home"]:
        label = html.escape(RAIL_HOME_LABEL[loc], quote=True)
        buckets["home"].append(
            f'<a class="tbtn" href="{HOME[loc]}" title="{label}" aria-label="{label}">{HOME_ICON}</a>'
        )
    parts = []
    for key in ("search", "home", "github", "fs", "theme", "top"):
        if buckets[key]:
            parts.append(buckets[key][0])
    parts.extend(buckets["other"])
    new_inner = "\n" + "\n".join(parts) + "\n"
    return text[: m.end()] + new_inner + text[end:]


def make_version_syncer(assets: Path):
    """Bring stale ?v= hashes in preserved es/fr pages in line with current assets."""
    cache: dict[str, str] = {}
    pat = re.compile(r'(["\'(\\s])(/?assets/([A-Za-z0-9._-]+)\\?v=)([0-9a-fA-F]{6,12})'.replace('\\\\', '\\'))

    def sync(text: str) -> str:
        def repl(m: re.Match[str]) -> str:
            name = m.group(3)
            f = assets / name
            if not f.is_file():
                return m.group(0)
            if name not in cache:
                cache[name] = hashlib.sha1(f.read_bytes()).hexdigest()[:8]
            return m.group(1) + m.group(2) + cache[name]
        return pat.sub(repl, text)
    return sync


def inject_rail_lang() -> dict[str, int]:
    assets = SITE / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    css = (SRC / "lang-fab.css").read_bytes()
    js = (SRC / "lang-fab.js").read_bytes()
    (assets / "lang-fab.css").write_bytes(css)
    (assets / "lang-fab.js").write_bytes(js)
    css_v = hashlib.sha1(css).hexdigest()[:8]
    js_v = hashlib.sha1(js).hexdigest()[:8]
    for name, data in (("lang-fab.css", css), ("lang-fab.js", js)):
        with (assets / (name + ".gz")).open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as gz:
            gz.write(data)

    sync_versions = make_version_syncer(assets)
    css_tag = f'<link rel="stylesheet" href="/assets/lang-fab.css?v={css_v}">'
    js_tag = f'<script src="/assets/lang-fab.js?v={js_v}" defer></script>'
    stats = {"pages": 0, "injected": 0, "skipped": 0, "gz": 0}
    for path in sorted(SITE.rglob("*.html")):
        rel_parts = path.relative_to(SITE).parts
        if "og" in rel_parts or "md" in rel_parts:
            continue
        text = path.read_text(encoding="utf-8")
        if '<div class="fab"' not in text:
            stats["skipped"] += 1
            continue
        stats["pages"] += 1
        loc, url = file_url(path)
        links = page_lang_links(text, loc, url)
        widget = widget_html(loc, links)

        text = re.sub(r'\s*<link[^>]+href="/assets/lang-fab\.css[^"]*"[^>]*>', "", text, count=1)
        text = re.sub(r'\s*<script[^>]+src="/assets/lang-fab\.js[^"]*"[^>]*></script>', "", text, count=1)
        text = re.sub(r'<details class="lang-fab"[\s\S]*?</details>\s*', "", text, count=1)
        text = normalize_rail(text, loc)
        m = re.search(r'<div class="fab"[^>]*>', text)
        if not m or "</head>" not in text or "</body>" not in text:
            stats["skipped"] += 1
            continue
        text = text[:m.end()] + "\n" + widget + text[m.end():]
        text = text.replace("</head>", css_tag + "\n</head>", 1)
        text = text.replace("</body>", js_tag + "\n</body>", 1)
        text = sync_versions(text)
        path.write_text(text, encoding="utf-8", newline="")
        gz_path = path.with_name(path.name + ".gz")
        if gz_path.exists():
            with gz_path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, compresslevel=6, mtime=0) as gz:
                gz.write(text.encode("utf-8"))
            stats["gz"] += 1
        stats["injected"] += 1
    return stats


if __name__ == "__main__":
    s = inject_rail_lang()
    print(f"[rail-lang] injected={s['injected']} skipped={s['skipped']} gz={s['gz']}")
