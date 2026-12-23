"""The super-element page's wall uses only the thesis's own numbers.

pages/super-element/wall.js reads every figure it shows from the table on the page. These are the
same figures, typed from the thesis (Table 5.6, printed page 181), so a slip in the page fails here.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "pages" / "super-element" / "index.html"

WHOLE_WALL = ("0.580", "0.213")  # seconds for one sway; feet the top moves
# Lower floor of the gap: middle panel's time and top movement, then the outside panel's, each
# divided by the whole wall's.
TABLE_5_6 = {
    "10": ["1.00", "1.00", "1.00", "1.02"],
    "6": ["1.01", "1.02", "1.11", "1.17"],
    "2": ["1.02", "1.03", "1.47", "1.58"],
}


class WallNumbers(unittest.TestCase):
    def setUp(self):
        found = re.search(r'<table id="wall-numbers".*?</table>', PAGE.read_text(encoding="utf-8"), re.S)
        self.assertIsNotNone(found, "the page has no wall-numbers table")
        self.table = found.group()

    def test_the_whole_wall_matches_the_thesis(self):
        self.assertIn('data-time="{}" data-top="{}"'.format(*WHOLE_WALL), self.table)
        self.assertIn("{} seconds for one sway, and its top moves {} feet".format(*WHOLE_WALL), self.table)

    def test_every_missing_panel_matches_the_thesis(self):
        rows = re.findall(r'<tr data-floor="(\d+)"><th scope="row">(\d+) to (\d+)</th>(.*?)</tr>', self.table)
        self.assertEqual({floor: re.findall(r"<td>(.*?)</td>", cells) for floor, _, _, cells in rows}, TABLE_5_6)
        self.assertEqual([(low, int(high)) for _, low, high, _ in rows],
                         [(floor, int(floor) + 1) for floor, *_ in rows])

    def test_the_columns_are_in_the_order_the_script_reads(self):
        self.assertLess(self.table.index("Middle panel"), self.table.index("Outside panel"))
        self.assertEqual(re.findall(r'<th scope="col">(.*?)</th>', self.table), ["Time for one sway", "Top moves"] * 2)


if __name__ == "__main__":
    unittest.main()
