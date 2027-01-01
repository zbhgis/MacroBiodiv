#!/usr/bin/env python3
"""MacroBiodiv ES/FR 周报模板与期刊名回归修复（可重复执行，幂等）。"""
from pathlib import Path
import gzip

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"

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
    ],
}

def main():
    changed = 0
    for loc, pairs in REPL.items():
        d = SITE / loc
        for f in d.rglob("*"):
            if not f.is_file() or f.suffix not in (".html", ".js", ".json", ".txt", ".xml"):
                continue
            s = f.read_text(encoding="utf-8")
            orig = s
            for a, b in pairs:
                s = s.replace(a, b)
            if s != orig:
                f.write_text(s, encoding="utf-8")
                gz = f.with_name(f.name + ".gz")
                if gz.exists():
                    gz.write_bytes(gzip.compress(s.encode("utf-8"), compresslevel=9, mtime=0))
                changed += 1
    print(f"[macro i18n normalize] files changed={changed}")

if __name__ == "__main__":
    main()
