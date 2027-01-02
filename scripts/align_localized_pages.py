#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Align MacroBiodiv localized pages with the Chinese dynamic templates.

The localized /en /es /fr statistics and search pages were built from an older
static "en-*" template.  This script rebuilds them from the Chinese dynamic
template (same DOM, same widgets, same JS pipeline) and feeds localized strings
through window.STATS_L10N / papers.<loc>.js.  It also regenerates localized
weekly-data-<loc>.js indexes from the static translated weekly issues so that
localized search can match translated titles and full text.

Run after build_en_pages() and before fix_seo_i18n() in build_site.py.
Idempotent: every run starts from the Chinese page and rewrites localized pages.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from html import unescape
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
ASSETS = SITE / "assets"
LOCS = ("en", "es", "fr")

# ---------------------------------------------------------------- localized text
STATS_TXT = {
    "en": {
        "title": "Site statistics",
        "overview": "Collection overview",
        "t1": "Papers · items", "t2": "Source journals", "t3": "Research keywords", "t4": "Paper views",
        "hot": "Most viewed", "hot_sub": "Top 5 · by visitor views · all papers",
        "loading": "Loading…",
        "journal": "Journal", "type": "Type", "time": "Date", "all": "All",
        "by_journal": "Filter by journal", "by_type": "Filter by type",
        "from_aria": "Online publication date from", "to_aria": "Online publication date to",
        "date_title": "Filter by online publication date (month-only records match the whole month)",
        "reset": "Reset", "empty": "No papers match the current filters",
        "growth": "Online publication trend", "growth_sub": "By online publication date · cumulative",
        "types": "Article types", "journals": "Top 10 journals",
        "hotwords": "Research terms", "kw": "Keywords", "wc": "Title · abstract",
        "cta1": "Looking for a paper?", "cta_search": "Search the whole site",
        "cta2": ", or return to the ", "cta_home": "paper library home",
        "cta3": " to browse by tag and journal.",
    },
    "es": {
        "title": "Estadísticas del sitio",
        "overview": "Resumen de la colección",
        "t1": "Artículos · entradas", "t2": "Revistas de origen", "t3": "Palabras clave de investigación", "t4": "Vistas de artículos",
        "hot": "Más vistos", "hot_sub": "Top 5 · por vistas de visitantes · todos los artículos",
        "loading": "Cargando…",
        "journal": "Revista", "type": "Tipo", "time": "Fecha", "all": "Todos",
        "by_journal": "Filtrar por revista", "by_type": "Filtrar por tipo",
        "from_aria": "Fecha de publicación en línea desde", "to_aria": "Fecha de publicación en línea hasta",
        "date_title": "Filtrar por fecha de publicación en línea (los registros con solo mes coinciden con el mes completo)",
        "reset": "Restablecer", "empty": "Ningún artículo coincide con los filtros actuales",
        "growth": "Evolución de publicaciones en línea", "growth_sub": "Por fecha de publicación en línea · acumulado",
        "types": "Composición por tipo de artículo", "journals": "Revistas Top 10",
        "hotwords": "Términos de investigación", "kw": "Palabras clave", "wc": "Título · resumen",
        "cta1": "¿Busca un artículo?", "cta_search": "Buscar en todo el sitio",
        "cta2": ", o vuelva a la ", "cta_home": "página principal de la biblioteca",
        "cta3": " para navegar por etiquetas y revistas.",
    },
    "fr": {
        "title": "Statistiques du site",
        "overview": "Aperçu de la collection",
        "t1": "Articles · entrées", "t2": "Revues sources", "t3": "Mots-clés de recherche", "t4": "Vues des articles",
        "hot": "Les plus consultés", "hot_sub": "Top 5 · par vues des visiteurs · tous les articles",
        "loading": "Chargement…",
        "journal": "Revue", "type": "Type", "time": "Date", "all": "Tous",
        "by_journal": "Filtrer par revue", "by_type": "Filtrer par type",
        "from_aria": "Date de publication en ligne à partir du", "to_aria": "Date de publication en ligne jusqu’au",
        "date_title": "Filtrer par date de publication en ligne (les fiches au mois seul correspondent au mois entier)",
        "reset": "Réinitialiser", "empty": "Aucun article ne correspond aux filtres actuels",
        "growth": "Évolution des publications en ligne", "growth_sub": "Par date de publication en ligne · cumulé",
        "types": "Répartition par type d’article", "journals": "Top 10 des revues",
        "hotwords": "Termes de recherche", "kw": "Mots-clés", "wc": "Titre · résumé",
        "cta1": "Vous cherchez un article ?", "cta_search": "Rechercher sur tout le site",
        "cta2": ", ou revenez à l’", "cta_home": "accueil de la bibliothèque",
        "cta3": " pour parcourir par étiquette et par revue.",
    },
}

STATS_JS = {
    "en": {
        "all": "All", "nodata": "No data", "noPub": "No publication date data",
        "other": "Other", "donutAria": "Article type composition",
        "donutCenter": "papers · {types} types",
        "donutTitle": "{label} · {n} papers ({pct}%)",
        "growthTip": "Cumulative {n} papers (+{add})",
        "count": "{n} / {total} papers matched",
        "noViewData": "No view data yet",
        "journalUnknown": "Journal unknown",
        "viewUnit": "{n} views",
        "viewFail": "Failed to load view data (statistics service unreachable)",
        "viewTitle": "Counted by unique visitor views after deployment",
        "viewPreview": "No view statistics in local preview (counted by visitor views after deployment)",
    },
    "es": {
        "all": "Todos", "nodata": "Sin datos", "noPub": "Sin datos de fecha de publicación",
        "other": "Otros", "donutAria": "Composición por tipo de artículo",
        "donutCenter": "artículos · {types} tipos",
        "donutTitle": "{label} · {n} artículos ({pct}%)",
        "growthTip": "Acumulado {n} artículos (+{add})",
        "count": "{n} / {total} artículos encontrados",
        "noViewData": "Aún no hay datos de vistas",
        "journalUnknown": "Revista desconocida",
        "viewUnit": "{n} vistas",
        "viewFail": "No se pudieron obtener los datos de vistas (servicio de estadísticas inaccesible)",
        "viewTitle": "Se cuenta por vistas reales de visitantes tras el despliegue",
        "viewPreview": "Sin estadísticas de vistas en la vista local (se contarán por visitantes tras el despliegue)",
    },
    "fr": {
        "all": "Tous", "nodata": "Aucune donnée", "noPub": "Aucune donnée de date de publication",
        "other": "Autres", "donutAria": "Répartition par type d’article",
        "donutCenter": "articles · {types} types",
        "donutTitle": "{label} · {n} articles ({pct}%)",
        "growthTip": "Cumulé {n} articles (+{add})",
        "count": "{n} / {total} articles trouvés",
        "noViewData": "Aucune donnée de consultation pour le moment",
        "journalUnknown": "Revue inconnue",
        "viewUnit": "{n} vues",
        "viewFail": "Impossible de charger les données de consultation (service de statistiques inaccessible)",
        "viewTitle": "Compté par vues réelles des visiteurs après déploiement",
        "viewPreview": "Aucune statistique de consultation en aperçu local (comptée par visiteurs après déploiement)",
    },
}

SEARCH_TXT = {
    "en": {
        "title": "Site search",
        "lede": "Search all {n} papers (title / authors / DOI / journal / keywords / full abstract / tags) "
                "and the full text of every Weekly Digest issue; separate multiple terms with spaces (all must match).",
        "ph": "Search all content…",
    },
    "es": {
        "title": "Búsqueda en el sitio",
        "lede": "Busque en los {n} artículos (título / autores / DOI / revista / palabras clave / resumen completo / etiquetas) "
                "y en el texto completo de cada número del boletín semanal; separe varios términos con espacios (todos deben coincidir).",
        "ph": "Buscar en todo el contenido…",
    },
    "fr": {
        "title": "Recherche sur le site",
        "lede": "Recherchez dans les {n} articles (titre / auteurs / DOI / revue / mots-clés / résumé complet / étiquettes) "
                "et dans le texte intégral de chaque numéro du bulletin hebdomadaire ; séparez plusieurs termes par des espaces (tous doivent correspondre).",
        "ph": "Rechercher dans tout le contenu…",
    },
}


# ---------------------------------------------------------------- helpers
def ver(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha1(data).hexdigest()[:8]


def asset_ver(name: str) -> str:
    return ver((ASSETS / name).read_bytes())


def write_bytes(path: Path, data: bytes) -> None:
    path.write_bytes(data)
    with gzip.open(str(path) + ".gz", "wb", compresslevel=9) as f:
        f.write(data)


def write_asset(name: str, text: str) -> str:
    data = text.encode("utf-8")
    write_bytes(ASSETS / name, data)
    return ver(data)


def write_html(path: Path, text: str) -> None:
    # Keep .html and .html.gz in lockstep: deployments serve precompressed .gz.
    write_bytes(path, text.encode("utf-8"))
    gz = path.with_name(path.name + ".gz")
    with gzip.open(str(gz), "wb", compresslevel=9) as f:
        f.write(text.encode("utf-8"))


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def zh_segment(zh_html: str) -> str:
    """Return Chinese <main>..<footer prefix, with any embedded scripts stripped."""
    i = zh_html.find("<main")
    j = zh_html.find("<footer", i)
    if i < 0 or j < 0:
        raise RuntimeError("Chinese template missing main/footer")
    seg = zh_html[i:j]
    seg = re.sub(r"<script\b[^>]*>.*?</script>\s*", "", seg, flags=re.S | re.I)
    return seg


def replace_main_before_footer(doc: str, new_seg: str) -> str:
    i = doc.find("<main")
    j = doc.find("<footer", i)
    if i < 0 or j < 0:
        raise RuntimeError("localized page missing main/footer")
    return doc[:i] + new_seg + doc[j:]


MANAGED_SCRIPTS = re.compile(
    r'[ \t]*<script\b[^>]*\bsrc="[^"]*/(?:stats-data|stats-i18n[^"/]*|stats|papers-data[^"/]*|papers(?:\.[a-z]{2})?|motion|weekly-data[^"/]*)\.js(?:\?[^"]*)?"[^>]*>\s*</script>[ \t]*\n?',
    re.I,
)


def remove_managed_scripts(doc: str) -> str:
    doc = MANAGED_SCRIPTS.sub("", doc)
    # relative paths such as ../assets/stats-data.js are covered by the regex above
    return doc


def insert_after_main(doc: str, tags: str) -> str:
    k = doc.find("</main>")
    if k < 0:
        raise RuntimeError("missing </main>")
    k += len("</main>")
    return doc[:k] + "\n" + tags + doc[k:]


def strip_en_page(doc: str) -> str:
    def repl(m):
        cls = [c for c in m.group(1).split() if c != "en-page"]
        return '<body class="' + " ".join(cls) + '">' if cls else "<body>"
    return re.sub(r'<body class="([^"]*)"', repl, doc, count=1)


def replace_required(seg: str, pairs, loc: str, page: str) -> str:
    for old, new in pairs:
        if old not in seg:
            raise RuntimeError(f"[{page}:{loc}] snippet missing: {old[:80]!r}")
        seg = seg.replace(old, new)
    return seg


# ---------------------------------------------------------------- weekly data
class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip = 0
        self.out = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "nav"):
            self.skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "nav") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_text(fragment: str) -> str:
    p = TextExtractor()
    p.feed(fragment)
    return re.sub(r"\s+", " ", unescape("".join(p.out))).strip()


def extract_div_inner(html: str, cls: str) -> str:
    m = re.search(r'<div\b[^>]*class="[^"]*\b' + re.escape(cls) + r'\b[^"]*"[^>]*>', html)
    if not m:
        return ""
    start = m.end()
    depth = 1
    pos = start
    for t in re.finditer(r"<(/?)div\b[^>]*>", html[start:]):
        if t.group(1) == "/":
            depth -= 1
            if depth == 0:
                return html[start:start + t.start()]
        else:
            depth += 1
    return html[start:]


def generate_weekly_data() -> None:
    zh_js = read(ASSETS / "weekly-data.js")
    zh = json.loads(zh_js[zh_js.find("["):zh_js.rfind("]") + 1])
    for loc in LOCS:
        rows = []
        for item in zh:
            u = item["u"]
            p = SITE / loc / u / "index.html"
            if not p.exists():
                raise RuntimeError(f"missing localized weekly page {p}")
            h = read(p)
            m = re.search(r"<h1[^>]*>(.*?)</h1>", h, re.S)
            title = html_text(m.group(1)) if m else item["t"]
            md = re.search(r'<meta name="description" content="([^"]*)"', h)
            summary = unescape(md.group(1)) if md else ""
            content = html_text(extract_div_inner(h, "wk-content"))
            wm = re.search(r"([\d,]+)\s*(?:words|palabras|mots)", html_text(re.sub(r"<script.*?</script>", "", h, flags=re.S)))
            words = int(wm.group(1).replace(",", "")) if wm else len(content.split())
            row = {
                "u": u, "t": title, "d": item.get("d", ""), "s": summary,
                "w": words, "x": content[:30000],
            }
            rows.append(row)
        js = "window.MBD_WK = " + json.dumps(rows, ensure_ascii=False, separators=(",", ":")) + ";\n"
        write_asset(f"weekly-data-{loc}.js", js)
        print(f"weekly-data-{loc}.js: {len(rows)} issues, {len(js.encode('utf-8')) // 1024} KB")


# ---------------------------------------------------------------- statistics
def localize_stats_seg(seg: str, loc: str) -> str:
    t = STATS_TXT[loc]
    pairs = [
        ('<h1 class="spage-title">全站统计</h1>', f'<h1 class="spage-title">{t["title"]}</h1>'),
        ('aria-label="收录总览"', f'aria-label="{t["overview"]}"'),
        ('<span>收录文献 · 篇</span>', f'<span>{t["t1"]}</span>'),
        ('<span>来源期刊 · 种</span>', f'<span>{t["t2"]}</span>'),
        ('<span>研究关键词 · 个</span>', f'<span>{t["t3"]}</span>'),
        ('<span>文献被浏览 · 次</span>', f'<span>{t["t4"]}</span>'),
        ('<h3>访问量<em>Top 5 · 按访客浏览量 · 全量口径</em></h3>',
         f'<h3>{t["hot"]}<em>{t["hot_sub"]}</em></h3>'),
        ('<p class="st-none">加载中…</p>', f'<p class="st-none">{t["loading"]}</p>'),
        ('<span class="flabel">期刊</span>', f'<span class="flabel">{t["journal"]}</span>'),
        ('<span class="flabel">类型</span>', f'<span class="flabel">{t["type"]}</span>'),
        ('<span class="flabel">时间</span>', f'<span class="flabel">{t["time"]}</span>'),
        ('<option value="*">全部</option>', f'<option value="*">{t["all"]}</option>'),
        ('aria-label="按期刊筛选"', f'aria-label="{t["by_journal"]}"'),
        ('aria-label="按类型筛选"', f'aria-label="{t["by_type"]}"'),
        ('aria-label="online 发表日期 起"', f'aria-label="{t["from_aria"]}"'),
        ('aria-label="online 发表日期 止"', f'aria-label="{t["to_aria"]}"'),
        ('title="按 online 发表日期筛选（仅精确到月的文献按整月重叠匹配）"', f'title="{t["date_title"]}"'),
        ('>重置</button>', f'>{t["reset"]}</button>'),
        ('>当前筛选条件下没有文献</p>', f'>{t["empty"]}</p>'),
        ('<h3>Online 发表动态<em>按 online 发表日期 · 累计</em></h3>',
         f'<h3>{t["growth"]}<em>{t["growth_sub"]}</em></h3>'),
        ('<h3>文章类型构成</h3>', f'<h3>{t["types"]}</h3>'),
        ('<h3>期刊 Top 10</h3>', f'<h3>{t["journals"]}</h3>'),
        ('<h3>研究热词', f'<h3>{t["hotwords"]}'),
        ('data-tab="kwc">关键词</button>', f'data-tab="kwc">{t["kw"]}</button>'),
        ('data-tab="wc">标题 · 摘要</button>', f'data-tab="wc">{t["wc"]}</button>'),
        ('<p class="st-cta">想找某篇文献？<a href="../search/">去全站搜索</a>，或回<a href="../">文献库首页</a>按标签与期刊浏览。</p>',
         f'<p class="st-cta">{t["cta1"]}<a href="/{loc}/search/">{t["cta_search"]}</a>{t["cta2"]}'
         f'<a href="/{loc}/">{t["cta_home"]}</a>{t["cta3"]}</p>'),
    ]
    return replace_required(seg, pairs, loc, "stats")


def align_stats(loc: str) -> None:
    p = SITE / loc / "statistics" / "index.html"
    doc = read(p)
    seg = localize_stats_seg(zh_segment(read(SITE / "statistics" / "index.html")), loc)
    doc = replace_main_before_footer(doc, seg)
    doc = strip_en_page(doc)
    doc = remove_managed_scripts(doc)
    # remove zoom lightbox leftovers? keep page's existing localized inline scripts (theme/mnav/backtotop)
    doc = strip_legacy_chrome_inline(doc)
    tags = (
        f'<script src="/assets/stats-data.js?v={asset_ver("stats-data.js")}"></script>\n'
        f'<script src="/assets/stats-i18n.{loc}.js?v={asset_ver(f"stats-i18n.{loc}.js")}"></script>\n'
        f'<script src="/assets/stats.js?v={asset_ver("stats.js")}"></script>\n'
        f'<script src="/assets/papers.{loc}.js?v={asset_ver(f"papers.{loc}.js")}"></script>\n'
        f'<script src="/assets/motion.js?v={asset_ver("motion.js")}"></script>'
    )
    doc = insert_after_main(doc, tags)
    write_html(p, doc)


# ---------------------------------------------------------------- search
def localize_search_seg(seg: str, loc: str) -> str:
    t = SEARCH_TXT[loc]
    m = re.search(r"检索全部\s*(\d+)\s*篇文献", seg)
    n = m.group(1) if m else "421"
    lede = t["lede"].replace("{n}", n)
    seg = re.sub(
        r'<h1 class="spage-title">[\s\S]*?</h1>',
        f'<h1 class="spage-title">{t["title"]}</h1>', seg, count=1)
    seg = re.sub(
        r'<p class="lede">[\s\S]*?</p>',
        f'<p class="lede">{lede}</p>', seg, count=1)
    seg = re.sub(
        r'(<input id="spage-q"[^>]*?placeholder=")[^"]*(")',
        lambda mm: mm.group(1) + t["ph"] + mm.group(2), seg, count=1)
    return seg


def align_search(loc: str) -> None:
    p = SITE / loc / "search" / "index.html"
    doc = read(p)
    seg = localize_search_seg(zh_segment(read(SITE / "search" / "index.html")), loc)
    doc = replace_main_before_footer(doc, seg)
    doc = strip_en_page(doc)
    doc = strip_legacy_chrome_inline(doc)
    doc = remove_managed_scripts(doc)
    doc = re.sub(r'data-up="[^"]*"', f'data-up="/{loc}/paper/"', doc)
    doc = re.sub(r'data-wk="[^"]*"',
                 f'data-wk="/assets/weekly-data-{loc}.js?v={asset_ver(f"weekly-data-{loc}.js")}"', doc)
    doc = re.sub(r'data-se="[^"]*"', f'data-se="/assets/search-data.js?v={asset_ver("search-data.js")}"', doc)
    pdata = "papers-data.js" if loc == "en" else f"papers-data-{loc}.js"
    tags = (
        f'<script src="/assets/{pdata}?v={asset_ver(pdata)}"></script>\n'
        f'<script src="/assets/papers.{loc}.js?v={asset_ver(f"papers.{loc}.js")}"></script>\n'
        f'<script src="/assets/motion.js?v={asset_ver("motion.js")}"></script>'
    )
    doc = insert_after_main(doc, tags)
    write_html(p, doc)



# ---------------------------------------------------------------- shared page chrome
RSTYLE_LABEL = {
    "en": ("Rendering color scheme", ("Plain style: system colors, no title decoration", "Accent style: blue rendering", "Accent style: green rendering", "Accent style: light purple rendering", "Accent style: orange rendering")),
    "es": ("Cambio de color de renderizado", ("Estilo normal: colores del sistema, sin decoración del título", "Estilo de acento: renderizado azul", "Estilo de acento: renderizado verde", "Estilo de acento: renderizado violeta claro", "Estilo de acento: renderizado naranja")),
    "fr": ("Changement de couleur de rendu", ("Style simple : couleurs du système, sans décoration du titre", "Style accentué : rendu bleu", "Style accentué : rendu vert", "Style accentué : rendu violet clair", "Style accentué : rendu orange")),
}
RSTYLE_KEYS = ("plain", "accent", "green", "purple", "orange")


def rstyle_html(loc: str, default: str = "plain") -> str:
    aria, titles = RSTYLE_LABEL[loc]
    btns = "".join(
        f'<button type="button" class="rst-btn" data-rs="{v}" title="{t}" '
        f'aria-pressed="{str(default == v).lower()}"><i class="rst-dot rst-dot-{v}"></i></button>'
        for v, t in zip(RSTYLE_KEYS, titles))
    return f'<span class="rstyle" role="group" aria-label="{aria}">{btns}</span>'


def ensure_rstyle_head(doc: str, default: str = "plain") -> str:
    doc = re.sub(r'<script>try\{var r=localStorage\.getItem\("mbd-rstyle"\);.*?</script>\s*', "", doc, flags=re.S)
    tag = (f'<script>try{{var r=localStorage.getItem("mbd-rstyle");'
           f'document.documentElement.setAttribute("data-rstyle",r||"{default}")}}'
           f'catch(e){{document.documentElement.setAttribute("data-rstyle","{default}")}}</script>\n')
    return doc.replace("</head>", tag + "</head>", 1)


CHROME_SCRIPTS = re.compile(
    r'[ \t]*<script\b[^>]*\bsrc="[^"]*/(?:image-lightbox[^"/]*|article-toc[^"/]*|papers(?:\.[a-z]{2})?|motion)\.js(?:\?[^"]*)?"[^>]*>\s*</script>[ \t]*\n?',
    re.I,
)


def normalize_chrome_scripts(doc: str, loc: str) -> str:
    doc = CHROME_SCRIPTS.sub("", doc)
    li = "image-lightbox.en.js" if loc == "en" else f"image-lightbox.{loc}.js"
    toc = "article-toc.en.js" if loc == "en" else f"article-toc.{loc}.js"
    tags = (
        f'<script src="/assets/{li}?v={asset_ver(li)}"></script>\n'
        f'<script src="/assets/{toc}?v={asset_ver(toc)}"></script>\n'
        f'<script src="/assets/papers.{loc}.js?v={asset_ver(f"papers.{loc}.js")}"></script>\n'
        f'<script src="/assets/motion.js?v={asset_ver("motion.js")}"></script>'
    )
    return insert_after_main(doc, tags)


# ---------------------------------------------------------------- paper detail
PAPER_TXT = {
    "en": {
        "back": "Back to all", "prev": "Previous", "next": "Next",
        "s1": "1. Information", "s2": "2. Abstract", "s3": "3. Figures", "s4": "4. Citation",
        "journal": "Journal", "type": "Type", "published": "Published",
        "vol": "Volume · issue · pages", "indexed": "Indexed", "views": "Views", "keywords": "Keywords",
        "alt_summary": "Original abstract (English)",
        "copy_cite": "Copy citation", "copy_bib": "Copy BibTeX", "view_bib": "View BibTeX",
        "expand": "Show all authors",
        "cover_alt": "{title} — cover or graphical abstract",
    },
    "es": {
        "back": "Volver a todas", "prev": "Anterior", "next": "Siguiente",
        "s1": "1. Información", "s2": "2. Resumen", "s3": "3. Figuras", "s4": "4. Cita",
        "journal": "Revista", "type": "Tipo", "published": "Publicado",
        "vol": "Volumen · número · páginas", "indexed": "Indexado", "views": "Vistas", "keywords": "Palabras clave",
        "alt_summary": "Resumen original (English)",
        "copy_cite": "Copiar cita", "copy_bib": "Copiar BibTeX", "view_bib": "Ver BibTeX",
        "expand": "Mostrar todos los autores",
        "cover_alt": "{title} — portada o resumen gráfico",
    },
    "fr": {
        "back": "Retour à toutes", "prev": "Précédent", "next": "Suivant",
        "s1": "1. Informations", "s2": "2. Résumé", "s3": "3. Figures", "s4": "4. Citation",
        "journal": "Revue", "type": "Type", "published": "Publié",
        "vol": "Volume · numéro · pages", "indexed": "Indexé", "views": "Vues", "keywords": "Mots-clés",
        "alt_summary": "Résumé original (English)",
        "copy_cite": "Copier la citation", "copy_bib": "Copier BibTeX", "view_bib": "Voir BibTeX",
        "expand": "Afficher tous les auteurs",
        "cover_alt": "{title} — couverture ou résumé graphique",
    },
}


def inner_text(fragment: str) -> str:
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def first_match(pattern: str, text: str, flags=re.S):
    m = re.search(pattern, text, flags)
    return m.group(1) if m else ""


def read_old_paper(path: Path) -> dict:
    t = read(path)
    return {
        "title": first_match(r"<h1[^>]*>(.*?)</h1>", t).strip(),
        "authors": first_match(r'<p class="en-record-authors">(.*?)</p>', t).strip(),
        "abstract": first_match(r'<p class="en-abstract">(.*?)</p>', t).strip(),
        "citation": first_match(r'<p class="en-citation">(.*?)</p>', t).strip(),
    }


def paper_ids() -> list[str]:
    return sorted(p.name for p in SITE.iterdir() if p.is_dir() and re.fullmatch(r"[0-9a-f]{10}", p.name))


def collect_titles(loc: str, ids: list[str]) -> dict:
    out = {}
    for pid in ids:
        old = read_old_paper(SITE / loc / "paper" / pid / "index.html")
        out[pid] = old["title"]
    return out


def localize_paper_seg(zh_seg: str, loc: str, old: dict, titles: dict) -> str:
    t = PAPER_TXT[loc]
    seg = zh_seg
    # 中文详情页在 /<id>/（深度 1），../assets/ 指向站根；本地化页在 /<loc>/paper/<id>/
    # （深度 3），同一相对路径会落到 /<loc>/assets/ 造成缺图——统一改为站根绝对路径。
    seg = seg.replace('="../assets/', '="/assets/')
    # English original title from Chinese template (alt-title)
    en_title = first_match(r'<p class="alt-title">(.*?)</p>', seg).strip()
    plain_title = inner_text(old["title"])
    title_html = old["title"] or plain_title

    # back link
    seg = re.sub(r'(<a class="back" href=")\.\./(")', lambda m: m.group(1) + f"/{loc}/papers/" + m.group(2), seg, count=1)
    seg = seg.replace("</svg>返回全部</a>", f'</svg>{t["back"]}</a>')

    # title / alt title
    seg = re.sub(r'(<h1 class="p-title">).*?(</h1>)', lambda m: m.group(1) + title_html + m.group(2), seg, count=1, flags=re.S)
    if loc == "en" or not en_title:
        seg = re.sub(r'<p class="alt-title">.*?</p>', "", seg, count=1, flags=re.S)
    else:
        seg = re.sub(r'(<p class="alt-title">).*?(</p>)', lambda m: m.group(1) + en_title + m.group(2), seg, count=1, flags=re.S)
    # authors
    if old["authors"]:
        seg = re.sub(r'(<p class="p-auth">).*?(</p>)', lambda m: m.group(1) + old["authors"] + m.group(2), seg, count=1, flags=re.S)
    # auth toggle initial label
    seg = re.sub(r'(<button type="button" class="auth-toggle" id="authToggle" data-n="\d+">).*?(</button>)',
                 lambda m: m.group(1) + t["expand"] + m.group(2), seg, count=1, flags=re.S)
    # rstyle labels
    aria, btitles = RSTYLE_LABEL[loc]
    seg = seg.replace('aria-label="渲染颜色切换"', f'aria-label="{aria}"')
    zh_rst = ("普通样式：系统色，标题无装饰", "强调样式：蓝色渲染", "强调样式：绿色渲染",
              "强调样式：淡紫渲染", "强调样式：橘色渲染")
    for z, loc_t in zip(zh_rst, btitles):
        seg = seg.replace(f'title="{z}"', f'title="{loc_t}"')
    # section headings: numbering shifts when a section is absent (e.g. no abstract)
    words = {
        "en": {"信息": "Information", "摘要": "Abstract", "图表": "Figures", "引用": "Citation"},
        "es": {"信息": "Información", "摘要": "Resumen", "图表": "Figuras", "引用": "Cita"},
        "fr": {"信息": "Informations", "摘要": "Résumé", "图表": "Figures", "引用": "Citation"},
    }
    for zh_word, loc_word in words[loc].items():
        seg = re.sub(r'<span class="tx">(\d+)\. ' + zh_word + r'</span>',
                     lambda m, w=loc_word: f'<span class="tx">{m.group(1)}. {w}</span>', seg)
    # field labels
    for z, k in (("期刊", "journal"), ("类型", "type"), ("发表", "published"), ("卷期页", "vol"),
                 ("收录", "indexed"), ("被浏览", "views"), ("关键词", "keywords")):
        seg = seg.replace(f'<i class="fk">{z}</i>', f'<i class="fk">{t[k]}</i>')
    # abstract main
    if old["abstract"]:
        seg = re.sub(r'(<p class="abs-main">).*?(</p>)', lambda m: m.group(1) + old["abstract"] + m.group(2),
                     seg, count=1, flags=re.S)
    # alt abstract
    if loc == "en":
        seg = re.sub(r'<details class="abs-alt">.*?</details>', "", seg, count=1, flags=re.S)
    else:
        seg = seg.replace("<summary>原文摘要（English）</summary>", f'<summary>{t["alt_summary"]}</summary>')
    # cover alt
    alt_txt = t["cover_alt"].replace("{title}", plain_title)
    alt_attr = alt_txt.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;")
    seg = re.sub(r'(<figure class="p-cover"><img\b[^>]*\balt=")[^"]*(")',
                 lambda m: m.group(1) + alt_attr + m.group(2), seg, count=1, flags=re.S)
    # citation line and buttons
    if old["citation"]:
        seg = re.sub(r'(<span id="citeline">).*?(</span>)', lambda m: m.group(1) + old["citation"] + m.group(2),
                     seg, count=1, flags=re.S)
    seg = seg.replace(">复制引用</button>", f'>{t["copy_cite"]}</button>')
    seg = seg.replace(">复制 BibTeX</button>", f'>{t["copy_bib"]}</button>')
    seg = seg.replace(">查看 BibTeX</summary>", f'>{t["view_bib"]}</summary>')
    # pager labels + localized titles + localized links
    seg = seg.replace("上一篇</span>", f'{t["prev"]}</span>')
    seg = seg.replace("下一篇<svg", f'{t["next"]}<svg')

    def fix_pager(m):
        block = m.group(0)

        def fix_a(a):
            tag = a.group(0)
            pid = a.group(1)
            tag = tag.replace(f'href="../{pid}/"', f'href="/{loc}/paper/{pid}/"')
            tt = titles.get(pid, "")
            if tt:
                tag = re.sub(r'(<span class="ttl">).*?(</span>)',
                             lambda mm: mm.group(1) + tt + mm.group(2), tag, count=1, flags=re.S)
            return tag
        block = re.sub(r'<a class="pn-(?:prev|next)" href="\.\./([0-9a-f]{10})/">.*?</a>', fix_a, block, flags=re.S)
        return block

    seg = re.sub(r'<div class="pager">.*?</div>', fix_pager, seg, count=1, flags=re.S)
    return seg


PAPER_FIELDS_CACHE = ROOT / "meta" / "localized_paper_fields.json"


def load_paper_fields(ids: list[str]) -> dict:
    """Translated paper fields (title / authors / abstract / citation) per locale.

    Kept in a standalone cache instead of scraping the localized pages: after the
    first rebuild those pages use the Chinese .pbody template, so scraping them
    would make this script non-idempotent and overwrite translations with Chinese.
    """
    if not PAPER_FIELDS_CACHE.exists():
        raise RuntimeError(f"missing {PAPER_FIELDS_CACHE}")
    data = json.loads(read(PAPER_FIELDS_CACHE))
    # Some editorial/comment pieces legitimately have no author list.
    missing = [(loc, pid) for loc in LOCS for pid in ids
               if not all(data.get(loc, {}).get(pid, {}).get(k)
                          for k in ("title", "abstract", "citation"))]
    if missing:
        raise RuntimeError(f"paper fields cache incomplete: {len(missing)} missing, e.g. {missing[:3]}")
    return data


def align_papers() -> int:
    ids = paper_ids()
    fields = load_paper_fields(ids)
    titles = {loc: {pid: fields[loc][pid]["title"] for pid in ids} for loc in LOCS}
    count = 0
    for pid in ids:
        zh_seg = zh_segment(read(SITE / pid / "index.html"))
        for loc in LOCS:
            p = SITE / loc / "paper" / pid / "index.html"
            doc = read(p)
            old = fields[loc][pid]
            seg = localize_paper_seg(zh_seg, loc, old, titles[loc])
            doc = replace_main_before_footer(doc, seg)
            doc = strip_en_page(doc)
            doc = ensure_rstyle_head(doc, "accent")
            doc = normalize_chrome_scripts(doc, loc)
            doc = strip_legacy_chrome_inline(doc)
            write_html(p, doc)
        count += 1
    return count


# ---------------------------------------------------------------- weekly detail
def patch_weekly_details() -> int:
    zh_slugs = sorted(p.name for p in (SITE / "weekly").iterdir()
                      if p.is_dir() and re.fullmatch(r"weekly-\d+", p.name))
    count = 0
    main_tag = '<main class="wrap" id="main" tabindex="-1">'
    for slug in zh_slugs:
        for loc in LOCS:
            p = SITE / loc / "weekly" / slug / "index.html"
            doc = read(p)
            # 1) move wk-shell out of .wrap (Chinese weekly pages render wk-shell as body child;
            #    .wrap only wraps the footer).  This removes the extra 1180px constraint.
            k_main = doc.find(main_tag)
            k_shell = doc.find('<div class="wk-shell">')
            if k_main >= 0 and k_shell > k_main:
                rest = doc[k_main + len(main_tag):].lstrip()
                doc = doc[:k_main] + rest
                fi = doc.find("<footer")
                if fi > 0:
                    doc = doc[:fi] + main_tag + "\n" + doc[fi:]
            doc = strip_en_page(doc)
            # 2) add rendering style toggle to .wk-meta (Chinese template has it)
            if 'class="rstyle"' not in doc:
                doc = re.sub(r'(<div class="wk-meta">.*?)(</div>)',
                             lambda m: m.group(1) + rstyle_html(loc, "plain") + m.group(2),
                             doc, count=1, flags=re.S)
            doc = ensure_rstyle_head(doc, "plain")
            doc = normalize_chrome_scripts(doc, loc)
            doc = strip_legacy_chrome_inline(doc)
            write_html(p, doc)
        count += 1
    return count


def write_stats_i18n() -> None:
    for loc in LOCS:
        js = ("window.STATS_BASE = " + json.dumps(f"/{loc}/paper/") + ";\n"
              "window.STATS_L10N = " + json.dumps(STATS_JS[loc], ensure_ascii=False, indent=1) + ";\n")
        write_asset(f"stats-i18n.{loc}.js", js)


# 旧版英文模板 _en_shell 尾部的内联 chrome 脚本（themeBtn / fsBtn / topBtn）。
# 对齐后的本地化页面已加载 papers.{loc}.js 负责同一交互，两份监听器同时存在会
# 让主题/字号按钮一次点击切换两次（视觉上毫无变化）；统一移除内联旧实现。
LEGACY_CHROME_INLINE = re.compile(
    r'<script>\s*\(function\(\)\{\s*var root=document\.documentElement;[\s\S]*?'
    r'getElementById\("themeBtn"\)[\s\S]*?\}\)\(\);\s*</script>\s*'
)


def strip_legacy_chrome_inline(doc: str) -> str:
    return LEGACY_CHROME_INLINE.sub("", doc, count=1)


WEEKLY_PAGER_TEXT = {
    "en": ("Weekly digest pages", "‹ Previous", "Next ›"),
    "es": ("Páginas del resumen semanal", "‹ Anterior", "Siguiente ›"),
    "fr": ("Pages du résumé hebdomadaire", "‹ Précédent", "Suivant ›"),
}


def align_weekly_pagination(doc: str, loc: str) -> str:
    """按中文 /weekly/ 的每页 3 个月分组规则补齐本地化 weekly 列表页的翻页结构与页码。"""
    doc = re.sub(
        r'<nav class="wk-pgbar" id="wk-pgbar"[\s\S]*?</nav><noscript>[\s\S]*?</noscript>',
        "", doc, count=1)
    months = re.findall(r'<section class="wk-group" id="m-(\d{4})-(\d{2})"[^>]*>', doc)
    page_of = {f"{y}-{m}": i // 3 + 1 for i, (y, m) in enumerate(months)}
    if not page_of:
        return doc
    doc = re.sub(
        r'<section class="wk-group" id="m-(\d{4}-\d{2})"[^>]*>',
        lambda m: (f'<section class="wk-group" id="m-{m.group(1)}" '
                   f'data-page="{page_of[m.group(1)]}"'
                   f'{"" if page_of[m.group(1)] == 1 else " hidden"}>'),
        doc)
    doc = re.sub(
        r'<a class="wk-btn" href="#m-(\d{4}-\d{2})"(?: data-page="\d+")?>',
        lambda m: (f'<a class="wk-btn" href="#m-{m.group(1)}" '
                   f'data-page="{page_of.get(m.group(1), 1)}">'),
        doc)
    n_pages = max(page_of.values())
    if n_pages <= 1:
        return doc
    nums = [n for n in range(1, n_pages + 1) if n == 1 or n == n_pages or n - 1 <= 2]
    parts, last_n = [], 0
    for n in nums:
        if last_n and n - last_n > 1:
            parts.append('<span class="pggap">…</span>')
        parts.append(f'<button type="button" class="wk-btn wk-pgbtn{" on" if n == 1 else ""}"'
                     f' data-p="{n}" aria-current="{str(n == 1).lower()}">{n}</button>')
        last_n = n
    aria, prev, nxt = WEEKLY_PAGER_TEXT[loc]
    pager = (f'<nav class="wk-pgbar" id="wk-pgbar" aria-label="{aria}">'
             f'<button type="button" class="wk-btn wk-pgbtn" id="wk-pg-prev" disabled>{prev}</button>'
             f'<span id="wk-pgnums">{"".join(parts)}</span>'
             f'<button type="button" class="wk-btn wk-pgbtn" id="wk-pg-next">{nxt}</button>'
             f'</nav><noscript><style>.wk-group[hidden]{{display:block}}'
             f'.wk-pgbar{{display:none}}</style></noscript>')
    anchor = "</section></div>"
    i = doc.rfind(anchor)
    if i >= 0:
        i += len(anchor)
        doc = doc[:i] + pager + doc[i:]
    return doc


def patch_loc_static_pages(loc: str) -> None:
    """把本地化 about / weekly 列表页的页面骨架与脚本对齐中文基线。

    - 去掉旧英文模板残留的 body.en-page、en-hero/en-about-hero、lede 与
      en-updated，标题宽度与正文 820px 栏宽回到中文模板的 header.site + wk-content；
    - 补上中文页已加载的 papers.{loc}.js（主题/字号/渲染色切换与全站交互依赖它），
      使本地化页与中文页面脚本资源量一致（4 个外部脚本）。
    - weekly 列表页补齐中文的每页 3 个月分组翻页条（papers.{loc}.js 已具备翻页逻辑）。
    """
    pjs = f"papers.{loc}.js"
    ptag = f'<script src="/assets/{pjs}?v={asset_ver(pjs)}"></script>\n'
    for rel in ("about/index.html", "weekly/index.html"):
        p = SITE / loc / rel
        doc = read(p)
        doc = strip_en_page(doc)
        if rel == "about/index.html":
            doc = doc.replace('<header class="site en-hero en-about-hero">', '<header class="site">')
            doc = re.sub(
                r'(<header class="site">\s*<p class="kicker">.*?</p>\s*<h1\b[^>]*>.*?</h1>)\s*<p class="lede">.*?</p>',
                r"\1", doc, count=1, flags=re.S)
            doc = doc.replace('<article class="about-body">', '<article class="wk-content">')
            doc = re.sub(r'\s*<p class="en-updated">.*?</p>', "", doc, count=1, flags=re.S)
        if f"/assets/{pjs}" not in doc:
            m = re.search(r'<script\b[^>]*\bsrc="[^"]*/motion\.js(?:\?[^"]*)?"[^>]*>\s*</script>', doc)
            if m:
                doc = doc[:m.start()] + ptag + doc[m.start():]
            else:
                doc = doc.replace("</body>", ptag + "</body>", 1)
        if rel == "weekly/index.html":
            doc = align_weekly_pagination(doc, loc)
        doc = strip_legacy_chrome_inline(doc)
        write_html(p, doc)


def align_all() -> dict:
    write_stats_i18n()
    generate_weekly_data()
    for loc in LOCS:
        align_stats(loc)
        align_search(loc)
        patch_loc_static_pages(loc)
    for loc in LOCS:
        # 本地化首页（build_en 生成）同样已加载 papers.{loc}.js，移除旧内联 chrome 防止双触发
        home_p = SITE / loc / "index.html"
        home_doc = read(home_p)
        if f"/assets/papers.{loc}.js" in home_doc:
            new_doc = strip_legacy_chrome_inline(home_doc)
            if new_doc != home_doc:
                write_html(home_p, new_doc)
    papers = align_papers()
    weekly = patch_weekly_details()
    return {"stats": len(LOCS), "search": len(LOCS), "weeklyData": len(LOCS),
            "papers": papers, "weeklyDetails": weekly}


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(align_all(), indent=2))
