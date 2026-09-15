"""Extract separately labeled date candidates for subsequent source review.

Candidates are not adjudications. In particular, journal-issue candidates can
include headers for neighboring articles and require identity/context review.
"""
import argparse
import calendar
import csv
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

MONTHS = {name: i for i, name in enumerate(calendar.month_name) if name}
MONTH_LOOKUP = {key.lower(): value for key,value in MONTHS.items()}
MONTH_LOOKUP.update({key[:3].lower(): value for key,value in MONTHS.items()})
MONTH_LOOKUP["sept"] = 9
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
YEAR = r"(?:18|19|20)\d{2}"
PATTERNS = [
    ("iso", re.compile(rf"(?<!\d)({YEAR})[-/](\d{{1,2}})[-/](\d{{1,2}})(?!\d)")),
    ("dmy", re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th)?\s+({MONTH})[,\s]+({YEAR})(?!\d)",re.I)),
    ("mdy", re.compile(rf"\b({MONTH})\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s+({YEAR})(?!\d)",re.I)),
    ("ymd", re.compile(rf"(?<!\d)({YEAR})\s+({MONTH})\s+(\d{{1,2}})(?!\d)",re.I)),
    ("range", re.compile(rf"\b({MONTH})\s*[-–—/]\s*({MONTH})[,\s]+({YEAR})(?!\d)",re.I)),
    ("jp", re.compile(r"(?:(昭和|平成|令和)\s*)?(\d{2,4})\s*年\s*(\d{1,2})\s*月(?:\s*(\d{1,2})\s*日)?")),
    ("my", re.compile(rf"\b({MONTH})[,\s]+({YEAR})(?!\d)",re.I)),
    ("ym", re.compile(rf"(?<!\d)({YEAR})\s+({MONTH})(?!\w)",re.I)),
    ("year", re.compile(rf"(?<!\d)({YEAR})(?!\d)")),
]
ONLINE = re.compile(r"(?:first\s+published\s+online|published\s+online|available\s+online|first\s+online|online\s+publication(?:\s+date)?|published\s+electronically|advance\s+access\s+publication|online\s+published)\s*[:：]?",re.I)
GENERIC = re.compile(rf"\b(?:published(?:\s+date)?|publication\s+date|date\s+of\s+publication)\s*(?:[:：]\s*|(?=(?:\d|{MONTH}\s)))",re.I)
ISSUE = re.compile(r"(?:issue\s+date|print\s+publication(?:\s+date)?|published\s+in\s+print)\s*[:：]?",re.I)
EXCLUDE_ISSUE = re.compile(r"receiv|accept|revis|copyright|©|download|accessed|submitted|\barxiv\b|conference|congress|workshop|symposium|on\s+line|online|protected by|by guest|受理|受付|收到|收稿",re.I)


def month_number(value):
    return MONTH_LOOKUP[value.rstrip(".").lower()]


def find_dates(text):
    text = unicodedata.normalize("NFKC", text)
    occupied, results = [], []
    for kind, pattern in PATTERNS:
        for match in pattern.finditer(text):
            if any(match.start() < end and match.end() > start for start,end in occupied):
                continue
            groups = match.groups()
            if kind == "dmy" and re.search(r"\b(?:number|no\.?|vol(?:ume)?\.?)\s*$",text[:match.start()],re.I):
                continue
            if kind == "year" and re.search(r"\d{4}\s*[-–—]\s*\d{4}",text[max(0,match.start()-6):match.end()+6]):
                continue
            try:
                if kind == "iso":
                    value = date(*map(int,groups)).isoformat()
                elif kind == "dmy":
                    value = date(int(groups[2]),month_number(groups[1]),int(groups[0])).isoformat()
                elif kind == "mdy":
                    value = date(int(groups[2]),month_number(groups[0]),int(groups[1])).isoformat()
                elif kind == "ymd":
                    value = date(int(groups[0]),month_number(groups[1]),int(groups[2])).isoformat()
                elif kind == "range":
                    year = int(groups[2]); first,last = month_number(groups[0]),month_number(groups[1])
                    if first > last:
                        continue
                    value = f"{year:04d}-{first:02d}/{year:04d}-{last:02d}"
                elif kind == "jp":
                    era, year, month, day = groups
                    year = int(year) + {None:0,"昭和":1925,"平成":1988,"令和":2018}[era]
                    if year < 1800 or year > 2027:
                        continue
                    value = f"{year:04d}-{int(month):02d}"
                    date(year,int(month),1)
                    if day:
                        value = date(year,int(month),int(day)).isoformat()
                elif kind == "my":
                    value = f"{int(groups[1]):04d}-{month_number(groups[0]):02d}"
                elif kind == "ym":
                    value = f"{int(groups[0]):04d}-{month_number(groups[1]):02d}"
                else:
                    value = groups[0]
                if int(value[:4]) > 2027:
                    continue
                occupied.append(match.span())
                results.append({"date": value, "raw_date": match.group(), "span": list(match.span())})
            except (ValueError, KeyError):
                occupied.append(match.span())
                continue
    return sorted(results, key=lambda x:x["span"][0])


def candidates(row, evidence):
    found = []
    for page in evidence["pages"]:
        for method in ("native", "ocr"):
            lines = page[method+"_lines"]
            for index,line in enumerate(lines):
                text = unicodedata.normalize("NFKC", line["text"])
                for event, pattern in (("online",ONLINE),("publication_unspecified",GENERIC),("issue",ISSUE)):
                    for label in pattern.finditer(text):
                        if event == "publication_unspecified" and ONLINE.search(text[:label.end()]):
                            continue
                        following = text[label.end():]
                        quote = text
                        if len(following.strip()) < 5 and index+1 < len(lines):
                            following += " " + lines[index+1]["text"]
                            quote += " " + lines[index+1]["text"]
                        following = re.split(r"\b(?:by|received|accepted|revised|copyright|doi|http)\b|[;©]",following,flags=re.I)[0][:80]
                        dates = find_dates(following)
                        if dates and dates[0]["span"][0] <= 15:
                            found.append({"event":event,**dates[0],"page":page["page"],"method":method,
                                          "evidence":quote[:360],"bbox":line["bbox"],"rule":"explicit_label"})
                boundary = line["bbox"][1] < page["height"]*0.14 or line["bbox"][3] > page["height"]*0.89
                if boundary and not EXCLUDE_ISSUE.search(text):
                    cleaned = re.sub(r"https?://\S+|(?:doi\s*[:=]?\s*)?10\.\d{4,9}/\S+", "", text, flags=re.I)
                    dates = find_dates(cleaned)
                    for candidate in dates:
                        # Year-only headers must look bibliographic; prose/title
                        # year mentions remain in raw evidence for manual review.
                        if len(candidate["date"]) == 4 and not (re.search(r"\bvol\b|\bno\b|\bissue\b|\bjournal\b|\bj\b|\bpp\b|巻|誌|\(\s*\d{4}\s*\)|\d+\s*[,;:]",cleaned,re.I) or cleaned.strip()==candidate["date"]):
                            continue
                        found.append({"event":"issue",**candidate,"page":page["page"],"method":method,
                                      "evidence":text[:260],"bbox":line["bbox"],"rule":"header_footer_candidate"})
    unique = {}
    for item in found:
        key = item["event"],item["date"],item["page"],item["method"],item["evidence"]
        unique[key] = item
    return list(unique.values())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit",type=Path)
    args=parser.parse_args()
    (args.audit/"date_candidates").mkdir(exist_ok=True)
    rows=json.loads((args.audit/"sample.json").read_text())
    ready=0
    for row in rows:
        identifier=row["id"].split("/")[-1]
        path=args.audit/"page_evidence"/(identifier+".json")
        if not path.exists():continue
        evidence=json.loads(path.read_text())
        if evidence.get("schema_version") != 2:
            continue
        result={"work_id":identifier,"pdf_sha256":evidence["pdf_sha256"],"candidates":candidates(row,evidence)}
        (args.audit/"date_candidates"/(identifier+".json")).write_text(json.dumps(result,ensure_ascii=False,indent=2))
        ready+=1
    print(f"Date candidates saved for {ready}/{len(rows)} works")


if __name__=="__main__":main()
