# DOI-required publication-date audit — 13 September 2026

**Requiring a DOI greatly improves external metadata coverage, but does not
establish day-level publication-date precision.** First-of-month dates remain
especially common before 2000. English-language conflicts are substantially
less common within the PubMed-linked subset, while confirmed full-text and
document-type eligibility still require review.

This repeats the original analysis with one additional pre-sampling constraint:
`NULLIF(btrim(doi), '') IS NOT NULL`. It retains the local dump's `type=article`
and `language=en` conditions, the eight decade strata, the same random seeds,
and the March 30, 2026 snapshot. DOI format, resolution, registry membership,
and successful metadata retrieval are not added eligibility filters.

The [frozen sample](data/audit_20260913_doi/sample.csv),
[manifest](data/audit_20260913_doi/manifest.json),
[Crossref comparisons](data/audit_20260913_doi/comparisons.csv),
[PubMed coverage](data/audit_20260913_doi/pubmed_coverage.csv),
[comparison CSV](data/audit_20260913_doi/comparison_with_original.csv), and
[review queue](data/audit_20260913_doi/review_queue.csv) are in a separate local
run directory. Generated data and cached responses are ignored by Git; preserve
the directory separately when archiving or sharing the report.

8,000 distinct works, 1,000 per decade; every DOI is non-null and nonblank in the dump.

The samples share 5,280 works. The same seeds and frozen dump were used. Differences are descriptive of the changed eligibility frame; the samples are not independent.

## Date precision and agreement

All percentages below use all sampled works in the relevant decade. Partial compatibility is not exact-day confirmation; discrepancies are not adjudicated errors.

| Decade | Original day 1 | DOI-only day 1 | DOI-only Jan 1 | Exact day agreement | Partial compatible | Outside interval | Unresolved |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1950–1959 | 83.0% | 87.8% | 24.8% | 31.4% | 64.8% | 1.0% | 2.8% |
| 1960–1969 | 84.6% | 89.0% | 24.4% | 32.1% | 62.3% | 1.2% | 4.4% |
| 1970–1979 | 88.0% | 92.8% | 27.0% | 26.1% | 68.2% | 1.4% | 4.3% |
| 1980–1989 | 87.8% | 90.6% | 28.9% | 23.5% | 70.4% | 1.7% | 4.4% |
| 1990–1999 | 86.8% | 90.0% | 25.3% | 26.8% | 68.5% | 1.6% | 3.1% |
| 2000–2009 | 71.5% | 60.2% | 22.7% | 25.8% | 43.6% | 19.6% | 11.0% |
| 2010–2019 | 50.3% | 44.2% | 20.1% | 29.3% | 30.9% | 24.9% | 14.9% |
| 2020–2026 | 30.7% | 27.1% | 15.0% | 47.7% | 13.9% | 20.2% | 18.2% |

## External coverage and eligibility

Crossref metadata found: **7,439/8,000**. No usable Crossref comparator date: **631**. A present DOI does not guarantee a Crossref record or useful date.

PubMed records found: **1,719**. Metadata from either provider: **7,449**; neither provider: **551**.

PubMed lists English for **1,696**, another language without English for **23**, and unknown language for **0**. These counts concern the PMID-linked subset and do not establish full-text eligibility for the entire sample.

There are **716** dates outside the Crossref comparator interval: **709** earlier and **7** later. Missing online events, version differences, and source corrections remain possible explanations.

The sample includes **21** works dated 2026. The March 2026 snapshot does not represent the full calendar year.

## Interpretation

The DOI constraint restricts the target population to DOI-bearing records labeled English articles in this dump. It does not confirm language, document type, source independence, first public availability, or day-level precision. Overall figures describe the balanced sample, not population-weighted estimates.

Raw-date intervals, event definitions, missing-provider outcomes, and the independent-review protocol are unchanged. Cached external evidence preserves original retrieval timestamps. Publisher/PDF adjudication and citation-order sensitivity analysis remain necessary.

`comparison_with_original.csv` also includes the original sample restricted to DOI-bearing works, with its actual (smaller) decade denominators. This separates conditioning on DOI within the old sample from the additional draws required to reach 1,000 per decade.

## What changed relative to the first audit

| Measure | Original sample | DOI-required sample |
|---|---:|---:|
| Works | 8,000 | 8,000 |
| DOI present | 5,280 (66.0%) | 8,000 (100%) |
| Crossref metadata found | 4,877 (61.0%) | 7,439 (93.0%) |
| Metadata from Crossref or PubMed | 5,600 (70.0%) | 7,449 (93.1%) |
| Exact-day agreement with Crossref comparator | 1,650 (20.6%) | 2,427 (30.3%) |
| Compatible only with partial date | 2,684 (33.6%) | 4,226 (52.8%) |
| No usable Crossref comparator date | 3,168 (39.6%) | 631 (7.9%) |
| PubMed lists another language without English | 372/1,859 (20.0%) | 23/1,719 (1.3%) |

The denominators in the final row are the PMID-linked subsets, not all 8,000
works. Those subsets differ in composition and are concentrated in medicine.
These language labels are not substitutes for full-text review.

The fraction outside the Crossref interval rises when expressed over all
8,000 records because more records now have comparison dates. Among records
with usable comparator dates, it is 716/7,369 (9.7%) in the repeat versus
498/4,832 (10.3%) originally. Neither figure is an adjudicated error rate, and
neither pooled comparison is a population-weighted estimate.

The day-1 pattern differs by decade: it increases from 83.0–88.0% to
87.8–92.8% for the 1950s–1990s, while decreasing in each post-2000 stratum.
January 1 becomes less common in every stratum. This is consistent with
removing some year-only records while retaining many month-only records;
heaping alone does not establish the source precision of individual works.

## Source checks and remaining adjudication

Three checks from the previous audit were carried forward after confirming
identical underlying dump attributes for shared IDs. No new full publisher/PDF
adjudication is claimed in this repeat:

- **W2792928804** remains in the DOI-required sample. Its DOI does not change
  the observed Spanish-language full text or the September–December 2017 issue
  period, compared with January 1 in the dump. The paper's first-public
  availability still has not been established. [Article PDF, pp. 163–164](https://dialnet.unirioja.es/descarga/articulo/6235670.pdf)
- **W2052470854** still has a June 30, 2003 dump date versus a July 2003 print
  month in Crossref/PubMed. An earlier online event remains unresolved.
  [PubMed record](https://pubmed.ncbi.nlm.nih.gov/12834667/)
- **W2109945233** retains conflicting event dates: the dump gives July 9, 2011;
  cached PubMed XML gives an electronic date of July 8; Crossref gives September
  15; the publisher page displays August 25. A DOI does not identify which
  event should define the network timestamp.
  [PubMed record](https://pubmed.ncbi.nlm.nih.gov/21742863/),
  [publisher article](https://journals.asm.org/doi/10.1128/jb.05136-11)

The non-DOI thesis and German-language example from the first report are
excluded by the new frame. Their exclusion does not imply that all remaining
records are eligible English research articles. There are 55 automated title
identity flags requiring review. No sampled year/date conflicts or dates after
the snapshot release were found.

## Reproducibility and validation

The repeat contains the original sample's 5,280 DOI-bearing works plus 2,720
additional probability-sampled works. All shared dump attributes are identical
except their new within-decade ranks. All eight strata contain 1,000 unique
works with nonblank DOIs; a separate 100-record missing-year diagnostic sample
also satisfies the DOI requirement.

All Crossref DOI lookups and all 1,719 PubMed lookups completed. Existing
Crossref envelopes were copied into the new run to preserve original retrieval
timestamps and avoid refreshing shared evidence. New DOI outcomes were fetched
and cached. The original run was not overwritten. Seven regression tests
passed, including cache reuse across changed sample/batch boundaries; the run
comparison validates sample checksums, coverage, and eligibility.

Run `compare_runs.py` as described in [the protocol](README.md) to regenerate
the comparative tables. The detailed [repeat provenance](data/audit_20260913_doi/repeat_provenance.json)
records the source run, hashes, overlap, and carried-forward reviews.
