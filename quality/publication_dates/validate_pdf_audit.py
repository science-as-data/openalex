"""Validate final sample membership, source hashes, date bounds and artifacts."""
import argparse
from collections import Counter
import csv
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path

import fitz


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.work_rows = 0

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a":
            self.links.append(values.get("href", ""))
        if tag == "tr" and "data-decade" in values:
            self.work_rows += 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    root = args.audit
    sample = json.loads((root/"sample.json").read_text())
    results = json.loads((root/"publication_events.json").read_text())
    attempts = json.loads((root/"attempts.json").read_text())
    order = json.loads((root/"random_order_by_decade.json").read_text())
    proof = json.loads((root/"event_audit_manifest.json").read_text())
    excluded = json.loads((root/"content_exclusions.json").read_text())
    assert len(sample) == len(results) == 800
    assert Counter(r["decade"] for r in sample) == Counter({d:100 for d in range(1950,2030,10)})
    assert len({r["id"] for r in sample}) == 800
    assert {r["id"].split("/")[-1] for r in sample}.isdisjoint(excluded)
    assert {r["id"] for r in sample} == {r["id"] for r in attempts if r["result"] == "selected"}
    for decade in range(1950,2030,10):
        group = [r for r in attempts if r["decade"] == decade]
        assert [r["decade_random_rank"] for r in group] == list(range(1,len(group)+1))
        assert [r["id"] for r in group] == order[str(decade)][:len(group)]
        assert group[-1]["result"] == "selected"
        links = list((root/"selected_pdfs"/str(decade)).glob("*.pdf"))
        assert len(links) == 100 and all(link.exists() for link in links)
    by_id = {r["work_id"]:r for r in results}
    errors = 0
    for work in sample:
        identifier = work["id"].split("/")[-1]
        assert work["doi"] and work["language"] == "en" and work["type"] == "article"
        path = Path(work["fulltext_path"])
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        provenance = json.loads(Path(str(path)+".provenance.json").read_text())
        assert digest == provenance["sha256"] == proof["pdf_sha256"][identifier]
        assert provenance["source_url"] == f"https://content.openalex.org/works/{identifier}.pdf"
        evidence = json.loads((root/"page_evidence"/(identifier+".json")).read_text())
        assert digest == evidence["pdf_sha256"] and evidence["schema_version"] == 2
        assert all("\t" not in l["text"] and "\n" not in l["text"] for p in evidence["pages"] for l in p["ocr_lines"])
        errors += len(evidence["errors"])
        with fitz.open(path) as pdf:
            assert len(pdf) == work["pages"] == len(evidence["pages"]) and len(pdf) > 0
        row = by_id[identifier]
        for event in ("online","issue","publication_unspecified"):
            if row[event+"_date"]:
                assert 1 <= row[event+"_pdf_page"] <= work["pages"]
                assert row[event+"_lower"] <= row[event+"_upper"]
                assert row[event+"_status"] == "source_reviewed"
        assert row["preprint_public_availability_date"] == "", "No exact announcement day was verified in this audit"
    for filename,key in (("sample.json","sample_sha256"),("publication_events.csv","comparison_csv_sha256")):
        assert hashlib.sha256((root/filename).read_bytes()).hexdigest() == proof[key]
    assert len(list(csv.DictReader((root/"publication_events.csv").open()))) == 800
    browser = LinkParser()
    browser.feed((root/"evidence_browser.html").read_text())
    assert browser.work_rows == 800
    for link in browser.links:
        if not link.startswith(("https://","http://")):
            assert (root/link.split("#")[0]).exists(), link
    assert len(json.loads((root/"pdf_identity_screen.json").read_text())) == 800
    print(f"Validated 800 PDFs, 100 per decade; random-order prefixes, hashes, date intervals, evidence pages and browser links. OCR page errors recorded: {errors}.")


if __name__ == "__main__":
    main()
