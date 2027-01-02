#!/usr/bin/env python3
"""MacroBiodiv ES/FR 数据层回归：禁止期刊名旧机翻、DOI 破坏、法语 range 误译、摘要漏译与 .gz 不同步。"""
from pathlib import Path
from html.parser import HTMLParser
import gzip, json, re, sys

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BAD = [
    "Naturaleza Cambio Climático", "Nature Changement climatique", "Ecología y evolución de la naturaleza",
    "Nature Ecologie & Evolution", "Avances científicos", "Avancées scientifiques", "Célula", "Cellule",
    "Una Tierra", "Une Terre", "Villes Nature", "Ciudades Naturales", "Plantes naturelles", "Plantas Nat",
    "Méthodes naturelles", "Métodos Nat", "Alimentation naturelle", "Comida Nat", "Citas de la naturaleza",
    "Registro en inglés de MacroBiodiv", "MacroBiodiv French record", "MacroBiodiv English record",
    "Naturaleza · Ciencia · Célula", "Nature · Science · Cellule", "Avance científico", "Nat Rev Medio Ambiente de la Tierra",
    "<h2>Abstracto</h2>", "<h2>Abstrait</h2>", "Résumé original (anglais)",
    "changements de gamme", "changement de gamme", "extension de gamme",
    "contraction de gamme", "contractions de gamme",
    "dernière mise à jour le 2026-12-15",
]
CJK = re.compile(r"[\u4e00-\u9fff]")
DOI_RE = re.compile(r'10\.\d{4,9}/[^\s"\'<>\),;\]]+')
TEXT_SUFFIXES = (".html", ".js", ".json", ".txt", ".xml")
SOURCE_DOIS = set()

class Visible(HTMLParser):
    def __init__(self):
        super().__init__(); self.buf = []; self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"): self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip: self.skip -= 1
    def handle_data(self, data):
        if not self.skip: self.buf.append(data)

def load_source_dois():
    p = ROOT / "meta" / "papers.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return set()
    items = data.get("items", data) if isinstance(data, dict) else data
    out = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        d = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", str(it.get("doi") or "").strip(), flags=re.I)
        if d:
            out.add(d.lower())
    return out

def locale_files(loc):
    d = SITE / loc
    if d.exists():
        for f in d.rglob("*"):
            if f.is_file() and f.suffix in TEXT_SUFFIXES:
                yield f
    for name in (f"llms-{loc}.txt", f"llms-{loc}-full.txt"):
        p = SITE / name
        if p.exists():
            yield p

def main():
    errors = 0; checked = 0
    global SOURCE_DOIS
    SOURCE_DOIS = load_source_dois()
    for loc in ("es", "fr"):
        d = SITE / loc
        if not d.exists():
            print(f"[WARN] missing {d}"); continue
        for f in locale_files(loc):
            checked += 1
            s = f.read_text(encoding="utf-8", errors="ignore")
            rel = f.relative_to(SITE)
            for b in BAD:
                if b in s:
                    print(f"[BAD] {rel}: {b!r}"); errors += 1
            for m in DOI_RE.finditer(s):
                got = re.split(r"[·,;]", m.group(0))[0].rstrip(".").lower()
                if SOURCE_DOIS and got not in SOURCE_DOIS:
                    print(f"[DOI] {rel}: {got!r}"); errors += 1
            if "911cdf10df" in str(rel).replace("\\", "/"):
                for marker in ('class="en-abstract">INTRODUCTION Anthropogenic',
                               '"abstract": "INTRODUCTION Anthropogenic',
                               '"description": "INTRODUCTION Anthropogenic',
                               'name="citation_abstract" content="INTRODUCTION Anthropogenic'):
                    if marker in s:
                        print(f"[EN-ABSTRACT] {rel}: {marker!r}"); errors += 1
            if f.suffix == ".html":
                p = Visible()
                try: p.feed(s)
                except Exception: pass
                visible = " ".join(p.buf)
                visible_no_switcher = visible.replace("中文", "")
                for m in CJK.finditer(visible_no_switcher):
                    print(f"[CJK] {rel}: {visible_no_switcher[max(0,m.start()-25):m.start()+35]!r}"); errors += 1; break
            gz = f.with_name(f.name + ".gz")
            if gz.exists() and gzip.decompress(gz.read_bytes()) != f.read_bytes():
                print(f"[GZ-MISMATCH] {gz.relative_to(SITE)}"); errors += 1
    print(f"[macrobiodiv i18n audit] files={checked} errors={errors}")
    return 1 if errors else 0

if __name__ == "__main__":
    sys.exit(main())
