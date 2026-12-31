# About MacroBiodiv

MacroBiodiv collects publicly published literature in macroecology and biodiversity, providing structured metadata, abstracts and weekly digests so researchers can search and review the field quickly.

Metadata comes from Crossref and OpenAlex. The site is generated as a static site, and its code and data are open source on [GitHub](https://github.com/zbhgis/MacroBiodiv).

# Frequently asked questions

## How are papers selected?

The index focuses on macroecology and biodiversity, mainly large-scale studies from Nature, Science, Cell and related journals. The maintainer hand-picks a set of papers each week. After a DOI is added, metadata is fetched automatically from Crossref and OpenAlex, and abstract records are prepared for the library.

## Are the abstracts machine translated? How reliable are they?

The library includes Chinese-language abstract summaries produced by a large language model and reviewed before publication; some titles and abstracts are also checked by hand. Article types (Article, Review, and so on) are likewise assigned with model assistance. The original English abstract is kept alongside the record for comparison — for formal citation, always rely on the original English paper.

## How do I find papers?

The full-site search supports title, author, DOI and abstract text, including the weekly digests. The [English library](https://macrobiodiv.zbhgis.com/en/papers/) supports free-text search plus journal, article-type and year filters, while the Chinese library home can be filtered by tag, journal and year; filtered or sorted results can be shared directly by URL.

## What is the "Weekly Digest"?

The Weekly Digest is a deeper look at a small set of selected papers each week. Issues are archived by month and can be paged through; their full text is searchable too. The entry is in the top menu of the Chinese interface.

## How do I cite a paper or content from this site?

Each paper record provides a citation string and BibTeX that can be copied in one click. For scholarly citation, always cite the original paper via its DOI. When citing curated content from this site, credit MacroBiodiv and include a link to the original paper.

## How can I follow updates?

The RSS section lets you build custom subscription links by journal, article type and item count. Two site-wide feeds are also available: paper updates and weekly-digest updates; add either to any feed reader.

## Can figures on the site be reused directly?

Figures come from the original papers and remain the copyright of the original publishers; they are provided for personal study and reference. For reuse, follow the licence of the original paper and request permission from the publisher where needed.

## Is the site open source?

Yes. It is statically generated, and the code is released under the MIT licence on [GitHub](https://github.com/zbhgis/MacroBiodiv). Literature metadata comes from the public Crossref and OpenAlex scholarly data sources.

## Is an English interface available?

Yes. The English [paper library](https://macrobiodiv.zbhgis.com/en/papers/) offers search, journal/type/year filters, five sort orders and pagination, with 421 English paper records at `/en/paper/<id>/` containing the original English titles, authors, journal metadata, keywords and abstracts. The Chinese interface remains available for translated abstract summaries. An English index for AI crawlers is available at [llms-en.txt](https://macrobiodiv.zbhgis.com/llms-en.txt).

# A note

This is a personally maintained, non-profit literature index with no affiliation to the authors, journals or publishers of the papers it lists. Metadata comes from public data sources, and translated summaries and automated checks can contain mistakes — for searching, reading and citation, rely on the original paper; reuse of figures and data is likewise governed by the original paper's licence. Corrections are welcome through a GitHub [issue](https://github.com/zbhgis/MacroBiodiv/issues).
