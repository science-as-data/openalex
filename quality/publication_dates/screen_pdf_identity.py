"""Flag PDF identity questions; a heuristic match is not an adjudication."""
import argparse
import html
import json
from pathlib import Path
import re
import unicodedata

from rapidfuzz.fuzz import partial_ratio


def normalize(text):
    plain = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    return re.sub(r"[^\w]+", " ", unicodedata.normalize("NFKC", plain).lower()).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    args = parser.parse_args()
    root = args.audit
    result = []
    for work in json.loads((root/"sample.json").read_text()):
        identifier = work["id"].split("/")[-1]
        evidence = json.loads((root/"page_evidence"/(identifier+".json")).read_text())
        texts = [" ".join(l["text"] for method in ("native_lines","ocr_lines") for l in p[method]) for p in evidence["pages"]]
        title = normalize(work["title"])
        front = " ".join(texts[:4])
        doi = work["doi"].removeprefix("https://doi.org/").lower()
        doi_present = doi in re.sub(r"\s+", "", front).lower()
        score = partial_ratio(title, normalize(front)) if len(title) >= 20 else None
        supported = doi_present or (score is not None and score >= 88)
        result.append({"work_id":identifier,"pdf_sha256":evidence["pdf_sha256"],
                       "status":"heuristic_title_or_doi_support" if supported else "identity_not_established_by_heuristic",
                       "doi_in_first_four_pages":doi_present,"title_score":round(score,1) if score is not None else None,
                       "limitation":"Reference-list DOI matches, translated titles, short titles, and whole issues require source review; this flag does not determine inclusion."})
    (root/"pdf_identity_screen.json").write_text(json.dumps(result,indent=2,ensure_ascii=False))
    print(f"Identity screen saved for {len(result)} works")


if __name__ == "__main__":
    main()
