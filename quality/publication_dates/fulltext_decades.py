"""Stratified PDF sampling from a frozen DOI-required parent sample."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil

from fulltext import extract, metadata, now, request


def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False))
    temporary.replace(path)


def fetch_pdf(identifier, root, key):
    path = root / "content" / (identifier + ".pdf")
    source_url = "https://content.openalex.org/works/" + identifier + ".pdf"
    if path.exists():
        return path, "cached"
    response = request(source_url, key)
    if response.status_code in (404, 410):
        return None, "advertised_but_unavailable"
    if response.status_code != 200:
        raise RuntimeError(f"Content service returned HTTP {response.status_code}")
    if b"%PDF-" not in response.content[:1024]:
        return None, "non_pdf_response"
    path.write_bytes(response.content)
    write_json(Path(str(path) + ".provenance.json"), {
        "downloaded_at": now(), "source_url": source_url,
        "retrieval_route": "openalex_content",
        "sha256": hashlib.sha256(response.content).hexdigest(), "bytes": len(response.content)})
    return path, "downloaded"


def collect(args, key):
    root = args.output
    for name in ("metadata", "content", "text", "excerpts", "pages", "selected_pdfs"):
        (root / name).mkdir(parents=True, exist_ok=True)
    parent = json.loads(args.sample.read_text())
    exclusions_path = root / "content_exclusions.json"
    exclusions = json.loads(exclusions_path.read_text()) if exclusions_path.exists() else {}
    assert len({r["id"] for r in parent}) == len(parent)
    assert all(r["doi"] and r["language"] == "en" and r["type"] == "article" for r in parent)
    strata = {d: sorted((r for r in parent if r["decade"] == d),
                       key=lambda r: hashlib.sha256((args.seed + r["id"]).encode()).hexdigest())
              for d in range(1950, 2030, 10)}
    manifest = {"parent_sample_sha256": hashlib.sha256(args.sample.read_bytes()).hexdigest(),
                "parent_n": len(parent), "parent_n_by_decade": {str(d): len(v) for d,v in strata.items()},
                "seed": args.seed, "target_per_decade": args.count, "target_n": 8*args.count,
                "method": "Within each frozen decade, first 100 usable API-archived PDFs in fixed SHA256 random order. No selection on date evidence or body language.",
                "format": "pdf", "source_route": "openalex_content",
                "comparison_targets": ["online_publication", "journal_issue"],
                "eligibility": "Frozen parent language=en, type=article, nonempty DOI. Live corrections retained separately."}
    if exclusions:
        manifest["reviewed_content_exclusions"] = exclusions
    existing_path = root / "manifest.json"
    if existing_path.exists():
        old = json.loads(existing_path.read_text())
        assert all(old[k] == v for k,v in manifest.items()), "Output belongs to a different sampling design"
        manifest["started_at"] = old["started_at"]
    else:
        manifest["started_at"] = now()
    write_json(existing_path, manifest)
    write_json(root / "random_order_by_decade.json", {str(d): [r["id"] for r in v] for d,v in strata.items()})
    if args.reuse_root:
        copied = 0
        for folder, pattern in (("metadata", "*.json"), ("content", "*.pdf.provenance.json")):
            for source in (args.reuse_root / folder).glob(pattern):
                dest = root / folder / source.name
                if dest.exists():
                    continue
                if folder == "content":
                    info = json.loads(source.read_text())
                    if not info["source_url"].startswith("https://content.openalex.org/works/"):
                        continue
                    pdf = source.with_name(source.name.removesuffix(".provenance.json"))
                    shutil.copy2(pdf, root / folder / pdf.name)
                shutil.copy2(source, dest)
                copied += 1
        print(f"Reused {copied} metadata/content cache entries", flush=True)
    selected, attempts = [], []
    counts = Counter()
    with ThreadPoolExecutor(max_workers=8) as lookups, ThreadPoolExecutor(max_workers=4) as downloads:
        for decade, rows in strata.items():
            print(f"Starting {decade}s: target {args.count}", flush=True)
            for start in range(0, len(rows), 48):
                batch = rows[start:start+48]
                envelopes = list(lookups.map(lambda r: metadata(r, root, key), batch))
                # Prefetch advertised PDFs within this bounded metadata batch;
                # selection still follows the fixed random order.
                pending = []
                for offset, (row, envelope) in enumerate(zip(batch, envelopes)):
                    identifier = row["id"].rsplit("/", 1)[-1]
                    live = envelope.get("work") or {}
                    advertised = bool((live.get("has_content") or {}).get("pdf"))
                    future = downloads.submit(fetch_pdf, identifier, root, key) if advertised else None
                    pending.append((start+offset+1, row, envelope, future))
                for rank, row, envelope, future in pending:
                    if counts[decade] >= args.count:
                        break
                    identifier = row["id"].rsplit("/", 1)[-1]
                    live = envelope.get("work") or {}
                    attempt = {"id": row["id"], "decade": decade, "decade_random_rank": rank,
                               "api_status": envelope["http_status"], "result": "no_advertised_pdf"}
                    if future:
                        path, status = future.result()
                        if path is None:
                            attempt["result"] = status
                        else:
                            if identifier in exclusions:
                                assert hashlib.sha256(path.read_bytes()).hexdigest() == exclusions[identifier]["pdf_sha256"], "Excluded PDF changed; re-review it"
                                attempt.update(result="reviewed_invalid_content", failure_detail=exclusions[identifier]["reason"])
                                attempts.append(attempt)
                                continue
                            details = extract(path, root, identifier)
                            if details["parse_status"] not in ("text_extracted", "image_only_or_sparse"):
                                attempt.update(result="unusable_pdf", failure_detail=details["parse_status"])
                            else:
                                counts[decade] += 1
                                attempt["result"] = "selected"
                                selected.append({**row, "decade_random_rank": rank, "fulltext_number_in_decade": counts[decade],
                                    "api_id": live.get("id"), "api_doi": live.get("doi"),
                                    "api_publication_date": live.get("publication_date"),
                                    "api_language": live.get("language"), "api_type": live.get("type"),
                                    "api_title": live.get("title"), "metadata_retrieved_at": envelope["retrieved_at"],
                                    "fulltext_path": str(path), **details})
                                linkdir = root / "selected_pdfs" / str(decade)
                                linkdir.mkdir(exist_ok=True)
                                link = linkdir / path.name
                                if not link.exists():
                                    link.symlink_to(Path("../../content") / path.name)
                    attempts.append(attempt)
                # Every submitted future is awaited, including bounded prefetch
                # after the stopping rank; those PDFs are caches, not sample rows.
                for _, _, _, future in pending:
                    if future:
                        future.result()
                write_json(root / "sample.json", selected)
                write_json(root / "attempts.json", attempts)
                write_json(root / "progress.json", {"updated_at": now(), "selected": len(selected),
                           "counts_by_decade": dict(counts), "assessed": len(attempts)})
                print(f"{decade}s: {counts[decade]}/{args.count}; assessed through rank {attempts[-1]['decade_random_rank']}", flush=True)
                if counts[decade] >= args.count:
                    break
            if counts[decade] < args.count:
                manifest.setdefault("shortfalls", {})[str(decade)] = counts[decade]
    manifest.update(completed_at=now(), selected_n=len(selected), selected_n_by_decade=dict(counts),
                    assessed_n=len(attempts), cached_pdf_n=len(list((root / "content").glob("*.pdf"))))
    write_json(existing_path, manifest)
    if len(selected) != 8*args.count:
        raise RuntimeError("Some decades have fewer than the requested number of usable PDFs in the parent sample; see manifest shortfalls")
