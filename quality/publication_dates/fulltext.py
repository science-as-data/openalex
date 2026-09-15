"""Randomly select and cache 100 available OpenAlex full texts from a frozen sample.

Credentials are read from a local file, never stored in output or error messages.
Selection is by frozen random priority, independent of date readability.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import hashlib
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz
import requests

fitz.TOOLS.mupdf_display_errors(False)
fitz.TOOLS.mupdf_display_warnings(False)


class AllowanceExhausted(RuntimeError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def read_key(path):
    key = path.read_text().strip()
    if key.startswith("{"):
        values = json.loads(key)
        key = values.get("api_key") or values.get("OPENALEX_API_KEY") or ""
    elif re.match(r"(?:export\s+)?[A-Z_]+\s*=", key):
        values = {}
        for line in key.splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                name, value = line.split("=",1)
                values[name.removeprefix("export ").strip()] = value.strip().strip("\"'")
        key = values.get("OPENALEX_API_KEY", "")
    if not key or any(c.isspace() for c in key):
        raise RuntimeError("API key file has an unsupported format")
    return key


def request(url, key):
    # Query authentication also works on the content service. Never log the
    # request/response URL or raw requests exception, which can contain the key.
    for attempt in range(5):
        try:
            response = requests.get(url, params={"api_key": key}, timeout=(15, 90))
        except requests.RequestException:
            if attempt == 4:
                raise RuntimeError("Network request failed after retries (URL/credentials suppressed)") from None
            time.sleep(2 ** attempt)
            continue
        if response.status_code == 429:
            raise AllowanceExhausted("OpenAlex returned HTTP 429; allowance/rate limit reached")
        if response.status_code in (401, 402, 403):
            raise RuntimeError(f"OpenAlex returned HTTP {response.status_code}; authentication/budget/access must be checked")
        if response.status_code >= 500:
            if attempt == 4:
                raise RuntimeError(f"OpenAlex server error HTTP {response.status_code}")
            time.sleep(2 ** attempt)
            continue
        return response


def metadata(row, root, key):
    identifier = row["id"].rsplit("/", 1)[-1]
    path = root / "metadata" / (identifier + ".json")
    if not path.exists():
        response = request("https://api.openalex.org/works/" + identifier, key)
        if response.status_code not in (200, 404, 410):
            raise RuntimeError(f"Work lookup returned HTTP {response.status_code}")
        body = response.json() if response.status_code == 200 else None
        envelope = {"requested_id": row["id"], "retrieved_at": now(),
                    "http_status": response.status_code, "work": body}
        # Defend against API-returned content URLs containing a credential.
        raw = json.dumps(envelope, ensure_ascii=False).replace(key, "[REDACTED]")
        path.write_text(raw)
    return json.loads(path.read_text())


def public_pdf(live):
    """Fetch openly accessible PDF links supplied by work metadata, without a key."""
    seen = set()
    for location in live.get("locations") or []:
        url = location.get("pdf_url")
        if not location.get("is_oa") or not url or url in seen or not url.startswith(("https://", "http://")):
            continue
        seen.add(url)
        try:
            response = requests.get(url, timeout=(10, 35))
            if response.status_code == 200 and b"%PDF-" in response.content[:1024]:
                return response.content, url
        except requests.RequestException:
            continue
    return None, None


def extract(path, root, identifier):
    """Save page text plus compact date-context excerpts for source review."""
    pages = []
    if path.suffix == ".pdf":
        try:
            with fitz.open(path) as doc:
                if doc.page_count == 0:
                    return {"parse_status": "empty_pdf", "pages": 0}
                pages = [page.get_text(sort=True) for page in doc]
                if sum(len(p.strip()) for p in pages) <= 100:
                    visible = False
                    for page in doc:
                        pixels = page.get_pixmap(matrix=fitz.Matrix(0.4,0.4), colorspace=fitz.csGRAY)
                        if sum(value < 245 for value in pixels.samples) > len(pixels.samples)*0.001:
                            visible = True
                            break
                    if not visible:
                        return {"parse_status": "blank_or_corrupt_pdf", "pages": len(pages)}
        except Exception:
            return {"parse_status": "pdf_parse_failed", "pages": None}
    else:
        from lxml import etree
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        try:
            payload = path.read_bytes()
            if payload.startswith(b"\x1f\x8b"):
                payload = gzip.decompress(payload)
            tree = etree.fromstring(payload, parser)
        except (etree.XMLSyntaxError, OSError, EOFError):
            return {"parse_status": "xml_parse_failed", "pages": 0}
        body_text = " ".join(tree.xpath("//*[local-name()='text']//*[local-name()='body']//text()"))
        if len(body_text.strip()) <= 100:
            return {"parse_status": "xml_without_article_body", "pages": 0}
        pages = ["\n".join(tree.itertext())]
    text = "\n".join(f"\n=== PAGE {i+1} ===\n{p}" for i, p in enumerate(pages))
    if len(pages) == 1 and re.search(r"sorry,?\s+we don.t have this article in pdf format", " ".join(text.split()), re.I):
        return {"parse_status": "publisher_placeholder", "pages": 1}
    if len(pages) <= 2 and "Полный текст доступен по подписке" in text:
        return {"parse_status": "publisher_placeholder", "pages": len(pages)}
    (root / "text" / (identifier + ".txt")).write_text(text)
    pattern = re.compile(r"publish|publication|available online|accepted|received|first online|issue date|copyright|©|online first|version of record", re.I)
    excerpts = []
    for number, page in enumerate(pages, 1):
        lines = page.splitlines()
        selected = set()
        for index, line in enumerate(lines):
            if pattern.search(line):
                selected.update(range(max(0,index-1), min(len(lines),index+3)))
        # Date histories generally occur in the front/back matter. Still scan
        # all pages; limit repeated reference/body context to keep review usable.
        matching = "\n".join(lines[i] for i in sorted(selected))
        if matching:
            excerpts.append({"page": number, "text": matching[:6000]})
    detail = {"pages": len(pages), "text_characters": len(text),
              "first_page": pages[0][:14000] if pages else "",
              "date_contexts": excerpts,
              "parse_status": "text_extracted" if sum(len(p.strip()) for p in pages)>100 else "image_only_or_sparse"}
    (root / "excerpts" / (identifier + ".json")).write_text(json.dumps(detail, ensure_ascii=False, indent=2))
    return {k: detail[k] for k in ("pages", "text_characters", "parse_status")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--key-file", type=Path, default=Path.home()/".apiKeys/open_alex.txt")
    parser.add_argument("--seed", default="fulltext-audit:20260913:")
    parser.add_argument("--count", type=int, default=100)
    parser.add_argument("--per-decade", action="store_true", help="Collect count PDFs separately in each frozen decade")
    parser.add_argument("--reuse-root", type=Path, help="Reuse archived metadata and PDFs from an earlier audit")
    parser.add_argument("--check-allowance", action="store_true")
    parser.add_argument("--public-pdf-fallback", action="store_true",
                        help="After content allowance exhaustion, try public OA PDF URLs returned by the API")
    args = parser.parse_args()
    key = read_key(args.key_file)
    if args.check_allowance:
        response = requests.get("https://api.openalex.org/rate-limit", params={"api_key": key}, timeout=30)
        print("HTTP", response.status_code)
        # Redact credentials even if the service echoes them in its response.
        print(json.dumps(response.json().get("rate_limit", {}), indent=2))
        return
    if args.per_decade:
        from fulltext_decades import collect
        collect(args, key)
        return
    rows = json.loads(args.sample.read_text())
    rows.sort(key=lambda r: hashlib.sha256((args.seed+r["id"]).encode()).hexdigest())
    root = args.output
    for name in ("metadata", "content", "text", "excerpts", "pages"):
        (root/name).mkdir(parents=True, exist_ok=True)
    provenance = {"parent_sample_sha256": hashlib.sha256(args.sample.read_bytes()).hexdigest(),
                  "parent_sample_n": len(rows), "seed": args.seed, "target_n": args.count,
                  "method": "Global random priority over DOI-required parent sample; first 100 retrievable API-advertised PDFs or XMLs. PDF preferred. No selection on dates or text readability.",
                  "sampling_unit": "work", "equal_decade_allocation": False,
                  "comparison_target": "frozen dump date; live API date stored separately"}
    manifest_path = root/"manifest.json"
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text())
        if any(existing[k] != provenance[k] for k in provenance):
            raise RuntimeError("Output directory belongs to a different sample/design")
        provenance = existing
    else:
        provenance["started_at"] = now()
    for field in ("completed_at", "downloaded_n", "assessed_n", "metadata_cached_n"):
        provenance.pop(field, None)
    manifest_path.write_text(json.dumps(provenance,indent=2))
    (root/"random_order.json").write_text(json.dumps([r["id"] for r in rows],indent=2))
    selected, attempts = [], []
    exclusions_path = root / "content_exclusions.json"
    exclusions = json.loads(exclusions_path.read_text()) if exclusions_path.exists() else {}
    provenance["reviewed_content_exclusions"] = exclusions
    allowance_exhausted = False
    provenance["public_pdf_fallback_enabled"] = args.public_pdf_fallback
    # Free singleton lookups preserve the content allowance for downloads.
    # Process results in fixed random order, regardless of request finish order.
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for start in range(0, len(rows), 24):
            batch = rows[start:start+24]
            envelopes = list(pool.map(lambda row: metadata(row,root,key), batch))
            for offset, (row, env) in enumerate(zip(batch, envelopes)):
                rank = start+offset+1
                identifier = row["id"].rsplit("/",1)[-1]
                live = env.get("work") or {}
                advertised = live.get("has_content") or {}
                attempt = {"id": row["id"], "random_rank": rank, "decade": row["decade"],
                           "api_status": env["http_status"], "api_id": live.get("id"),
                           "advertised_pdf": bool(advertised.get("pdf")),
                           "advertised_xml": bool(advertised.get("grobid_xml")),
                           "result": "not_available"}
                formats = [("pdf", ".pdf"), ("grobid_xml", ".grobid-xml")]
                for field, extension in formats:
                    if not advertised.get(field):
                        continue
                    path = root/"content"/(identifier+extension)
                    if not path.exists():
                        source_url = "https://content.openalex.org/works/"+identifier+extension
                        payload = None
                        try:
                            if allowance_exhausted:
                                raise AllowanceExhausted("Content allowance exhausted")
                            response = request(source_url,key)
                            if response.status_code in (404,410):
                                attempt["result"] = "advertised_but_unavailable"
                                continue
                            if response.status_code != 200:
                                raise RuntimeError(f"Content service returned HTTP {response.status_code}")
                            payload = response.content
                        except AllowanceExhausted:
                            if not args.public_pdf_fallback:
                                raise
                            allowance_exhausted = True
                            attempt["content_allowance_exhausted"] = True
                            if field == "pdf":
                                payload, source_url = public_pdf(live)
                            if payload is None:
                                attempt["result"] = "allowance_exhausted_no_public_pdf_retrieved"
                                continue
                        if field == "pdf" and b"%PDF-" not in payload[:1024]:
                            raise RuntimeError("Content service returned non-PDF bytes for advertised PDF")
                        path.write_bytes(payload)
                        (root/"content"/(identifier+extension+".provenance.json")).write_text(json.dumps({
                            "downloaded_at": now(), "source_url": source_url,
                            "retrieval_route": "public_oa_location" if allowance_exhausted else "openalex_content",
                            "sha256": hashlib.sha256(payload).hexdigest(), "bytes": len(payload)},indent=2))
                    details = extract(path,root,identifier)
                    exclusion = exclusions.get(path.name)
                    if exclusion and hashlib.sha256(path.read_bytes()).hexdigest() == exclusion["sha256"]:
                        attempt["result"] = "unusable_content"
                        attempt["failure_detail"] = exclusion["reason"]
                        continue
                    if details["parse_status"] in ("empty_pdf", "pdf_parse_failed", "blank_or_corrupt_pdf", "publisher_placeholder", "xml_without_article_body", "xml_parse_failed"):
                        attempt["result"] = "unusable_content"
                        attempt["failure_detail"] = details["parse_status"]
                        continue
                    attempt["result"] = "downloaded"
                    selected.append({**row, "random_rank": rank, "fulltext_number": len(selected)+1,
                        "api_id": live.get("id"), "api_doi": live.get("doi"),
                        "api_publication_date": live.get("publication_date"),
                        "api_publication_year": live.get("publication_year"),
                        "api_type": live.get("type"), "api_language": live.get("language"),
                        "api_title": live.get("title"), "metadata_retrieved_at": env["retrieved_at"],
                        "fulltext_path": str(path), "fulltext_format": field, **details})
                    print(f"Downloaded {len(selected)}/{args.count}: {identifier} ({row['decade']}, {details['parse_status']})",flush=True)
                    break
                attempts.append(attempt)
                (root/"attempts.json").write_text(json.dumps(attempts,indent=2))
                (root/"sample.json").write_text(json.dumps(selected,indent=2,ensure_ascii=False))
                if len(selected) == args.count:
                    break
            print(f"Random-order positions assessed: {len(attempts)}; full texts: {len(selected)}",flush=True)
            if len(selected) == args.count:
                break
    provenance.update(completed_at=now(), downloaded_n=len(selected), assessed_n=len(attempts),
                      metadata_cached_n=len(list((root/"metadata").glob("*.json"))))
    manifest_path.write_text(json.dumps(provenance,indent=2))
    if len(selected) != args.count:
        raise RuntimeError(f"Only {len(selected)} full texts available in the parent sample")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Never render a credentials-bearing exception/traceback from requests.
        if isinstance(exc, RuntimeError):
            print(str(exc), flush=True)
        else:
            print(f"Fulltext collection stopped: {type(exc).__name__} (details suppressed)",flush=True)
        raise SystemExit(1)
