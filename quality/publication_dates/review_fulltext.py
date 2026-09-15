"""Join document-review annotations to the frozen full-text sample.

This script computes comparisons; it does not infer publication dates from
received/accepted dates, PDF creation timestamps, or reference lists.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path


def date_interval(value):
    """Preserve day, month, year, or explicit multi-month interval precision."""
    if value == "-":
        return None, None, "none"
    if "/" in value:
        first, last = value.split("/")
        lower = date_interval(first)[0]
        upper = date_interval(last)[1]
        if lower > upper:
            raise ValueError("Reversed date interval")
        return lower, upper, "range"
    parts = [int(part) for part in value.split("-")]
    if len(parts) == 1:
        return date(parts[0], 1, 1), date(parts[0], 12, 31), "year"
    if len(parts) == 2:
        year, month = parts
        return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1]), "month"
    if len(parts) == 3:
        day = date(*parts)
        return day, day, "day"
    raise ValueError("Unsupported date precision")


def compare_date(openalex_date, lower, upper, event):
    if lower is None:
        return "no_publication_date_identified"
    if event in {"preprint_version", "thesis_cover"}:
        return "different_version_or_document_event"
    observed = date.fromisoformat(openalex_date)
    if observed < lower or observed > upper:
        return "outside_document_interval"
    return "exact_day" if lower == upper else "compatible_partial"


def summarize(rows):
    return {
        "n": len(rows),
        "comparison": dict(Counter(row["comparison"] for row in rows)),
        "precision": dict(Counter(row["document_precision"] for row in rows)),
        "body_languages": dict(Counter(row["document_language"] for row in rows)),
        "document_forms": dict(Counter(row["document_form"] for row in rows)),
        "day_one_n": sum(row["dump_date"].endswith("-01") for row in rows),
        "january_one_n": sum(row["dump_date"].endswith("-01-01") for row in rows),
        "live_date_changed_n": sum(row["dump_date"] != row["live_api_date"] for row in rows),
        "live_doi_changed_n": sum(row["doi"] != row["live_api_doi"] for row in rows),
        "live_language_changed_n": sum(row["dump_language"] != row["live_api_language"] for row in rows),
        "live_type_changed_n": sum(row["dump_type"] != row["live_api_type"] for row in rows),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--annotations", type=Path, default=Path(__file__).with_name("fulltext_review_20260913.tsv"))
    parser.add_argument("--review-manifest", type=Path,
                        default=Path(__file__).with_name("fulltext_review_manifest_20260913.json"))
    args = parser.parse_args()
    root = args.audit
    sample = json.loads((root / "sample.json").read_text())
    manifest = json.loads((root / "manifest.json").read_text())
    review_manifest = json.loads(args.review_manifest.read_text())
    assert review_manifest["sample_sha256"] == hashlib.sha256((root / "sample.json").read_bytes()).hexdigest(), "Sample differs from reviewed sample"
    assert review_manifest["annotation_sha256"] == hashlib.sha256(args.annotations.read_bytes()).hexdigest(), "Review annotations changed; update review manifest after review"
    assert manifest.get("completed_at") and len(sample) == manifest["target_n"] == 100
    with args.annotations.open() as handle:
        raw = list(csv.DictReader(handle, delimiter="\t"))
    annotations = {row["work_id"]: row for row in raw}
    assert len(annotations) == len(raw), "Duplicate review annotation"
    assert len({row["id"] for row in sample}) == 100
    results = []
    for work in sample:
        identifier = work["id"].rsplit("/", 1)[-1]
        review = annotations[identifier]
        lower, upper, precision = date_interval(review["date"])
        assert bool(lower) == (review["event"] != "none")
        path = Path(work["fulltext_path"])
        provenance = json.loads(Path(str(path) + ".provenance.json").read_text())
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest == provenance["sha256"]
        assert digest == review_manifest["document_sha256"][identifier], "Document differs from reviewed version"
        assert provenance["source_url"].startswith("https://content.openalex.org/works/")
        assert 1 <= int(review["page"]) <= work["pages"]
        assert work["doi"] and work["language"] == "en" and work["type"] == "article"
        observed = date.fromisoformat(work["publication_date"])
        result = {
            "work_id": identifier, "doi": work["doi"], "live_api_doi": work["api_doi"], "title": work["title"],
            "decade": work["decade"], "random_rank": work["random_rank"],
            "dump_date": work["publication_date"], "live_api_date": work["api_publication_date"],
            "dump_language": work["language"], "live_api_language": work["api_language"],
            "dump_type": work["type"], "live_api_type": work["api_type"],
            "document_date": review["date"], "document_event": review["event"],
            "document_precision": precision,
            "document_lower": lower.isoformat() if lower else "",
            "document_upper": upper.isoformat() if upper else "",
            "comparison": compare_date(work["publication_date"], lower, upper, review["event"]),
            "live_comparison": compare_date(work["api_publication_date"], lower, upper, review["event"]),
            "lag_min_days": (observed-upper).days if lower else "",
            "lag_max_days": (observed-lower).days if lower else "",
            "document_language": review["language"], "document_form": review["form"],
            "evidence_page": int(review["page"]), "review_note": review["note"],
            "fulltext_format": work["fulltext_format"], "fulltext_path": str(path),
            "source_url": provenance["source_url"], "sha256": digest,
            "downloaded_at": provenance["downloaded_at"],
        }
        results.append(result)
    with (root / "fulltext_comparisons.csv").open("w") as handle:
        writer = csv.DictWriter(handle, fieldnames=results[0].keys())
        writer.writeheader()
        writer.writerows(results)
    attempts = json.loads((root / "attempts.json").read_text())
    assert len(attempts) == results[-1]["random_rank"]
    assert sum(a["result"] == "downloaded" for a in attempts) == 100
    summary = {
        "all": summarize(results),
        "english_body": summarize([row for row in results if row["document_language"] == "en"]),
        "by_decade": {str(decade): summarize([row for row in results if row["decade"] == decade])
                      for decade in range(1950, 2030, 10)},
        "retrieval_attempts": dict(Counter(a["result"] for a in attempts)),
        "assessed_n": len(attempts),
        "annotation_sha256": hashlib.sha256(args.annotations.read_bytes()).hexdigest(),
        "sample_sha256": hashlib.sha256((root / "sample.json").read_bytes()).hexdigest(),
        "review_method": "Single AI-assisted document review; extracted text plus targeted visual inspection. Not independent dual adjudication.",
        "positive_lag_definition": "OpenAlex later than the document event. For partial dates, both lag bounds are retained.",
        "interpretation": "Outside a document interval is a discrepancy with that labeled event, not automatically an OpenAlex error."
    }
    (root / "fulltext_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
