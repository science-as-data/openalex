"""Compare a DOI-required audit with the original, unrestricted audit.

All percentages describe the sampled strata. Samples overlap and target
different populations; differences are descriptive, not causal effects.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from compare import csv_write


def read_csv(path: Path) -> list[dict]:
    with path.open() as handle:
        return list(csv.DictReader(handle))


def metrics(rows: list[dict]) -> dict:
    counts = Counter(r["comparison_status"] for r in rows)
    n = len(rows)
    values = {
        "n": n,
        "doi": sum(bool((r["doi"] or "").strip()) for r in rows),
        "crossref_found": sum(r["lookup_status"] == "found" for r in rows),
        "jan_1": sum(r["jan_1"] == "True" for r in rows),
        "day_1": sum(r["day_1"] == "True" for r in rows),
        "exact_day": counts["exact_day_agreement"],
        "partial_compatible": counts["within_partial_date_interval"],
        "outside_interval": counts["earlier_than_interval"] + counts["later_than_interval"],
        "earlier": counts["earlier_than_interval"], "later": counts["later_than_interval"],
        "unresolved": sum(counts[k] for k in (
            "no_comparison_date", "openalex_date_missing", "openalex_date_invalid")),
    }
    for key, value in list(values.items()):
        if key != "n":
            values[key + "_pct"] = round(100 * value / n, 3) if n else None
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("doi_run", type=Path)
    args = parser.parse_args()
    original = read_csv(args.baseline / "comparisons.csv")
    current = read_csv(args.doi_run / "comparisons.csv")
    pubmed = read_csv(args.doi_run / "pubmed_coverage.csv")
    sample = json.loads((args.doi_run / "sample.json").read_text())
    manifest = json.loads((args.doi_run / "manifest.json").read_text())
    if not manifest.get("require_doi"):
        raise ValueError("Expected a DOI-required sampling manifest")
    if len(sample) != len({r["id"] for r in sample}) or any(not (r["doi"] or "").strip() for r in sample):
        raise ValueError("Invalid DOI-required sample")
    sample_ids = {r["id"] for r in sample}
    for name, rows in (("comparison", current), ("PubMed coverage", pubmed)):
        if len(rows) != len(sample) or {r["id"] for r in rows} != sample_ids:
            raise ValueError(f"Incomplete {name} rows")
    if any(r["lookup_status"] == "not_fetched" for r in current + pubmed):
        raise ValueError("External lookups are incomplete")
    if hashlib.sha256((args.doi_run / "sample.json").read_bytes()).hexdigest() != manifest["sample_sha256"]:
        raise ValueError("Frozen sample checksum changed")
    original_ids = {r["id"] for r in original}
    comparative = []
    for decade in range(1950, 2030, 10):
        old = [r for r in original if int(r["decade"]) == decade]
        new = [r for r in current if int(r["decade"]) == decade]
        if len(new) != manifest["per_decade"]:
            raise ValueError(f"Unexpected sample size in {decade}")
        row = {"decade": decade, "overlap_with_original": len({r["id"] for r in new} & original_ids)}
        for label, subset in (("original", old), ("original_doi_subset", [r for r in old if r["doi"]]), ("doi_run", new)):
            row.update({label + "_" + k: v for k, v in metrics(subset).items()})
        comparative.append(row)
    csv_write(args.doi_run / "comparison_with_original.csv", comparative)
    total = metrics(current)
    pm_found = [r for r in pubmed if r["lookup_status"] == "found"]
    langs = Counter(r["language_assessment"] for r in pm_found)
    by_id = {r["id"]: r for r in current}
    union = sum(r["lookup_status"] == "found" or by_id[r["id"]]["lookup_status"] == "found" for r in pubmed)
    summary = {
        "sample_n": len(sample), "overlap_with_original": len(sample_ids & original_ids),
        "sample_metrics": total, "crossref_lookup_status": dict(Counter(r["lookup_status"] for r in current)),
        "pubmed_found": len(pm_found), "pubmed_languages": dict(langs),
        "either_provider_found": union, "neither_provider_found": len(sample) - union,
        "sample_2026_n": sum(r["publication_year"] == 2026 for r in sample),
        "identity_review_flags": sum(r["identity_review_needed"] == "True" for r in current),
        "year_date_conflicts": sum(r["year_date_conflict"] == "True" for r in current),
        "dates_after_release": sum(r["after_snapshot_release"] == "True" for r in current),
        "sample_sha256": manifest["sample_sha256"],
    }
    (args.doi_run / "run_comparison_summary.json").write_text(json.dumps(summary, indent=2))
    lines = ["# DOI-required repeat: comparison with original audit", "",
             f"{len(sample):,} distinct works, {manifest['per_decade']:,} per decade; every DOI is non-null and nonblank in the dump.", "",
             f"The samples share {summary['overlap_with_original']:,} works. The same seeds and frozen dump were used. Differences are descriptive of the changed eligibility frame; the samples are not independent.", "",
             "## Date precision and agreement", "",
             "All percentages below use all sampled works in the relevant decade. Partial compatibility is not exact-day confirmation; discrepancies are not adjudicated errors.", "",
             "| Decade | Original day 1 | DOI-only day 1 | DOI-only Jan 1 | Exact day agreement | Partial compatible | Outside interval | Unresolved |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    keys = ("original_day_1_pct", "doi_run_day_1_pct", "doi_run_jan_1_pct", "doi_run_exact_day_pct",
            "doi_run_partial_compatible_pct", "doi_run_outside_interval_pct", "doi_run_unresolved_pct")
    for row in comparative:
        decade = row["decade"]
        label = f"{decade}–{min(decade + 9, 2026)}"
        lines.append("| " + label + " | " + " | ".join(f"{row[k]:.1f}%" for k in keys) + " |")
    lines += ["", "## External coverage and eligibility", "",
              f"Crossref metadata found: **{total['crossref_found']:,}/{len(sample):,}**. No usable Crossref comparator date: **{total['unresolved']:,}**. A present DOI does not guarantee a Crossref record or useful date.", "",
              f"PubMed records found: **{len(pm_found):,}**. Metadata from either provider: **{union:,}**; neither provider: **{len(sample)-union:,}**.", "",
              f"PubMed lists English for **{langs['english_listed']:,}**, another language without English for **{langs['other_language_listed']:,}**, and unknown language for **{langs['unknown']:,}**. These counts concern the PMID-linked subset and do not establish full-text eligibility for the entire sample.", "",
              f"There are **{total['outside_interval']:,}** dates outside the Crossref comparator interval: **{total['earlier']:,}** earlier and **{total['later']:,}** later. Missing online events, version differences, and source corrections remain possible explanations.", "",
              f"The sample includes **{summary['sample_2026_n']}** works dated 2026. The March 2026 snapshot does not represent the full calendar year.", "",
              "## Interpretation", "",
              "The DOI constraint restricts the target population to DOI-bearing records labeled English articles in this dump. It does not confirm language, document type, source independence, first public availability, or day-level precision. Overall figures describe the balanced sample, not population-weighted estimates.", "",
              "Raw-date intervals, event definitions, missing-provider outcomes, and the independent-review protocol are unchanged. Cached external evidence preserves original retrieval timestamps. Publisher/PDF adjudication and citation-order sensitivity analysis remain necessary.", "",
              "`comparison_with_original.csv` also includes the original sample restricted to DOI-bearing works, with its actual (smaller) decade denominators. This separates conditioning on DOI within the old sample from the additional draws required to reach 1,000 per decade.", ""]
    (args.doi_run / "comparison_with_original.md").write_text("\n".join(lines))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
