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
        ("<span class=\"flabel\">Diario</span>", "<span class=\"flabel\">Revista</span>"),
        ("<dt>Diario</dt>", "<dt>Revista</dt>"),
        ("<dt>paginas</dt>", "<dt>Páginas</dt>"),
        ("<dt>Publicado por primera vez en línea.</dt><dd>Verdadero</dd>", "<dt>Publicado por primera vez en línea</dt><dd>Sí</dd>"),
        ("<dt>Publicado por primera vez en línea.</dt><dd>Falso</dd>", "<dt>Publicado por primera vez en línea</dt><dd>No</dd>"),
        ("<dt>Tipo de artículo</dt><dd>Revisar</dd>", "<dt>Tipo de artículo</dt><dd>Revisión</dd>"),
        ("<dt>Tipo de artículo</dt><dd>Destacar</dd>", "<dt>Tipo de artículo</dt><dd>Foco</dd>"),
        ("<dt>Tipo de artículo</dt><dd>Asuntos que surgen</dd>", "<dt>Tipo de artículo</dt><dd>Cuestiones emergentes</dd>"),
        ("<dt>Tipo de artículo</dt><dd>A fondo</dd>", "<dt>Tipo de artículo</dt><dd>En profundidad</dd>"),
        ("<dt>Tipo de artículo</dt><dd>Ciencia y sociedad</dd>", "<dt>Tipo de artículo</dt><dd>Ciencia y Sociedad</dd>"),
        ('<label for="enPaperJournal">Diario</label>', '<label for="enPaperJournal">Revista</label>'),
        ('<option value="journal_az">Diario A-Z</option>', '<option value="journal_az">Revista A-Z</option>'),
        ('<option value="">All</option>', '<option value="">Todos</option>'),
        ("Registro en inglés de MacroBiodiv", "Ficha de MacroBiodiv"),
        ("MacroBiodiv English record", "Ficha de MacroBiodiv"),
        ("MacroBiodiv French record", "Ficha de MacroBiodiv"),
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
        ("<span class=\"flabel\">Journal</span>", "<span class=\"flabel\">Revue</span>"),
        ("<dt>Journal</dt>", "<dt>Revue</dt>"),
        ("<dt>Publié pour la première fois en ligne</dt><dd>Vrai</dd>", "<dt>Publié pour la première fois en ligne</dt><dd>Oui</dd>"),
        ("<dt>Publié pour la première fois en ligne</dt><dd>Faux</dd>", "<dt>Publié pour la première fois en ligne</dt><dd>Non</dd>"),
        ("<dt>Type d'article</dt><dd>Revoir</dd>", "<dt>Type d'article</dt><dd>Revue</dd>"),
        ("<dt>Type d'article</dt><dd>Avis</dd>", "<dt>Type d'article</dt><dd>Opinion</dd>"),
        ("<dt>Type d'article</dt><dd>Mettre en lumière</dd>", "<dt>Type d'article</dt><dd>En lumière</dd>"),
        ('<label for="enPaperJournal">Journal</label>', '<label for="enPaperJournal">Revue</label>'),
        ('<option value="journal_az">Journal A à Z</option>', '<option value="journal_az">Revue A à Z</option>'),
        ('<option value="">All</option>', '<option value="">Tous</option>'),
        ("MacroBiodiv French record", "Fiche MacroBiodiv"),
        ("MacroBiodiv English record", "Fiche MacroBiodiv"),
        ("<span>Cellule</span>", "<span>Cell</span>"),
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


CANON_JOURNALS = {
    "Nature Communications",
    "Nature Ecology & Evolution",
    "Science",
    "Nature Reviews Biodiversity",
    "Science Advances",
    "Trends in Ecology & Evolution",
    "Nature",
    "One Earth",
    "Nature Climate Change",
    "Nature Sustainability",
    "Nature Cities",
    "Nature Plants",
    "Nature Food",
    "Nature Geoscience",
    "Nature Reviews Earth & Environment",
    "Nature Reviews Microbiology",
    "Nature Water",
    "Cell",
    "Nature Methods",
    "Nature Microbiology",
}

ARTICLE_TYPE_LABELS = {
    "es": {
        "Article": "Artículo",
        "Review": "Revisión",
        "Perspective": "Perspectiva",
        "Opinion": "Opinión",
        "Comment": "Comentario",
        "Editorial": "Editorial",
        "Letter": "Carta",
        "Expert Voice": "Voz experta",
        "Spotlight": "Foco",
        "Correspondence": "Correspondencia",
        "Matters Arising": "Cuestiones emergentes",
        "In Depth": "En profundidad",
        "Policy Article": "Artículo de política",
        "Science & Society": "Ciencia y Sociedad",
    },
    "fr": {
        "Article": "Article",
        "Review": "Revue",
        "Perspective": "Perspective",
        "Opinion": "Opinion",
        "Comment": "Commentaire",
        "Editorial": "Éditorial",
        "Letter": "Lettre",
        "Expert Voice": "Voix d'expert",
        "Spotlight": "En lumière",
        "Correspondence": "Correspondance",
        "Matters Arising": "Questions soulevées",
        "In Depth": "En profondeur",
        "Policy Article": "Article de politique",
        "Science & Society": "Science & Société",
    },
}

JOURNAL_VARIANTS = {
    "es": {
        "Ciencia": "Science",
        "Ciencia avanzada": "Science Advances",
        "Naturaleza": "Nature",
        "Naturaleza, Ecología y Evolución": "Nature Ecology & Evolution",
        "comuna nacional": "Nature Communications",
        "comida nacional": "Nature Food",
        "Comida Nat": "Nature Food",
        "Comida Natural": "Nature Food",
        "Plantas naturales": "Nature Plants",
        "Plantas Naturales": "Nature Plants",
        "Plantas Nat": "Nature Plants",
        "Biodiversidad Nacional Rev": "Nature Reviews Biodiversity",
        "Naturaleza Comentarios Biodiversidad": "Nature Reviews Biodiversity",
        "Reseñas de la naturaleza Tierra y medio ambiente": "Nature Reviews Earth & Environment",
        "Nat Rev Medio Ambiente de la Tierra": "Nature Reviews Earth & Environment",
        "Reseñas de Naturaleza Tierra y Medio Ambiente": "Nature Reviews Earth & Environment",
        "Sostenibilidad de la naturaleza": "Nature Sustainability",
        "Naturaleza Sostenibilidad": "Nature Sustainability",
        "Naturaleza Geociencia": "Nature Geoscience",
        "Geociencias de la naturaleza": "Nature Geoscience",
        "naturaleza agua": "Nature Water",
        "Agua Natural": "Nature Water",
        "Métodos de la naturaleza": "Nature Methods",
        "Métodos de la Naturaleza": "Nature Methods",
        "Métodos Nat": "Nature Methods",
        "Naturaleza Comentarios Microbiología": "Nature Reviews Microbiology",
        "Nature Reviews Microbiología": "Nature Reviews Microbiology",
        "Microbiología de la naturaleza": "Nature Microbiology",
        "Microbiología de la Naturaleza": "Nature Microbiology",
        "Nat Microbiol": "Nature Microbiology",
        "Celúla": "Cell",
        "Celda": "Cell",
        "Ciudades Nacionales": "Nature Cities",
        "Nat Ecol Evol": "Nature Ecology & Evolution",
    },
    "fr": {
        "Avancé en sciences": "Science Advances",
        "Sciences": "Science",
        "Nourriture Nat": "Nature Food",
        "Nat Comm": "Nature Communications",
        "Nat Rev Terre Environ": "Nature Reviews Earth & Environment",
        "Cellule": "Cell",
        "Nat Ecol Evol": "Nature Ecology & Evolution",
        "Nat Clim Chang": "Nature Climate Change",
        "Plantes Nat": "Nature Plants",
        "Villes Nat": "Nature Cities",
        "Eau Nat": "Nature Water",
        "Méthodes Nat": "Nature Methods",
        "Géosciences de la nature": "Nature Geoscience",
    },
}

FIGCAPTION_PREFIX = {
    "Nat Commun": "Nature Communications",
    "Nat Ecol Evol": "Nature Ecology & Evolution",
    "Ciencia": "Science",
    "Sciences": "Science",
    "Nat Rev Biodivers": "Nature Reviews Biodiversity",
    "Avance científico": "Science Advances",
    "Sci Adv": "Science Advances",
    "Tendencias en Ecología y Evolución": "Trends in Ecology & Evolution",
    "Naturaleza": "Nature",
    "Nature": "Nature",
    "One Earth": "One Earth",
    "Nat Clim Chang": "Nature Climate Change",
    "Nat Sustain": "Nature Sustainability",
    "Plantas Nat": "Nature Plants",
    "Plantes Nat": "Nature Plants",
    "Ciudades Nacionales": "Nature Cities",
    "Villes Nat": "Nature Cities",
    "Comida Nat": "Nature Food",
    "Nat Food": "Nature Food",
    "Nat Geosci": "Nature Geoscience",
    "Agua Natural": "Nature Water",
    "Eau Nat": "Nature Water",
    "Nat Rev Medio Ambiente de la Tierra": "Nature Reviews Earth & Environment",
    "Nat Rev Earth Environ": "Nature Reviews Earth & Environment",
    "Nat Rev Microbiol": "Nature Reviews Microbiology",
    "Nat Microbiol": "Nature Microbiology",
    "Celda": "Cell",
    "Cellule": "Cell",
    "Métodos Nat": "Nature Methods",
    "Science Advances": "Science Advances",
    "Science": "Science",
    "Biodiversité": "Nature Reviews Biodiversity",
}


def fix_journal_markup(s: str, loc: str) -> str:
    esc = lambda t: html.escape(t, quote=False)
    variants = dict(JOURNAL_VARIANTS[loc])
    # The filter chips carry the canonical journal name in data-v; use that
    # mapping to repair the translated labels wherever they appear.
    for m in re.finditer(r'<button[^>]*class="chip"[^>]*data-v="([^"]+)"[^>]*>(.*?)<i class="n">', s, re.S):
        canonical = html.unescape(m.group(1))
        label = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        if canonical in CANON_JOURNALS and label:
            variants.setdefault(label, canonical)

    def repl_chip(m: re.Match) -> str:
        head, v, attrs = m.group(1), m.group(2), m.group(3)
        canonical = html.unescape(v)
        if canonical in CANON_JOURNALS:
            return f"{head}{v}{attrs}{v}<i class=\"n\">"
        label = ARTICLE_TYPE_LABELS.get(loc, {}).get(canonical)
        if label:
            return f"{head}{v}{attrs}{esc(label)}<i class=\"n\">"
        return m.group(0)

    s = re.sub(
        r'(<button[^>]*class="chip"[^>]*data-v=")([^"]+)("[^>]*>)(.*?)(<i class="n">)',
        lambda m: f"{m.group(1)}{m.group(2)}{m.group(3)}"
        + (
            m.group(2)
            if html.unescape(m.group(2)) in CANON_JOURNALS
            else esc(ARTICLE_TYPE_LABELS.get(loc, {}).get(html.unescape(m.group(2)), ""))
            or m.group(4)
        )
        + m.group(5),
        s,
        flags=re.S,
    )

    def repl_cj(m: re.Match) -> str:
        title = html.unescape(m.group(1))
        inner = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).strip()
        canonical = (
            variants.get(inner)
            or variants.get(title)
            or (inner if inner in CANON_JOURNALS else None)
            or (title if title in CANON_JOURNALS else None)
        )
        if not canonical:
            return m.group(0)
        return f'<span class="c-j" title="{esc(canonical)}">{esc(canonical)}</span>'

    s = re.sub(r'<span class="c-j"[^>]*title="([^"]*)"[^>]*>(.*?)</span>', repl_cj, s, flags=re.S)

    def repl_fc(m: re.Match) -> str:
        text = html.unescape(m.group(1)).strip()
        prefix = text.split("·", 1)[0].strip()
        canonical = FIGCAPTION_PREFIX.get(prefix)
        if not canonical and text in CANON_JOURNALS:
            canonical = text
        return f"<figcaption>{esc(canonical)}</figcaption>" if canonical else m.group(0)

    s = re.sub(r"<figcaption>(.*?)</figcaption>", repl_fc, s, flags=re.S)
    return s


def fix_journal_names() -> int:
    """Copy journal proper names from /en/paper pages so ES/FR never show machine-translated titles."""
    en_root = SITE / "en" / "paper"
    if not en_root.exists():
        return 0
    fixed = 0
    for loc, label in (("es", "Revista"), ("fr", "Revue")):
        for p in sorted((SITE / loc / "paper").glob("*/index.html")):
            en_page = en_root / p.parent.name / "index.html"
            if not en_page.exists():
                continue
            en_html = en_page.read_text(encoding="utf-8", errors="ignore")
            m_en = re.search(r"<dt>Journal</dt><dd>(.*?)</dd>", en_html, re.S)
            if not m_en:
                continue
            journal_html = m_en.group(1)
            s = p.read_text(encoding="utf-8")
            new_s, n = re.subn(
                rf"<dt>{label}</dt><dd>.*?</dd>",
                lambda _m: f"<dt>{label}</dt><dd>{journal_html}</dd>",
                s,
                count=1,
                flags=re.S,
            )
            if n and new_s != s:
                p.write_text(new_s, encoding="utf-8")
                sync_gz(p)
                fixed += 1
    return fixed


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
                s = re.sub(r"\b(\d+) paginas\b", r"\1 páginas", s)
                fixed = fix_dois(s, doi_map)
                if fixed != s:
                    print(f"[doi] {f.relative_to(SITE)}")
                    s = fixed
            else:
                s = fix_fr_dates(s)
            if f.suffix == ".html":
                s = fix_journal_markup(s, loc)
            if s != orig:
                f.write_text(s, encoding="utf-8")
                sync_gz(f)
                changed.append(str(f.relative_to(SITE)))
    inject_911_abstracts(changed)
    journals_fixed = fix_journal_names()
    print(f"[macro i18n normalize] files changed={len(changed)} journal_files_fixed={journals_fixed}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
