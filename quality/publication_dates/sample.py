"""Freeze a reproducible, decade-stratified sample from local PostgreSQL.

All database operations are read-only. Outputs are exclusive-create by default.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SAMPLE_SQL = """
WITH candidates AS MATERIALIZED (
    SELECT id, publication_year,
           CASE WHEN publication_year BETWEEN 1950 AND 2026
                THEN (publication_year / 10) * 10
                WHEN publication_year IS NULL THEN 0 ELSE -1 END AS decade
    FROM openalex.works TABLESAMPLE BERNOULLI (%(percent)s)
         REPEATABLE (%(seed)s)
    WHERE type = 'article' AND language = 'en'
      AND (NOT %(require_doi)s OR NULLIF(btrim(doi), '') IS NOT NULL)
      AND (%(only_decade)s::integer IS NULL OR publication_year BETWEEN %(only_decade)s AND %(only_decade)s + 9)
), ranked AS (
    SELECT *, row_number() OVER (
        PARTITION BY decade ORDER BY md5(%(rank_seed)s || id), id) AS sample_rank
    FROM candidates WHERE decade >= 0
)
SELECT
    (SELECT jsonb_object_agg(decade, n) FROM (
        SELECT decade, count(*) AS n FROM candidates GROUP BY decade
    ) c) AS candidate_counts,
    (SELECT jsonb_agg(to_jsonb(r) ORDER BY decade, sample_rank)
     FROM ranked r WHERE sample_rank <= CASE WHEN decade = 0 THEN 100
                                            ELSE %(per_decade)s END) AS selected
"""

DETAIL_SQL = """
SELECT w.id, w.doi, w.title, w.publication_year, w.publication_date,
       w.language, w.type, w.is_xpac, w.is_retracted, w.is_paratext,
       w.referenced_works_count, w.cited_by_count, w.has_fulltext,
       w.primary_location_source_id, w.primary_topic_id, w.indexed_in,
       w.created_date, w.updated_date,
       s.display_name AS source_name, s.type AS source_type,
       s.host_organization_name AS publisher, s.country_code AS source_country,
       t.field_display_name AS field, t.domain_display_name AS domain,
       i.pmid, i.pmcid, b.volume, b.issue, b.first_page, b.last_page
FROM openalex.works w
LEFT JOIN openalex.sources s ON s.id = w.primary_location_source_id
LEFT JOIN openalex.topics t ON t.id = w.primary_topic_id
LEFT JOIN openalex.works_ids i ON i.work_id = w.id
LEFT JOIN openalex.works_biblio b ON b.work_id = w.id
WHERE w.id = ANY(%s)
"""


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--per-decade", type=int, default=1000)
    parser.add_argument("--percent", type=float, default=1)
    parser.add_argument("--seed", type=int, default=20260913)
    parser.add_argument("--snapshot", default="RELEASE 2026-03-30")
    parser.add_argument("--require-doi", action="store_true",
                        help="Require a non-null, nonblank DOI in the dump before sampling")
    parser.add_argument("--only-decade", type=int, choices=range(1950,2030,10),
                        help="Restrict a supplementary candidate pool to one decade")
    args = parser.parse_args()
    if not 0 < args.percent <= 100 or args.per_decade < 1:
        parser.error("percent must be in (0,100]; per-decade must be positive")
    args.output.mkdir(parents=True, exist_ok=False)
    metadata = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "snapshot": args.snapshot, "seed": args.seed,
        "rank_seed": f"publication-date-audit:{args.seed}:rank:",
        "bernoulli_percent": args.percent, "per_decade": args.per_decade,
        "eligibility": "dump type=article AND language=en; publication_year 1950..2026"
                       + ("; DOI non-null and nonblank" if args.require_doi else ""),
        "require_doi": args.require_doi,
        "only_decade": args.only_decade,
        "design": "Bernoulli row sampling, then independent hash rank within decade",
        "population_counts": "Not measured. Candidate counts are NOT population counts.",
        "reproducibility": "REPEATABLE requires unchanged physical table; preserve frozen IDs.",
    }
    notes = Path("/media/simone/ssd2/openalex/snapshot/RELEASE_NOTES.txt")
    if notes.exists():
        metadata["local_release_notes_sha256"] = hashlib.sha256(notes.read_bytes()).hexdigest()
    (args.output / "sampling.sql").write_text(SAMPLE_SQL)
    manifest = args.output / "manifest.json"
    manifest.write_text(json.dumps(metadata, indent=2))
    dsn = os.environ.get("OPENALEX_DSN", "dbname=openalex user=simone host=localhost")
    with psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '45min'")
        conn.execute("SET LOCAL work_mem = '128MB'")
        metadata["database_version"] = conn.info.server_version
        print("Scanning works with row-level Bernoulli sampling (one full heap scan)...", flush=True)
        result = conn.execute(SAMPLE_SQL, {
            "percent": args.percent, "seed": args.seed,
            "rank_seed": metadata["rank_seed"], "per_decade": args.per_decade,
            "require_doi": args.require_doi,
            "only_decade": args.only_decade,
        }).fetchone()
        metadata["candidate_counts"] = result["candidate_counts"]
        selected = result["selected"] or []
        (args.output / "selected_ids.json").write_text(json.dumps(selected, indent=2))
        manifest.write_text(json.dumps(metadata, indent=2))
        counts = Counter(r["decade"] for r in selected)
        expected_decades = [args.only_decade] if args.only_decade else range(1950,2030,10)
        if any(counts[d] != args.per_decade for d in expected_decades):
            raise RuntimeError(f"Insufficient candidates: {dict(counts)}; rerun in a NEW directory at a larger percent")
        print(f"Selected {dict(counts)}; fetching bibliographic details...", flush=True)
        by_id = {r["id"]: r for r in selected}
        details = []
        ids = list(by_id)
        for start in range(0, len(ids), 200):
            for row in conn.execute(DETAIL_SQL, (ids[start:start + 200],)):
                details.append({**by_id[row["id"]], **row})
            if start % 1000 == 0:
                print(f"Details: {len(details)}/{len(ids)}", flush=True)
    details.sort(key=lambda r: (r["decade"], r["sample_rank"]))
    if len(details) != len(selected) or len({r["id"] for r in details}) != len(selected):
        raise RuntimeError("Detail joins changed sample cardinality")
    if args.require_doi and any(not (r["doi"] or "").strip() for r in details):
        raise RuntimeError("DOI-required sample contains a missing DOI")
    # JSON preserves nested metadata; CSV is for human review.
    (args.output / "sample.json").write_text(json.dumps(
        [r for r in details if r["decade"] > 0], default=str, indent=2))
    write_csv(args.output / "sample.csv", [r for r in details if r["decade"] > 0])
    write_csv(args.output / "missing_year_supplement.csv", [r for r in details if r["decade"] == 0])
    metadata["completed_at"] = datetime.now(timezone.utc).isoformat()
    metadata["sample_sha256"] = hashlib.sha256((args.output / "sample.json").read_bytes()).hexdigest()
    metadata["selected_counts"] = dict(counts)
    manifest.write_text(json.dumps(metadata, indent=2))
    print(f"Frozen sample saved to {args.output}", flush=True)


if __name__ == "__main__":
    main()
