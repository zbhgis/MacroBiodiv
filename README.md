<p align="center">
  <img src="assets_src/logo.png" alt="MacroBiodiv" width="160">
</p>

<h1 align="center">MacroBiodiv</h1>

<p align="center">A searchable library of macroecology and biodiversity literature — weekly curated selection from Nature / Science / Cell portfolio journals.</p>

<p align="center"><a href="https://macrobiodiv.zbhgis.com/en/">macrobiodiv.zbhgis.com</a> · <a href="https://macrobiodiv.zbhgis.com/">中文站</a> · <a href="usage.md">Maintenance guide (Chinese)</a> · <a href="DESIGN.md">Design notes (Chinese)</a> · <a href="README.zh-CN.md">中文说明</a></p>

## What is this

A searchable, filterable and subscribable library of macroecology and biodiversity papers:

- **Paper card masonry**: cover image, article type, journal badge and title (Chinese-first in the Chinese UI; English titles on `/en/`), responsive 4 / 3 / 2 columns.
- **Full-text search and multi-dimensional filters**: title / author / DOI / abstract search, multi-select filters for tags, journals and years; filters and sorting are shareable via URL.
- **Weekly digest**: a curated batch of papers with in-depth summaries each week (archived by month, paginated, full-text searchable).
- **Paper detail page**: Chinese summary as the main reading layer with a collapsible English abstract, one-click copy for GB/T 7714 citation and BibTeX, display-size WebP figures (≤1200px) with lightbox to originals, table of contents and previous / next navigation.
- **Site statistics**: collection overview, most-read papers, publication trends, journal and keyword distributions.
- **English pages**: `/en/` landing page, `/en/about/`, a complete English library at `/en/papers/` (search, journal/type/year filters, sorting, pagination) and 421 English paper records at `/en/paper/<id>/` with original English abstracts, backed by `sitemap-en.xml`, `llms-en.txt` and hreflang. The Chinese UI remains unchanged.
- Dark / light themes (dark by default), font-size control, Open Graph cards and Atom feeds.

Paper metadata comes from [Crossref](https://www.crossref.org/) and [OpenAlex](https://openalex.org/). Chinese abstracts and article types are LLM-assisted (draft translation plus review), with manual proofreading for selected entries.

## Local preview

```bash
git clone https://github.com/zbhgis/MacroBiodiv.git
cd MacroBiodiv
python scripts/build_site.py            # static site build (Python 3.9+, no third-party dependencies)
cd site && python -m http.server 7332   # open http://127.0.0.1:7332
```

## Maintenance

Content management and publishing use a local admin interface (paste DOI / upload weekly digest → automatic metadata fetch and Chinese localization → one-click static-site release). Release pipeline, troubleshooting, server deployment and LLM configuration are documented in **[usage.md](usage.md)** (Chinese).

## License

Code is MIT-licensed. Literature metadata comes from [Crossref](https://www.crossref.org/) and [OpenAlex](https://openalex.org/); copyrights belong to the original publishers. The DOI fetching strategy is inspired by [doi2md](https://github.com/zbhgis/doi2md).
