import sys
import unittest
from pathlib import Path
from unittest.mock import patch

FIXTURES = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(FIXTURES.parents[1] / "scripts"))

from build_site import build_ics
from check_links import check
from fetch_sheet import CONFIG, download
from parse import header_index, normalize, parse_all, parse_date, parse_tab, read_rows, website


class HubTests(unittest.TestCase):
    def test_real_exports(self):
        tabs, issues, disclaimer, updated = parse_all(FIXTURES)
        self.assertEqual([len(t["items"]) for t in tabs.values()], [13, 26, 17, 15, 22, 28])
        self.assertEqual(updated, "Aug 2026")
        self.assertIn("3-6 months", disclaimer)
        self.assertEqual(tabs["organizations"]["items"][0]["group"], "Umbrella Organisations")
        self.assertEqual(tabs["organizations"]["items"][0]["url"], "https://ipconsortium.org")
        self.assertEqual(tabs["courses"]["items"][0]["fields"]["us"], "Yes")
        self.assertEqual(tabs["awards"]["items"][0]["name"], "Gold Medal Award")
        self.assertTrue(any(row == 6 and "TBD" in problem for _, row, _, problem, _ in issues))
        self.assertTrue(any(row == 21 and "Link is empty" in problem for _, row, _, problem, _ in issues))
        self.assertFalse(any("column" in problem.lower() for _, _, _, problem, _ in issues))

    def test_moved_header_with_missing_and_new_columns(self):
        tab = CONFIG["tabs"]["conferences"]
        rows = [[], *read_rows(FIXTURES, "conferences")]
        self.assertEqual(header_index(rows, tab["columns"]), 4)
        self.assertEqual(normalize(" US   Based ? "), "us based")
        rows[4][2] = "Address"
        rows[5][3] = "April 5, 2027"
        rows[6] = rows[5].copy()
        rows[7][0] = ""
        issues = []
        items = parse_tab(tab, rows, issues, {}, {})
        self.assertNotIn("location", items[0]["fields"])
        for row, fragment in [(5, "Expected column"), (5, "Column not used"), (6, "Deadline after"),
                              (7, "Duplicate"), (8, "Empty name")]:
            self.assertTrue(any(x[1] == row and fragment in x[3] for x in issues), fragment)

    def test_ranges_and_times(self):
        cases = [
            ("January 28 – 30, 2027", "2027-01-28", "2027-01-30"),
            ("March 17–20, 2027", "2027-03-17", "2027-03-20"),
            ("May 1-5, 2027", "2027-05-01", "2027-05-05"),
            ("Apr 30–May 2, 2027", "2027-04-30", "2027-05-02"),
            ("Sept. 9, 2026", "2026-09-09", "2026-09-09"),
        ]
        for value, start, end in cases:
            self.assertEqual(parse_date(value), {"start": start, "end": end, "time": ""})
        for value in ["", "TBD", "March 31–1, 2027", "February 29, 2027", "TBD for 2027"]:
            self.assertIsNone(parse_date(value))
        self.assertEqual(parse_date(" June 30, 2026 11:59 p.m. ET   ")["time"], "11:59 p.m. ET")
        self.assertEqual(parse_date("September 10, 2026, at 5:00 p.m. ET")["time"], "5:00 p.m. ET")

    def test_ics(self):
        tabs, *_ = parse_all(FIXTURES)
        content = build_ics(tabs["conferences"]["items"])
        self.assertEqual(content.count("BEGIN:VEVENT"), 14)
        self.assertIn("DTEND;VALUE=DATE:20270131", content)
        self.assertIn("11:59 p.m. ET", content)
        self.assertTrue(all(len(line.encode()) <= 75 for line in content.splitlines()))

    def test_links(self):
        self.assertFalse(website("javascript:alert(1)"))
        self.assertFalse(website("https://example.com or https://example.org"))
        with patch("check_links.request", side_effect=[405, 200]):
            self.assertIsNone(check("https://example.org"))
        for status in (403, 429):
            with patch("check_links.request", return_value=status):
                self.assertIn("Couldn’t check", check("https://example.org"))

    def test_reject_login_page(self):
        with patch("requests.Session.get") as get:
            get.return_value.headers = {"Content-Type": "text/html"}
            with self.assertRaisesRegex(RuntimeError, "Expected a public CSV"):
                download(("intro", CONFIG["intro"]))
