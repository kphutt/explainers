"""Tests for scripts/browser_check.py: reading the browser's events, the self-test and main().

These start no browser. The ci job runs the real one, and the script checks itself against broken
pages each time it runs.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import browser_check as b  # noqa: E402

URL = "http://x/page/"


def event(method, **params):
    return {"method": method, "params": params}


def answered(status=200, url=URL, kind="Document"):
    return event("Network.responseReceived", type=kind, response={"url": url, "status": status})


def log(text, level="error", **more):
    return event("Log.entryAdded", entry={"level": level, "text": text, **more})


class ProblemsIn(unittest.TestCase):
    def found(self, *events):
        return b.problems_in([answered(), *events], URL)

    def test_a_page_that_answers_200_and_reports_nothing_passes(self):
        self.assertEqual(self.found(event("Page.loadEventFired"), {"method": "Bare.event"}), [])

    def test_a_page_with_another_status_fails(self):
        self.assertEqual(b.problems_in([answered(404)], URL), ["the page answered 404, expected 200"])

    def test_a_page_that_never_answered_fails(self):
        for other in ([], [answered(url="http://x/other/")], [answered(kind="Script")]):
            self.assertEqual(b.problems_in(other, URL), ["the page answered None, expected 200"])

    def test_a_failed_load_names_its_url_and_the_reason(self):
        sent = event("Network.requestWillBeSent", requestId="1", request={"url": "http://x/a.js"})
        self.assertEqual(self.found(sent, event("Network.loadingFailed", requestId="1", errorText="net::ERR_FAILED")),
                         ["load failed: http://x/a.js (net::ERR_FAILED)"])
        self.assertEqual(self.found(sent, event("Network.loadingFailed", requestId="1", errorText="", blockedReason="csp")),
                         ["load failed: http://x/a.js (csp)"])
        self.assertEqual(self.found(event("Network.loadingFailed", requestId="9", errorText="net::ERR_FAILED")),
                         ["load failed: unknown URL (net::ERR_FAILED)"])

    def test_a_load_the_page_cancelled_is_not_a_problem(self):
        self.assertEqual(self.found(event("Network.loadingFailed", requestId="1", errorText="x", canceled=True)), [])

    def test_a_browser_error_counts_and_a_warning_does_not(self):
        self.assertEqual(self.found(log("Blocked", url="http://x/a.js"), log("Refused"), log("Old feature", level="warning")),
                         ["browser error: Blocked http://x/a.js", "browser error: Refused"])

    def test_console_errors_and_failed_asserts_count_and_other_messages_do_not(self):
        args = [{"value": "bad"}, {"value": 3}, {"description": "Error: x"}, {"type": "undefined"}]
        self.assertEqual(self.found(event("Runtime.consoleAPICalled", type="error", args=args),
                                    event("Runtime.consoleAPICalled", type="assert", args=[{"value": "no"}]),
                                    event("Runtime.consoleAPICalled", type="log", args=[{"value": "hi"}])),
                         ["console error: bad 3 Error: x ", "console error: no"])

    def test_an_exception_gives_its_description_or_else_its_text(self):
        self.assertEqual(self.found(
            event("Runtime.exceptionThrown", exceptionDetails={"text": "Uncaught", "exception": {"description": "TypeError: x"}}),
            event("Runtime.exceptionThrown", exceptionDetails={"text": "Uncaught 5", "exception": {"value": 5}}),
            event("Runtime.exceptionThrown", exceptionDetails={"text": "Uncaught"})),
            ["exception: TypeError: x", "exception: Uncaught 5", "exception: Uncaught"])


class OpenPage(unittest.TestCase):
    def open(self, loaded, during):
        ws = mock.Mock(events=[log("from the page before")])
        ws.call.side_effect = lambda *a, **k: ws.events.append(answered())

        def wait(name, seconds):
            if name == "Page.loadEventFired":
                return loaded
            ws.events.extend(during)
            return False
        ws.wait_for.side_effect = wait
        return b.open_page(ws, URL, 7), ws

    def test_it_forgets_the_page_before_and_reads_what_comes_after_the_load(self):
        problems, ws = self.open(True, [log("late")])
        self.assertEqual(problems, ["browser error: late"])
        ws.call.assert_called_once_with("Page.navigate", url=URL)
        self.assertEqual([c.args[1] for c in ws.wait_for.call_args_list], [b.LOAD_SECONDS, 7])

    def test_a_page_that_never_finishes_loading_fails(self):
        problems, _ = self.open(False, [])
        self.assertEqual(problems, ["did not finish loading in 30 seconds"])

    def test_a_page_that_never_answers_fails(self):
        ws = mock.Mock(events=[])
        ws.call.side_effect = TimeoutError("timed out")
        self.assertEqual(b.open_page(ws, URL, 7), ["did not answer in 30 seconds"])


class Serve(unittest.TestCase):
    def test_it_serves_the_files_with_the_headers_and_404s_the_rest(self):
        with b.serve({"/a.js": (b.JS, "1;")}, {"X-Test": "yes"}) as base:
            with urllib.request.urlopen(base + "/a.js") as r:
                self.assertEqual((r.status, r.read(), r.headers["X-Test"], r.headers["Content-Type"]),
                                 (200, b"1;", "yes", b.JS))
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(base + "/b.js")
            self.assertEqual((caught.exception.code, caught.exception.headers["X-Test"]), (404, "yes"))
            self.assertEqual(caught.exception.read(), b"Not found")
            caught.exception.close()

    def test_it_stops_its_server_afterwards(self):
        threads = threading.active_count()
        with b.serve({}, {}) as base:
            self.assertEqual(threading.active_count(), threads + 1)
        with self.assertRaises(urllib.error.URLError) as caught:
            urllib.request.urlopen(base + "/", timeout=5)
        self.assertIsInstance(caught.exception.reason, ConnectionRefusedError)
        deadline = time.monotonic() + 5
        while threading.active_count() > threads and time.monotonic() < deadline:
            time.sleep(0.01)
        self.assertEqual(threading.active_count(), threads)


class SelfTest(unittest.TestCase):
    def run_with(self, answers):
        """self_test() with open_page() answering each path from answers."""
        with mock.patch.object(b, "open_page", side_effect=lambda ws, url, settle: answers["/" + url.rsplit("/", 1)[1]]) as opened:
            wrong = b.self_test(mock.Mock(), 1)
        self.assertEqual(opened.call_count, len(b.SELF_TEST))
        return wrong

    def good(self):
        return {b.SOUND: [], **{path: ["first", f"has {text} in it"] for path, text in b.BROKEN.items()}}

    def test_it_passes_when_each_broken_page_fails_for_its_own_reason(self):
        self.assertEqual(self.run_with(self.good()), [])

    def test_every_page_but_the_sound_one_is_broken(self):
        self.assertEqual({b.SOUND, *b.BROKEN}, set(b.SELF_TEST))
        self.assertEqual(len(b.BROKEN), 4)

    def test_a_broken_page_that_reports_nothing_or_something_else_is_wrong(self):
        for path, text in b.BROKEN.items():
            for found in ([], ["another problem"]):
                self.assertEqual(self.run_with({**self.good(), path: found}),
                                 [f"self-test page {path} should fail with {text!r}, and reported {found}"])

    def test_a_sound_page_that_fails_is_wrong(self):
        self.assertEqual(self.run_with({**self.good(), b.SOUND: ["oops"]}), ["self-test page /sound should pass: oops"])

    def test_its_pages_are_served_with_the_sites_headers(self):
        seen = {}

        def fetch(ws, url, settle):
            with urllib.request.urlopen(url) as r:
                seen[url] = r.headers["Content-Security-Policy"]
            with urllib.request.urlopen(url.rsplit("/", 1)[0] + "/favicon.ico") as r:
                self.assertEqual(r.status, 200)
            return []
        with mock.patch.object(b, "open_page", side_effect=fetch):
            b.self_test(mock.Mock(), 1)
        self.assertEqual(set(seen.values()), {b.expected_headers()["Content-Security-Policy"]})


    def test_every_script_its_pages_name_is_served_as_a_script(self):
        named = [src for _, body in b.SELF_TEST.values() for src in re.findall(r'<script src="([^"]+)"', body)]
        self.assertEqual(len(named), 3)
        for src in named:
            self.assertEqual(b.SELF_TEST_FILES[src][0], "text/javascript; charset=utf-8")
        self.assertEqual({kind for kind, _ in b.SELF_TEST.values()}, {"text/html; charset=utf-8"})
        self.assertEqual(b.SELF_TEST_FILES["/favicon.ico"], ("image/x-icon", ""))


class CommandLine(unittest.TestCase):
    def test_help_describes_the_script_and_its_options(self):
        ran = subprocess.run([sys.executable, b.__file__, "--help"], capture_output=True, text=True, timeout=60,
                             env={**os.environ, "COLUMNS": "1000", "NO_COLOR": "1"})
        said = " ".join(ran.stdout.split())
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertIn(f"] base {' '.join(b.__doc__.partition(chr(10) * 2)[0].split())} positional arguments:", said)
        self.assertIn("base address of a running copy, such as http://127.0.0.1:8080 options:", said)
        self.assertTrue(said.endswith("--chrome CHROME path to Chrome or Chromium "
                                      "--settle SETTLE seconds to keep listening after a page loads"), said)


class Main(unittest.TestCase):
    def run_main(self, argv, wrong=(), pages=None):
        ws, out = mock.Mock(), io.StringIO()

        @contextlib.contextmanager
        def browser(chrome):
            self.chrome = chrome
            yield ws
        with mock.patch.object(sys, "argv", ["browser_check.py", *argv]), \
                mock.patch.object(b, "find_chrome", side_effect=lambda given: given or "found"), \
                mock.patch.object(b, "browser", browser), mock.patch.object(b, "slugs", return_value=["one", "two"]), \
                mock.patch.object(b, "self_test", return_value=list(wrong)) as self_test, \
                mock.patch.object(b, "open_page", side_effect=lambda ws, url, settle: (pages or {}).get(url, [])) as opened, \
                contextlib.redirect_stdout(out):
            code = b.main()
        self.settles = {self_test.call_args.args[1], *(c.args[2] for c in opened.call_args_list)}
        return code, out.getvalue(), ws, [c.args[1] for c in opened.call_args_list]

    def test_it_opens_the_landing_page_every_explainer_and_the_404_page(self):
        code, out, ws, opened = self.run_main(["http://h:1/"])
        self.assertEqual(code, 0)
        self.assertEqual(opened, ["http://h:1/", "http://h:1/one/", "http://h:1/two/", "http://h:1/404.html"])
        self.assertTrue(out.startswith("Browser check passed against http://h:1: 4 page(s) opened"), out)
        self.assertIn("(/, /one/, /two/, /404.html)", out)
        self.assertIn("4 broken pages", out)
        self.assertEqual((self.chrome, self.settles), ("found", {1}))
        ws.sock.settimeout.assert_called_once_with(b.LOAD_SECONDS)
        self.assertEqual([c.args[0] for c in ws.call.call_args_list],
                         ["Page.enable", "Network.enable", "Log.enable", "Runtime.enable", "Network.setCacheDisabled"])
        self.assertEqual(ws.call.call_args.kwargs, {"cacheDisabled": True})

    def test_only_slashes_are_cut_from_the_end_of_the_address(self):
        _, _, _, opened = self.run_main(["http://hostX/"])
        self.assertEqual(opened[0], "http://hostX/")

    def test_options_are_passed_through(self):
        self.run_main(["http://h:1", "--chrome", "/c", "--settle", "0.5"])
        self.assertEqual((self.chrome, self.settles), ("/c", {0.5}))

    def test_a_problem_on_any_page_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], pages={"http://h:1/two/": ["bad", "worse"]})
        self.assertEqual(code, 1)
        self.assertIn("FAILED against http://h:1 (2 problem(s))", out)
        self.assertIn("  - /two/: bad\n  - /two/: worse\n", out)

    def test_a_failed_self_test_fails_the_run_and_opens_no_page(self):
        code, out, _, opened = self.run_main(["http://h:1"], wrong=["self-test page broke"])
        self.assertEqual((code, opened), (1, []))
        self.assertIn("  - self-test page broke\n", out)


if __name__ == "__main__":
    unittest.main()
