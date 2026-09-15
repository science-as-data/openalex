"""Regression checks for evidence precision and unusable full-text responses."""
import gzip
import tempfile
import unittest
from datetime import date
from pathlib import Path

import fitz

from fulltext import extract
from review_fulltext import compare_date, date_interval


class EvidenceTests(unittest.TestCase):
    def test_partial_date_is_not_exact_day(self):
        lower, upper, precision = date_interval("2020-02")
        self.assertEqual((lower, upper, precision), (date(2020, 2, 1), date(2020, 2, 29), "month"))
        self.assertEqual(compare_date("2020-02-01", lower, upper, "issue"), "compatible_partial")
        self.assertEqual(compare_date("2020-01-01", lower, upper, "issue"), "outside_document_interval")

    def test_range_and_unresolved_version(self):
        lower, upper, precision = date_interval("1999-11/1999-12")
        self.assertEqual((lower, upper, precision), (date(1999, 11, 1), date(1999, 12, 31), "range"))
        self.assertEqual(compare_date("1999-11-01", lower, upper, "preprint_version"), "different_version_or_document_event")
        self.assertEqual(compare_date("1999-11-01", None, None, "none"), "no_publication_date_identified")

    def test_blank_pdf_and_wrapped_placeholder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "test.pdf"
            with fitz.open() as doc:
                doc.new_page()
                doc.save(path)
            self.assertEqual(extract(path, root, "test")["parse_status"], "blank_or_corrupt_pdf")
            with fitz.open() as doc:
                page = doc.new_page()
                page.insert_text((50, 50), "Sorry, we don't have\nthis article in PDF format.")
                path = root / "placeholder.pdf"
                doc.save(path)
            self.assertEqual(extract(path, root, "test")["parse_status"], "publisher_placeholder")

    def test_compressed_xml_body_and_empty_wrapper(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("text", "excerpts"):
                (root / name).mkdir()
            path = root / "test.grobid-xml"
            metadata = "Metadata description only. " * 20
            empty = f"<html><body><tei><teiheader>{metadata}</teiheader><text/></tei></body></html>"
            path.write_bytes(gzip.compress(empty.encode()))
            self.assertEqual(extract(path, root, "test")["parse_status"], "xml_without_article_body")
            body = "This is the actual article body. " * 20
            valid = f"<TEI><text><body><p>{body}</p></body></text></TEI>"
            path.write_bytes(gzip.compress(valid.encode()))
            self.assertEqual(extract(path, root, "test")["parse_status"], "text_extracted")


if __name__ == "__main__":
    unittest.main()
