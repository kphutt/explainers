#!/usr/bin/env python3
"""Unit tests for page_share.py. Run: python -m unittest discover -s scripts -p "test_*.py" """

from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import page_share as p  # noqa: E402

PAGE = ("a1 feat: a page", ["pages/one/index.html"])
TOOL = ("b2 test: a check", ["scripts/check.py"])


class Counted(unittest.TestCase):
    def one(self, *files, title="a1 feat: x"):
        return p.counted([(title, list(files))])

    def test_a_served_file_under_pages_counts_and_nothing_else_does(self):
        for files, page in [(["pages/one/app.js"], True), (["scripts/a.py", "pages/index.css"], True), ([], False),
                            (["pages/one/README.md", "pages/indexnow.txt"], False), (["docs/pages/a.html"], False)]:
            self.assertEqual(self.one(*files), [("a1 feat: x", page)], files)

    def test_a_backlog_sync_is_left_out_and_does_not_use_up_a_place(self):
        found = [("c3 chore(backlog): sync", ["pages/one/index.html"])] * 5 + [PAGE] * 30
        self.assertEqual(p.counted(found), [(PAGE[0], True)] * 20)

    def test_a_title_that_only_mentions_the_backlog_counts(self):
        self.assertEqual(len(self.one(title="a1 fix: read chore(backlog) titles")), 1)

    def test_it_takes_the_newest(self):
        self.assertEqual(p.counted([TOOL] * 20 + [PAGE]), [(TOOL[0], False)] * 20)


class Merges(unittest.TestCase):
    def test_it_reads_titles_and_files_newest_first_up_to_the_commit(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(p, "REPO", Path(d)):
            def git(*args):
                return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=d, check=True, capture_output=True, encoding="utf-8").stdout.strip()
            git("init", "-q", "-b", "main")
            for name, title in [("one.txt", "first – é"), ("two.txt", "second"), ("pagé.txt", "third"), ("four.txt", "fourth")]:
                Path(d, name).write_text("x", encoding="utf-8")
                git("add", name)
                git("commit", "-q", "-m", title, "-m", "body: not-a-file.txt")
            self.assertEqual([(t.split(" ", 1)[1], f) for t, f in p.merges("HEAD~1")][:2],
                             [("third", ["pagé.txt"]), ("second", ["two.txt"])])
            with self.assertRaises(subprocess.CalledProcessError):
                p.merges("no-such-commit")


class Main(unittest.TestCase):
    def run_main(self, found, *argv, shallow="false\n"):
        out = io.StringIO()
        with mock.patch.object(p, "merges", return_value=found) as self.asked, \
                mock.patch.object(p, "git", return_value=shallow) as self.git, contextlib.redirect_stdout(out), \
                mock.patch.object(sys, "argv", ["page_share.py", *argv]):
            return p.main(), out.getvalue()

    def test_the_mark_passes_and_one_under_it_fails(self):
        code, out = self.run_main([PAGE] * 8 + [TOOL] * 12)
        self.assertEqual((code, out.splitlines()[-1]), (0, "8 of the last 20 changes touched a page; the mark is 8."))
        self.assertEqual((out.splitlines()[0], out.splitlines()[-2]), ("page  a1 feat: a page", "      b2 test: a check"))
        code, out = self.run_main([PAGE] * 7 + [TOOL] * 13)
        self.assertEqual(code, 1)
        self.assertEqual(out.splitlines()[-1], "7 of the last 20 changes touched a page; the mark is 8. Put page work first. "
                         "A row that only adds a test or a check waits, unless something broke live.")

    def test_too_little_history_fails_even_when_it_is_all_pages(self):
        code, out = self.run_main([PAGE] * 19)
        self.assertEqual((code, out), (1, "Only 19 changes to count, and the number needs 20.\n"))

    def test_a_shallow_clone_fails_whatever_it_counts(self):
        self.assertEqual(self.run_main([PAGE] * 20, shallow="true\n"),
                         (1, "This clone is shallow, and git lists its oldest commit as adding every file. "
                             "Run: git fetch --unshallow\n"))
        self.git.assert_called_once_with("rev-parse", "--is-shallow-repository")

    def test_it_counts_from_origin_main_unless_told(self):
        self.run_main([PAGE] * 20)
        self.asked.assert_called_once_with("origin/main")
        self.run_main([PAGE] * 20, "--at", "abc")
        self.asked.assert_called_once_with("abc")

    def test_help_shows_how_to_run_it_as_written(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(SystemExit), mock.patch.object(sys, "argv", ["x", "-h"]):
            p.main()
        self.assertIn("\n    python scripts/page_share.py --at REV   # as it stood at an older commit\n", out.getvalue())
        self.assertTrue(" ".join(out.getvalue().split()).endswith(" --at REV count back from this commit"), out.getvalue())

    def test_the_file_runs_as_a_script(self):
        said = subprocess.run([sys.executable, p.__file__, "--help"], capture_output=True, encoding="utf-8")
        self.assertEqual((said.returncode, said.stdout[:6]), (0, "usage:"))


if __name__ == "__main__":
    unittest.main()
