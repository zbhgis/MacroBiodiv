#!/usr/bin/env python3
"""Post-build SEO/i18n normalization: reciprocal four-language hreflang,
concise overlong titles/descriptions (audit limits: title <= 75, desc <= 175).

Idempotent. Runs on every generated HTML page (zh/en generated + es/fr static),
then syncs existing .gz siblings so nginx gzip_static stays consistent.
"""
from __future__ import annotations

import gzip
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
IS_GEO = ROOT.name == "GeoSciPlot"
SITE_URL = "https://geosciplot.zbhgis.com" if IS_GEO else "https://macrobiodiv.zbhgis.com"
DETAIL_SEG = "figure" if IS_GEO else "paper"

LOCALES = ("zh", "en", "es", "fr")
HREFLANG = {"zh": "zh-CN", "en": "en", "es": "es", "fr": "fr"}
TITLE_MAX = 65
DESC_MAX = 160

# GSC Image Metadata 告警修复（2027-01）：Organization.logo 的 ImageObject 补齐
# 创作者 / 版权 / 许可 / 授权页（自有品牌图，指向主站 About 的版权与许可说明）。
MAIN_LICENSE = {
    "zh": "https://www.zbhgis.com/about#licensing",
    "en": "https://www.zbhgis.com/en/about#licensing",
    "es": "https://www.zbhgis.com/es/acerca#licensing",
    "fr": "https://www.zbhgis.com/fr/a-propos#licensing",
}
OWN_CREATOR = {
    "@type": "Person",
    "@id": "https://www.zbhgis.com/about#person",
    "name": "ZBHGIS",
    "alternateName": "浩瀚地学",
    "url": "https://www.zbhgis.com/en/about",
}


def enrich_logo_images(doc: str, loc: str = "zh") -> tuple[str, int]:
    """Fill Image Metadata fields on the site logo ImageObject in every JSON-LD block."""
    lic = MAIN_LICENSE.get(loc, MAIN_LICENSE["zh"])
    notice = {
        "zh": "© 2027 MacroBiodiv / ZBHGIS。保留所有权利。",
        "en": "© 2027 MacroBiodiv / ZBHGIS. All rights reserved.",
        "es": "© 2027 MacroBiodiv / ZBHGIS. Todos los derechos reservados.",
        "fr": "© 2027 MacroBiodiv / ZBHGIS. Tous droits réservés.",
    }.get(loc, "© 2027 MacroBiodiv / ZBHGIS. All rights reserved.")
    pat = re.compile(
        r'(<script[^>]*type=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',
        re.S | re.I,
    )

    def fill(node: dict) -> bool:
        changed = False
        fields = {
            "creator": dict(OWN_CREATOR),
            "creditText": "MacroBiodiv / ZBHGIS",
            "copyrightNotice": notice,
            "license": lic,
            "acquireLicensePage": lic,
        }
        for k, v in fields.items():
            if not node.get(k):
                node[k] = v
                changed = True
        if node.get("copyrightNotice") != notice:
            node["copyrightNotice"] = notice
            changed = True
        return changed

    def walk(obj) -> bool:
        changed = False
        if isinstance(obj, dict):
            if obj.get("@type") == "ImageObject" and str(obj.get("url") or "").endswith("/assets/logo.png"):
                changed = fill(obj) or changed
            for v in obj.values():
                changed = walk(v) or changed
        elif isinstance(obj, list):
            for v in obj:
                changed = walk(v) or changed
        return changed

    def repl(m: re.Match) -> str:
        try:
            data = json.loads(m.group(2))
        except Exception:
            return m.group(0)
        if not walk(data):
            return m.group(0)
        out = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        return m.group(1) + out + m.group(3)

    new = pat.sub(repl, doc)
    return new, (1 if new != doc else 0)


# --------------------------------------------------------------------------
# path / language helpers (keep in sync with inject_rail_lang.py)
# --------------------------------------------------------------------------
def _load_rail_helpers():
    from inject_rail_lang import file_url, split_local, url_exists
    return file_url, split_local, url_exists


def _key_for(loc: str, url: str, split_local) -> tuple:
    segs = split_local(loc, url)
    if loc == "zh" and len(segs) == 1 and re.fullmatch(r"[0-9a-f]{6,16}", segs[0]):
        return ("detail", segs[0])
    if (loc != "zh" and len(segs) == 2 and segs[0] == DETAIL_SEG
            and re.fullmatch(r"[0-9a-f]{6,16}", segs[1])):
        return ("detail", segs[1])
    return ("path", tuple(segs))


def _url_for_key(key: tuple, code: str) -> str:
    if key[0] == "detail":
        return f"/{key[1]}/" if code == "zh" else f"/{code}/{DETAIL_SEG}/{key[1]}/"
    inner = "/".join(key[1])
    if code == "zh":
        return "/" + (inner + "/" if inner else "")
    return f"/{code}/" + (inner + "/" if inner else "")


def alternates_for(key: tuple, url_exists) -> list[tuple[str, str]]:
    urls: dict[str, str] = {}
    for code in LOCALES:
        cand = _url_for_key(key, code)
        if url_exists(code, cand):
            urls[code] = cand
    if len(urls) < 2:
        return []
    order = [c for c in LOCALES if c in urls]
    links = [(HREFLANG[c], urls[c]) for c in order]
    xdef = urls.get("en") or urls.get("zh") or urls[order[0]]
    links.append(("x-default", xdef))
    return links


def replace_hreflang(doc: str, links: list[tuple[str, str]]) -> str:
    if not links:
        return doc

    def _strip(m):
        tag = m.group(0)
        if (re.search(r'\brel=["\'][^"\']*\balternate\b', tag, re.I)
                and re.search(r'\bhreflang=', tag, re.I)):
            return ""
        return tag

    doc = re.sub(r"<link\b[^>]*>", _strip, doc, flags=re.I)
    block = "".join(
        f'<link rel="alternate" hreflang="{hl}" href="{SITE_URL}{href}">'
        for hl, href in links
    )
    m = re.search(r'<link\s+rel="canonical"[^>]*>', doc, re.I)
    if m:
        return doc[:m.end()] + block + doc[m.end():]
    m = re.search(r"</head>", doc, re.I)
    if m:
        return doc[:m.start()] + block + doc[m.start():]
    return doc


OG_LOCALE = {"zh": "zh_CN", "en": "en_US", "es": "es_ES", "fr": "fr_FR"}
HREFLANG_TO_OG = {"zh-CN": "zh_CN", "en": "en_US", "es": "es_ES", "fr": "fr_FR"}
SEARCH_PREFIX = {"zh": "", "en": "/en", "es": "/es", "fr": "/fr"}


def ensure_html_lang(doc: str, loc: str) -> tuple[str, bool]:
    """Keep the root <html lang> in sync with the localized directory."""
    code = HREFLANG.get(loc)
    if not code:
        return doc, False
    m = re.search(r"<html\b[^>]*>", doc, re.I)
    if not m:
        return doc, False
    tag = m.group(0)
    if re.search(r"\blang=[\"'][^\"']*[\"']", tag, re.I):
        new_tag = re.sub(r"\blang=[\"'][^\"']*[\"']", f'lang="{code}"', tag, count=1, flags=re.I)
    else:
        new_tag = tag[:-1] + f' lang="{code}">'
    if new_tag == tag:
        return doc, False
    return doc[:m.start()] + new_tag + doc[m.end():], True


def ensure_og_meta(doc: str, loc: str, links: list[tuple[str, str]]) -> tuple[str, bool]:
    """Ensure og:locale / og:locale:alternate / og:image:alt are complete.

    Core ZH pages historically had no og:locale at all and several EN/localized
    pages missed alternates; derive alternates from the resolved hreflang set so
    Open Graph and hreflang always agree.
    """
    own = OG_LOCALE.get(loc)
    if not own:
        return doc, False
    changed = False
    tag_re = r'<meta\b[^>]*property=["\']og:locale["\'][^>]*>'
    if re.search(tag_re, doc, re.I):
        def _repl_locale(m):
            nonlocal changed
            tag = m.group(0)
            if re.search(r'content=["\']' + re.escape(own) + r'["\']', tag, re.I):
                return tag
            changed = True
            if re.search(r'content=["\']', tag, re.I):
                return re.sub(r'content=["\'][^"\']*["\']', f'content="{own}"', tag, count=1, flags=re.I)
            return tag[:-1] + f' content="{own}">'

        doc = re.sub(tag_re, _repl_locale, doc, count=1, flags=re.I)
    else:
        new_tag = f'<meta property="og:locale" content="{own}">'
        anchor = (re.search(r'<meta\b[^>]*property=["\']og:site_name["\'][^>]*>', doc, re.I)
                  or re.search(r'<meta\b[^>]*property=["\']og:title["\'][^>]*>', doc, re.I))
        if anchor:
            doc = doc[:anchor.end()] + "\n" + new_tag + doc[anchor.end():]
            changed = True

    alts: list[str] = []
    if links:
        for hl, _href in links:
            og = HREFLANG_TO_OG.get(hl)
            if og and og != own and og not in alts:
                alts.append(og)
    else:
        # 没有 hreflang 互指的单语页（如 /rss/）不应声明不存在的其他语言版本
        stripped = re.sub(
            r'\n?<meta\b[^>]*property=["\']og:locale:alternate["\'][^>]*>',
            '', doc, flags=re.I,
        )
        if stripped != doc:
            doc = stripped
            changed = True
    if alts:
        stripped = re.sub(
            r'\n?<meta\b[^>]*property=["\']og:locale:alternate["\'][^>]*>',
            '', doc, flags=re.I,
        )
        if stripped != doc:
            doc = stripped
            changed = True
        alt_block = "".join(
            f'\n<meta property="og:locale:alternate" content="{og}">' for og in alts
        )
        m = re.search(r'<meta\b[^>]*property=["\']og:locale["\'][^>]*>', doc, re.I)
        if m:
            doc = doc[:m.end()] + alt_block + doc[m.end():]
            changed = True

    if not re.search(r'<meta\b[^>]*property=["\']og:image:alt["\']', doc, re.I):
        alt = ""
        tm = re.search(r'<meta\b[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']*)', doc, re.I)
        if tm:
            alt = html.unescape(tm.group(1))
        if not alt:
            tm = re.search(r'<title>(.*?)</title>', doc, re.S | re.I)
            if tm:
                alt = html.unescape(re.sub(r'<[^>]+>', '', tm.group(1))).strip()
        if alt:
            esc_alt = html.escape(alt, quote=True)
            img_m = re.search(r'<meta\b[^>]*property=["\']og:image["\'][^>]*>', doc, re.I)
            alt_tag = f'<meta property="og:image:alt" content="{esc_alt}">'
            if img_m:
                doc = doc[:img_m.end()] + "\n" + alt_tag + doc[img_m.end():]
            else:
                doc = doc.replace("</head>", alt_tag + "\n</head>", 1)
            changed = True
    return doc, changed


def ensure_web_site_search_action(doc: str, loc: str) -> tuple[str, bool]:
    """Add localized SearchAction to any WebSite JSON-LD node missing it."""
    prefix = SEARCH_PREFIX.get(loc)
    if prefix is None:
        return doc, False
    url_template = f"{SITE_URL}{prefix}/search/?q={{search_term_string}}"
    changed = False
    pattern = re.compile(
        r'(<script[^>]*type=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',
        re.S | re.I,
    )

    def _repl_script(m):
        nonlocal changed
        try:
            data = json.loads(m.group(2))
        except Exception:
            return m.group(0)
        if isinstance(data, list):
            nodes = data
        elif isinstance(data, dict) and isinstance(data.get("@graph"), list):
            nodes = data["@graph"]
        elif isinstance(data, dict):
            nodes = [data]
        else:
            return m.group(0)
        touched = False
        for node in nodes:
            if not isinstance(node, dict):
                continue
            typ = node.get("@type")
            is_site = (typ == "WebSite") or (isinstance(typ, list) and "WebSite" in typ)
            if is_site and not node.get("potentialAction"):
                node["potentialAction"] = {
                    "@type": "SearchAction",
                    "target": {"@type": "EntryPoint", "urlTemplate": url_template},
                    "query-input": "required name=search_term_string",
                }
                touched = True
        if not touched:
            return m.group(0)
        changed = True
        out = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
        return m.group(1) + out + m.group(3)

    doc = pattern.sub(_repl_script, doc)
    return doc, changed


# --------------------------------------------------------------------------
# metadata helpers
# --------------------------------------------------------------------------
def esc_len(text: str) -> int:
    return len(html.escape(text, quote=False))


def cut_text(text: str, max_chars: int) -> str:
    """Trim decoded text to fit escaped length <= max_chars, ellipsis if cut."""
    text = re.sub(r"\s+", " ", html.unescape(text)).strip()
    if esc_len(text) <= max_chars:
        return text
    if max_chars <= 1:
        return "…"[:max_chars]
    budget = max_chars - 1
    cut = text
    while cut and esc_len(cut) > budget:
        cut = cut[:-1]
    if " " in cut and len(cut) > 16:
        wb = cut.rstrip()
        sp = wb.rfind(" ")
        if sp >= budget * 0.55:
            cut = wb[:sp]
    cut = cut.rstrip(" ,;:—–-·(&")
    if not cut:
        return "…"[:max_chars]
    return cut + "…"


def replace_meta(doc: str, key: str, value: str) -> str:
    escaped = html.escape(value, quote=True)

    def _repl(m):
        tag = m.group(0)
        if not re.search(r'\b(?:name|property)=["\']' + re.escape(key) + r'["\']', tag, re.I):
            return tag
        if not re.search(r'\bcontent=["\']', tag, re.I):
            return tag
        return re.sub(
            r'(\bcontent=(["\'])).*?\2',
            lambda mm: mm.group(1) + escaped + mm.group(2),
            tag, count=1, flags=re.I | re.S,
        )

    return re.sub(r"<meta\b[^>]*>", _repl, doc, flags=re.I)


def set_title(doc: str, value: str) -> str:
    escaped = html.escape(value, quote=False)
    doc = re.sub(r"<title>.*?</title>", lambda _m: f"<title>{escaped}</title>",
                 doc, count=1, flags=re.S | re.I)
    doc = replace_meta(doc, "og:title", value)
    doc = replace_meta(doc, "twitter:title", value)
    return doc


def set_desc(doc: str, value: str) -> str:
    doc = replace_meta(doc, "description", value)
    doc = replace_meta(doc, "og:description", value)
    doc = replace_meta(doc, "twitter:description", value)
    return doc


# --------------------------------------------------------------------------
# concise copy overrides (core pages flagged by the audit)
# --------------------------------------------------------------------------
GEO_OVERRIDES = {
    "es/about/index.html": {
        "title": "Acerca de GeoSciPlot — Galería de referencia de figuras",
    },
    "es/figures/index.html": {
        "title": "Galería de figuras — Ciencias de la Tierra | GeoSciPlot",
    },
    "fr/about/index.html": {
        "title": "À propos de GeoSciPlot — Galerie de figures scientifiques",
    },
    "fr/guide/index.html": {
        "title": "Guides de cartographie — Figures scientifiques | GeoSciPlot",
    },
    "fr/figures/index.html": {
        "title": "Galerie de figures — Sciences de la Terre | GeoSciPlot",
    },
    "en/index.html": {
        "desc": ("GeoSciPlot is a curated gallery of figures from Earth-science papers. "
                 "Explore map layouts, colour palettes and source DOIs for figure design."),
    },
    "en/color-lab/index.html": {
        "desc": ("Crop a scientific figure to list its dominant colours as HEX/RGB, "
                 "replace a colour and preview colour-vision simulations in the browser. "
                 "Exports PNG."),
    },
}

MACRO_OVERRIDES = {
    "fr/index.html": {
        "title": "MacroBiodiv — Index de littérature scientifique",
    },
    "es/index.html": {
        "title": "MacroBiodiv — Índice de literatura científica",
    },
    "en/weekly/index.html": {
        "title": "Weekly Digest — Biodiversity Research | MacroBiodiv",
    },
    "en/papers/index.html": {
        "title": "Paper Library — Macroecology & Biodiversity | MacroBiodiv",
    },
    "es/about/index.html": {
        "title": "Acerca de MacroBiodiv — Índice de literatura científica",
    },
    "es/weekly/index.html": {
        "title": "Resumen semanal — Macroecología y biodiversidad | MacroBiodiv",
    },
    "es/statistics/index.html": {
        "title": "Estadísticas de la biblioteca — MacroBiodiv",
    },
    "fr/about/index.html": {
        "title": "À propos de MacroBiodiv — Index de littérature scientifique",
    },
    "fr/weekly/index.html": {
        "title": "Recueil hebdomadaire — Macroécologie | MacroBiodiv",
    },
    "fr/statistics/index.html": {
        "title": "Statistiques de la bibliothèque — MacroBiodiv",
    },
    "en/weekly/weekly-49/index.html": {
        "title": "Biodiversity Research Digest #49 | MacroBiodiv",
    },
    "en/statistics/index.html": {
        "title": "Library Statistics — MacroBiodiv",
    },
    "en/index.html": {
        "desc": ("MacroBiodiv is a weekly literature index for macroecology and "
                 "biodiversity: 421 papers from 20 journals with Crossref/OpenAlex metadata, "
                 "abstracts and DOIs."),
    },
}

GUIDE_SUFFIXES = (
    " — GeoSciPlot Guides",
    ": guías GeoSciPlot",
    " — Guides GeoSciPlot",
    " — Guías GeoSciPlot",
)


def weekly_title(rel: str) -> str | None:
    m = re.match(r"^(?:(en|es|fr)/)?weekly/weekly-(\d+)/index\.html$", rel)
    if not m:
        return None
    loc = m.group(1) or "zh"
    n = int(m.group(2))
    if loc == "en":
        return f"Weekly Digest #{n} — Biodiversity Research | MacroBiodiv"
    if loc == "es":
        return f"Resumen semanal n.º {n} — Biodiversidad | MacroBiodiv"
    if loc == "fr":
        return f"Recueil hebdomadaire n° {n} — Biodiversité | MacroBiodiv"
    return None


def macro_paper_title(doc: str, raw: str) -> str:
    """Rebuild a paper-detail title from the full <h1> so earlier truncation
    never compounds, while keeping the journal/site suffix when it fits."""
    h1m = re.search(r"<h1\b[^>]*>(.*?)</h1>", doc, re.S | re.I)
    head = ""
    if h1m:
        head = re.sub(r"<[^>]+>", " ", h1m.group(1))
        head = re.sub(r"\s+", " ", html.unescape(head)).strip()
    text = re.sub(r"\s+", " ", html.unescape(raw)).strip()
    if not head:
        return cut_text(text, TITLE_MAX)
    tail = " | MacroBiodiv"
    if " — " in text:
        maybe = text.rsplit(" — ", 1)[1].strip()
        if "MacroBiodiv" in maybe:
            tail = " — " + maybe
    avail = TITLE_MAX - esc_len(tail)
    if avail >= 40:
        cand = cut_text(head, avail) + tail
        if esc_len(cand) <= TITLE_MAX:
            return cand
    suffix = " | MacroBiodiv"
    return cut_text(head, TITLE_MAX - esc_len(suffix)) + suffix


def shorten_title(raw: str, rel: str, loc: str) -> str:
    text = re.sub(r"\s+", " ", html.unescape(raw)).strip()
    if esc_len(text) <= TITLE_MAX:
        return text
    # GeoSciPlot figure detail: "<tags> — Figure ... <id> | GeoSciPlot"
    if IS_GEO and " — " in text:
        tags, tail = text.rsplit(" — ", 1)
        if re.search(r"(figure|figura|图件|圖)", tail, re.I):
            parts = [x.strip() for x in tags.split(" · ") if x.strip()]
            for n in (3, 2, 1):
                if len(parts) >= n:
                    cand = " · ".join(parts[:n]) + " — " + tail
                    if esc_len(cand) <= TITLE_MAX:
                        return cand
            avail = TITLE_MAX - esc_len(tail) - 3  # " — "
            if avail >= 6 and parts:
                cand = cut_text(parts[0], avail) + " — " + tail
                if esc_len(cand) <= TITLE_MAX:
                    return cand
            if esc_len(tail) <= TITLE_MAX:
                return tail
    # GeoSciPlot guide article: keep the localized "GeoSciPlot Guides" suffix
    if IS_GEO:
        for suffix in GUIDE_SUFFIXES:
            if text.endswith(suffix):
                avail = TITLE_MAX - esc_len(suffix) - 1
                if avail >= 8:
                    cand = cut_text(text[:-len(suffix)], avail) + suffix
                    if esc_len(cand) <= TITLE_MAX:
                        return cand
    # MacroBiodiv paper detail: keep the paper title readable; keep journal tail
    # when it still leaves room (~28 chars), otherwise keep just the site suffix.
    if not IS_GEO and " — " in text:
        head, tail = text.rsplit(" — ", 1)
        avail = TITLE_MAX - esc_len(" — " + tail)
        if avail >= 40:
            cand = cut_text(head, avail) + " — " + tail
            if esc_len(cand) <= TITLE_MAX:
                return cand
        suffix = " | MacroBiodiv"
        if "MacroBiodiv" in tail:
            cand = cut_text(head, TITLE_MAX - esc_len(suffix)) + suffix
            if esc_len(cand) <= TITLE_MAX:
                return cand
    return cut_text(text, TITLE_MAX)


def upgrade_main_landmark(doc: str) -> str:
    """Convert page wrappers to a single <main> landmark; flatten nested wk-main."""
    # ES/FR weekly pages already have <main class="wrap"> plus nested <main class="wk-main">
    inner = '<main class="wk-main">'
    while inner in doc:
        i = doc.index(inner)
        doc = doc[:i] + '<div class="wk-main">' + doc[i + len(inner):]
        j = doc.find("</main>", i)
        if j != -1:
            doc = doc[:j] + "</div>" + doc[j + len("</main>"):]
    opener = '<div class="wrap" id="main" tabindex="-1">'
    plain = '<div class="wrap">'
    if re.search(r"<main\b", doc, re.I):
        return doc
    use = opener if opener in doc else (plain if plain in doc else None)
    if not use:
        return doc
    start = doc.index(use)
    pos = start + len(use)
    depth = 1
    for m in re.finditer(r"<(/?)div\b[^>]*>", doc[pos:], re.I):
        if m.group(1) == "":
            depth += 1
        else:
            depth -= 1
        if depth == 0:
            abs_start = pos + m.start()
            abs_end = pos + m.end()
            repl = ('<main class="wrap" id="main" tabindex="-1">' if use == opener
                    else '<main class="wrap">')
            return (doc[:start] + repl
                    + doc[start + len(use):abs_start] + "</main>" + doc[abs_end:])
    return doc


def sync_gz(path: Path) -> None:
    gz = path.with_name(path.name + ".gz")
    if not gz.exists():
        return
    with gz.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                                            compresslevel=6, mtime=0) as fh:
        fh.write(path.read_bytes())


def enrich_scholarly_articles(doc: str) -> tuple[str, int]:
    """Complete ScholarlyArticle JSON-LD fields across zh/en/es/fr paper pages."""
    meta_m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', doc, re.I)
    fallback_desc = html.unescape(meta_m.group(1)).strip() if meta_m else ""
    kws: list[str] = []
    for km in re.finditer(r'<span[^>]*class="[^"]*\ben-kw\b[^"]*"[^>]*>(.*?)</span>', doc, re.S | re.I):
        kw = html.unescape(re.sub(r"<[^>]+>", "", km.group(1))).strip()
        if kw and kw not in kws:
            kws.append(kw)
    keywords = ", ".join(kws)
    pat = re.compile(
        r'(<script[^>]*type=["\']application/ld\+json["\'][^>]*>)(.*?)(</script>)',
        re.S | re.I,
    )

    def repl(m: re.Match) -> str:
        try:
            data = json.loads(m.group(2))
        except Exception:
            return m.group(0)
        nodes = data if isinstance(data, list) else [data]
        changed = False
        for node in nodes:
            if not isinstance(node, dict) or node.get("@type") != "ScholarlyArticle":
                continue
            if len(node) <= 2 and "@context" not in node:
                continue
            if not node.get("isAccessibleForFree"):
                node["isAccessibleForFree"] = True
                changed = True
            if not node.get("dateModified") and node.get("datePublished"):
                node["dateModified"] = node["datePublished"]
                changed = True
            if not node.get("abstract") and isinstance(node.get("description"), str) and node["description"].strip():
                node["abstract"] = node["description"]
                changed = True
            if not node.get("description") and fallback_desc:
                node["description"] = fallback_desc
                changed = True
            if not node.get("keywords") and keywords:
                node["keywords"] = keywords
                changed = True
        if not changed:
            return m.group(0)
        out = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        return m.group(1) + out + m.group(3)

    new = pat.sub(repl, doc)
    return new, (1 if new != doc else 0)


def process_page(path: Path, stats: dict) -> None:
    file_url, split_local, url_exists = _load_rail_helpers()
    rel = "/".join(path.relative_to(SITE).parts)
    doc = path.read_text(encoding="utf-8")
    orig = doc
    loc, url = file_url(path)
    key = None
    if rel != "404.html" and not rel.endswith("/404.html"):
        key = _key_for(loc, url, split_local)
        links = alternates_for(key, url_exists)
        if links:
            new_doc = replace_hreflang(doc, links)
            if new_doc != doc:
                stats["hreflang_pages"] += 1
                doc = new_doc
        doc, og_changed = ensure_og_meta(doc, loc, links)
        if og_changed:
            stats["og_pages"] += 1
        doc, action_changed = ensure_web_site_search_action(doc, loc)
        if action_changed:
            stats["search_action_pages"] += 1

    doc, lang_changed = ensure_html_lang(doc, loc)
    if lang_changed:
        stats["lang_pages"] = stats.get("lang_pages", 0) + 1

    if not IS_GEO:
        upgraded = upgrade_main_landmark(doc)
        if upgraded != doc:
            stats["main_upgraded"] = stats.get("main_upgraded", 0) + 1
            doc = upgraded
        doc, schema_changed = enrich_scholarly_articles(doc)
        if schema_changed:
            stats["schema_pages"] = stats.get("schema_pages", 0) + 1
        doc, logo_changed = enrich_logo_images(doc, loc or "zh")
        if logo_changed:
            stats["schema_pages"] = stats.get("schema_pages", 0) + 1

    title_m = re.search(r"<title>(.*?)</title>", doc, re.S | re.I)
    desc_m = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', doc, re.I)
    if not title_m:
        path.write_text(doc, encoding="utf-8")
        return

    overrides = GEO_OVERRIDES if IS_GEO else MACRO_OVERRIDES
    ov = overrides.get(rel, {})
    new_title = None
    if IS_GEO and "title" in ov:
        new_title = ov["title"]
    elif not IS_GEO and "title" in ov:
        new_title = ov["title"]
    elif not IS_GEO:
        wt = weekly_title(rel)
        if wt:
            new_title = wt
    if new_title is None:
        if not IS_GEO and key and key[0] == "detail" and loc != "zh":
            new_title = macro_paper_title(doc, title_m.group(1))
        else:
            new_title = shorten_title(title_m.group(1), rel, loc)
    if new_title != html.unescape(title_m.group(1)):
        doc = set_title(doc, new_title)
        stats["title_changed"] += 1

    if desc_m:
        cur_desc = html.unescape(desc_m.group(1))
        if "desc" in ov:
            new_desc = ov["desc"]
        else:
            new_desc = cut_text(cur_desc, DESC_MAX) if esc_len(cur_desc) > DESC_MAX else cur_desc
        if new_desc != cur_desc:
            doc = set_desc(doc, new_desc)
            stats["desc_changed"] += 1

    if doc != orig:
        path.write_text(doc, encoding="utf-8")
        sync_gz(path)
        stats["changed"] += 1


def main() -> int:
    stats = {"pages": 0, "changed": 0, "hreflang_pages": 0,
             "title_changed": 0, "desc_changed": 0, "main_upgraded": 0,
             "og_pages": 0, "search_action_pages": 0, "schema_pages": 0, "lang_pages": 0}
    for path in sorted(SITE.rglob("*.html")):
        if "/assets/" in path.as_posix():
            continue
        stats["pages"] += 1
        process_page(path, stats)
    print(f"· SEO/i18n 规范化：{stats['changed']}/{stats['pages']} 页更新"
          f"（hreflang {stats['hreflang_pages']}，OG {stats['og_pages']}，"
          f"SearchAction {stats['search_action_pages']}，标题 {stats['title_changed']}，"
          f"描述 {stats['desc_changed']}，main 地标 {stats.get('main_upgraded', 0)}，"
          f"结构化数据 {stats.get('schema_pages', 0)}，html lang {stats.get('lang_pages', 0)}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
