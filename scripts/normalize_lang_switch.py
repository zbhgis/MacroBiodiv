#!/usr/bin/env python3
"""Normalize the top-bar language switcher to one dropdown across zh/en/es/fr.

Works on generated static sites (GeoSciPlot, MacroBiodiv, Article).  The target
language URLs are collected from the page's own hreflang alternates and current
switcher, then checked against the local site tree; missing translations fall
back to the target locale home instead of emitting a dead URL.

Usage:
    python scripts/normalize_lang_switch.py [--site E:/AAAproject/X/site]
                                             [--domain https://x.example]
                                             [--no-takeover-js] [--dry-run]
"""
from __future__ import annotations

import argparse
import gzip
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

LOCALES = ("zh", "en", "es", "fr")
HL = {"zh": "zh-CN", "en": "en", "es": "es", "fr": "fr"}
NAMES = {"zh": "中文", "en": "English", "es": "Español", "fr": "Français"}
SHORT = {"zh": "ZH", "en": "EN", "es": "ES", "fr": "FR"}
LOCALE_DIRS = {"en", "es", "fr"}

CARET = ('<svg class="mnav-more-caret" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
         'stroke-width="2" aria-hidden="true"><path stroke-linecap="round" stroke-linejoin="round" '
         'd="m6 9 6 6 6-6"/></svg>')

TAKEOVER_JS = (
    '<script data-mnav-all>(function(){var items=[].slice.call(document.querySelectorAll(".mnav-more"));'
    'function set(m,open){m.setAttribute("data-open",open?"true":"false");m.classList.toggle("open",open);'
    'var b=m.querySelector(".mnav-more-trigger");if(b)b.setAttribute("aria-expanded",open?"true":"false");}'
    'items.forEach(function(m){var old=m.querySelector(".mnav-more-trigger");if(!old)return;'
    'var b=old.cloneNode(true);old.parentNode.replaceChild(b,old);'
    'b.addEventListener("click",function(e){e.preventDefault();e.stopPropagation();'
    'var open=m.getAttribute("data-open")!=="true";items.forEach(function(o){if(o!==m)set(o,false);});set(m,open);});});'
    'document.addEventListener("click",function(e){items.forEach(function(m){if(!m.contains(e.target))set(m,false);});});'
    'document.addEventListener("keydown",function(e){if(e.key==="Escape")items.forEach(function(m){set(m,false);});});'
    '})();</script>'
)


def parse_attrs(tag: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for m in re.finditer(r'([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(["\'])(.*?)\2', tag):
        out[m.group(1).lower()] = m.group(3)
    return out


def norm_loc(value: str) -> str | None:
    v = value.lower()
    if v in ("zh", "zh-cn", "zh-hans"):
        return "zh"
    if v in ("en", "en-us", "en-gb"):
        return "en"
    if v in ("es", "es-es"):
        return "es"
    if v in ("fr", "fr-fr"):
        return "fr"
    return None


def match_close(s: str, start: int, tag: str) -> int:
    """Return end index (after closing tag) of the element starting at `start`."""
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


def find_nth(s: str, needle: str, n: int = 0) -> int:
    pos = -1
    for _ in range(n + 1):
        pos = s.find(needle, pos + 1)
        if pos < 0:
            return -1
    return pos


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


class Normalizer:
    def __init__(self, site: Path, domain: str, takeover_js: bool = True, dry_run: bool = False):
        self.site = site.resolve()
        self.domain = domain.rstrip("/")
        self.host = urlparse(self.domain).netloc.lower()
        self.takeover_js = takeover_js
        self.dry_run = dry_run
        self.changed = 0
        self.skipped = 0
        self.bad_links = 0

    # ---------- URL helpers ----------
    def to_path(self, href: str) -> str | None:
        href = href.strip()
        if not href:
            return None
        if href.startswith("//"):
            href = "https:" + href
        if href.startswith(("http://", "https://")):
            u = urlparse(href)
            if u.netloc.lower() != self.host:
                return None
            return u.path or "/"
        if href.startswith("/"):
            return urlparse(href).path or "/"
        return None

    def local_exists(self, path: str) -> bool:
        if not path.startswith("/"):
            return False
        clean = unquote(path.split("?", 1)[0].split("#", 1)[0]).lstrip("/")
        target = self.site / clean
        if clean == "":
            return (self.site / "index.html").is_file()
        if target.is_dir():
            return (target / "index.html").is_file()
        if target.is_file():
            return True
        if not Path(clean).suffix:
            return (target / "index.html").is_file()
        return False

    def home_url(self, loc: str) -> str:
        return "/" if loc == "zh" else f"/{loc}/"

    # ---------- page info ----------
    def page_locale_slug(self, f: Path) -> tuple[str, str]:
        rel = f.relative_to(self.site)
        if rel.parts and rel.parts[0] in LOCALE_DIRS:
            return rel.parts[0], Path(*rel.parts[1:]).as_posix()
        return "zh", rel.as_posix()

    def collect_targets(self, html: str, f: Path) -> tuple[str, dict[str, str]]:
        loc, slug = self.page_locale_slug(f)
        candidates: dict[str, str] = {}

        # 1) header links already present (handles special pages like search)
        hm = re.search(r'<header\b[^>]*class="[^"]*\bmnav\b[^"]*"[^>]*>', html, re.I)
        if hm:
            header_end = match_close(html, hm.start(), "header")
            header = html[hm.start():header_end]
            for a in re.findall(r'<a\b[^>]*>', header, re.I):
                at = parse_attrs(a)
                l = norm_loc(at.get("hreflang", ""))
                if l and at.get("href"):
                    p = self.to_path(at["href"])
                    if p and self.local_exists(p):
                        candidates.setdefault(l, p)

        # 2) head alternates override header links
        for tag in re.findall(r'<link\b[^>]*>', html[: hm.start() if hm else len(html)], re.I):
            at = parse_attrs(tag)
            if "alternate" not in at.get("rel", "").lower() or "text/plain" in at.get("type", "").lower():
                continue
            l = norm_loc(at.get("hreflang", ""))
            if l and at.get("href"):
                p = self.to_path(at["href"])
                if p and self.local_exists(p):
                    candidates[l] = p

        # 3) site-specific translated search routes (slugs differ by locale)
        if self.site.parent.name.lower() == "article" and slug.rstrip("/") in ("search", "search/index.html", "buscar/index.html", "recherche/index.html"):
            search_map = {"zh": "/search", "en": "/en/search", "es": "/es/buscar", "fr": "/fr/recherche"}
            for l, p in search_map.items():
                if self.local_exists(p):
                    candidates[l] = p

        # 4) fallback: same-slug convention (validated), else locale home
        if slug == "404.html":
            fallback_slug = ""
        elif slug == "index.html":
            fallback_slug = ""
        elif slug.endswith("/index.html"):
            fallback_slug = slug[: -len("/index.html")] + "/"
        else:
            fallback_slug = slug
        for l in LOCALES:
            if l in candidates:
                continue
            p = self.home_url(l) if fallback_slug == "" else (f"/{fallback_slug}" if l == "zh" else f"/{l}/{fallback_slug}")
            if self.local_exists(p):
                candidates[l] = p
            else:
                home = self.home_url(l)
                candidates[l] = home if self.local_exists(home) else p
        return loc, candidates

    # ---------- markup ----------
    def desktop_dd(self, loc: str, targets: dict[str, str]) -> str:
        parts = []
        for l in LOCALES:
            href = targets[l]
            href_attr = href.replace("&", "&amp;").replace('"', "&quot;")
            cur = ' aria-current="true"' if l == loc else ""
            parts.append(
                f'<li><a href="{href_attr}" hreflang="{HL[l]}"{cur}>{NAMES[l]}</a></li>'
            )
        return (
            f'<li class="mnav-more mnav-lang" data-open="false">'
            f'<button type="button" class="mnav-link mnav-more-trigger" aria-haspopup="true" '
            f'aria-expanded="false">{SHORT[loc]}{CARET}</button>'
            f'<ul class="mnav-dd mnav-more-dd">{"".join(parts)}</ul></li>'
        )

    def mobile_items(self, loc: str, targets: dict[str, str]) -> str:
        out = []
        for l in LOCALES:
            href = targets[l].replace("&", "&amp;").replace('"', "&quot;")
            cur = ' aria-current="true"' if l == loc else ""
            out.append(f'<li><a href="{href}" hreflang="{HL[l]}"{cur}>{NAMES[l]}</a></li>')
        return "".join(out)

    def patch_header(self, html: str, f: Path) -> str:
        hm = re.search(r'<header\b[^>]*class="[^"]*\bmnav\b[^"]*"[^>]*>', html, re.I)
        if not hm:
            return html
        header_end = match_close(html, hm.start(), "header")
        header = html[hm.start():header_end]
        loc, targets = self.collect_targets(html, f)

        # ---- desktop mnav-links ----
        ul_start = header.find('<ul class="mnav-links">')
        if ul_start >= 0:
            ul_end = match_close(header, ul_start, "ul")
            inner = header[ul_start + len('<ul class="mnav-links">'): ul_end - len("</ul>")]
            spans = top_level_li(inner)
            chunks = [inner[s:e] for s, e in spans]
            lang_idx = [i for i, c in enumerate(chunks) if "hreflang=" in c]
            dd = self.desktop_dd(loc, targets)
            if lang_idx:
                first = lang_idx[0]
                new_chunks = [c for i, c in enumerate(chunks) if i not in lang_idx[1:]]
                new_chunks[first] = dd
            else:
                # insert right before the rightmost "More" dropdown
                more_idx = next((i for i, c in enumerate(chunks) if 'class="mnav-more"' in c or "mnav-more " in c), len(chunks))
                new_chunks = chunks[:more_idx] + [dd] + chunks[more_idx:]
            new_inner = "\n".join(new_chunks)
            header = header[:ul_start + len('<ul class="mnav-links">')] + new_inner + header[ul_end - len("</ul>"):]
        # ---- mobile details ----
        dm = re.search(r'<details\b[^>]*class="[^"]*\bmnav-m\b[^"]*"[^>]*>', header, re.I)
        if dm:
            det_end = match_close(header, dm.start(), "details")
            det = header[dm.start():det_end]
            mu = det.find('<ul class="mnav-dd">')
            if mu >= 0:
                mu_end = match_close(det, mu, "ul")
                minner = det[mu + len('<ul class="mnav-dd">'): mu_end - len("</ul>")]
                mspans = top_level_li(minner)
                mchunks = [minner[s:e] for s, e in mspans]
                mlang = [i for i, c in enumerate(mchunks) if "hreflang=" in c]
                mitems = self.mobile_items(loc, targets)
                if mlang:
                    first = mlang[0]
                    new_m = [c for i, c in enumerate(mchunks) if i not in mlang[1:]]
                    new_m[first] = mitems
                else:
                    # insert after the last regular nav link, before separator
                    sep = next((i for i, c in enumerate(mchunks) if 'mnav-dd-sep' in c), len(mchunks))
                    new_m = mchunks[:sep] + [mitems] + mchunks[sep:]
                mnew = "\n".join(new_m)
                det = det[:mu + len('<ul class="mnav-dd">')] + mnew + det[mu_end - len("</ul>"):]
            header = header[:dm.start()] + det + header[det_end:]

        return html[:hm.start()] + header + html[header_end:]

    def process(self) -> None:
        files = sorted(self.site.rglob("*.html"))
        for f in files:
            rel_parts = f.relative_to(self.site).parts
            if any(p in ("assets", "images", "_next") for p in rel_parts):
                continue
            try:
                html = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if '<header' not in html or 'mnav' not in html:
                continue
            new = self.patch_header(html, f)
            if self.takeover_js and "data-mnav-all" not in new and 'class="mnav-more' in new:
                if "</body>" in new:
                    new = new.replace("</body>", TAKEOVER_JS + "\n</body>", 1)
                else:
                    new = new + TAKEOVER_JS
            if new != html:
                self.changed += 1
                if not self.dry_run:
                    f.write_text(new, encoding="utf-8")
                    gz = f.with_name(f.name + ".gz")
                    if gz.exists():
                        with gzip.open(gz, "wb", compresslevel=9) as fh:
                            fh.write(f.read_bytes())
            else:
                self.skipped += 1
        print(f"[lang-switch] site={self.site} changed={self.changed} unchanged={self.skipped} dry={self.dry_run}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", required=True)
    ap.add_argument("--domain", required=True)
    ap.add_argument("--no-takeover-js", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    n = Normalizer(Path(args.site), args.domain, takeover_js=not args.no_takeover_js, dry_run=args.dry_run)
    n.process()
    return 0


if __name__ == "__main__":
    sys.exit(main())
