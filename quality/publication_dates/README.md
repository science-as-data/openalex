# Publication-date quality audit

Assess whether the local OpenAlex dump supports temporal ordering for a model
of reference choice. This is a staged audit: automated metadata comparison is
followed by independent source review and model sensitivity analysis. Neither
a syntactically complete date nor agreement between databases proves accuracy.

## Frozen sampling design

- Eight strata: 1950–1959, 1960–1969, …, 2010–2019, 2020–2026; 1,000 works each.
- Frame: the **local dump's** `type = 'article' AND language = 'en'`, stratified
  by its `publication_year`. Reviews and other labeled types are outside this
  initial scope. Confirm actual document type and full-text language in review.
- The original audit keeps works without DOIs. The requested DOI-only repeat
  adds `--require-doi`, requiring `NULLIF(btrim(doi), '') IS NOT NULL` **before**
  within-decade ranking. A present DOI need not resolve or belong to Crossref.
  This changes the target population to DOI-bearing works. Each run has its own
  frozen files and manifest; filtering the original 8,000 rows alone would not
  retain 1,000 per decade. Using the same seeds makes the samples overlap, so
  their differences should not be analyzed as independent samples.
- Keep missing `publication_date`, zero linked references,
  retracted works, unknown journals/topics, and expansion-corpus records.
  These properties are potential bias predictors, not exclusion criteria.
- Missing years cannot be assigned to a decade. Preserve a separate random
  diagnostic sample of up to 100 such records; it is additional to the 8,000.
  Candidate counts also track out-of-range years. Year misclassification can
  move works across strata or exclude eligible works; this design cannot measure
  false exclusions without an external sampling frame.
- The local release notes identify **RELEASE 2026-03-30**. The final stratum is
  incomplete, especially 2026. Do not equate snapshot release with guaranteed
  coverage through that day. Retain future-dated records and flag them.
- PostgreSQL row-level `BERNOULLI(1) REPEATABLE(20260913)` selects candidates,
  then an independently salted MD5 rank selects 1,000 in each decade.
  Conditional on enough candidates, random thinning followed by a uniform
  within-stratum selection yields a simple random sample without replacement
  (using reproducible pseudorandom ranks). Unlike block sampling, eligibility
  is not affected by clustering of works on disk. Insufficient strata abort;
  a higher-rate run must use a new directory and be recorded, never selectively
  refill based on verification success. DOI eligibility is fixed in advance
  for the DOI-only repeat.
- `REPEATABLE` depends on the physical table remaining unchanged. Archive the
  actual selected IDs, sample checksum, SQL, parameters, timestamps, database
  version, and release-notes hash. Do not refresh sampled fields from the live
  OpenAlex API: this audit evaluates the frozen dump.
- Candidate counts are **not population counts**. Report per-decade estimates.
  Overall population estimates will require decade population counts and
  weights `N_h/n_h`; simply pooling the equal-size strata answers a different
  question. Domain/publisher summaries pooled across decades are descriptive
  of the balanced sample, not population rates. Cross-tabulate with decade
  before interpreting field or publisher differences.

## What date is being validated?

The user-confirmed target is **first public availability**, recording journal
online publication, issue/print publication, and preprint availability as
distinct events. Retain acceptance/submission dates when available. A preprint
may have a different reference list, so its availability does not date every
reference in the journal version. Historical online dates may be digitization
dates. Issue labels need not equal actual distribution dates.

OpenAlex's current documentation describes `publication_date` as usually the
earliest electronic-publication date for the primary-location version; other
versions may be earlier. Its language label describes automatically detected
metadata language, which may differ from full-text language. These are current
definitions, not a guarantee that every March snapshot row follows them.
[OpenAlex work attributes](https://help.openalex.org/data/works/attributes/)

Store every date with event, version, raw value, supported precision, lower and
upper bounds, source URL, retrieval date, locator (page/section), and reviewer.
Year-only means January 1–December 31; month-only means the complete month.
Seasonal or conflicting dates require review. Never fill in missing components
and then call the result observed day-level precision. January 1/day 1 heaping
is a diagnostic signal, not proof that individual dates are wrong.

## 100 available PDFs per decade: completed extension

The [800-PDF report](results_fulltext_decades_20260914.md) supersedes the
global-100 pilot for comparisons by decade. The final artifact directory is
`data/fulltext_decades_final_20260914/`; use its `selected_pdfs/` folders, not
all cached content files. The CSV and searchable `evidence_browser.html` retain
online, nominal issue/volume, and medium-unspecified publication dates separately.
Bibliographic years are labeled as coarse evidence, not exact issue dates.
Preprint first submissions and first-announcement months are separate fields.

The 1980s parent was extended from 1,000 to 2,000 works after the original pool
was exhausted at 91 usable PDFs. The other seven parents remain unchanged.
`data/doi_decades_extended_20260913/manifest.json` records both source hashes and
the extension; the first 1,000 extended IDs reproduced the original 1980s IDs.
This is an extension for full-text availability sampling, not replacement of
the original metadata audit based on date-verification success.

Four source-reviewed invalid content files were replaced by the next candidates
in the same random order. Preserve `pdf_content_exclusions_20260914.json` and
the final directory's identical `content_exclusions.json` when reproducing the
collection. Exclusions are tied to PDF hashes. Missing dates, non-English bodies,
and metadata type corrections do not cause replacement.

To rebuild the completed comparison from its local caches:

```bash
python quality/publication_dates/date_candidates.py \
  quality/publication_dates/data/fulltext_decades_final_20260914
python quality/publication_dates/compare_pdf_events.py \
  quality/publication_dates/data/fulltext_decades_final_20260914
python quality/publication_dates/report_pdf_events.py \
  quality/publication_dates/data/fulltext_decades_final_20260914
python quality/publication_dates/validate_pdf_audit.py \
  quality/publication_dates/data/fulltext_decades_final_20260914
python -m unittest discover -s quality/publication_dates -p 'test_*.py'
```

Collection uses `fulltext.py PARENT --output OUTPUT --per-decade --reuse-root
PREVIOUS_OUTPUT`. `sample.py --only-decade 1980 --per-decade 2000 --require-doi`
reproduces the supplemental sampling query on the unchanged physical database.
New collection designs require separate output directories. The collector uses
`has_content.pdf` and the OpenAlex content service, with bounded prefetch and
selection strictly in seeded order. The optional public-link fallback belongs
to the old global sampling mode and is not used here.

`ocr_dates.py AUDIT --ocr-root ROOT --workers 4` caches native text for every
page and targeted OCR. It requires PyMuPDF and the extracted Tesseract 4.1.1
runtime with English/Japanese data; this run used `/tmp/openalex-ocr`. The
existing `page_evidence/` files suffice for offline comparison, so that temporary
runtime is not needed to rebuild the report. `preprint_dates.py AUDIT
--abstract-pages` retrieves or reuses arXiv histories. It deliberately does not
equate submission and public-announcement dates. `screen_pdf_identity.py`
provides heuristic identity flags using `rapidfuzz`; these are diagnostic,
not definitive identity decisions or automatic sampling exclusions.

All accepted date evidence is tied to its PDF hash and page. The new
`pdf_event_review_20260914.json` records source-excerpt decisions and targeted
visual corrections; identical-PDF pilot annotations are also carried forward.
Review was assistant-assisted and not independently double coded. An empty
machine-candidate review queue does not imply every page was visually reviewed
or every missing event is absent. The report states these limits explicitly.

## Evidence and adjudication

1. Inspect the publisher's article history, original article/issue PDF or scan,
   and issue contents. Prefer evidence explicitly tied to the relevant event.
   Record contradictions rather than applying a blanket source ranking.
2. Use publisher-deposited Crossref dates for scalable corroboration, retaining
   separate `published-online`, `published-print`, `published`, and `issued`
   date parts. Created/deposited timestamps concern metadata, not publication.
   The script caches them for provenance but does not compare them as events.
   [Crossref date definitions](https://community.crossref.org/t/date-types-in-the-rest-api/15118)
3. Use PubMed/PMC publication histories, repository version histories, and
   library/archival issue records to corroborate or fill gaps. Check identity
   using title, authors, journal, volume, pages, and DOI. No-DOI works remain
   in the sample and require bibliographic lookup. Failure to verify is an
   outcome, never a reason to replace a sampled work.
4. Crossref/OpenAlex agreement can reflect shared upstream metadata. Record it
   as agreement, not ground truth. Live Crossref corrections since March are
   another explanation for discrepancies. Do not treat `published`, `issued`,
   and print dates as three independent sources.

The first 25 random ranks per decade are a prespecified **200-work random
independent-review pilot**, before looking at discrepancies. Also investigate
large disagreements, heaped dates, no-DOI cases, possible identity mismatches,
and non-journal source types as diagnostic cases. Keep those selections labeled
separately; a discrepancy-selected subset cannot estimate an error rate.
The complete 8,000-row review queue supports eventual full adjudication. A
second reviewer should independently code a random subset and all unresolved
conflicts, with the adjudication history retained.

## Outputs and interpretation

`sample.json`/`sample.csv` freeze 8,000 works. `manifest.json` records provenance.
`comparisons.csv` retains all sample rows and lookup failures. `date_evidence.csv`
stores each available Crossref event and its raw precision. `review_queue.csv`
is a fillable independent-review sheet and is never overwritten on rerun.
`automated_report.md` and `summary_by_group.csv` summarize the first pass.
Generated data and response caches live under the ignored `data/` directory.

With `--pubmed`, all available PMIDs are also fetched in cached XML batches.
`pubmed_coverage.csv` preserves language and publication-type labels for the
entire sample, including records without PMIDs. `pubmed_date_evidence.csv`
separates issue dates, electronic article dates, and submission/acceptance
history. Indexing events (`pubmed`, `medline`, `entrez`) are excluded from
publication-date comparisons. Free-text ranges/seasons remain unresolved;
`und` is unknown language, not evidence of a non-English full text. PubMed is
another metadata source, not independent full-text verification. Its subset
is medically concentrated and cannot represent all sampled works.
[NLM XML documentation](https://www.nlm.nih.gov/bsd/licensee/elements_descriptions.html)

The automated comparator takes the minimum of the *reported* online/print
intervals, falling back to generic published/issued intervals. It does not
establish that no earlier version existed. Compare each event individually
using the evidence table. The signed date error is OpenAlex minus comparator;
partial dates give error bounds. Report exact-day agreement separately from
compatibility with coarse intervals, missing data, and discrepancies. Inspect
identity/type mismatches before interpreting discrepancies as date errors.

For adjudicated outcomes, estimate by decade: verified day/month/year precision;
absolute error exceeding 1/7/30/90/365 days; signed bias; unresolved fraction;
and year/decade misclassification. Use Wilson intervals for proportions and
resampling for error quantiles, preserving the decade design. With 1,000
independent observations, a worst-case proportion has about ±3.1 percentage
points of 95% sampling uncertainty before verification losses. The 25-per-decade
review pilot has much wider uncertainty and serves to refine the protocol.
Show denominators and unresolved cases; bound all-sample error prevalence by
classifying unresolved cases as all correct versus all wrong. Investigate
variation by decade/year, field, publisher/source, DOI availability, expansion
status, reference count, and verification success. Precision and missingness
may both be nonrandom. Do not infer day precision from absence of date heaping.

## Consequences for a reference-choice model

An article's publication date is only a proxy for when its reference choices
were made; the reference list can be largely fixed before publication. Even
perfect publication dates would not recover the exact decision times.

In a subsequent edge audit, retrieve references of sampled citing works plus
the cited works' dates and available versions. This is a sample of citing works,
not a uniform sample of citation edges. Report missing targets, ties, and
apparently future citations, keeping no-reference works in the work denominator.
For citing interval `[L_i,U_i]` and cited availability `[L_j,U_j]`, `U_j < L_i`
establishes ordering, `L_j > U_i` establishes reversal under those event
definitions, and overlapping intervals leave it unresolved. Same-day order is
unknown without timestamps. Private circulation and reference-list revisions
can also explain apparent reversals; do not automatically delete those edges.

Assess sensitivity to day/month/year time bins, tied events, alternative
online/print/preprint definitions, lag buffers, and date intervals. Any date
imputation must declare assumptions and examine nonuniform alternatives.
Compare risk-set eligibility and parameter stability under these choices before
deciding whether OpenAlex dates support the planned temporal resolution. No
model fitness decision follows from metadata agreement alone.

## Run

The [100-document full-text pilot](results_fulltext_20260913.md) draws from the
DOI-required sample in a separate globally randomized order. It does not replace
the previously specified 200-work source-review pilot or complete that review.
It uses the OpenAlex content API, retaining the frozen dump attributes and live
API attributes separately. Credentials are read locally and excluded from outputs.
Additional dependencies: `pip install pymupdf lxml`.

```bash
python quality/publication_dates/fulltext.py \
  quality/publication_dates/data/audit_20260913_doi/sample.json \
  --output quality/publication_dates/data/fulltext_100_20260913
python quality/publication_dates/review_fulltext.py \
  quality/publication_dates/data/fulltext_100_20260913
python -m unittest discover -s quality/publication_dates -p 'test_*.py'
```

The key defaults to `~/.apiKeys/open_alex.txt`; plain keys, JSON, and env-style
`OPENALEX_API_KEY=...` are supported. `--check-allowance` prints only allowance
fields, without fetching works or content. Existing content and metadata are
cached. Preserve `content_exclusions.json`: it records a reviewed abstract-only
XML response, keyed to its file hash, that must not count as full text.
The final audit uses archived PDFs exclusively. The optional
`--public-pdf-fallback` collection mode has a different availability mechanism
and must be reported separately; `review_fulltext.py` rejects that source route.

`fulltext_review_20260913.tsv` records the main dated event or unresolved outcome
for every selected work. Supplementary events are in
`fulltext_other_events_20260913.tsv`. `review_fulltext.py` computes interval
comparisons from these human-readable review decisions; it does not automatically
adjudicate dates. A new sample or different file version requires a new review.

For the DOI-only repeat (same sampling seeds and snapshot):

```bash
python quality/publication_dates/sample.py --require-doi \
  --output quality/publication_dates/data/audit_20260913_doi
python quality/publication_dates/compare.py \
  quality/publication_dates/data/audit_20260913_doi/sample.json --fetch --pubmed
python quality/publication_dates/compare_runs.py \
  quality/publication_dates/data/audit_20260913 \
  quality/publication_dates/data/audit_20260913_doi
```

Crossref cache loading supports reuse across changed batch boundaries. The
DOI-only run copies the original raw Crossref cache into its own directory,
retaining retrieval timestamps, then fetches only missing DOI outcomes. Results
can therefore be reproduced from a self-contained cache without re-requesting
shared DOIs. The recorded publisher checks are kept separately from automated
evidence and must be explicitly carried forward only for identical work IDs.
`compare_runs.py` verifies the DOI constraint, sample checksum, all eight
stratum sizes, and complete lookup coverage, then writes a comparison report,
CSV, and JSON summary. It also compares with the DOI-bearing subset of the
original sample, preserving those smaller denominators.

From the repository root, using `psycopg` and `requests` already used elsewhere:

```bash
python quality/publication_dates/sample.py \
  --output quality/publication_dates/data/audit_20260913
python quality/publication_dates/compare.py \
  quality/publication_dates/data/audit_20260913/sample.json --fetch --pubmed
# Rebuild comparisons from cache without network access:
python quality/publication_dates/compare.py \
  quality/publication_dates/data/audit_20260913/sample.json --pubmed
python -m unittest discover -s quality/publication_dates -p 'test_*.py'
```

Supply `OPENALEX_DSN` as needed; the default reads the local PostgreSQL database
as `simone`, using credentials from `~/.pgpass`. Sampling is read-only and scans
the works heap once; it may take minutes on a large dump. Crossref requests are
batched, cached, paced, and retried with backoff; `--email` optionally supplies
a contact for its polite pool. API failures stop fetching with completed batches
retained; rerun to resume. No emails or colleague messages are sent.
[Crossref filters](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-filters/),
[PostgreSQL sampling semantics](https://www.postgresql.org/docs/18/sql-select.html)
