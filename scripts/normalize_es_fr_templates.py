#!/usr/bin/env python3
"""MacroBiodiv ES/FR 文案、DOI 与周报模板回归修复（可重复执行，幂等）。"""
from __future__ import annotations

import gzip
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
TEXT_SUFFIXES = {".html", ".js", ".json", ".txt", ".xml"}
DOI_RE = re.compile(r'10\.\d{4,9}/[^\s"\'<>\),;\]]+')

REPL = {
    "es": [
        ("El rango de diario seleccionado es el siguiente:", "El conjunto de revistas seleccionado es el siguiente:"),
        ("Serie Naturaleza: Naturaleza, Nature Reviews Earth &amp; Environment, Nature Reviews Biodiversidad, Nature Climate Change, Nature Water, Nature Sustainability, Naturaleza Alimentos, Naturaleza Ecología y Evolución, Nature Geoscience, Naturaleza Plantas, Naturaleza Ciudades, Comunicaciones sobre la Naturaleza",
         "Serie Nature: Nature, Nature Reviews Earth &amp; Environment, Nature Reviews Biodiversity, Nature Climate Change, Nature Water, Nature Sustainability, Nature Food, Nature Ecology &amp; Evolution, Nature Geoscience, Nature Plants, Nature Cities, Nature Communications"),
        ("Serie de ciencias: ciencia, avances científicos", "Serie Science: Science, Science Advances"),
        ("Serie celular: Trends in Ecology & Evolution, Una Tierra", "Serie Cell: Cell, Trends in Ecology &amp; Evolution, One Earth"),
        ("Serie celular", "Serie Cell"),
        ("(Las comunicaciones sobre la naturaleza y los avances científicos a veces se compilan por separado)", "(Nature Communications y Science Advances a veces se recopilan por separado)"),
        ("Diario\u00a0: Una Tierra", "Revista: One Earth"),
        ("Diario\u00a0:", "Revista:"),
        ("Diario: Una Tierra", "Revista: One Earth"),
        ("Diario:", "Revista:"),
        ("Una Tierra", "One Earth"),
        ("Naturaleza · Ciencia · Célula", "Nature · Science · Cell"),
        ("Naturaleza Cambio Climático", "Nature Climate Change"),
        ("Ecología y evolución de la naturaleza", "Nature Ecology & Evolution"),
        ("Avances científicos", "Science Advances"),
        ("Ciudades Naturales", "Nature Cities"),
        ("Citas de la naturaleza", "Nature Cities"),
        ("Comunicaciones de la naturaleza", "Nature Communications"),
        ("Reseñas de la naturaleza Biodiversidad", "Nature Reviews Biodiversity"),
        ("Tendencias en ecología y evolución", "Trends in Ecology & Evolution"),
        ("<h2>Abstracto</h2>", "<h2>Resumen</h2>"),
        ("Resumen: INTRODUCCIÓN", "Resumen completo: INTRODUCCIÓN"),
    ],
    "fr": [
        ("La plage de journaux sélectionnée est la suivante :", "La sélection de revues est la suivante :"),
        ("Série scientifique : Science, avancées scientifiques", "Série Science : Science, Science Advances"),
        ("Série Cellulaire : Tendances en matière d'écologie et d'évolution, One Earth", "Série Cell : Cell, Trends in Ecology &amp; Evolution, One Earth"),
        ("Série Cellulaire", "Série Cell"),
        ("Journal\u00a0: Cellule", "Revue : Cell"),
        ("Journal\u00a0: Une Terre", "Revue : One Earth"),
        ("Journal\u00a0:", "Revue :"),
        ("Journal : Une Terre", "Revue : One Earth"),
        ("Journal : Cellule", "Revue : Cell"),
        ("Nature, Science, Cellule", "Nature, Science, Cell"),
        ("Une Terre", "One Earth"),
        ("Journal :", "Revue :"),
        ("Nature · Science · Cellule", "Nature · Science · Cell"),
        ("Nature Changement climatique", "Nature Climate Change"),
        ("Nature Ecologie & Evolution", "Nature Ecology & Evolution"),
        ("Avancées scientifiques", "Science Advances"),
        ("Villes Nature", "Nature Cities"),
        ("Plantes naturelles", "Nature Plants"),
        ("Méthodes naturelles", "Nature Methods"),
        ("Alimentation naturelle", "Nature Food"),
        ("Changement climatique naturel", "Nature Climate Change"),
        ("Durabilité de la nature", "Nature Sustainability"),
        ("Villes naturelles", "Nature Cities"),
        ("Nature Reviews, Biodiversité", "Nature Reviews Biodiversity"),
        ("Tendances en écologie et évolution", "Trends in Ecology & Evolution"),
        ("Source : Cellule", "Source : Cell"),
        ("Revue : Cellule", "Revue : Cell"),
        ("<h2>Abstrait</h2>", "<h2>Résumé</h2>"),
        ("Résumé original (anglais)\u00a0:", "Résumé complet\u00a0:"),
        ("Résumé original (anglais) :", "Résumé complet :"),
        # French false friend: ecological "range" is "aire de répartition", not "gamme".
        ("changements de gamme de plantes", "changements de l’aire de répartition des plantes"),
        ("changements de gamme", "changements d’aire de répartition"),
        ("changement de gamme", "changement d’aire de répartition"),
        ("contractions de gamme", "contractions d’aire de répartition"),
        ("contraction de gamme", "contraction d’aire de répartition"),
        ("extension de gamme", "extension d’aire de répartition"),
    ],
}

FR_MONTHS = {
    "01": "janvier", "02": "février", "03": "mars", "04": "avril",
    "05": "mai", "06": "juin", "07": "juillet", "08": "août",
    "09": "septembre", "10": "octobre", "11": "novembre", "12": "décembre",
}


def sync_gz(path: Path) -> None:
    gz = path.with_name(path.name + ".gz")
    if gz.exists():
        gz.write_bytes(gzip.compress(path.read_bytes(), compresslevel=9, mtime=0))


def locale_files(loc: str):
    d = SITE / loc
    if d.exists():
        for f in sorted(d.rglob("*")):
            if f.is_file() and f.suffix in TEXT_SUFFIXES:
                yield f
    for name in (f"llms-{loc}.txt", f"llms-{loc}-full.txt"):
        p = SITE / name
        if p.exists():
            yield p


def canonical_doi_map() -> dict[str, str]:
    """Map each paper slug to its Crossref/OpenAlex DOI (lowercase)."""
    try:
        data = json.loads((ROOT / "meta" / "papers.json").read_text(encoding="utf-8"))
    except Exception:
        return {}
    items = data.get("items", data) if isinstance(data, dict) else data
    out: dict[str, str] = {}
    for it in items:
        if not isinstance(it, dict):
            continue
        pid = str(it.get("id") or "")
        doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", str(it.get("doi") or "").strip(), flags=re.I)
        if pid and doi:
            out[pid] = doi.lower()
    return out


def build_doi_fix_map() -> dict[str, str]:
    """Find mistranslated DOIs in Spanish paper pages and map them back to canonical DOIs."""
    canonical = canonical_doi_map()
    mapping: dict[str, str] = {}
    pdir = SITE / "es" / "paper"
    if not pdir.exists():
        return mapping
    for p in sorted(pdir.glob("*/index.html")):
        target = canonical.get(p.parent.name)
        if not target:
            continue
        text = p.read_text(encoding="utf-8")
        for m in DOI_RE.findall(text):
            got = m.rstrip(".").lower()
            if got != target:
                prev = mapping.get(got)
                if prev and prev != target:
                    print(f"[WARN] conflicting DOI map {got}: {prev} vs {target}")
                mapping[got] = target
    return mapping


def fix_dois(text: str, mapping: dict[str, str]) -> str:
    if not mapping:
        return text
    pat = re.compile("|".join(re.escape(k) for k in sorted(mapping, key=len, reverse=True)), re.I)
    return pat.sub(lambda m: mapping[m.group(0).lower()], text)


def fix_fr_dates(text: str) -> str:
    def repl(m: re.Match) -> str:
        y, mo, day = m.group(1), m.group(2), int(m.group(3))
        month = FR_MONTHS.get(mo)
        if not month:
            return m.group(0)
        return f"dernière mise à jour : {day} {month} {y}"
    return re.sub(r"dernière mise à jour le (\d{4})-(\d{2})-(\d{2})", repl, text)


def extract_911_summary(loc: str) -> str | None:
    p = SITE / f"llms-{loc}-full.txt"
    if not p.exists():
        return None
    text = p.read_text(encoding="utf-8")
    i = text.find("911cdf10df/")
    if i < 0:
        return None
    seg = text[i:i + 20000]
    if loc == "es":
        m = re.search(r"Resumen(?: completo)?:\s*(INTRODUCCIÓN[\s\S]*?\[Créditos:[^\n]*\])", seg)
    else:
        m = re.search(r"Résumé(?: original \(anglais\))?(?: complet)?\s*:\s*(INTRODUCTION[\s\S]*?\[Crédits[^\n]*\])", seg)
    return m.group(1).strip() if m else None


def replace_911_jsonld(doc: str, summary: str) -> tuple[str, bool]:
    changed = False

    def repl(m: re.Match) -> str:
        nonlocal changed
        raw = m.group(1)
        try:
            data = json.loads(raw)
        except Exception:
            return m.group(0)
        if not (isinstance(data, dict) and data.get("@type") == "ScholarlyArticle"):
            return m.group(0)
        local = False
        for key in ("description", "abstract"):
            val = data.get(key)
            if isinstance(val, str) and "Anthropogenic" in val:
                data[key] = summary
                local = True
        if not local:
            return m.group(0)
        changed = True
        out = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        return f'<script type="application/ld+json">{out}</script>'

    new = re.sub(
        r'<script\s+type="application/ld\+json">([\s\S]*?)</script>',
        repl,
        doc,
    )
    return new, changed


def inject_911_abstracts(changed: list[str]) -> None:
    for loc in ("es", "fr"):
        summary = extract_911_summary(loc)
        if not summary:
            print(f"[WARN] 911cdf10df {loc}: localized full abstract not found")
            continue
        page = SITE / loc / "paper" / "911cdf10df" / "index.html"
        if not page.exists():
            continue
        doc = page.read_text(encoding="utf-8")
        orig = doc
        doc, _ = replace_911_jsonld(doc, summary)
        escaped = html.escape(summary, quote=False)
        doc, n = re.subn(
            r'(<p[^>]*class="[^"]*\ben-abstract\b[^"]*"[^>]*>)[\s\S]*?(</p>)',
            lambda m: m.group(1) + escaped + m.group(2),
            doc,
            count=1,
        )
        if n != 1:
            print(f"[WARN] 911cdf10df {loc}: en-abstract paragraph not found")
        meta_summary = html.escape(" ".join(summary.split()), quote=True)
        doc, nmeta = re.subn(
            r'(<meta name="citation_abstract" content=")[^"]*(">)',
            lambda m: m.group(1) + meta_summary + m.group(2),
            doc,
            count=1,
        )
        if nmeta != 1:
            print(f"[WARN] 911cdf10df {loc}: citation_abstract meta not found")
        if doc != orig:
            page.write_text(doc, encoding="utf-8")
            sync_gz(page)
            changed.append(str(page.relative_to(SITE)))


def main() -> int:
    changed: list[str] = []
    doi_map = build_doi_fix_map()
    if doi_map:
        print(f"[macro i18n normalize] mistranslated DOIs to repair={len(doi_map)}")
    for loc, pairs in REPL.items():
        for f in locale_files(loc):
            try:
                s = f.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            orig = s
            for a, b in pairs:
                s = s.replace(a, b)
            if loc == "es":
                fixed = fix_dois(s, doi_map)
                if fixed != s:
                    print(f"[doi] {f.relative_to(SITE)}")
                    s = fixed
            else:
                s = fix_fr_dates(s)
            if s != orig:
                f.write_text(s, encoding="utf-8")
                sync_gz(f)
                changed.append(str(f.relative_to(SITE)))
    inject_911_abstracts(changed)
    print(f"[macro i18n normalize] files changed={len(changed)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
