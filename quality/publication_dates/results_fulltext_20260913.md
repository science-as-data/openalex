# Publication dates checked against 100 OpenAlex full texts

Completed 13 September 2026. **The sample does not support treating every
OpenAlex `publication_date` as an observed, accurate day.** It contains both
unsupported precision and discrepancies with explicitly labeled document dates.
These findings are a diagnostic pilot, not an estimated error rate for the dump.

All 100 final documents are PDFs downloaded directly from the OpenAlex content
API. The comparison uses the frozen DOI-required sample's dates; **all 100 live
API dates still equal their frozen dump dates**.

## Results

| Outcome | All 100 works | English full text only, n=78 |
|---|---:|---:|
| Exact agreement with a day-level document date | 15 | 15 |
| Compatible with a coarser document interval; exact day unverified | 45 | 32 |
| Outside the document's stated publication/issue interval | 21 | 15 |
| No publication date identified in the retrieved document | 18 | 15 |
| Different document event: thesis cover date | 1 | 1 |

The selected document evidence has day precision for **23** works, month
precision for **18**, year precision for **38**, and a multi-month range for
**3**; **18** have no identified publication date. The month count includes the
thesis cover, which is kept out of the ordinary publication comparison.
Of the 23 day-level comparators, 15 agree and 8 differ. Restricting to English
texts gives 15 agreements and 7 differences among 22 day-level comparators.
Neither conditional percentage measures the accuracy of all 100 works.

Of the 21 discrepancies, OpenAlex is earlier in 17 and later in 4. These are
differences from the **named document event**, not 21 proven database errors:
an earlier online publication can legitimately precede a printed issue, and an
issue's nominal date need not equal its actual distribution date. The data
retain signed lag intervals rather than inventing a day for month/year dates.

OpenAlex dates fall on the first of a month for **60/100**, including January 1
for **32/100**. Among the English texts these counts are 42/78 and 17/78.
Heaping alone does not establish error: one historical report's corrected cover
actually says January 1, 1954.

## Cases that matter for the proposed citation model

| Work | Frozen and live OpenAlex | Document evidence | Interpretation |
|---|---|---|---|
| [CrTe₂ electronic structure, W4417267988](data/fulltext_100_20260913/content/W4417267988.pdf#page=1) | 2025-11-20 | Accepted 2025-11-20; published 2025-12-16 | OpenAlex equals acceptance, 26 days before stated publication; this pattern is consistent with event confusion, but does not establish how OpenAlex obtained it. |
| [Small-angle X-ray analysis, W1508889367](data/fulltext_100_20260913/content/W1508889367.pdf#page=2) | 2014-07-01 | Published online 2014-05-22 | OpenAlex is 40 days later than an explicitly documented availability event. |
| [Adipocyte study, W2409225877](data/fulltext_100_20260913/content/W2409225877.pdf#page=2) | 2016-06-12 | Available online 2016-06-10 | Two-day difference. |
| [Cell elastic properties, W3008361203](data/fulltext_100_20260913/content/W3008361203.pdf#page=1) | 2020-01-01 | Accepted 2020-02-07; online 2020-02-18 | OpenAlex precedes both events; 48 days before stated online publication. |
| [Thermophoresis study, W4280517677](data/fulltext_100_20260913/content/W4280517677.pdf#page=1) | 2022-05-06 | Available online 2022-04-30 | Six-day difference. |
| [Enterobius treatment, W2012632528](data/fulltext_100_20260913/content/W2012632528.pdf#page=1) | 1977-01-01 | Issue December 1977 | OpenAlex is 334–364 days earlier; scan supports month, not day. |
| [Pediatric nurses, W4386770481](data/fulltext_100_20260913/content/W4386770481.pdf#page=1) | 2023-09-15 | Printed/published date 2023-12-31 | 107-day difference; an earlier online event remains unverified. |
| [Meiofauna thesis, W2259839955](data/fulltext_100_20260913/content/W2259839955.pdf#page=1) | 2010-01-01; frozen type article | Doctoral thesis cover November 1978 | Document-type and historical-date problem; cover date is not assumed to be repository release date. The live API now labels it dissertation. |

Additional dates and their event labels are recorded in
[supplementary event annotations](fulltext_other_events_20260913.tsv).
For example, a 1993 abstract collection has an online date in 2012 on its
publisher wrapper; treating that retrospective digitization as first publication
would produce a misleading comparison.

## Language and document eligibility

**22 of the 100 documents have non-English bodies**, despite the frozen
OpenAlex records being labeled `language=en`: 15 Japanese and one
each Indonesian, German, Portuguese, Korean, French, Serbian, and Slovenian.
Several have English titles or abstracts. These cases remain in the audit and
the table also reports the English-body subset; they were not silently replaced.
OpenAlex documents that its language detection concerns metadata, which need
not match full-text language. [OpenAlex work attributes](https://help.openalex.org/data/works/attributes/)

The files also include conference abstracts, news, letters, a reviewer list,
reports, a book review, an erratum, and a thesis. `type=article` therefore does
not by itself define a homogeneous set of research articles for this project.
The form classifications in the evidence table are review judgments, not an
independently validated taxonomy.

All 100 satisfy the **frozen** DOI-present constraint. One work, W24987276,
now has a null DOI in the live API; its title and work ID still match the
Japanese document. It is retained because this is an audit of the frozen sample.
The live API also corrects its language to Japanese and changes the type of
eight sampled works: the current labels are 92 articles, three conference papers,
two reports, two conference abstracts, and one dissertation. None of these live
corrections changes the frozen sampling eligibility or the publication dates.

## Decade distribution

This is one global random sample of available texts from the balanced
8,000-work parent, not a second sample with equal decade quotas.

| Frozen decade | PDFs | Exact day | Compatible partial | Outside interval | No comparable publication date |
|---|---:|---:|---:|---:|---:|
| 1950–1959 | 11 | 5 | 1 | 1 | 4 |
| 1960–1969 | 10 | 0 | 4 | 3 | 3 |
| 1970–1979 | 13 | 1 | 6 | 1 | 5 |
| 1980–1989 | 6 | 0 | 3 | 2 | 1 |
| 1990–1999 | 12 | 0 | 8 | 3 | 1 |
| 2000–2009 | 8 | 0 | 8 | 0 | 0 |
| 2010–2019 | 15 | 4 | 5 | 4 | 2 |
| 2020–2026 | 25 | 5 | 10 | 7 | 3 |
| **Total** | **100** | **15** | **45** | **21** | **19** |

The last column includes the thesis. Small cell sizes and differences in
document availability/type prevent reliable decade-specific error estimates.
The original dump's 2026 coverage is incomplete; this sample does not remedy it.

## Collection and review method

1. Start with the frozen 8,000 DOI-bearing, English-labeled articles: 1,000 per
   decade from the earlier audit. Rank all IDs by SHA-256 of
   `fulltext-audit:20260913:` plus the full OpenAlex work ID, in ascending order.
2. Traverse that fixed random order, using live singleton API lookups to inspect
   `has_content`. Try the archived PDF first, then advertised GROBID XML if needed.
   Continue until 100 usable documents are retrieved. Do not select on date
   agreement, readable dates, language found in the body, or text extraction success.
3. The final selection ends at **random rank 526**: 416 records have no advertised
   archived content, 10 yield unusable content, and 100 yield usable PDFs. These
   counts describe the assessed prefix; they are not full-parent coverage counts.
   Unusable material comprises empty/damaged files and previews without the
   article body. Scanned visible papers remain eligible.
4. A temporary credit interruption prompted public-link fallback downloads.
   After the user added credits, these were preserved separately and replaced
   with direct archive downloads; previously skipped ranks were revisited.
   **No public-link fallback file contributes to the final 100-document audit.**
   Two fallback links returned preprints where the archive returned journal PDFs,
   demonstrating why version identity matters. All selected final IDs and dates
   were rejoined to their final files.
5. Review extracted page text, publication-history contexts, headers/footers,
   and targeted rendered pages. Record explicit online/publication dates when
   present; otherwise retain issue/cover/wrapper precision. Keep materially
   different events separate. Never substitute receipt, acceptance, copyright,
   reference-list, PDF metadata, download, or conference dates for publication.
   A documented older original issue takes precedence over later digitization.

This was a **single AI-assisted review**, with targeted visual checking rather
than independent dual adjudication or exhaustive visual inspection of every
page. “No date identified” is a review outcome, not proof no date exists.
The dated-event choices and page locators are explicit so colleagues can revise
them. Coarse compatible dates do not demonstrate that OpenAlex originally had
only coarse evidence.

Two recent Scientific Reports PDFs illustrate extraction risk: W3035252449's
text layer says a placeholder where its rendered page 11 says June 15, 2020;
W3105924160's text layer omits the online date visible on page 8, November 18,
2020. Both are exact agreements after visual inspection. More generally,
OpenAlex warns that GROBID parsing can omit or misread information and does not
perform OCR. [OpenAlex full-text documentation](https://help.openalex.org/access/fulltext/)

Availability depends on archive coverage, publishers, document types, and
historical period. This sample estimates neither all-dump nor all-English-article
date accuracy. Agreement with a PDF also cannot establish the earliest time a
particular version or reference list circulated.

## Consequences for the model and saved evidence

For now, use event-labeled date intervals and allow uncertain ordering. Before
fitting a daily network-change model, distinguish the time a cited work became
available from the time a citing work's references were chosen. Test whether
risk sets and estimates change under month/year aggregation, online-versus-issue
dates, and uncertainty intervals. The observed one-day through multi-month
differences could change reference eligibility near the citing event. This
audit has not yet tested citation-edge ordering or model stability.

- [100-row comparison CSV](data/fulltext_100_20260913/fulltext_comparisons.csv):
  dump/live dates and DOIs, document dates, event types, precision, lag bounds,
  language/form judgments, notes, page locators, paths, source URLs, and hashes.
- [Review annotations](fulltext_review_20260913.tsv): one review record per final work.
- [Review version manifest](fulltext_review_manifest_20260913.json): binds those
  decisions to the exact sample and document hashes; changed files require review.
- [Machine-readable summary](data/fulltext_100_20260913/fulltext_summary.json).
- [Selection manifest](data/fulltext_100_20260913/manifest.json) and
  [retrieval outcomes](data/fulltext_100_20260913/attempts.json).
- [100 selected PDFs](data/fulltext_100_20260913/selected_pdfs/), extracted text, and
  rendered review pages are kept under the ignored audit directory.

All selected file hashes and source routes were checked, along with parent
eligibility, unique work IDs, sample size, and complete annotation coverage.
The publication-date regression suite passes 11 tests, including compressed
XML, blank/placeholder files, leap-year intervals, and coarse-date comparisons.
