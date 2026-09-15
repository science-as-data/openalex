"""Regressions for publication events, precision and common OCR/date traps."""
import unittest

from date_candidates import find_dates, candidates
from compare_pdf_events import choose, compare, credible_issue


class PublicationEventTests(unittest.TestCase):
    def test_issue_number_not_day(self):
        values = [x["date"] for x in find_dates("Volume 18, Number 3 July 1984")]
        self.assertEqual(values, ["1984-07"])
        self.assertNotIn("1995-09-03", [x["date"] for x in find_dates("Number 3 September 1995")])

    def test_pages_are_not_years(self):
        self.assertEqual([x["date"] for x in find_dates("Phys. 31 (1998) 1887–1895")], ["1998"])

    def test_invalid_date_does_not_become_year_evidence(self):
        self.assertEqual(find_dates("2023-02-30"), [])
        self.assertEqual(find_dates("2043"), [])

    def test_partial_and_japanese_dates(self):
        self.assertEqual(find_dates("昭和32年11月")[0]["date"], "1957-11")
        self.assertEqual(find_dates("November–December 1999")[0]["date"], "1999-11/1999-12")

    def test_conflict_is_not_resolved_by_agreement_with_openalex(self):
        make = lambda value: {"date":value,"page":1,"method":"native"}
        selected,status = choose([make("1970"),make("1971")])
        self.assertIsNone(selected)
        self.assertEqual(status,"conflicting_evidence")
        selected,status = choose([make("2020"),make("2020-02")])
        self.assertEqual(selected["date"],"2020-02")
        self.assertEqual(compare("2020-02-01",selected),"compatible_partial")
        self.assertEqual(compare("2020-01-01",selected),"earlier_than_evidence")

    def test_explicit_events_stay_separate_and_quote_continuation(self):
        lines = [{"text":text,"bbox":[10,200+i*15,300,210+i*15]} for i,text in enumerate([
            "Accepted: 1 February 2020", "Published online:", "15 February 2020", "Published: 20 February 2020"])]
        evidence = {"pages":[{"page":1,"height":800,"native_lines":lines,"ocr_lines":[]}]}
        result = candidates({},evidence)
        self.assertEqual({(x["event"],x["date"]) for x in result},
                         {("online","2020-02-15"),("publication_unspecified","2020-02-20")})
        self.assertIn("15 February 2020",next(x["evidence"] for x in result if x["event"]=="online"))

    def test_guest_stamp_not_issue(self):
        c = {"date":"2023-07-16","page":1,"rule":"header_footer_candidate",
             "bbox":[10,10,200,20],"evidence":"on July 16, 2023 by guest. Protected by"}
        self.assertFalse(credible_issue(c,[c],{"pages":[{"height":800}]}))


if __name__ == "__main__":
    unittest.main()
