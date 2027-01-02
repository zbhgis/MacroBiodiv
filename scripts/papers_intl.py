#!/usr/bin/env python3
"""Generate localized copies of MacroBiodiv papers.js for the full-gallery homepages.

Chinese papers.js stays the behavioural source.  Localized copies only replace
UI literals via L10N, point card/search links at /<loc>/paper/<id>/ and use the
localized title field (it.te, which is translated in papers-data-es/fr.js and is
the original English title in papers-data.js).
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets_src" / "papers.js"
SITE = ROOT / "site"

L10N = {
    "en": {
        "views": "views", "first": "First visit",
        "expand_authors_n": "Show all {n} authors", "expand_authors": "Show all authors",
        "collapse_authors": "Collapse authors",
        "fs_lg": "Font size: large (click to reset)", "fs_std": "Font size: standard (click to enlarge)",
        "copied": "✓ Copied",
        "search_hint": "Enter a title / author / DOI / journal / keyword / abstract / weekly text to search; separate terms with spaces (all must match)",
        "loading_index": "Loading the paper search index…",
        "loading_index_hint": "Loading the paper search index; results will appear automatically…",
        "found": "Found {a} / {b} papers · ",
        "weekly_loading": "loading weekly data…",
        "weekly_count": "{n} / {b} weekly issues",
        "no_results": "No papers or weekly issues found for “{q}”",
        "group_weekly": "Weekly Digest",
        "chars": "{n} characters",
        "page_title": "Page {n}",
        "pages": "{n} pages",
        "cover": "Cover image",
        "search_all": "Search all content for “{q}” (including abstracts and weekly texts)",
        "tags": "Tags", "journal": "Journal", "type": "Type", "date": "Date", "search": "Search",
        "list_sep": ", ", "etc_pre": " etc. ", "etc_post": " items",
        "filters_open": "Filters ▴", "filters_closed": "Filters ▾",
        "filter_active": "Current filters: ", "filter_toggle": "Show or hide filter controls",
    },
    "es": {
        "views": "vistas", "first": "Primera visita",
        "expand_authors_n": "Mostrar los {n} autores", "expand_authors": "Mostrar todos los autores",
        "collapse_authors": "Contraer autores",
        "fs_lg": "Tamaño de letra: grande (clic para restablecer)", "fs_std": "Tamaño de letra: estándar (clic para ampliar)",
        "copied": "✓ Copiado",
        "search_hint": "Introduce un título / autor / DOI / revista / palabra clave / resumen / texto semanal para buscar; separa los términos con espacios (deben coincidir todos)",
        "loading_index": "Cargando el índice de búsqueda de artículos…",
        "loading_index_hint": "Cargando el índice de búsqueda de artículos; los resultados aparecerán automáticamente…",
        "found": "Encontrados {a} / {b} artículos · ",
        "weekly_loading": "cargando datos semanales…",
        "weekly_count": "{n} / {b} boletines semanales",
        "no_results": "No se encontraron artículos ni boletines semanales para «{q}»",
        "group_weekly": "Resumen semanal",
        "chars": "{n} caracteres",
        "page_title": "Página {n}",
        "pages": "{n} páginas",
        "cover": "Imagen de portada",
        "search_all": "Buscar «{q}» en todo el sitio (incluidos resúmenes y textos semanales)",
        "tags": "Etiquetas", "journal": "Revista", "type": "Tipo", "date": "Fecha", "search": "Buscar",
        "list_sep": ", ", "etc_pre": " etc. ", "etc_post": " elementos",
        "filters_open": "Filtros ▴", "filters_closed": "Filtros ▾",
        "filter_active": "Filtros activos: ", "filter_toggle": "Mostrar u ocultar los controles de filtro",
    },
    "fr": {
        "views": "vues", "first": "Première visite",
        "expand_authors_n": "Afficher les {n} auteurs", "expand_authors": "Afficher tous les auteurs",
        "collapse_authors": "Réduire les auteurs",
        "fs_lg": "Taille de police : grande (cliquer pour réinitialiser)", "fs_std": "Taille de police : standard (cliquer pour agrandir)",
        "copied": "✓ Copié",
        "search_hint": "Saisissez un titre / auteur / DOI / revue / mot-clé / résumé / texte hebdomadaire pour rechercher ; séparez les termes par des espaces (tous doivent correspondre)",
        "loading_index": "Chargement de l’index de recherche des articles…",
        "loading_index_hint": "Chargement de l’index de recherche ; les résultats s’afficheront automatiquement…",
        "found": "{a} / {b} articles trouvés · ",
        "weekly_loading": "chargement des données hebdomadaires…",
        "weekly_count": "{n} / {b} bulletins hebdomadaires",
        "no_results": "Aucun article ni bulletin hebdomadaire trouvé pour « {q} »",
        "group_weekly": "Revue hebdomadaire",
        "chars": "{n} caractères",
        "page_title": "Page {n}",
        "pages": "{n} pages",
        "cover": "Image de couverture",
        "search_all": "Rechercher « {q} » sur tout le site (résumés et textes hebdomadaires inclus)",
        "tags": "Étiquettes", "journal": "Revue", "type": "Type", "date": "Date", "search": "Rechercher",
        "list_sep": ", ", "etc_pre": " etc. ", "etc_post": " éléments",
        "filters_open": "Filtres ▴", "filters_closed": "Filtres ▾",
        "filter_active": "Filtres actifs : ", "filter_toggle": "Afficher ou masquer les filtres",
    },
}

REPL = [
    (
        '  var CFG = window.MBD, ITEMS = window.MBD_DATA || [], PAGE = window.MBD_PAGE || 30;\n  if (!CFG) return;\n',
        '  var CFG = window.MBD, ITEMS = window.MBD_DATA || [], PAGE = window.MBD_PAGE || 30;\n'
        '  if (!CFG) return;\n'
        '  var __L10N__;\n'
        '  var FIG_BASE = "__FIG_BASE__";\n'
        '  var SEARCH_BASE = "__SEARCH_BASE__";\n'
        '  function T(k) { return __L10N__[k] || k; }\n'
        '  function F(k, a, b) { var s = T(k); if (a !== undefined) s = s.replace("{a}", String(a)); if (b !== undefined) s = s.replace("{b}", String(b)); return s; }\n'
        '  function titleOf(it) { return String(it.te || it.t || it.id || "").trim(); }\n',
    ),
    ('viewsEl.textContent = n ? n + " 次" : "首次";', 'viewsEl.textContent = n ? n + " " + T("views") : T("first");'),
    ('var authOpenTxt = authN ? "展开全部 " + authN + " 位作者" : "展开全部作者";',
     'var authOpenTxt = authN ? T("expand_authors_n").replace("{n}", String(authN)) : T("expand_authors");'),
    ('authBtn.textContent = opened ? "收起作者" : authOpenTxt;',
     'authBtn.textContent = opened ? T("collapse_authors") : authOpenTxt;'),
    ('fsBtn.title = fsOn ? "字号：放大（点击还原）" : "字号：标准（点击放大）";',
     'fsBtn.title = fsOn ? T("fs_lg") : T("fs_std");'),
    ('btn.textContent = "✓ 已复制";', 'btn.textContent = T("copied");'),
    ("if (w.w) meta.push(escHtml(w.w + \" 字\"));", "if (w.w) meta.push(escHtml(T(\"chars\").replace(\"{n}\", String(w.w))));"),
    (
        "sList.innerHTML = '<p class=\"spage-hint\">输入 标题 / 作者 / DOI / 期刊 / 关键词 / 摘要 / 周报内容 开始检索；多个词用空格分隔（需同时命中）</p>';",
        "sList.innerHTML = '<p class=\"spage-hint\">' + escHtml(T(\"search_hint\")) + '</p>';",
    ),
    ('sCount.textContent = "正在加载文献检索索引…";', 'sCount.textContent = T("loading_index");'),
    (
        "sList.innerHTML = '<p class=\"spage-hint\">正在加载文献检索索引，完成后将自动显示检索结果…</p>';",
        "sList.innerHTML = '<p class=\"spage-hint\">' + escHtml(T(\"loading_index_hint\")) + '</p>';",
    ),
    (
        'sCount.textContent = "找到 " + hits.length + " / " + ITEMS.length + " 篇文献 · "\n        + (WK === null ? "周报数据加载中…" : wkHits.length + " / " + WK.length + " 期周报");',
        'sCount.textContent = F("found", hits.length, ITEMS.length)\n        + (WK === null ? T("weekly_loading") : T("weekly_count").replace("{n}", String(wkHits.length)).replace("{b}", String(WK.length)));',
    ),
    (
        "sList.innerHTML = '<p class=\"spage-empty\">未找到与 “' + escHtml(raw) + '” 相关的文献或周报</p>';",
        "sList.innerHTML = '<p class=\"spage-empty\">' + escHtml(T(\"no_results\").replace(\"{q}\", raw)) + '</p>';",
    ),
    (
        "html += '<div class=\"spage-grouphd\">每周速递</div>'",
        "html += '<div class=\"spage-grouphd\">' + escHtml(T(\"group_weekly\")) + '</div>'",
    ),
    (
        "+ ' title=\"第 ' + i + ' 页\">' + i + '</button>';",
        "+ ' title=\"' + T(\"page_title\").replace(\"{n}\", String(i)) + '\">' + i + '</button>';",
    ),
    ('a.href = it.id + "/";', 'a.href = FIG_BASE + it.id + "/";'),
    ('a.title = (it.tz && it.t === it.tz) ? (it.te || it.t) : (it.tz || it.t);', 'a.title = titleOf(it);'),
    ('cov.alt = "封面图";', 'cov.alt = T("cover");'),
    ('cap.appendChild(el("span", "c-t", it.t));', 'cap.appendChild(el("span", "c-t", titleOf(it)));'),
    ('if (info) info.textContent = "共 " + pages + " 页";', 'if (info) info.textContent = T("pages").replace("{n}", String(pages));'),
    (
        'a.textContent = "去全站搜索 “" + state.q + "”（含摘要全文与周报正文）";',
        'a.textContent = T("search_all").replace("{q}", state.q);',
    ),
    (
        '        a.href = "../search/?q=" + encodeURIComponent(state.q);',
        '        a.href = SEARCH_BASE + "?q=" + encodeURIComponent(state.q);',
    ),
    (
        '    return label + " " + (sel.length <= 3 ? sel.join("、")\n      : sel.slice(0, 3).join("、") + " 等 " + sel.length + " 项");',
        '    return label + " " + (sel.length <= 3 ? sel.join(T("list_sep"))\n      : sel.slice(0, 3).join(T("list_sep")) + T("etc_pre") + sel.length + T("etc_post"));',
    ),
    (
        '    if ((s = chipSummary("tag", "标签"))) parts.push(s);\n'
        '    if ((s = chipSummary("journal", "期刊"))) parts.push(s);\n'
        '    if ((s = chipSummary("type", "类型"))) parts.push(s);\n'
        '    if (state.from || state.to) parts.push("时间 " + (state.from || "…") + " ~ " + (state.to || "…"));\n'
        '    if (state.q) parts.push("搜索 " + state.q);',
        '    if ((s = chipSummary("tag", T("tags")))) parts.push(s);\n'
        '    if ((s = chipSummary("journal", T("journal")))) parts.push(s);\n'
        '    if ((s = chipSummary("type", T("type")))) parts.push(s);\n'
        '    if (state.from || state.to) parts.push(T("date") + " " + (state.from || "…") + " ~ " + (state.to || "…"));\n'
        '    if (state.q) parts.push(T("search") + " " + state.q);',
    ),
    (
        '    filterBtn.textContent = (open ? "筛选 ▴" : "筛选 ▾") + (list.length ? " · " + list.length : "");',
        '    filterBtn.textContent = (open ? T("filters_open") : T("filters_closed")) + (list.length ? " · " + list.length : "");',
    ),
    (
        '    filterBtn.title = list.length ? "当前筛选：" + list.join(" / ") : "展开或收起筛选条件";',
        '    filterBtn.title = list.length ? T("filter_active") + list.join(" / ") : T("filter_toggle");',
    ),
    ('if (info) info.textContent = "共 " + pages0 + " 页";', 'if (info) info.textContent = T("pages").replace("{n}", String(pages0));'),
    ('var hay = (SE[it.id] || "").toLowerCase();', 'var hay = ((SE[it.id] || "") + " " + titleOf(it)).toLowerCase();'),
    ("hl(it.t, tokens)", "hl(titleOf(it), tokens)"),
    ('escHtml(w.u)', 'escHtml(__LOC_BASE__ + w.u)'),
]


def build_intl_papers_source(src: str, loc: str) -> str:
    if loc not in L10N:
        raise ValueError(loc)
    out = src
    for old, new in REPL:
        if old not in out:
            raise RuntimeError(f"[papers_intl:{loc}] snippet missing: {old[:90]!r}")
        out = out.replace(old, new, 1)
    out = out.replace("var __L10N__;", "var __L10N__ = " + json.dumps(L10N[loc], ensure_ascii=False) + ";", 1)
    out = out.replace("__FIG_BASE__", f"/{loc}/paper/", 1)
    out = out.replace("__SEARCH_BASE__", f"/{loc}/search/", 1)
    out = out.replace("__LOC_BASE__", f"/{loc}/", 1)
    return out


def write_intl_papers_js(site: Path, loc: str, minify_js=None) -> Path:
    base = (site / "assets" / "papers.js").read_text(encoding="utf-8")
    cfg_line = base.split("\n", 1)[0]
    if not cfg_line.startswith("window.MBD = "):
        raise RuntimeError("unexpected papers.js header")
    src = build_intl_papers_source(SRC.read_text(encoding="utf-8"), loc)
    js = cfg_line + "\n" + (minify_js(src) if minify_js else src)
    dst = site / "assets" / f"papers.{loc}.js"
    dst.write_text(js, encoding="utf-8", newline="")
    with gzip.open(str(dst) + ".gz", "wb", compresslevel=9) as f:
        f.write(js.encode("utf-8"))
    return dst


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import build_site  # type: ignore
    for locale in ("en", "es", "fr"):
        p = write_intl_papers_js(SITE, locale, build_site.minify_js)
        print(locale, p.stat().st_size)
