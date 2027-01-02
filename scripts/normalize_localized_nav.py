#!/usr/bin/env python3
"""Align localized (en/es/fr) headers with the Chinese mnav structure.

Chinese pages use a breadcrumb prefix (ZBHGIS / Tools / brand) and four primary
section links.  Localized pages previously rendered a logo + extra Overview /
Library / zbhgis.com links, which changed both the visual height and the menu
items when switching languages.  This normalizer keeps the existing language
dropdown and "More" dropdown, but rebuilds the crumbs and the primary links so
header layout/height matches Chinese across locales.

Usage: python scripts/normalize_localized_nav.py [--site E:/.../site] [--dry-run]
"""
from __future__ import annotations

import argparse
import gzip
import re
from pathlib import Path

LOCALES = ("en", "es", "fr")

CRUMB_LABELS = {
    "en": ("ZBHGIS", "Tools"),
    "es": ("ZBHGIS", "Herramientas"),
    "fr": ("ZBHGIS", "Outils"),
}
MAIN_BASE = {
    "en": "https://www.zbhgis.com/en",
    "es": "https://www.zbhgis.com/es",
    "fr": "https://www.zbhgis.com/fr",
}
TOOLS_URL = {
    "en": "https://www.zbhgis.com/en/tools",
    "es": "https://www.zbhgis.com/es/herramientas",
    "fr": "https://www.zbhgis.com/fr/outils",
}

SITES = {
    "GeoSciPlot": {
        "brand": "GeoSciPlot",
        "nav": {
            "en": [("color-lab/", "Colour Lab"), ("guide/", "Guides"), ("statistics/", "Statistics"), ("about/", "About")],
            "es": [("color-lab/", "Laboratorio de color"), ("guide/", "Guías"), ("statistics/", "Estadísticas"), ("about/", "Acerca de")],
            "fr": [("color-lab/", "Laboratoire de couleurs"), ("guide/", "Guides"), ("statistics/", "Statistiques"), ("about/", "À propos")],
        },
    },
    "MacroBiodiv": {
        "brand": "MacroBiodiv",
        "nav": {
            "en": [("rss/", "RSS Feed"), ("weekly/", "Weekly"), ("statistics/", "Statistics"), ("about/", "About")],
            "es": [("rss/", "Suscripción RSS"), ("weekly/", "Resumen semanal"), ("statistics/", "Estadísticas"), ("about/", "Acerca de")],
            "fr": [("rss/", "Abonnement RSS"), ("weekly/", "Résumé hebdomadaire"), ("statistics/", "Statistiques"), ("about/", "À propos")],
        },
    },
}

HEADER_RE = re.compile(r'<header\b[^>]*class="[^"]*\bmnav\b[^"]*"[^>]*>', re.I)
UL_RE = re.compile(r'<ul\b[^>]*class="[^"]*\bmnav-links\b[^"]*"[^>]*>', re.I)
DETAILS_RE = re.compile(r'<details\b[^>]*class="[^"]*\bmnav-m\b[^"]*"[^>]*>', re.I)
DETAIL_UL_RE = re.compile(r'<ul\b[^>]*class="[^"]*\bmnav-dd\b[^"]*"[^>]*>', re.I)
BRAND_RE = re.compile(r'<a\b[^>]*class="[^"]*\bmnav-brand\b[^"]*"[^>]*>.*?</a>', re.I | re.S)
ATTR_RE = re.compile(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(["\'])(.*?)\2', re.S)


def attrs_of(tag: str) -> dict[str, str]:
    return {m.group(1).lower(): m.group(3) for m in ATTR_RE.finditer(tag)}


def close_index(s: str, start: int, tag: str) -> int:
    """Index just after the matching closing tag, starting at start."""
    depth = 0
    pat = re.compile(rf'<(/?){tag}\b[^>]*>', re.I)
    for m in pat.finditer(s, start):
        if m.group(1):
            depth -= 1
            if depth == 0:
                return m.end()
        else:
            depth += 1
    return len(s)


def top_level_li(inner: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    depth = 0
    start = None
    for m in re.finditer(r'<(/?)li\b[^>]*>', inner, re.I):
        if not m.group(1):
            if depth == 0:
                start = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and start is not None:
                spans.append((start, m.end()))
                start = None
    return spans


def primary_links(site: str, loc: str, active_slug: str) -> str:
    out = []
    for slug, label in SITES[site]["nav"][loc]:
        section = slug.rstrip("/")
        active = active_slug == section
        flag = "true" if active else "false"
        cur = ' aria-current="page"' if active else ""
        out.append(
            f'<li><a class="mnav-link" data-active="{flag}"{cur} href="/{loc}/{slug}">{label}</a></li>'
        )
    return "\n".join(out)


def mobile_links(site: str, loc: str) -> str:
    return "\n".join(
        f'<li><a href="/{loc}/{slug}">{label}</a></li>'
        for slug, label in SITES[site]["nav"][loc]
    )


def rewrite_header(html: str, file: Path, site: str) -> str:
    hm = HEADER_RE.search(html)
    if not hm:
        return html
    h_end = close_index(html, hm.start(), "header")
    header = html[hm.start():h_end]
    rel = file.parts
    loc = rel[-1]
    # locale is first dir under site
    for l in LOCALES:
        if l in rel:
            loc = l
            break
    else:
        return html
    idx = rel.index(loc)
    tail = rel[idx + 1:]
    if tail and tail[-1] == "index.html":
        tail = tail[:-1]
    active_slug = tail[0] if tail else ""

    # --- locate nav + desktop ul ---
    nav_m = re.search(r'<nav\b[^>]*class="[^"]*\bmnav-in\b[^"]*"[^>]*>', header, re.I)
    ul_m = UL_RE.search(header)
    if not nav_m or not ul_m:
        return html
    ul_end = close_index(header, ul_m.start(), "ul")
    inner = header[ul_m.end(): ul_end - len("</ul>")]
    spans = top_level_li(inner)
    chunks = [inner[s:e] for s, e in spans]

    lang_chunk = next((c for c in chunks if "mnav-lang" in c or "hreflang=" in c), "")
    more_chunk = next((c for c in chunks if "mnav-more" in c and "mnav-lang" not in c), "")

    # --- brand metadata from existing localized anchor ---
    bm = BRAND_RE.search(header)
    if not bm:
        return html
    old_brand_tag = bm.group(0)
    open_tag = old_brand_tag[: old_brand_tag.find(">") + 1]
    bat = attrs_of(open_tag)
    brand_title = bat.get("title", SITES[site]["brand"])
    brand_aria = bat.get("aria-label", brand_title)
    old_brand_html = re.sub(r"<img\b[^>]*>", "", old_brand_tag)
    old_brand_text = re.sub(r"<[^>]+>", "", old_brand_html).strip() or SITES[site]["brand"]

    main_label, tools_label = CRUMB_LABELS[loc]
    crumbs = (
        '<div class="mnav-crumbs">\n'
        f'<span class="mnav-pre"><a href="{MAIN_BASE[loc]}" target="_blank" rel="noopener">{main_label}</a>'
        '<span class="mnav-sep" aria-hidden="true">/</span>'
        f'<a href="{TOOLS_URL[loc]}" target="_blank" rel="noopener">{tools_label}</a>'
        '<span class="mnav-sep" aria-hidden="true">/</span></span>\n'
        f'<a class="mnav-brand" href="/{loc}/" title="{brand_title}" aria-label="{brand_aria}">{old_brand_text}</a>\n'
        '</div>\n'
    )

    new_ul_inner = primary_links(site, loc, active_slug)
    if lang_chunk:
        new_ul_inner += "\n" + lang_chunk
    if more_chunk:
        new_ul_inner += "\n" + more_chunk
    new_ul = '<ul class="mnav-links">' + new_ul_inner + "</ul>"

    # rebuild header: nav open tag + crumbs + new ul + trailing mobile/details
    nav_open_end = nav_m.end()
    tail_html = header[ul_end:]
    # drop aria-label on nav to match Chinese markup
    nav_open = nav_m.group(0)
    nav_open = re.sub(r'\s+aria-label="[^"]*"', "", nav_open)
    header = header[:nav_m.start()] + nav_open + "\n" + crumbs + new_ul + tail_html

    # --- mobile details primary links ---
    dm = DETAILS_RE.search(header)
    if dm:
        d_end = close_index(header, dm.start(), "details")
        details = header[dm.start():d_end]
        du = DETAIL_UL_RE.search(details)
        if du:
            du_end = close_index(details, du.start(), "ul")
            den = details[du.end(): du_end - len("</ul>")]
            dspans = top_level_li(den)
            dchunks = [den[s:e] for s, e in dspans]
            lang_items = [c for c in dchunks if "hreflang=" in c]
            sep_idx = next((i for i, c in enumerate(dchunks) if "mnav-dd-sep" in c), None)
            main_items = dchunks[sep_idx:] if sep_idx is not None else []
            primary_chunks = [
                f'<li><a href="/{loc}/{slug}">{label}</a></li>'
                for slug, label in SITES[site]["nav"][loc]
            ]
            mchunks = list(primary_chunks)
            if lang_items:
                mchunks.append("".join(lang_items))
            if main_items:
                mchunks.extend(main_items)
            details = details[:du.end()] + "\n".join(mchunks) + details[du_end - len("</ul>"):]
            header = header[:dm.start()] + details + header[d_end:]
    return html[:hm.start()] + header + html[h_end:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    site_dir = Path(args.site).resolve()
    site = site_dir.parent.name
    if site not in SITES:
        raise SystemExit(f"unsupported site {site}")
    changed = 0
    for loc in LOCALES:
        root = site_dir / loc
        if not root.exists():
            continue
        for f in sorted(root.rglob("*.html")):
            html = f.read_text(encoding="utf-8")
            if "mnav" not in html:
                continue
            # ensure file.parts contains locale for rewrite_header
            new = rewrite_header(html, f, site)
            if new != html:
                changed += 1
                if not args.dry_run:
                    f.write_text(new, encoding="utf-8")
                    gz = f.with_name(f.name + ".gz")
                    if gz.exists():
                        gz.write_bytes(gzip.compress(f.read_bytes(), compresslevel=9, mtime=0))
    print(f"[localized-nav] site={site} changed={changed} dry={args.dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
