"""The super-element page's wall uses only the thesis's own numbers.

pages/super-element/wall.js reads every figure it shows from the table on the page. These are the
same figures, typed from the thesis (Table 5.6, printed page 181), so a slip in the page fails here.
scripts/browser_check.py presses each panel and looks for the words in its ANSWERS, which must follow
from the same figures.
"""
from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import browser_check  # noqa: E402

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

    def test_the_words_the_browser_check_looks_for_follow_from_the_thesis(self):
        def more(ratio, word):
            percent = round(float(ratio) * 100) - 100
            return f"{percent}% {word}" if percent else f"no {word}"
        lines = [f"{where} panel out, floors {floor} to {int(floor) + 1}. The top moves {more(top, 'farther')}, "
                 f"and each sway takes {more(time, 'longer')}."
                 for floor, (*middle, time3, top3) in TABLE_5_6.items()
                 for where, time, top in (("Middle", *middle), ("Outside", time3, top3))]
        self.assertEqual(browser_check.ANSWERS["/super-element/"][1], lines)


class WallFirst(unittest.TestCase):
    def test_the_wall_comes_before_the_reading(self):
        page = PAGE.read_text(encoding="utf-8")
        places = [page.index(part) for part in ('<h2 id="try-h">Take out a panel</h2>', 'id="wall-stage"',
                                                'id="wall-numbers"', "<h2>Walls made of panels</h2>")]
        self.assertEqual(places, sorted(places))

    def test_the_landing_card_says_you_can_pull_out_a_panel(self):
        landing = (PAGE.parent.parent / "index.html").read_text(encoding="utf-8")
        self.assertIn("Pull a panel out of a 12-storey concrete wall", landing)


if __name__ == "__main__":
    unittest.main()
