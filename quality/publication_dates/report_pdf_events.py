"""Build a research report and searchable local evidence browser for 800 PDFs."""
import argparse
from collections import Counter
import csv
import hashlib
import html
import json
from pathlib import Path


def make_report(root, output):
    rows = json.loads((root/"publication_events.json").read_text())
    sample = json.loads((root/"sample.json").read_text())
    manifest = json.loads((root/"manifest.json").read_text())
    parent = json.loads((root.parent/"doi_decades_extended_20260913/sample.json").read_text())
    preprints = json.loads((root/"preprint_dates.json").read_text())
    annotations_path = Path(__file__).with_name("pdf_event_review_20260914.json")
    annotations = json.loads(annotations_path.read_text())
    events = ("online", "issue", "publication_unspecified")
    counts = {e:sum(bool(r[e+"_date"]) for r in rows) for e in events}
    missing = sum(not any(r[e+"_date"] for e in events) for r in rows)
    both = sum(bool(r["online_date"] and r["issue_date"]) for r in rows)
    base = "data/" + root.name
    lines = ["# Publication events in 800 stratified OpenAlex PDFs", "",
        "Completed 14 September 2026. The audit contains **100 archived PDFs per decade**, "
        "1950–1959 through 2020–2026, sampled from DOI-bearing works labeled English articles in the frozen dump.", "",
        f"Separate online dates were identified for **{counts['online']}** works and issue/volume evidence for "
        f"**{counts['issue']}**. **{both}** have both. Another event field preserves explicit but medium-unspecified "
        f"publication dates ({counts['publication_unspecified']} works; these sets overlap). **{missing}** have no "
        "identified comparable journal date under this extraction and review protocol.", "",
        "The results do **not** justify treating every OpenAlex date as a verified day of first public availability. "
        "They distinguish date precision, publication events, retrospective digitization, and unresolved evidence.", "",
        f"[Searchable evidence browser]({base}/evidence_browser.html) · "
        f"[800-row CSV]({base}/publication_events.csv) · [PDFs by decade]({base}/selected_pdfs/) · "
        f"[Sampling manifest]({base}/manifest.json)", "",
        "## Separate event coverage", "",
        "| Frozen decade | PDFs | Online date | Issue/volume evidence | Issue evidence more precise than year | Unspecified publication date | No comparable journal date |",
        "|---|---:|---:|---:|---:|---:|---:|"]
    for decade in range(1950,2030,10):
        group = [r for r in rows if r["decade"] == decade]
        label = f"{decade}–{2026 if decade == 2020 else decade+9}"
        lines.append(f"| {label} | {len(group)} | {sum(bool(r['online_date']) for r in group)} | "
                     f"{sum(bool(r['issue_date']) for r in group)} | "
                     f"{sum(r['issue_precision'] in ('day','month','range') for r in group)} | "
                     f"{sum(bool(r['publication_unspecified_date']) for r in group)} | "
                     f"{sum(not any(r[e+'_date'] for e in events) for r in group)} |")
    precision = Counter(r["issue_precision"] for r in rows)
    lines += ["", "Issue evidence retains its actual precision: "
              f"{precision['day']} days, {precision['month']} months, {precision['range']} multi-month ranges, "
              f"and {precision['year']} bibliographic years. A bibliographic year is useful coarse journal evidence; "
              "it does not establish a specific issue-release date. The CSV flags it as such. "
              "Continuous-publication dates are not silently duplicated as separate issue dates. "
              "No month is inferred solely from an issue number.", "",
              "## Comparison with the frozen OpenAlex date", "",
              "| PDF event | Exact day | Compatible with partial interval | OpenAlex earlier | OpenAlex later | Unresolved |",
              "|---|---:|---:|---:|---:|---:|"]
    for event,label in (("online","Online"),("issue","Issue/volume"),("publication_unspecified","Published, medium unspecified")):
        c = Counter(r["dump_vs_"+event] for r in rows)
        lines.append(f"| {label} | {c['exact_day']} | {c['compatible_partial']} | {c['earlier_than_evidence']} | {c['later_than_evidence']} | {c['unresolved']} |")
    lines += ["", "These are discrepancies from the **named PDF event**, not proven database error rates. "
              "An online date can legitimately precede an issue. Later online dates can describe retrospective "
              "platform publication or digitization. Nominal issue dates need not equal actual distribution dates. "
              "A year/month match does not validate OpenAlex's exact day.", "",
              f"OpenAlex dates fall on day 1 for **{sum(r['dump_date'].endswith('-01') for r in rows)}/800**, "
              f"including January 1 for **{sum(r['dump_date'].endswith('-01-01') for r in rows)}/800**. "
              f"The live API date differs from the frozen dump for **{sum(r['dump_date'] != r['live_api_date'] for r in rows)}** works; "
              "both comparisons are retained in the CSV. Heaping is a diagnostic signal, not proof of error in any particular record.", "",
              "## First public availability and preprints", "",
              "The target is **first public availability**, with versions kept separate. "
              "`earliest_documented_journal_lower/upper` describes the earliest of the observed journal events; "
              "`earliest_documented_any_version_lower/upper` additionally uses documented preprint announcement months. "
              "These are intervals for the earliest *observed* event, not proof that no earlier version existed. "
              "Their names do not make nominal issue dates verified distribution dates. Missing dates remain missing.", "",
              f"The final OpenAlex location records link **{len({p['work_id'] for p in preprints})} works** to preprint repositories. "
              f"arXiv first-submission histories were retrieved for **{sum(bool(p.get('metadata')) for p in preprints)}**, "
              "with journal DOI agreement recorded. First submission and first announcement are different events. "
              "arXiv's identifier establishes the first-announcement **month**; the exact public-release day remains unresolved. "
              "For example, an arXiv record submitted on 30 September 2008 has identifier 0810.0011, giving October first announcement. "
              "We do not substitute September 30 for availability. "
              "[arXiv availability and identifier policy](https://info.arxiv.org/help/availability.html)", "",
              f"[Preprint records and source links]({base}/preprint_dates.json) keep these repository metadata separate from PDF evidence. "
              "The linked SSRN item's posting date could not be established here. Unlinked preprints may exist; "
              "the search is limited to locations in the sampled OpenAlex records. "
              "A preprint's earlier availability also does not establish when the journal version's particular reference list became public.", "",
              "## Cases illustrating the modeling problem", "",
              "| Work | Frozen OpenAlex | PDF evidence | Implication |", "|---|---|---|---|"]
    example_ids = [
        ("W2055883006","JBC Foxp3 study","Online 2008-12-24; issue 2009-02-27","Journal online release precedes issue by 65 days.",1),
        ("W2981682100","Endoscopy study","Online 2019-10-25; issue year 2020","Different publication years for online and issue events.",2),
        ("W4417267988","CrTe₂ electronic structure","Accepted 2025-11-20; published 2025-12-16; preprint first-announced May 2025","OpenAlex equals acceptance; the preprint was public months earlier.",1),
        ("W3008361203","Cell elastic properties","Online 2020-02-18; accepted 2020-02-07","OpenAlex 2020-01-01 precedes both named events.",1),
        ("W4248658754","Historical nuclear-science material","Issue August 1993; online 2012-03-15","Retrospective online release is not original first publication.",2),
        ("W74450308","Boreal-lake chlorophyll study","Journal masthead 2003-03-25","Frozen/live OpenAlex dates this repository-linked record to 2024-12-12.",1),
        ("W2010348089","Sandstone thermal formation","Original header March 1970; publisher wrapper 1971","Conflicting document evidence is withheld from issue comparison.",2),
        ("W4298185535","Optically active monoanilides","Visible header 1965; OCR read 1968","Visual review corrected an OCR error before comparison.",1)]
    by_id = {r["work_id"]:r for r in rows}
    for identifier,label,evidence,meaning,page in example_ids:
        row = by_id[identifier]
        lines.append(f"| [{label}]({base}/content/{identifier}.pdf#page={page}) | {row['dump_date']} | {evidence} | {meaning} |")
    lines += ["", "## Sampling and availability bias", "",
              "Seven decades use the original 1,000-work DOI-required parent strata. The original 1980s pool "
              "contained only 91 usable archived PDFs after all 1,000 candidates were assessed. That decade was "
              "extended to 2,000 candidates with the same dump, eligibility filters, BERNOULLI seed and MD5 ranking. "
              "Its first 1,000 IDs exactly reproduce the original stratum. All 2,000 were then ranked by the same "
              "SHA256 full-text sampling rule before selecting 100. The other parent strata were unchanged. "
              "This extension changes the candidate pool, not the publication-date criterion.", "",
              f"The final selection assessed **{manifest['assessed_n']}** works in fixed within-decade random order. "
              "Eligibility was nonmissing DOI, `language=en`, `type=article` in the March dump and a usable "
              "PDF archived by the live OpenAlex content service. Download completion order did not determine inclusion. "
              "No replacement was made because date evidence was missing, coarse, contradictory, or in a non-English body. "
              "Four source-reviewed invalid files (access-block message, supplementary figure, and two different articles) "
              "were excluded by PDF hash, with the next candidates taken in the same fixed order. These failures are retained "
              f"in [content exclusions]({base}/content_exclusions.json) and [attempts]({base}/attempts.json). "
              "Older parse failures and bounded download prefetch are also recorded; cached files beyond stopping ranks are not sample members.", "",
              "The PDFs are a sample conditional on archived full-text availability, not a representative sample of all "
              "English-language research articles. The source-country composition demonstrates substantial selection:", "",
              "| Decade | Parent works | Japan-based source in parent | Japan-based source in 100 PDFs |",
              "|---|---:|---:|---:|"]
    for decade in range(1950,2030,10):
        p = [r for r in parent if r["decade"] == decade]
        s = [r for r in sample if r["decade"] == decade]
        lines.append(f"| {decade}s | {len(p)} | {100*sum(r['source_country']=='JP' for r in p)/len(p):.1f}% | {sum(r['source_country']=='JP' for r in s)}% |")
    langs = Counter(r["document_language_reviewed"] for r in rows)
    reviewed = 800 - langs["not_reviewed"]
    nonenglish = reviewed - langs["en"]
    lines += ["", f"Body-language review is available for {reviewed} works, including {nonenglish} non-English bodies. "
              "This subset combines carried-forward pilot reviews and targeted checks; it cannot estimate the English-language "
              "share of all 800. The remaining bodies have not been individually language-adjudicated. Source country "
              "is not body language. Metadata eligibility also admits letters, indexes, reports, abstracts and other forms. "
              "Known types and languages remain in the CSV. "
              "[OpenAlex language/type attributes](https://help.openalex.org/data/works/attributes/)", "",
              "The 2020–2026 stratum is incomplete because the local snapshot release is 2026-03-30. "
              "Stratification uses the dump's year and thus cannot diagnose works excluded or assigned to the wrong decade "
              "without an external frame. Equal decade allocation must not be pooled into a population-wide error rate.", "",
              "## Evidence review and reproducibility", "",
              "Every selected PDF has a source URL, retrieval timestamp and SHA256. Native text was retained for all pages; "
              "OCR covered the first three and last two pages and additional pages detected by article-history labels. "
              "OCR used Tesseract 4.1.1 at 180 dpi, English and, for older/CJK documents, Japanese. "
              "This is targeted OCR, not visual inspection of every page; image-only interior histories may be missed. "
              "[Tesseract command-line documentation](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html)", "",
              "Proposed dates were reviewed in their native/OCR source excerpts, with targeted PDF rendering for OCR conflicts. "
              "The annotations are assistant-assisted source review, not independent human double coding. "
              "Conflicting issue years, ambiguous numeric dates, receipt/acceptance, download timestamps, body events and "
              "reference-list dates were kept out of the relevant comparisons. Publisher/repository wrappers are visible "
              "in the evidence notes and are not assumed independent of metadata. "
              "The search combines original article histories, journal mastheads and bibliographic headers; it does not "
              "claim that every missing date is absent from the document.", "",
              f"The final CSV covers all 800 selected works. [Event evidence]({base}/event_evidence.json), "
              f"[raw candidate files]({base}/date_candidates/), [page text/OCR]({base}/page_evidence/), "
              f"[review annotations](pdf_event_review_20260914.json) and [audit checksums]({base}/event_audit_manifest.json) "
              "make each coded date traceable to a file and PDF page. The searchable browser links directly to these pages.", "",
              "For the network model, retain separate version-specific events and interval-valued times. "
              "Evaluate sensitivity to journal-online timing, nominal issue timing and earliest documented availability. "
              "Do not treat January 1 imputations or acceptance dates as observed arrival times. A claim about why a "
              "reference was chosen also requires checking when that reference appeared in the relevant citing version; "
              "this audit does not compare reference lists across versions.", ""]
    output.write_text("\n".join(lines))
    proof = {"sample_sha256":hashlib.sha256((root/"sample.json").read_bytes()).hexdigest(),
             "annotations_sha256":hashlib.sha256(annotations_path.read_bytes()).hexdigest(),
             "comparison_csv_sha256":hashlib.sha256((root/"publication_events.csv").read_bytes()).hexdigest(),
             "selected_n":len(rows),"n_by_decade":dict(Counter(r["decade"] for r in rows)),
             "pdf_sha256":{r["work_id"]:r["pdf_sha256"] for r in rows},
             "review_scope":"Native/OCR candidate excerpts plus targeted visual checks; no independent double coding or exhaustive page-by-page visual review",
             "annotated_selected_works":sum(r["work_id"] in annotations for r in rows)}
    (root/"event_audit_manifest.json").write_text(json.dumps(proof,indent=2))
    make_browser(root,rows)
    print(f"Report: {output}; evidence browser: {root/'evidence_browser.html'}")


def make_browser(root,rows):
    esc = lambda value: html.escape(str(value or ""),quote=True)
    body = []
    for r in rows:
        different = any(r["dump_vs_"+e] in ("earlier_than_evidence","later_than_evidence") for e in ("online","issue","publication_unspecified"))
        record = f'<tr data-decade="{r["decade"]}" data-different="{int(different)}"><td>{r["decade"]}s</td>'
        record += f'<td><a href="content/{r["work_id"]}.pdf">{esc(r["title"] or r["work_id"])}</a><br><small>{esc(r["work_id"])} · {esc(r["source_name"])}</small><details><summary>Evidence and notes</summary>'
        for event,label in (("online","Online"),("issue","Issue/volume"),("publication_unspecified","Published, unspecified")):
            page = r[event+"_pdf_page"]
            link = f' <a href="content/{r["work_id"]}.pdf#page={page}">PDF page {page}</a>' if page else ""
            record += f'<p><b>{label}</b>: {esc(r[event+"_status"])}{link}<br>{esc(r[event+"_evidence"])}</p>'
        record += f'<p>{esc(r["review_note"])}</p><p>Body language: {esc(r["document_language_reviewed"])}; form: {esc(r["document_form_reviewed"])}.</p>'
        record += f'<p>Live API: {esc(r["live_api_date"])}. <a href="{esc(r["doi"])}">DOI</a></p></details></td>'
        record += f'<td>{r["dump_date"]}</td>'
        for event in ("online","issue","publication_unspecified"):
            record += f'<td>{esc(r[event+"_date"]) or "—"}<br><small>{esc(r["dump_vs_"+event].replace("_"," "))}</small></td>'
        record += f'<td>{esc(r["preprint_first_public_month"]) or "—"}</td></tr>'
        body.append(record)
    page = '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>OpenAlex publication-date evidence</title>
<style>body{font:15px system-ui;margin:2rem;color:#182c3c;background:#f8fafc}h1{margin-bottom:.4rem}a{color:#175b85}p{max-width:1000px;line-height:1.5}small{color:#526574}table{border-collapse:collapse;background:white;width:100%}th,td{padding:.8rem;border-bottom:1px solid #dce3e8;text-align:left;vertical-align:top}th{background:#eaf1f5;position:sticky;top:0}td:nth-child(2){max-width:390px}input,select{font:inherit;padding:.5rem;margin:.4rem}summary{cursor:pointer;color:#175b85;margin-top:.5rem}details p{font-size:13px}header{margin-bottom:1rem}.count{font-weight:bold}tr[hidden]{display:none}</style>
<header><h1>Publication-date evidence: 800 PDFs</h1><p>100 English-labeled, DOI-bearing works per decade. Online, issue/volume and unspecified publication dates are separate. A partial-date match does not validate an exact day. Issue labels are nominal; blank cells mean no date established by this review.</p><p><a href="publication_events.csv">Download CSV</a> · <a href="preprint_dates.json">Preprint histories</a> · <a href="manifest.json">Sampling record</a></p>
<input id="query" placeholder="Search title, source, ID or evidence" size="40" aria-label="Search"><select id="decade" aria-label="Decade"><option value="">All decades</option>''' + "".join(f'<option value="{d}">{d}s</option>' for d in range(1950,2030,10)) + '''</select><label><input type="checkbox" id="different">Dates differ from an identified event</label><span class="count" id="count">800 works</span></header>
<table><thead><tr><th>Decade</th><th>Work and evidence</th><th>OpenAlex dump</th><th>Online</th><th>Issue/volume</th><th>Published, unspecified</th><th>Preprint first-announced month</th></tr></thead><tbody>''' + "".join(body) + '''</tbody></table>
<script>const rows=[...document.querySelectorAll('tbody tr')],q=document.querySelector('#query'),d=document.querySelector('#decade'),m=document.querySelector('#different');function filter(){let n=0;for(const r of rows){r.hidden=!(r.textContent.toLowerCase().includes(q.value.toLowerCase())&&(!d.value||r.dataset.decade===d.value)&&(!m.checked||r.dataset.different==='1'));if(!r.hidden)n++}document.querySelector('#count').textContent=n+' works'}for(const e of [q,d,m])e.addEventListener('input',filter);</script></html>'''
    (root/"evidence_browser.html").write_text(page)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit",type=Path)
    parser.add_argument("--report",type=Path,default=Path(__file__).with_name("results_fulltext_decades_20260914.md"))
    args = parser.parse_args()
    make_report(args.audit,args.report)
