"""Cache geometric PDF text and OCR for publication-date evidence review.

OCR the first three and last two pages, plus pages with date-history labels.
Native text is retained for every page. Neither representation edits the PDF.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import time

import fitz

HISTORY = re.compile(r"(?:received|accepted)[^\n]{0,35}(?:19|20)\d{2}|(?:published|available|first)\s+online|(?:publication|article)\s+(?:date|history)|published\s*:", re.I)


def process_work(arguments):
    row, root_string, ocr_root_string = arguments
    root, ocr_root = Path(root_string), Path(ocr_root_string)
    identifier = row["id"].rsplit("/", 1)[-1]
    output = root / "page_evidence" / (identifier + ".json")
    path = Path(row["fulltext_path"])
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if output.exists():
        existing = json.loads(output.read_text())
        malformed = any("\t" in line["text"] or "\n" in line["text"] for p in existing["pages"] for line in p["ocr_lines"])
        if existing["pdf_sha256"] == digest and not malformed and existing.get("schema_version") == 2:
            return identifier, "cached"
    fitz.TOOLS.mupdf_display_errors(False)
    fitz.TOOLS.mupdf_display_warnings(False)
    env = dict(os.environ, OMP_THREAD_LIMIT="1",
               LD_LIBRARY_PATH=str(ocr_root / "usr/lib/x86_64-linux-gnu"))
    pages, errors = [], []
    with fitz.open(path) as doc:
        for number, page in enumerate(doc, 1):
            lines = []
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"])
                    if text.strip():
                        lines.append({"text": text, "bbox": list(line["bbox"]), "method": "native"})
            lines.sort(key=lambda x: (round(x["bbox"][1]/4), x["bbox"][0]))
            native = "\n".join(line["text"] for line in lines)
            # Search the entire document for histories; OCR front/back matter
            # irrespective of whether native extraction appears successful.
            use_ocr = number <= 3 or number > len(doc)-2 or bool(HISTORY.search(native))
            ocr_lines = []
            if use_ocr:
                pix = page.get_pixmap(matrix=fitz.Matrix(2.5, 2.5), colorspace=fitz.csGRAY)
                japanese = row["decade"] < 2000 or len(re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", native)) > 20
                language = "eng+jpn" if japanese else "eng"
                command = [str(ocr_root / "usr/bin/tesseract"), "stdin", "stdout", "--tessdata-dir",
                           str(ocr_root / "usr/share/tesseract-ocr/4.00/tessdata"),
                           "-l", language, "--psm", "3", "tsv"]
                try:
                    completed = subprocess.run(command, input=pix.tobytes("png"), capture_output=True, env=env, timeout=60)
                    if completed.returncode:
                        errors.append({"page": number, "error": "ocr_nonzero_exit"})
                    else:
                        groups = {}
                        for word in csv.DictReader(io.StringIO(completed.stdout.decode(errors="replace")), delimiter="\t", quoting=csv.QUOTE_NONE):
                            if word["level"] != "5" or not (word.get("text") or "").strip():
                                continue
                            key = (word["block_num"], word["par_num"], word["line_num"])
                            groups.setdefault(key, []).append(word)
                        for words in groups.values():
                            x0 = min(int(w["left"]) for w in words)/2.5
                            y0 = min(int(w["top"]) for w in words)/2.5
                            x1 = max(int(w["left"])+int(w["width"]) for w in words)/2.5
                            y1 = max(int(w["top"])+int(w["height"]) for w in words)/2.5
                            ocr_lines.append({"text": " ".join(w["text"] for w in words), "bbox": [x0,y0,x1,y1],
                                              "method": "ocr", "mean_confidence": sum(float(w["conf"]) for w in words)/len(words)})
                except subprocess.TimeoutExpired:
                    errors.append({"page": number, "error": "ocr_timeout"})
            pages.append({"page": number, "width": page.rect.width, "height": page.rect.height,
                          "native_lines": lines, "ocr_lines": ocr_lines, "ocr_attempted": use_ocr})
    result = {"schema_version": 2, "work_id": identifier, "pdf_sha256": digest, "pages": pages, "errors": errors,
              "ocr_engine": "Tesseract 4.1.1, 180 dpi, psm3, eng or eng+jpn",
              "policy": "Native all pages; OCR first3,last2,and pages matching history labels", "history_pattern": HISTORY.pattern}
    temporary = output.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, ensure_ascii=False))
    temporary.replace(output)
    return identifier, "processed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit", type=Path)
    parser.add_argument("--ocr-root", type=Path, default=Path("/tmp/openalex-ocr"))
    parser.add_argument("--watch", action="store_true")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    (args.audit / "page_evidence").mkdir(exist_ok=True)
    seen = set()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        while True:
            rows = json.loads((args.audit / "sample.json").read_text())
            jobs = [pool.submit(process_work, (r,str(args.audit),str(args.ocr_root))) for r in rows if r["id"] not in seen]
            for future in as_completed(jobs):
                identifier, status = future.result()
                seen.add("https://openalex.org/" + identifier)
                if len(seen) % 20 == 0:
                    print(f"Page evidence cached for {len(seen)} works", flush=True)
            manifest = json.loads((args.audit / "manifest.json").read_text())
            if not args.watch or (manifest.get("completed_at") and len(seen) >= len(json.loads((args.audit / "sample.json").read_text()))):
                break
            time.sleep(3)
    print(f"Finished: {len(seen)} works", flush=True)


if __name__ == "__main__":
    main()
