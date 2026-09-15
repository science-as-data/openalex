"""Regression checks for inference-sensitive date handling (no network)."""
import unittest
import json
import tempfile
from pathlib import Path
from datetime import date

from compare import analyze, batches, compare_interval, date_interval, normalize_doi, load_crossref_cache
from pubmed import parse_date
import xml.etree.ElementTree as ET


class DateTests(unittest.TestCase):
    def test_cache_reuse_keeps_negative_lookups_and_newest_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, timestamp, items in (
                ("a", "2026-09-13T21:00:00+00:00", [{"DOI": "10.1/YES"}]),
                ("b", "2026-09-12T21:00:00+00:00", []),
            ):
                (root / (name + ".json")).write_text(json.dumps({
                    "retrieved_at": timestamp, "requested_dois": ["10.1/yes", "10.1/no"],
                    "response": {"message": {"items": items}},
                }))
            records = load_crossref_cache(root, {"10.1/yes", "10.1/no", "10.1/new"})
            self.assertEqual(records["10.1/yes"]["status"], "found")
            self.assertEqual(records["10.1/no"]["status"], "not_found_in_crossref")
            self.assertNotIn("10.1/new", records)
            self.assertEqual(load_crossref_cache(root, {"10.1/no"}).keys(), {"10.1/no"})

    def test_partial_dates_and_leap_years(self):
        self.assertEqual(date_interval([2000, 2]), (date(2000, 2, 1), date(2000, 2, 29), "month"))
        self.assertEqual(date_interval([1900, 2])[1], date(1900, 2, 28))
        self.assertEqual(date_interval([1953])[1], date(1953, 12, 31))
        for parts in ([1900, 2, 29], [2020, 0], [2020, 13], [], [None], [True], ["2020"], [0]):
            self.assertIsNone(date_interval(parts))

    def test_compatibility_is_not_exact_agreement(self):
        self.assertEqual(compare_interval("1953-01-01", date_interval([1953])),
                         ("within_partial_date_interval", -364, 0))
        self.assertEqual(compare_interval("1954-01-01", date_interval([1953])),
                         ("later_than_interval", 1, 365))
        self.assertEqual(compare_interval("1952-12-31", date_interval([1953])),
                         ("earlier_than_interval", -365, -1))
        self.assertEqual(compare_interval("1953-04-25", date_interval([1953, 4, 25])),
                         ("exact_day_agreement", 0, 0))
        self.assertEqual(compare_interval(None, date_interval([1953]))[0], "openalex_date_missing")

    def test_late_digitization_does_not_replace_print(self):
        row = {"id": "W1", "doi": "https://doi.org/10.1/test", "publication_date": "1953-04-25",
               "publication_year": 1953, "title": "A test", "decade": 1950, "sample_rank": 1}
        record = {"published-online": {"date-parts": [[2006, 1, 1]]},
                  "published-print": {"date-parts": [[1953, 4, 25]]}, "title": ["A test"]}
        rows, evidence = analyze([row], {"10.1/test": {"status": "found", "record": record}})
        self.assertEqual(rows[0]["comparison_status"], "exact_day_agreement")
        self.assertEqual(len(evidence), 2)
        record["published-print"] = {"date-parts": [[1953]]}
        self.assertEqual(analyze([row], {"10.1/test": {"status": "found", "record": record}})[0][0]
                         ["comparison_status"], "within_partial_date_interval")

    def test_missing_provider_and_missing_doi_stay_in_denominator(self):
        rows, _ = analyze([
            {"id": "W1", "publication_year": 1953, "publication_date": "1953-01-01"},
            {"id": "W2", "doi": "10.1/missing", "publication_year": 1953, "publication_date": None},
        ], {})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["lookup_status"], "no_doi")
        self.assertEqual(rows[1]["lookup_status"], "not_fetched")

    def test_doi_batching_preserves_unusual_identifiers(self):
        self.assertEqual(normalize_doi(" https://DX.DOI.org/10.1/ABC "), "10.1/abc")
        dois = [f"10.1/{i}" for i in range(90)] + ["10.1/has,comma"]
        chunks = list(batches(dois))
        self.assertEqual([d for b in chunks for d in b], dois)
        self.assertTrue(all(len(b) <= 40 for b in chunks))
        self.assertEqual(chunks[-1], ["10.1/has,comma"])

    def test_pubmed_month_names_and_ambiguous_dates(self):
        def parse(xml):
            return parse_date(ET.fromstring("<PubDate>" + xml + "</PubDate>"))[1]
        self.assertEqual(parse("<Year>1953</Year><Month>Apr</Month>"), [1953, 4])
        self.assertEqual(parse("<MedlineDate>1953 Apr-May</MedlineDate>"), [])
        self.assertEqual(parse("<Year>1953</Year><Season>Spring</Season>"), [])
        self.assertEqual(parse("<Year>1953</Year><Day>25</Day>"), [])


if __name__ == "__main__":
    unittest.main()
