"""PubMed corroboration for sampled PMIDs; preserves language and date events."""
from __future__ import annotations

import calendar
import hashlib
import json
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import requests


def parse_date(node):
    """Return raw components and contiguous date parts, never invent a day."""
    raw = {child.tag: child.text for child in node}
    parts = []
    if raw.get("MedlineDate") or raw.get("Season"):
        return raw, parts  # Seasonal/ranged free text requires adjudication.
    for key in ("Year", "Month", "Day"):
        value = raw.get(key)
        if value is None:
            break
        if key == "Month" and not value.isdigit():
            months = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}
            value = months.get(value.lower())
        try:
            parts.append(int(value))
        except (ValueError, TypeError):
            return raw, []
    # A day without a month, or a month without a year, is malformed.
    if ("Day" in raw and len(parts) < 3) or ("Month" in raw and len(parts) < 2):
        return raw, []
    return raw, parts


def fetch_pubmed(rows, root, fetch, email=None):
    """Fetch batches by PMID and write all-sample coverage and event tables."""
    from compare import compare_interval, csv_write, date_interval

    cache = root / "pubmed"
    cache.mkdir(exist_ok=True)
    def pmid(row):
        value = (row.get("pmid") or "").rstrip("/").split("/")[-1]
        return value if re.fullmatch(r"\d+", value) else ""
    ids = sorted({pmid(r) for r in rows} - {""}, key=int)
    records = {}
    session = requests.Session()
    session.headers["User-Agent"] = "OpenAlexPublicationDateAudit/0.1"
    for start in range(0, len(ids), 100):
        batch = ids[start:start + 100]
        key = hashlib.sha256(json.dumps(batch).encode()).hexdigest()
        path = cache / f"{key}.json"
        if not path.exists() and fetch:
            params = {"db": "pubmed", "id": ",".join(batch), "retmode": "xml", "tool": "OpenAlexPublicationDateAudit"}
            if email:
                params["email"] = email
            for attempt in range(5):
                try:
                    response = session.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi", params=params, timeout=60)
                    response.raise_for_status()
                    tree = ET.fromstring(response.content)
                    if tree.tag == "ERROR" or tree.find(".//ERROR") is not None:
                        raise ValueError("PubMed returned an error element")
                    break
                except (requests.RequestException, ET.ParseError, ValueError):
                    if attempt == 4:
                        raise
                    time.sleep(2 ** attempt)
            envelope = {"retrieved_at": datetime.now(timezone.utc).isoformat(),
                        "request_url": response.url, "requested_pmids": batch, "xml": response.text}
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(envelope))
            temp.replace(path)
            time.sleep(0.4)
        if path.exists():
            envelope = json.loads(path.read_text())
            tree = ET.fromstring(envelope["xml"])
            for item in batch:
                records[item] = {"status": "not_returned_as_pubmed_article", "retrieved_at": envelope["retrieved_at"]}
            for article in tree.findall("PubmedArticle"):
                identifier = article.findtext("MedlineCitation/PMID")
                if identifier not in batch:
                    raise ValueError("Unexpected PMID returned")
                title_node = article.find("MedlineCitation/Article/ArticleTitle")
                title = "".join(title_node.itertext()) if title_node is not None else ""
                events = []
                for node in article.findall("MedlineCitation/Article/Journal/JournalIssue/PubDate"):
                    events.append(("journal_issue", *parse_date(node)))
                for node in article.findall("MedlineCitation/Article/ArticleDate"):
                    events.append(("article_" + node.get("DateType", "unknown"), *parse_date(node)))
                for node in article.findall("PubmedData/History/PubMedPubDate"):
                    event = node.get("PubStatus", "unknown")
                    if event in ("ppublish", "epublish", "aheadofprint", "received", "accepted", "revised"):
                        events.append((event, *parse_date(node)))
                records[identifier] = {"status": "found", "title": title,
                    "languages": [n.text for n in article.findall("MedlineCitation/Article/Language")],
                    "publication_types": [n.text for n in article.findall("MedlineCitation/Article/PublicationTypeList/PublicationType")],
                    "events": events, "retrieved_at": envelope["retrieved_at"]}
        print(f"PubMed: {min(start + 100, len(ids))}/{len(ids)} PMID outcomes", flush=True)
    coverage, evidence = [], []
    for row in rows:
        identifier = pmid(row)
        record = records.get(identifier, {"status": "no_pmid" if not identifier else "not_fetched"})
        langs = record.get("languages", [])
        known_languages = set(langs) - {"und", "", None}
        assessment = ("english_listed" if "eng" in known_languages else
                      "other_language_listed" if known_languages else "unknown")
        coverage.append({"id": row["id"], "decade": row["decade"], "pmid": identifier,
                         "lookup_status": record["status"], "pubmed_title": record.get("title", ""),
                         "languages": "|".join(langs), "english_listed": "eng" in langs if langs else "",
                         "language_assessment": assessment,
                         "publication_types": "|".join(record.get("publication_types", [])),
                         "retrieved_at": record.get("retrieved_at", "")})
        for event, raw, parts in record.get("events", []):
            interval = date_interval(parts)
            status, dmin, dmax = compare_interval(row["publication_date"], interval)
            evidence.append({"id": row["id"], "decade": row["decade"], "pmid": identifier,
                "provider": "pubmed", "event": event, "raw_components": json.dumps(raw),
                "precision": interval[2] if interval else "unresolved",
                "lower": str(interval[0]) if interval else "", "upper": str(interval[1]) if interval else "",
                "comparison_status": status, "delta_days_min": dmin, "delta_days_max": dmax,
                "source_url": f"https://pubmed.ncbi.nlm.nih.gov/{identifier}/",
                "retrieved_at": record["retrieved_at"]})
    csv_write(root / "pubmed_coverage.csv", coverage)
    csv_write(root / "pubmed_date_evidence.csv", evidence)
    return coverage, evidence
