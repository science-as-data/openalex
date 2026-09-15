"""Keep arXiv first-submission dates separate from PDF journal dates.

Only query arXiv IDs explicitly linked by the sampled work's OpenAlex record.
These are supplementary repository metadata, not evidence extracted from a PDF.
"""
import argparse
import hashlib
import html
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
import xml.etree.ElementTree as ET

import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--abstract-pages", action="store_true", help="Use cached/public abstract pages directly when the API is unavailable")
    args = parser.parse_args()
    root = args.audit
    rows = json.loads((root / "sample.json").read_text())
    links = []
    for row in rows:
        identifier = row["id"].split("/")[-1]
        live = json.loads((root/"metadata"/(identifier+".json")).read_text())["work"]
        for location in live.get("locations") or []:
            url = location.get("landing_page_url") or ""
            if re.search(r"arxiv.org/abs/|biorxiv.org/content/|medrxiv.org/content/|researchsquare.com/article/|ssrn.com",url,re.I):
                match = re.search(r"arxiv.org/abs/([^?#]+)",url)
                links.append({"work_id":identifier,"url":url,"arxiv_id":match[1] if match else None,
                              "openalex_linked_version":location.get("version")})
    (root/"preprint_links.json").write_text(json.dumps(links,indent=2))
    ids = sorted({re.sub(r"v\d+$","",x["arxiv_id"]) for x in links if x["arxiv_id"]})
    entries = {}
    ns = {"atom":"http://www.w3.org/2005/Atom", "arxiv":"http://arxiv.org/schemas/atom"}
    for start in range(0,len(ids),25):
        batch = ids[start:start+25]
        cache = root/f"arxiv_metadata_{hashlib.sha256(','.join(batch).encode()).hexdigest()[:12]}.xml"
        if not cache.exists():
            response = None
            if not args.abstract_pages:
                for attempt in range(2):
                    try:
                        response = requests.get("https://export.arxiv.org/api/query", params={"id_list":",".join(batch)},timeout=30)
                    except requests.RequestException:
                        response = None
                    if response is not None and response.status_code == 200:
                        break
                    time.sleep(3)
            if response is None or response.status_code != 200:
                print("Using public abstract pages for preprint histories", flush=True)
                for identifier in batch:
                    page_cache = root / ("arxiv_" + identifier.replace("/", "_") + ".html")
                    url = "https://arxiv.org/abs/" + identifier
                    if not page_cache.exists():
                        page = requests.get(url, timeout=45)
                        if page.status_code != 200:
                            continue
                        page_cache.write_text(page.text)
                        page_cache.with_suffix(".provenance.json").write_text(json.dumps({"source_url":url,"retrieved_at":datetime.now(timezone.utc).isoformat()},indent=2))
                        time.sleep(3)
                    raw = page_cache.read_text()
                    plain = html.unescape(re.sub(r"<[^>]+>"," ",raw))
                    match = re.search(r"\[v1\]\s*\w+,\s*(\d{1,2} \w+ \d{4})",plain)
                    title = re.search(r'<meta name="citation_title" content="([^"]+)"',raw)
                    doi = re.search(r'<meta name="citation_doi" content="([^"]+)"',raw)
                    if match:
                        entries[identifier] = {"repository":"arXiv","repository_id":identifier,"source_url":url,
                            "published":datetime.strptime(match[1],"%d %b %Y").date().isoformat(),
                            "title":html.unescape(title[1]) if title else None,"doi":doi[1] if doi else None,
                            "retrieval_route":"abstract_page_submission_history"}
                continue
            cache.write_bytes(response.content)
            cache.with_suffix(".provenance.json").write_text(json.dumps({"retrieved_at":datetime.now(timezone.utc).isoformat(),
                "endpoint":"https://export.arxiv.org/api/query","id_list":batch},indent=2))
            time.sleep(3)
        for entry in ET.fromstring(cache.read_bytes()).findall("atom:entry",ns):
            url = entry.findtext("atom:id",namespaces=ns)
            identifier = re.sub(r"v\d+$","",url.split("/abs/")[-1])
            entries[identifier] = {"repository":"arXiv","repository_id":identifier,"source_url":url,
                "published":entry.findtext("atom:published",namespaces=ns),
                "updated":entry.findtext("atom:updated",namespaces=ns),
                "title":" ".join(entry.findtext("atom:title",default="",namespaces=ns).split()),
                "doi":entry.findtext("arxiv:doi",namespaces=ns),
                "journal_reference":entry.findtext("arxiv:journal_ref",namespaces=ns)}
    result = []
    by_work = {r["id"].split("/")[-1]:r for r in rows}
    for link in links:
        identifier = re.sub(r"v\d+$","",link["arxiv_id"]) if link["arxiv_id"] else None
        entry = entries.get(identifier)
        row = {**link,"metadata":entry,"source_kind":"supplementary_repository_metadata",
               "status":"date_not_collected" if entry is None else "linked_preprint_metadata"}
        if entry:
            doi = (by_work[link["work_id"]]["doi"] or "").removeprefix("https://doi.org/").lower()
            row["doi_matches_parent"] = bool(entry["doi"] and entry["doi"].lower()==doi)
            row["preprint_first_submission_date"] = entry["published"][:10]
            row["availability_status"] = "submission_proxy_not_verified_public_announcement"
            # arXiv documents that the identifier encodes first-announcement
            # month, which can differ from the original submission month.
            stamp = identifier.split("/")[-1][:4]
            yy, mm = int(stamp[:2]), int(stamp[2:])
            year = 1900 + yy if yy >= 91 else 2000 + yy
            row["preprint_first_public_month"] = f"{year:04d}-{mm:02d}"
            row["public_month_source"] = "arXiv identifier assignment policy: https://info.arxiv.org/help/availability.html"
            row["availability_status"] = "first_announcement_month_known_exact_day_unresolved"
        result.append(row)
    (root/"preprint_dates.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=="__main__":main()
