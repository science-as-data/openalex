"""Conservative, provenance-preserving comparison of separate PDF date events.

Explicit labels and plausible running headers are extracted independently of
OpenAlex dates. Unresolved conflicting dates are withheld from comparison.
Review overrides are bound to the exact PDF hash. Outputs distinguish machine
extraction from source-reviewed evidence; missing means not identified, not absent.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path
import re

from review_fulltext import date_interval

EVENTS = ("online", "issue", "publication_unspecified")
STRONG_HEADER = re.compile(r"\bvol(?:ume)?\b|\bissue\b|\bjournal\b|\bnature\b|\bscience\b|\blancet\b|\bbmj\b|\bplos\b|\bproc\b|\bphys(?:ical)?\b|\bno\.?\s*\d|巻|誌", re.I)
PROSE = re.compile(r"\bet al\b|\b(?:in|since|during|between|from|until|before|after)\s+(?:18|19|20)\d{2}|\b(?:access|download|copyright|retrieved|accepted|received|references|bibliography)\b|©|protected by|by guest|受理|受付|收到|收稿", re.I)


def credible_issue(candidate, all_candidates, evidence):
    if candidate["rule"] == "explicit_label":
        return True
    text = candidate["evidence"].strip()
    page = evidence["pages"][candidate["page"]-1]
    top = candidate["bbox"][1] < page["height"] * .14
    if PROSE.search(text) or re.match(r"^\[?\d{1,3}[.)\]]\s*[A-Z]", text):
        return False
    if len(text) > 190:
        return False
    if re.search(r"\b[A-Za-z]{3,},\s*[A-Z]\.",text):
        return False
    repeated = len({c["page"] for c in all_candidates if c["event"] == "issue" and
                    c["date"] == candidate["date"] and c["evidence"] == candidate["evidence"]}) >= 2
    bibliographic = bool(STRONG_HEADER.search(text) or re.search(r"\bJ\.?\s+[A-Z]|\d+\s*\(\s*(?:19|20)\d{2}\s*\)",text))
    short_dateline = len(text) <= 50 and (len(candidate["date"]) > 4 or text == candidate["date"])
    return (candidate["page"] <= 2 and top and (bibliographic or short_dateline)) or (repeated and (bibliographic or short_dateline))


def choose(candidates):
    """Choose the finest compatible evidence; never collapse conflicting dates."""
    if not candidates:
        return None, "not_identified"
    intervals = [(date_interval(c["date"]),c) for c in candidates]
    lower = max(v[0][0] for v in intervals)
    upper = min(v[0][1] for v in intervals)
    if lower > upper:
        return None, "conflicting_evidence"
    ordered = sorted(intervals, key=lambda v:((v[0][1]-v[0][0]).days,
                       v[1].get("method") != "review", v[1].get("method") != "native",v[1]["page"]))
    best = ordered[0][1]
    return best, "source_reviewed" if best.get("method") == "review" else "machine_extracted"


def compare(value, selected):
    if not selected:
        return "unresolved"
    lower, upper, _ = date_interval(selected["date"])
    observed = date.fromisoformat(value)
    if observed < lower:
        return "earlier_than_evidence"
    if observed > upper:
        return "later_than_evidence"
    return "exact_day" if lower == upper else "compatible_partial"


def csv_write(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def build(root, overrides_path, allow_partial=False):
    sample = json.loads((root/"sample.json").read_text())
    overrides = json.loads(overrides_path.read_text()) if overrides_path.exists() else {}
    legacy = {r["work_id"]:r for r in csv.DictReader(Path(__file__).with_name("fulltext_review_20260913.tsv").open(),delimiter="\t")}
    legacy_hashes = json.loads(Path(__file__).with_name("fulltext_review_manifest_20260913.json").read_text())["document_sha256"]
    secondary = list(csv.DictReader(Path(__file__).with_name("fulltext_other_events_20260913.tsv").open(),delimiter="\t"))
    preprints = json.loads((root/"preprint_dates.json").read_text()) if (root/"preprint_dates.json").exists() else []
    results, evidence_rows, details, review_queue = [], [], [], []
    for work in sample:
        identifier = work["id"].split("/")[-1]
        evidence_path = root/"page_evidence"/(identifier+".json")
        candidate_path = root/"date_candidates"/(identifier+".json")
        if not evidence_path.exists() or not candidate_path.exists():
            if allow_partial:
                continue
            raise ValueError("Missing evidence: " + identifier)
        evidence = json.loads(evidence_path.read_text())
        if evidence.get("schema_version") != 2:
            if allow_partial:
                continue
            raise ValueError("Outdated OCR cache: " + identifier)
        digest = hashlib.sha256(Path(work["fulltext_path"]).read_bytes()).hexdigest()
        assert digest == evidence["pdf_sha256"]
        raw = json.loads(candidate_path.read_text())
        assert digest == raw["pdf_sha256"]
        candidates = raw["candidates"]
        approved = {event:[c for c in candidates if c["event"] == event and
                    (event != "issue" or credible_issue(c,candidates,evidence))] for event in EVENTS}
        previous = legacy.get(identifier) if legacy_hashes.get(identifier) == digest else None
        language, form = "not_reviewed", "not_reviewed"
        if previous:
            language, form = previous["language"],previous["form"]
            mapping = {"online":"online","issue":"issue","published":"publication_unspecified", "published_print":"issue"}
            for note in [previous] + [x for x in secondary if x["work_id"] == identifier]:
                event = mapping.get(note["event"],"online" if note["event"] in ("electronic_version_published","retrospective_online_publication") else None)
                if event:
                    approved[event].append({"event":event,"date":note["date"],"page":int(note["page"]),"method":"review",
                                           "rule":"legacy_source_review","evidence":note["note"]})
            # Older review's absence decision does not suppress newly found dates.
            # Explicitly non-journal source forms do not supply journal events.
            if form in ("thesis","report","translation"):
                approved = {event:[] for event in EVENTS}
        override = overrides.get(identifier)
        if override:
            assert override["pdf_sha256"] == digest, "Review is for another PDF"
            language = override.get("language",language)
            form = override.get("form",form)
            for event, annotation in override.get("events",{}).items():
                approved[event] = [] if annotation is None else [{**annotation,"event":event,"method":"review","rule":"source_review_override"}]
        row = {"work_id":identifier,"decade":work["decade"],"doi":work["doi"],"title":work["title"],
               "source_name":work["source_name"],"dump_date":work["publication_date"],"live_api_date":work["api_publication_date"],
               "api_doi":work["api_doi"],"api_language":work["api_language"],"api_type":work["api_type"],
               "pdf_sha256":digest,"pdf_path":work["fulltext_path"],"document_language_reviewed":language,
               "document_form_reviewed":form,"ocr_error_count":len(evidence["errors"])}
        selected_events = {}
        for event in EVENTS:
            selected,status = choose(approved[event])
            if override and event in override.get("event_status",{}):
                status = override["event_status"][event]
            selected_events[event] = selected
            lower,upper,precision = date_interval(selected["date"] if selected else "-")
            row.update({event+"_date":selected["date"] if selected else "",event+"_precision":precision,
                        event+"_lower":lower.isoformat() if lower else "",event+"_upper":upper.isoformat() if upper else "",
                        event+"_status":status,event+"_pdf_page":selected["page"] if selected else "",
                        event+"_evidence":selected["evidence"] if selected else "",
                        "dump_vs_"+event:compare(work["publication_date"],selected),
                        "live_vs_"+event:compare(work["api_publication_date"],selected)})
            if status in ("conflicting_evidence","machine_extracted"):
                review_queue.append({"work_id":identifier,"decade":work["decade"],"event":event,"status":status,
                                     "candidates":approved[event]})
            for item in approved[event]:
                evidence_rows.append({"work_id":identifier,"pdf_sha256":digest,**item})
        # This is a bound on the earliest of observed JOURNAL events, not proof
        # that earlier availability did not occur. Issue labels remain proxies.
        available = [(e,date_interval(c["date"])) for e,c in selected_events.items() if c]
        row["earliest_documented_journal_lower"] = min(x[1][0] for x in available).isoformat() if available else ""
        row["earliest_documented_journal_upper"] = min(x[1][1] for x in available).isoformat() if available else ""
        row["availability_interpretation"] = "earliest_observed_journal_event_issue_date_is_nominal_proxy" if available else "unresolved"
        row["issue_evidence_kind"] = ("bibliographic_year_only_not_exact_issue_release" if row["issue_precision"] == "year" else
                                      "nominal_issue_period_not_distribution_date" if row["issue_date"] else "not_established")
        row["online_event_timing"] = ("later_than_nominal_issue_possibly_retrospective" if
            selected_events["online"] and selected_events["issue"] and
            date_interval(selected_events["online"]["date"])[0] > date_interval(selected_events["issue"]["date"])[1]
            else "not_established" if not selected_events["online"] else "online_event_documented")
        row["review_note"] = override.get("note", "") if override else ""
        linked = [p for p in preprints if p["work_id"] == identifier]
        row["linked_preprint_n"] = len(linked)
        row["preprint_first_submission_date"] = min((p["preprint_first_submission_date"] for p in linked if p.get("preprint_first_submission_date")),default="")
        row["preprint_public_availability_date"] = ""
        row["preprint_first_public_month"] = min((p["preprint_first_public_month"] for p in linked if p.get("preprint_first_public_month")),default="")
        row["preprint_availability_status"] = "first_announcement_month_known_exact_day_unresolved" if row["preprint_first_public_month"] else ("linked_date_unresolved" if linked else "no_link_identified_not_proof_of_absence")
        first_events = [x[1] for x in available]
        for item in linked:
            if item.get("preprint_first_public_month"):
                first_events.append(date_interval(item["preprint_first_public_month"]))
        row["earliest_documented_any_version_lower"] = min(x[0] for x in first_events).isoformat() if first_events else ""
        row["earliest_documented_any_version_upper"] = min(x[1] for x in first_events).isoformat() if first_events else ""
        results.append(row)
        details.append({"work_id":identifier,"pdf_sha256":digest,"selected_events":selected_events,
                        "approved_evidence":approved,"raw_candidate_count":len(candidates),"preprints":linked})
    if not allow_partial:
        assert len(results) == 800 and Counter(r["decade"] for r in results) == Counter({d:100 for d in range(1950,2030,10)})
    csv_write(root/"publication_events.csv",results)
    for name,value in (("publication_events.json",results),("event_evidence.json",details),("event_review_queue.json",review_queue)):
        (root/name).write_text(json.dumps(value,ensure_ascii=False,indent=2))
    summary = {}
    for decade in range(1950,2030,10):
        group = [r for r in results if r["decade"] == decade]
        summary[str(decade)] = {"n":len(group),**{event:{"identified":sum(bool(r[event+"_date"]) for r in group),
               "status":dict(Counter(r[event+"_status"] for r in group)),"comparison":dict(Counter(r["dump_vs_"+event] for r in group)),
               "precision":dict(Counter(r[event+"_precision"] for r in group))} for event in EVENTS}}
    (root/"event_summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps({"n":len(results),"review_queue_n":len(review_queue),"identified":{e:sum(bool(r[e+"_date"]) for r in results) for e in EVENTS}},indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit",type=Path)
    parser.add_argument("--overrides",type=Path,default=Path(__file__).with_name("pdf_event_review_20260914.json"))
    parser.add_argument("--allow-partial",action="store_true")
    args = parser.parse_args()
    build(args.audit,args.overrides,args.allow_partial)


if __name__ == "__main__":
    main()
