# Publication events in 800 stratified OpenAlex PDFs

Completed 14 September 2026. The audit contains **100 archived PDFs per decade**, 1950–1959 through 2020–2026, sampled from DOI-bearing works labeled English articles in the frozen dump.

Separate online dates were identified for **64** works and issue/volume evidence for **499**. **57** have both. Another event field preserves explicit but medium-unspecified publication dates (48 works; these sets overlap). **271** have no identified comparable journal date under this extraction and review protocol.

The results do **not** justify treating every OpenAlex date as a verified day of first public availability. They distinguish date precision, publication events, retrospective digitization, and unresolved evidence.

[Searchable evidence browser](data/fulltext_decades_final_20260914/evidence_browser.html) · [800-row CSV](data/fulltext_decades_final_20260914/publication_events.csv) · [PDFs by decade](data/fulltext_decades_final_20260914/selected_pdfs/) · [Sampling manifest](data/fulltext_decades_final_20260914/manifest.json)

## Separate event coverage

| Frozen decade | PDFs | Online date | Issue/volume evidence | Issue evidence more precise than year | Unspecified publication date | No comparable journal date |
|---|---:|---:|---:|---:|---:|---:|
| 1950–1959 | 100 | 2 | 51 | 28 | 0 | 49 |
| 1960–1969 | 100 | 0 | 58 | 29 | 0 | 42 |
| 1970–1979 | 100 | 4 | 62 | 29 | 0 | 38 |
| 1980–1989 | 100 | 1 | 61 | 21 | 0 | 39 |
| 1990–1999 | 100 | 3 | 71 | 31 | 0 | 29 |
| 2000–2009 | 100 | 12 | 72 | 31 | 6 | 25 |
| 2010–2019 | 100 | 28 | 66 | 17 | 16 | 24 |
| 2020–2026 | 100 | 14 | 58 | 15 | 26 | 25 |

Issue evidence retains its actual precision: 48 days, 146 months, 7 multi-month ranges, and 298 bibliographic years. A bibliographic year is useful coarse journal evidence; it does not establish a specific issue-release date. The CSV flags it as such. Continuous-publication dates are not silently duplicated as separate issue dates. No month is inferred solely from an issue number.

## Comparison with the frozen OpenAlex date

| PDF event | Exact day | Compatible with partial interval | OpenAlex earlier | OpenAlex later | Unresolved |
|---|---:|---:|---:|---:|---:|
| Online | 27 | 0 | 26 | 11 | 736 |
| Issue/volume | 31 | 374 | 88 | 6 | 301 |
| Published, medium unspecified | 34 | 2 | 10 | 2 | 752 |

These are discrepancies from the **named PDF event**, not proven database error rates. An online date can legitimately precede an issue. Later online dates can describe retrospective platform publication or digitization. Nominal issue dates need not equal actual distribution dates. A year/month match does not validate OpenAlex's exact day.

OpenAlex dates fall on day 1 for **567/800**, including January 1 for **289/800**. The live API date differs from the frozen dump for **8** works; both comparisons are retained in the CSV. Heaping is a diagnostic signal, not proof of error in any particular record.

## First public availability and preprints

The target is **first public availability**, with versions kept separate. `earliest_documented_journal_lower/upper` describes the earliest of the observed journal events; `earliest_documented_any_version_lower/upper` additionally uses documented preprint announcement months. These are intervals for the earliest *observed* event, not proof that no earlier version existed. Their names do not make nominal issue dates verified distribution dates. Missing dates remain missing.

The final OpenAlex location records link **10 works** to preprint repositories. arXiv first-submission histories were retrieved for **9**, with journal DOI agreement recorded. First submission and first announcement are different events. arXiv's identifier establishes the first-announcement **month**; the exact public-release day remains unresolved. For example, an arXiv record submitted on 30 September 2008 has identifier 0810.0011, giving October first announcement. We do not substitute September 30 for availability. [arXiv availability and identifier policy](https://info.arxiv.org/help/availability.html)

[Preprint records and source links](data/fulltext_decades_final_20260914/preprint_dates.json) keep these repository metadata separate from PDF evidence. The linked SSRN item's posting date could not be established here. Unlinked preprints may exist; the search is limited to locations in the sampled OpenAlex records. A preprint's earlier availability also does not establish when the journal version's particular reference list became public.

## Cases illustrating the modeling problem

| Work | Frozen OpenAlex | PDF evidence | Implication |
|---|---|---|---|
| [JBC Foxp3 study](data/fulltext_decades_final_20260914/content/W2055883006.pdf#page=1) | 2008-12-25 | Online 2008-12-24; issue 2009-02-27 | Journal online release precedes issue by 65 days. |
| [Endoscopy study](data/fulltext_decades_final_20260914/content/W2981682100.pdf#page=2) | 2019-10-25 | Online 2019-10-25; issue year 2020 | Different publication years for online and issue events. |
| [CrTe₂ electronic structure](data/fulltext_decades_final_20260914/content/W4417267988.pdf#page=1) | 2025-11-20 | Accepted 2025-11-20; published 2025-12-16; preprint first-announced May 2025 | OpenAlex equals acceptance; the preprint was public months earlier. |
| [Cell elastic properties](data/fulltext_decades_final_20260914/content/W3008361203.pdf#page=1) | 2020-01-01 | Online 2020-02-18; accepted 2020-02-07 | OpenAlex 2020-01-01 precedes both named events. |
| [Historical nuclear-science material](data/fulltext_decades_final_20260914/content/W4248658754.pdf#page=2) | 1993-08-01 | Issue August 1993; online 2012-03-15 | Retrospective online release is not original first publication. |
| [Boreal-lake chlorophyll study](data/fulltext_decades_final_20260914/content/W74450308.pdf#page=1) | 2024-12-12 | Journal masthead 2003-03-25 | Frozen/live OpenAlex dates this repository-linked record to 2024-12-12. |
| [Sandstone thermal formation](data/fulltext_decades_final_20260914/content/W2010348089.pdf#page=2) | 1971-03-01 | Original header March 1970; publisher wrapper 1971 | Conflicting document evidence is withheld from issue comparison. |
| [Optically active monoanilides](data/fulltext_decades_final_20260914/content/W4298185535.pdf#page=1) | 1965-08-31 | Visible header 1965; OCR read 1968 | Visual review corrected an OCR error before comparison. |

## Sampling and availability bias

Seven decades use the original 1,000-work DOI-required parent strata. The original 1980s pool contained only 91 usable archived PDFs after all 1,000 candidates were assessed. That decade was extended to 2,000 candidates with the same dump, eligibility filters, BERNOULLI seed and MD5 ranking. Its first 1,000 IDs exactly reproduce the original stratum. All 2,000 were then ranked by the same SHA256 full-text sampling rule before selecting 100. The other parent strata were unchanged. This extension changes the candidate pool, not the publication-date criterion.

The final selection assessed **5252** works in fixed within-decade random order. Eligibility was nonmissing DOI, `language=en`, `type=article` in the March dump and a usable PDF archived by the live OpenAlex content service. Download completion order did not determine inclusion. No replacement was made because date evidence was missing, coarse, contradictory, or in a non-English body. Four source-reviewed invalid files (access-block message, supplementary figure, and two different articles) were excluded by PDF hash, with the next candidates taken in the same fixed order. These failures are retained in [content exclusions](data/fulltext_decades_final_20260914/content_exclusions.json) and [attempts](data/fulltext_decades_final_20260914/attempts.json). Older parse failures and bounded download prefetch are also recorded; cached files beyond stopping ranks are not sample members.

The PDFs are a sample conditional on archived full-text availability, not a representative sample of all English-language research articles. The source-country composition demonstrates substantial selection:

| Decade | Parent works | Japan-based source in parent | Japan-based source in 100 PDFs |
|---|---:|---:|---:|
| 1950s | 1000 | 5.6% | 30% |
| 1960s | 1000 | 6.2% | 33% |
| 1970s | 1000 | 3.7% | 21% |
| 1980s | 2000 | 3.2% | 21% |
| 1990s | 1000 | 4.2% | 28% |
| 2000s | 1000 | 3.3% | 13% |
| 2010s | 1000 | 1.9% | 3% |
| 2020s | 1000 | 0.7% | 0% |

Body-language review is available for 106 works, including 24 non-English bodies. This subset combines carried-forward pilot reviews and targeted checks; it cannot estimate the English-language share of all 800. The remaining bodies have not been individually language-adjudicated. Source country is not body language. Metadata eligibility also admits letters, indexes, reports, abstracts and other forms. Known types and languages remain in the CSV. [OpenAlex language/type attributes](https://help.openalex.org/data/works/attributes/)

The 2020–2026 stratum is incomplete because the local snapshot release is 2026-03-30. Stratification uses the dump's year and thus cannot diagnose works excluded or assigned to the wrong decade without an external frame. Equal decade allocation must not be pooled into a population-wide error rate.

## Evidence review and reproducibility

Every selected PDF has a source URL, retrieval timestamp and SHA256. Native text was retained for all pages; OCR covered the first three and last two pages and additional pages detected by article-history labels. OCR used Tesseract 4.1.1 at 180 dpi, English and, for older/CJK documents, Japanese. This is targeted OCR, not visual inspection of every page; image-only interior histories may be missed. [Tesseract command-line documentation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html)

Proposed dates were reviewed in their native/OCR source excerpts, with targeted PDF rendering for OCR conflicts. The annotations are assistant-assisted source review, not independent human double coding. Conflicting issue years, ambiguous numeric dates, receipt/acceptance, download timestamps, body events and reference-list dates were kept out of the relevant comparisons. Publisher/repository wrappers are visible in the evidence notes and are not assumed independent of metadata. The search combines original article histories, journal mastheads and bibliographic headers; it does not claim that every missing date is absent from the document.

The final CSV covers all 800 selected works. [Event evidence](data/fulltext_decades_final_20260914/event_evidence.json), [raw candidate files](data/fulltext_decades_final_20260914/date_candidates/), [page text/OCR](data/fulltext_decades_final_20260914/page_evidence/), [review annotations](pdf_event_review_20260914.json) and [audit checksums](data/fulltext_decades_final_20260914/event_audit_manifest.json) make each coded date traceable to a file and PDF page. The searchable browser links directly to these pages.

For the network model, retain separate version-specific events and interval-valued times. Evaluate sensitivity to journal-online timing, nominal issue timing and earliest documented availability. Do not treat January 1 imputations or acceptance dates as observed arrival times. A claim about why a reference was chosen also requires checking when that reference appeared in the relevant citing version; this audit does not compare reference lists across versions.
