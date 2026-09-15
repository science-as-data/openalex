"""Cache Crossref metadata and compare date intervals with a frozen dump sample.

Crossref agreement is corroboration, not independent verification. No publisher
date is adjudicated automatically. Run with --fetch to retrieve missing batches.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import hashlib
import json
import re
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

import requests

DATE_FIELDS = ("published-online", "published-print", "published", "issued", "posted", "accepted")
SELECT = "DOI,title,type,publisher,container-title,published,published-online,published-print,issued,posted,accepted,created,deposited,URL,link,relation,assertion"


def normalize_doi(value: str | None) -> str:
    value = (value or "").strip().lower()
    return re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", value)


def date_interval(parts: list) -> tuple[date, date, str] | None:
    """Preserve source precision; reject malformed/invalid dates without coercion."""
    if not isinstance(parts, list) or len(parts) not in (1, 2, 3):
        return None
    if any(type(x) is not int for x in parts):
        return None
    try:
        year = parts[0]
        if len(parts) == 1:
            return date(year, 1, 1), date(year, 12, 31), "year"
        month = parts[1]
        if len(parts) == 2:
            return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1]), "month"
        exact = date(*parts)
        return exact, exact, "day"
    except (ValueError, TypeError, OverflowError):
        return None


def extract_interval(record: dict, field: str):
    all_parts = (record.get(field) or {}).get("date-parts")
    if not isinstance(all_parts, list) or len(all_parts) != 1:
        return None
    return date_interval(all_parts[0])


def compare_interval(oa: str | None, interval) -> tuple[str, int | None, int | None]:
    if not oa:
        return "openalex_date_missing", None, None
    try:
        observed = date.fromisoformat(oa)
    except ValueError:
        return "openalex_date_invalid", None, None
    if interval is None:
        return "no_comparison_date", None, None
    lower, upper, _ = interval
    delta_min, delta_max = (observed - upper).days, (observed - lower).days
    if observed < lower:
        status = "earlier_than_interval"
    elif observed > upper:
        status = "later_than_interval"
    elif lower == upper:
        status = "exact_day_agreement"
    else:
        status = "within_partial_date_interval"
    return status, delta_min, delta_max


def csv_write(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def batches(dois: list[str]):
    """Keep request URLs under 6 KB; delimiters in unusual DOIs need singletons."""
    batch = []
    for doi in dois:
        if "," in doi:
            if batch:
                yield batch
                batch = []
            yield [doi]
            continue
        trial = batch + [doi]
        query = urlencode({"filter": ",".join("doi:" + d for d in trial), "select": SELECT})
        if len(trial) > 40 or len(query) > 5500:
            yield batch
            batch = [doi]
        else:
            batch = trial
    if batch:
        yield batch


def load_crossref_cache(cache: Path, wanted: set[str]) -> dict:
    """Reuse exact DOI outcomes even when a new sample changes batch boundaries."""
    records = {}
    for path in sorted(cache.glob("*.json")):
        envelope = json.loads(path.read_text())
        requested = {normalize_doi(d) for d in envelope["requested_dois"]}
        message = envelope["response"]["message"]
        items = [message] if "DOI" in message else message.get("items", [])
        by_doi = {normalize_doi(item["DOI"]): item for item in items}
        if set(by_doi) - requested:
            raise ValueError(f"Unexpected DOI in cached exact lookup: {path}")
        for doi in requested & wanted:
            retrieved = envelope["retrieved_at"]
            if retrieved < records.get(doi, {}).get("retrieved_at", ""):
                continue
            result = {"status": "not_found_in_crossref", "retrieved_at": retrieved}
            if doi in by_doi:
                result.update(status="found", record=by_doi[doi])
            records[doi] = result
    return records


def fetch_records(rows: list[dict], root: Path, fetch: bool, email: str | None) -> dict:
    cache = root / "crossref"
    cache.mkdir(exist_ok=True)
    dois = sorted({normalize_doi(r.get("doi")) for r in rows} - {""})
    records = load_crossref_cache(cache, set(dois))
    pending = [doi for doi in dois if doi not in records]
    print(f"Crossref cached DOI outcomes: {len(records)}/{len(dois)}", flush=True)
    session = requests.Session()
    session.headers["User-Agent"] = "OpenAlexPublicationDateAudit/0.1" + (f" (mailto:{email})" if email else "")
    for number, batch in enumerate(batches(pending), 1):
        key = hashlib.sha256(json.dumps(batch).encode()).hexdigest()
        path = cache / f"{key}.json"
        if not path.exists() and fetch:
            singleton = len(batch) == 1 and "," in batch[0]
            url = "https://api.crossref.org/works" + ("/" + quote(batch[0], safe="") if singleton else "")
            params = {} if singleton else {
                "filter": ",".join("doi:" + d for d in batch), "select": SELECT, "rows": 1000,
            }
            if email:
                params["mailto"] = email
            response = None
            for attempt in range(5):
                try:
                    response = session.get(url, params=params, timeout=60)
                    if response.status_code == 404 and singleton:
                        body = {"message": {"items": [], "total-results": 0}}
                        break
                    if response.status_code == 429 or response.status_code >= 500:
                        wait = response.headers.get("Retry-After", "")
                        time.sleep(max(float(wait) if wait.isdigit() else 0, 2 ** attempt))
                        continue
                    response.raise_for_status()
                    body = response.json()
                    break
                except (requests.RequestException, ValueError):
                    if attempt == 4:
                        raise
                    time.sleep(2 ** attempt)
            else:
                raise RuntimeError(f"Crossref batch {number} failed after retries")
            message = body["message"]
            items = [message] if singleton and "DOI" in message else message.get("items", [])
            if not singleton and message.get("total-results", 0) > len(items):
                raise RuntimeError("Truncated Crossref response; do not mark missing DOIs")
            unexpected = {normalize_doi(r.get("DOI")) for r in items} - set(batch)
            if unexpected:
                raise RuntimeError(f"Unexpected DOIs in exact lookup: {unexpected}")
            envelope = {
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "request_url": response.url, "requested_dois": batch,
                "http_status": response.status_code, "response": body,
            }
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(envelope))
            temp.replace(path)
            time.sleep(0.5)
        if path.exists():
            envelope = json.loads(path.read_text())
            message = envelope["response"]["message"]
            items = [message] if "DOI" in message else message.get("items", [])
            for doi in batch:
                records[doi] = {"status": "not_found_in_crossref", "retrieved_at": envelope["retrieved_at"]}
            for item in items:
                records[normalize_doi(item["DOI"])] = {
                    "status": "found", "record": item, "retrieved_at": envelope["retrieved_at"],
                }
        if number % 10 == 0:
            print(f"Crossref batches: {number}; DOI outcomes: {len(records)}/{len(dois)}", flush=True)
    return records


def analyze(rows: list[dict], records: dict) -> tuple[list[dict], list[dict]]:
    comparisons, evidence = [], []
    for row in rows:
        doi = normalize_doi(row.get("doi"))
        result = records.get(doi, {"status": "no_doi" if not doi else "not_fetched"})
        cr = result.get("record", {})
        intervals = {f: extract_interval(cr, f) for f in DATE_FIELDS}
        # Earliest of the REPORTED journal events. It is not an adjudicated first
        # availability date; a missing earlier event remains possible.
        journal = [intervals[f] for f in ("published-online", "published-print") if intervals[f]]
        origin = "online_and_or_print"
        if not journal:
            journal = [intervals[f] for f in ("published", "issued") if intervals[f]]
            origin = "generic_fallback"
        earliest = None
        if journal:
            low = min(x[0] for x in journal)
            high = min(x[1] for x in journal)
            earliest = (low, high, "day" if low == high else "interval")
        status, delta_min, delta_max = compare_interval(row.get("publication_date"), earliest)
        oa = row.get("publication_date") or ""
        title = " ".join(cr.get("title") or [])
        def tokens(text):
            return set(re.findall(r"\w+", text.lower()))
        a, b = tokens(row.get("title") or ""), tokens(title)
        similarity = len(a & b) / len(a | b) if a and b else None
        out = {k: row.get(k) for k in (
            "id", "decade", "sample_rank", "title", "doi", "publication_year", "publication_date",
            "source_name", "source_type", "publisher", "field", "domain", "is_xpac",
            "referenced_works_count", "pmid", "pmcid",
        )}
        out.update({
            "lookup_status": result["status"], "crossref_retrieved_at": result.get("retrieved_at", ""),
            "crossref_title": title, "title_token_jaccard": similarity,
            "identity_review_needed": similarity is not None and similarity < 0.5,
            "crossref_type": cr.get("type", ""),
            "crossref_publisher": cr.get("publisher", ""),
            "comparison_basis": origin if earliest else "none",
            "earliest_reported_lower": str(earliest[0]) if earliest else "",
            "earliest_reported_upper": str(earliest[1]) if earliest else "",
            "comparison_status": status, "delta_days_min": delta_min, "delta_days_max": delta_max,
            "jan_1": oa.endswith("-01-01"), "day_1": bool(oa) and oa.endswith("-01"),
            "year_date_conflict": bool(oa) and int(oa[:4]) != row["publication_year"],
            "after_snapshot_release": bool(oa) and oa > "2026-03-30",
        })
        for field, interval in intervals.items():
            out[field + "_precision"] = interval[2] if interval else "missing_or_invalid"
            raw = (cr.get(field) or {}).get("date-parts")
            if raw is not None:
                event_status, dmin, dmax = compare_interval(oa, interval)
                evidence.append({
                    "id": row["id"], "doi": doi, "provider": "crossref", "event": field,
                    "raw_date_parts": json.dumps(raw), "precision": out[field + "_precision"],
                    "lower": str(interval[0]) if interval else "",
                    "upper": str(interval[1]) if interval else "",
                    "comparison_status": event_status, "delta_days_min": dmin, "delta_days_max": dmax,
                    "source_url": "https://api.crossref.org/works/" + quote(doi, safe=""),
                    "retrieved_at": result.get("retrieved_at", ""),
                })
        comparisons.append(out)
    return comparisons, evidence


def summarize(comparisons: list[dict], root: Path) -> None:
    metrics = []
    for dimension in ("decade", "domain", "field", "publisher", "is_xpac", "source_type"):
        groups = defaultdict(list)
        for row in comparisons:
            value = row.get(dimension)
            groups[str(value) if value is not None and value != "" else "unknown"].append(row)
        for group, rows in sorted(groups.items()):
            metrics.append({
                "dimension": dimension, "group": group, "n": len(rows),
                "doi_present": sum(bool(r["doi"]) for r in rows),
                "crossref_found": sum(r["lookup_status"] == "found" for r in rows),
                "oa_date_missing": sum(not r["publication_date"] for r in rows),
                "jan_1": sum(r["jan_1"] for r in rows), "day_1": sum(r["day_1"] for r in rows),
                "exact_day_agreement": sum(r["comparison_status"] == "exact_day_agreement" for r in rows),
                "partial_date_compatible": sum(r["comparison_status"] == "within_partial_date_interval" for r in rows),
                "outside_interval": sum(r["comparison_status"] in ("earlier_than_interval", "later_than_interval") for r in rows),
                "unresolved": sum(r["comparison_status"] in ("no_comparison_date", "openalex_date_missing", "openalex_date_invalid") for r in rows),
            })
    csv_write(root / "summary_by_group.csv", metrics)
    lines = [
        "# Publication-date audit: automated first pass", "",
        "This compares the frozen dump with live Crossref metadata. It does **not** certify publication dates or first public availability.", "",
        "Counts below use all sampled works as denominator. January 1 and day 1 are heaping flags, not proven errors. The day-1 column includes January 1.", "",
        "| Decade | n | DOI | Crossref | Jan 1 | Day 1 | Exact day agreement | Partial compatible | Outside interval | Unresolved |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for m in metrics:
        if m["dimension"] == "decade":
            lines.append("| " + " | ".join(str(m[k]) for k in (
                "group", "n", "doi_present", "crossref_found", "jan_1", "day_1",
                "exact_day_agreement", "partial_date_compatible", "outside_interval", "unresolved",
            )) + " |")
    lines.extend(["", "Comparison uses the earliest *reported* online/print interval, falling back to generic published/issued dates. Missing events may predate it. Signed differences are OpenAlex minus comparator; partial dates produce bounds, not invented exact dates.", "",
                  "Crossref and OpenAlex may share upstream publisher metadata. Disagreements can reflect event definitions, retrospective digitization, identity errors, or metadata corrections since the dump; agreement is not independent confirmation.", "",
                  "See `review_queue.csv` for independent publisher/issue/PDF checks. Its first 25 ranks per decade form a prespecified random review subset; other flagged cases support diagnosis, not unweighted error estimation. No manual review is implied by this file.", "",
                  "Use per-decade estimates. Equal allocation does not represent the overall publication population; exact decade population counts and weights have not been computed.", ""])
    (root / "automated_report.md").write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Frozen sample.json")
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--pubmed", action="store_true", help="Also corroborate all available PMIDs")
    parser.add_argument("--email", help="Optional contact email for Crossref polite pool")
    args = parser.parse_args()
    root = args.sample.parent
    rows = json.loads(args.sample.read_text())
    records = fetch_records(rows, root, args.fetch, args.email)
    comparisons, evidence = analyze(rows, records)
    csv_write(root / "comparisons.csv", comparisons)
    csv_write(root / "date_evidence.csv", evidence)
    reviews = []
    for row in comparisons:
        random_review = row["sample_rank"] <= 25
        review = dict(row)
        review.update({
            "review_design": "random_25_per_decade" if random_review else "diagnostic_or_remaining",
            "publisher_url": "https://doi.org/" + normalize_doi(row["doi"]) if row["doi"] else "",
            "review_status": "pending", "fulltext_english_confirmed": "", "article_type_confirmed": "",
            "identity_confirmed": "", "journal_online_raw": "", "journal_print_raw": "",
            "first_public_raw": "", "preprint_raw": "", "accepted_raw": "",
            "adjudicated_lower": "", "adjudicated_upper": "", "adjudicated_event": "",
            "evidence_url": "", "evidence_locator": "", "accessed_at": "", "reviewer": "", "notes": "",
        })
        reviews.append(review)
    # Never overwrite human work when refreshing the automated comparison.
    queue = root / "review_queue.csv"
    if not queue.exists():
        csv_write(queue, sorted(reviews, key=lambda r: (r["sample_rank"] > 25, r["decade"], r["sample_rank"])))
    summarize(comparisons, root)
    if args.pubmed:
        from pubmed import fetch_pubmed
        fetch_pubmed(rows, root, args.fetch, args.email)
    print(dict(Counter(r["lookup_status"] for r in comparisons)))
    print(f"Wrote comparisons and automated_report.md in {root}")


if __name__ == "__main__":
    main()
