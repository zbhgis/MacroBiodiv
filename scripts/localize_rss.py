#!/usr/bin/env python3
"""Generate localized MacroBiodiv RSS builder pages (/en/rss/, /es/rss/, /fr/rss/).

The Chinese /rss/ page is the layout source.  Localized pages reuse the same
styles and rss.js logic (journal / type / language / item-count query string),
with translated UI copy, localized metadata, and the localized site header.
"""
from __future__ import annotations

import html as html_lib
import json
import re
from pathlib import Path

from normalize_es_fr_templates import ARTICLE_TYPE_LABELS

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
DOMAIN = "https://macrobiodiv.zbhgis.com"

OG_LOCALE = {"en": "en_US", "es": "es_ES", "fr": "fr_FR"}
HL = {"zh": "zh-CN", "en": "en", "es": "es", "fr": "fr"}

T = {
    "en": {
        "title": "RSS Feed · MacroBiodiv",
        "desc": "Build a custom RSS feed link by journal and article type, paste it into any RSS reader (Zotero / Feedly / Inoreader / Follow…) and get new library updates automatically.",
        "h1": "RSS Feed",
        "lede": "Pick journals and article types to build a custom feed URL, then paste it into any RSS reader (Zotero / Feedly / Inoreader / Follow…). New library entries arrive automatically.",
        "journals": "Journals (multi-select; none selected = all journals)",
        "types": "Article types (multi-select; none selected = all types)",
        "all": "Select all",
        "invert": "Invert",
        "title_lang": "Title language",
        "zh_title": "Chinese title",
        "en_title": "English title",
        "max": "Maximum items",
        "items": "{n} items",
        "copy_link": "Copy link",
        "note": "The link is filtered server-side using the current options and always includes the latest additions after each library release. It updates live as you change options; re-copy it after changes. Feeds are deduplicated so items are not pushed twice.",
        "presets": "Preset feeds (unfiltered)",
        "all_updates": "Paper details updates",
        "weekly_updates": "Weekly digest updates",
        "copy": "Copy",
        "preset_note": "Paper details updates = papers from the latest 3 weekly issues; Weekly digest updates = the latest 3 weekly issues (including each paper’s title and the first summary sentence).",
        "footer1": "MacroBiodiv · Macroecology &amp; biodiversity literature index",
        "footer2": "<a href=\"https://github.com/zbhgis/MacroBiodiv\" rel=\"noopener\">GitHub repository</a> · Metadata from Crossref / OpenAlex · Copyright remains with the original publishers",
    },
    "es": {
        "title": "Suscripción RSS · MacroBiodiv",
        "desc": "Genera un enlace RSS personalizado por revista y tipo de artículo, pégalo en cualquier lector RSS (Zotero / Feedly / Inoreader / Follow…) y recibe automáticamente las novedades de la biblioteca.",
        "h1": "Suscripción RSS",
        "lede": "Elige revistas y tipos de artículo para generar una URL de suscripción y pégala en cualquier lector RSS (Zotero / Feedly / Inoreader / Follow…). Recibirás las novedades de la biblioteca automáticamente.",
        "journals": "Revistas (selección múltiple; ninguna = todas las revistas)",
        "types": "Tipos de artículo (selección múltiple; ninguno = todos los tipos)",
        "all": "Seleccionar todo",
        "invert": "Invertir",
        "title_lang": "Idioma del título",
        "zh_title": "Título en chino",
        "en_title": "Título en inglés",
        "max": "Número máximo de entradas",
        "items": "{n} entradas",
        "copy_link": "Copiar enlace",
        "note": "El servidor genera el enlace en tiempo real según las opciones actuales e incluye siempre las últimas incorporaciones tras cada publicación de la biblioteca; vuelve a copiarlo cuando cambies las opciones. La suscripción elimina duplicados y no reenvía entradas repetidas.",
        "presets": "Fuentes predefinidas (sin filtros)",
        "all_updates": "Novedades de artículos",
        "weekly_updates": "Novedades del resumen semanal",
        "copy": "Copiar",
        "preset_note": "Novedades de artículos = artículos de los últimos 3 números semanales; Novedades del resumen semanal = los últimos 3 números (incluyen el título y la primera frase del resumen de cada artículo).",
        "footer1": "MacroBiodiv · Índice de literatura de macroecología y biodiversidad",
        "footer2": "<a href=\"https://github.com/zbhgis/MacroBiodiv\" rel=\"noopener\">Repositorio de GitHub</a> · Metadatos de Crossref / OpenAlex · Derechos de autor de los editores originales",
    },
    "fr": {
        "title": "Abonnement RSS · MacroBiodiv",
        "desc": "Générez un lien RSS personnalisé par revue et type d’article, collez-le dans n’importe quel lecteur RSS (Zotero / Feedly / Inoreader / Follow…) et recevez automatiquement les mises à jour de la bibliothèque.",
        "h1": "Abonnement RSS",
        "lede": "Choisissez des revues et des types d’article pour générer une URL d’abonnement, puis collez-la dans n’importe quel lecteur RSS (Zotero / Feedly / Inoreader / Follow…). Les nouveautés de la bibliothèque arrivent automatiquement.",
        "journals": "Revues (sélection multiple ; aucune = toutes les revues)",
        "types": "Types d’article (sélection multiple ; aucun = tous les types)",
        "all": "Tout sélectionner",
        "invert": "Inverser",
        "title_lang": "Langue du titre",
        "zh_title": "Titre en chinois",
        "en_title": "Titre en anglais",
        "max": "Nombre maximal d’entrées",
        "items": "{n} entrées",
        "copy_link": "Copier le lien",
        "note": "Le lien est filtré côté serveur selon les options actuelles et inclut toujours les derniers ajouts publiés dans la bibliothèque. Il se met à jour en direct lorsque vous changez les options ; pensez à le recopier après modification. Les flux sont dédoublonnés pour éviter les envois en double.",
        "presets": "Flux préréglés (sans filtre)",
        "all_updates": "Mises à jour des articles",
        "weekly_updates": "Mises à jour du résumé hebdomadaire",
        "copy": "Copier",
        "preset_note": "Mises à jour des articles = articles des 3 derniers numéros hebdomadaires ; Mises à jour du résumé hebdomadaire = les 3 derniers numéros (avec le titre et la première phrase du résumé de chaque article).",
        "footer1": "MacroBiodiv · Index de littérature en macroécologie et biodiversité",
        "footer2": "<a href=\"https://github.com/zbhgis/MacroBiodiv\" rel=\"noopener\">Dépôt GitHub</a> · Métadonnées de Crossref / OpenAlex · Droits d’auteur des éditeurs d’origine",
    },
}


def extract_block(s: str, start_pat: str, tag: str) -> str:
    m = re.search(start_pat, s, re.S | re.I)
    if not m:
        raise ValueError(f"missing {start_pat}")
    depth = 0
    for tag_m in re.finditer(rf'<(/?){tag}\b[^>]*>', s[m.start():], re.I):
        if tag_m.group(1):
            depth -= 1
            if depth == 0:
                return s[m.start(): m.start() + tag_m.end()]
        else:
            depth += 1
    raise ValueError(f"unclosed {tag}")


def localize_rss(loc: str) -> str:
    t = T[loc]
    zh = (SITE / "rss" / "index.html").read_text(encoding="utf-8")
    about = (SITE / loc / "about" / "index.html").read_text(encoding="utf-8")

    # ---- body class / skip link / header / footer from existing localized page ----
    body_m = re.search(r'<body\b[^>]*>', about, re.I)
    skip_m = re.search(r'<a class="skip"[^>]*>.*?</a>', about, re.S | re.I)
    header = extract_block(about, r'<header\b[^>]*class="[^"]*mnav[^"]*"[^>]*>', "header")
    footer = extract_block(about, r'<footer\b[^>]*class="site"[^>]*>', "footer")

    s = zh
    s = s.replace('<html lang="zh-CN">', f'<html lang="{loc}">')
    s = re.sub(r'<body\b[^>]*>', body_m.group(0) if body_m else "<body>", s, count=1)
    if skip_m and '<a class="skip"' not in s:
        s = s.replace(body_m.group(0), body_m.group(0) + "\n" + skip_m.group(0), 1)

    # ---- head metadata ----
    s = re.sub(r'<title>.*?</title>', f'<title>{html_lib.escape(t["title"])}</title>', s, count=1, flags=re.S)
    desc_esc = html_lib.escape(t["desc"], quote=True)
    s = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{desc_esc}">', s, count=1)
    s = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{html_lib.escape(t["title"], quote=True)}">', s, count=1)
    s = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{desc_esc}">', s, count=1)
    s = re.sub(r'<meta property="og:url" content="[^"]*">', f'<meta property="og:url" content="{DOMAIN}/{loc}/rss/">', s, count=1)
    s = re.sub(r'<meta property="og:locale" content="[^"]*">', f'<meta property="og:locale" content="{OG_LOCALE[loc]}">', s, count=1)
    s = re.sub(r'<meta property="og:image:alt" content="[^"]*">', f'<meta property="og:image:alt" content="{html_lib.escape(t["title"], quote=True)}">', s, count=1)
    s = re.sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{html_lib.escape(t["title"], quote=True)}">', s, count=1)
    s = re.sub(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{desc_esc}">', s, count=1)
    s = re.sub(r'<meta name="twitter:image:alt" content="[^"]*">', f'<meta name="twitter:image:alt" content="{html_lib.escape(t["title"], quote=True)}">', s, count=1)
    canon = f'{DOMAIN}/{loc}/rss/'
    alts = "\n".join(
        f'<link rel="alternate" hreflang="{HL[l]}" href="{DOMAIN}/rss/">' if l == "zh"
        else f'<link rel="alternate" hreflang="{HL[l]}" href="{DOMAIN}/{l}/rss/">'
        for l in ("zh", "en", "es", "fr")
    ) + f'\n<link rel="alternate" hreflang="x-default" href="{DOMAIN}/en/rss/">'
    s = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{canon}">\n{alts}', s, count=1)
    # make relative asset paths absolute (page lives 2 levels deep under /en/rss/)
    s = s.replace("../assets/", "/assets/")

    # ---- header replacement ----
    zh_header = extract_block(s, r'<header\b[^>]*class="[^"]*mnav[^"]*"[^>]*>', "header")
    s = s.replace(zh_header, header, 1)

    # ---- rebuild main ----
    main_src = extract_block(s, r'<main\b[^>]*class="[^"]*wrap[^"]*"[^>]*>', "main")
    main = main_src
    # replace header/section text
    main = re.sub(r'<h1 class="spage-title">.*?</h1>', f'<h1 class="spage-title">{html_lib.escape(t["h1"])}</h1>', main, count=1, flags=re.S)
    main = re.sub(r'<p class="lede">.*?</p>', f'<p class="lede">{html_lib.escape(t["lede"])}</p>', main, count=1, flags=re.S)
    repl = [
        ("<h2><i>①</i>期刊（可多选，不选 = 全部期刊）</h2>", f'<h2><i>①</i>{html_lib.escape(t["journals"])}</h2>'),
        ("<h2><i>②</i>文章类型（可多选，不选 = 全部类型）</h2>", f'<h2><i>②</i>{html_lib.escape(t["types"])}</h2>'),
        ('data-act="all">全选</button>', f'data-act="all">{html_lib.escape(t["all"])}</button>'),
        ('data-act="invert">反选</button>', f'data-act="invert">{html_lib.escape(t["invert"])}</button>'),
        ("<h2><i>③</i>标题语言</h2>", f'<h2><i>③</i>{html_lib.escape(t["title_lang"])}</h2>'),
        ('data-v="zh" aria-pressed="true">中文标题</button>', f'data-v="zh" aria-pressed="false">{html_lib.escape(t["zh_title"])}</button>'),
        ('data-v="en" aria-pressed="false">英文标题</button>', f'data-v="en" aria-pressed="true">{html_lib.escape(t["en_title"])}</button>'),
        ("<h2><i>④</i>最多条目数</h2>", f'<h2><i>④</i>{html_lib.escape(t["max"])}</h2>'),
        ('data-v="10" aria-pressed="false">10 条</button>', f'data-v="10" aria-pressed="false">{t["items"].format(n=10)}</button>'),
        ('data-v="20" aria-pressed="true">20 条</button>', f'data-v="20" aria-pressed="true">{t["items"].format(n=20)}</button>'),
        ('data-v="30" aria-pressed="false">30 条</button>', f'data-v="30" aria-pressed="false">{t["items"].format(n=30)}</button>'),
        ('data-v="50" aria-pressed="false">50 条</button>', f'data-v="50" aria-pressed="false">{t["items"].format(n=50)}</button>'),
        ('data-copy="rssUrl">复制链接</button>', f'data-copy="rssUrl">{html_lib.escape(t["copy_link"])}</button>'),
        ('<p class="rscp-note">链接由服务器按当前选项实时过滤生成，文献库每次发布后自动带上最新收录；选项变化时链接实时更新，更新后记得重新复制。订阅后按条目去重，不会重复推送。</p>',
         f'<p class="rscp-note">{html_lib.escape(t["note"])}</p>'),
        ("<h2>预设订阅源（不筛选）</h2>", f'<h2>{html_lib.escape(t["presets"])}</h2>'),
        ('<span class="rscp-plab">文献详情更新</span>', f'<span class="rscp-plab">{html_lib.escape(t["all_updates"])}</span>'),
        ('<span class="rscp-plab">每周速递更新</span>', f'<span class="rscp-plab">{html_lib.escape(t["weekly_updates"])}</span>'),
        ('data-copy="rsAll">复制</button>', f'data-copy="rsAll">{html_lib.escape(t["copy"])}</button>'),
        ('data-copy="rsWk">复制</button>', f'data-copy="rsWk">{html_lib.escape(t["copy"])}</button>'),
        ('<p class="rscp-note">文献更新 = 最近 3 期周报对应的文献卡片；每周速递更新 = 最近 3 期周报（含每篇的中文标题与摘要首句清单）。</p>',
         f'<p class="rscp-note">{html_lib.escape(t["preset_note"])}</p>'),
    ]
    for a, b in repl:
        if a not in main:
            print(f"[localize-rss] warning {loc}: missing pattern {a[:50]!r}")
        main = main.replace(a, b)

    # article type chip visible labels (keep data-v canonical)
    type_labels = ARTICLE_TYPE_LABELS.get(loc, {})

    def chip_label(m: re.Match) -> str:
        v = m.group(2)
        label = type_labels.get(v, v)
        return m.group(1) + html_lib.escape(label) + m.group(4)

    main = re.sub(r'(<button type="button" class="rscp-chip" data-v=")([^"]+)(" aria-pressed="false">)([^<]*)(<i class="n">)',
                  lambda m: m.group(1) + m.group(2) + m.group(3) + html_lib.escape(type_labels.get(m.group(2), m.group(2))) + m.group(5),
                  main)

    # replace JSON-LD + footer inside main
    main = re.sub(r'<script type="application/ld\+json">.*?</script>', "", main, count=1, flags=re.S)
    old_footer = extract_block(main, r'<footer\b[^>]*class="site"[^>]*>', "footer")
    main = main.replace(old_footer, footer, 1)

    ld = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "@id": canon + "#webpage",
        "url": canon,
        "name": t["title"],
        "description": t["desc"],
        "inLanguage": loc,
        "isPartOf": {"@type": "WebSite", "@id": DOMAIN + "/#website", "name": "MacroBiodiv", "url": DOMAIN + "/"},
        "publisher": {"@type": "Person", "@id": "https://www.zbhgis.com/about#person", "name": "ZBHGIS", "url": "https://www.zbhgis.com/en/about", "image": "https://www.zbhgis.com/avatar.jpg"},
        "breadcrumb": {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "MacroBiodiv", "item": f"{DOMAIN}/{loc}/"},
                {"@type": "ListItem", "position": 2, "name": t["h1"], "item": canon},
            ],
        },
    }
    ld_tag = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False) + "</script>\n"
    main = main.replace(footer, ld_tag + footer, 1)

    s = s.replace(main_src, main, 1)

    # RSS feed link titles in head (optional localized)
    s = s.replace('title="MacroBiodiv · 文献更新"', f'title="{html_lib.escape(t["all_updates"])} · MacroBiodiv"')
    s = s.replace('title="MacroBiodiv · 每周速递更新"', f'title="{html_lib.escape(t["weekly_updates"])} · MacroBiodiv"')
    return s


def update_sitemaps() -> None:
    """Ensure localized RSS pages are listed with reciprocal hreflang links."""
    import gzip
    lastmod = "2027-01-02"
    links = "".join([
        f'<xhtml:link rel="alternate" hreflang="zh-CN" href="{DOMAIN}/rss/"/>',
        f'<xhtml:link rel="alternate" hreflang="en" href="{DOMAIN}/en/rss/"/>',
        f'<xhtml:link rel="alternate" hreflang="es" href="{DOMAIN}/es/rss/"/>',
        f'<xhtml:link rel="alternate" hreflang="fr" href="{DOMAIN}/fr/rss/"/>',
        f'<xhtml:link rel="alternate" hreflang="x-default" href="{DOMAIN}/en/rss/"/>',
    ])
    # zh sitemap already has /rss/ without alternates: attach links
    zh_sm = SITE / "sitemap.xml"
    if zh_sm.exists():
        s = zh_sm.read_text(encoding="utf-8")
        m = re.search(r'<url><loc>https://macrobiodiv\.zbhgis\.com/rss/</loc>.*?</url>', s)
        if m:
            block = m.group(0)
            if 'hreflang="es"' not in block:
                block2 = block.replace("</url>", links + "</url>")
                s = s.replace(block, block2, 1)
                zh_sm.write_text(s, encoding="utf-8")
                gz = zh_sm.with_name(zh_sm.name + ".gz")
                if gz.exists():
                    gz.write_bytes(gzip.compress(s.encode("utf-8"), compresslevel=9, mtime=0))
    for loc in ("en", "es", "fr"):
        sm = SITE / f"sitemap-{loc}.xml"
        if not sm.exists():
            continue
        s = sm.read_text(encoding="utf-8")
        loc_url = f"{DOMAIN}/{loc}/rss/"
        if loc_url in s:
            continue
        entry = (
            f'<url><loc>{loc_url}</loc><lastmod>{lastmod}</lastmod>'
            f'<changefreq>monthly</changefreq><priority>0.4</priority>{links}</url>'
        )
        s = s.replace("</urlset>", entry + "\n</urlset>")
        sm.write_text(s, encoding="utf-8")
        gz = sm.with_name(sm.name + ".gz")
        if gz.exists():
            gz.write_bytes(gzip.compress(s.encode("utf-8"), compresslevel=9, mtime=0))
    print("[localize-rss] sitemaps updated")


def main() -> int:
    for loc in ("en", "es", "fr"):
        html = localize_rss(loc)
        out = SITE / loc / "rss" / "index.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")
        gz = out.with_name(out.name + ".gz")
        if gz.exists():
            import gzip as _gzip
            gz.write_bytes(_gzip.compress(out.read_bytes(), compresslevel=9, mtime=0))
        print(f"[localize-rss] wrote {out} ({len(html)} bytes)")
    update_sitemaps()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
