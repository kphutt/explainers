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


def page(value, **more):
    """A browser whose page answers every script with value."""
    return mock.Mock(events=[answered()], **{"call.return_value": {"result": {"value": value}, **more}})


class RunInPage(unittest.TestCase):
    def test_it_calls_the_function_with_its_arguments_and_waits_for_the_value(self):
        ws = page("said")
        self.assertEqual(b.run_in_page(ws, "(f)", ['a"b'], 3), "said")
        ws.call.assert_called_once_with("Runtime.evaluate", expression='(f)(["a\\"b"], 3)', awaitPromise=True, returnByValue=True)

    def test_a_script_that_throws_stops_the_check(self):
        with self.assertRaises(RuntimeError) as caught:
            b.run_in_page(page(None, exceptionDetails="boom"), "(f)")
        self.assertEqual(str(caught.exception), "the check's own script failed in the page: boom")


class PressControls(unittest.TestCase):
    CONTROLS = [("one", ["#a"], "#b"), ("two", [], "#c")]

    def press(self, loads=(), answers=None, during=(), controls=CONTROLS):
        """press_controls() with each load's problems, and the page's answer to each script."""
        loads, self.ran, ws = iter(loads), [], mock.Mock(events=[answered()])

        def run(ws, function, *args):
            self.ran.append((function, *args))
            ws.events.extend(during)
            return (answers or {}).get(args[1] if function == b.PRESS else b.UNCOVERED, [] if function == b.UNCOVERED else "")
        with mock.patch.object(b, "open_page", side_effect=lambda *a: next(loads, [])) as self.opened, \
                mock.patch.object(b, "run_in_page", side_effect=run):
            return b.press_controls(ws, URL, list(controls))

    def test_each_control_is_pressed_on_a_fresh_page_and_all_are_counted_each_time(self):
        self.assertEqual(self.press(), [])
        self.assertEqual([c.args[1:] for c in self.opened.call_args_list], [(URL, 0)] * 3)
        count = (b.UNCOVERED, ["#b", "#c"])
        self.assertEqual(self.ran, [(b.PRESS, ["#a"], "#b", 100, 3000, 500), count,
                                    (b.PRESS, [], "#c", 100, 3000, 500), count, count])

    def test_a_press_that_shows_nothing_names_its_control(self):
        self.assertEqual(self.press(answers={"#c": "nothing"}), ["two: nothing"])

    def test_an_error_after_the_press_counts_too(self):
        self.assertEqual(self.press(answers={"#b": "nothing"}, during=[log("bad")], controls=self.CONTROLS[:1]),
                         ["one: nothing", "one: browser error: bad"])

    def test_a_page_that_does_not_open_is_not_pressed(self):
        self.assertEqual(self.press(loads=[["shut"]]), ["one: shut"])
        self.assertEqual([r[0] for r in self.ran], [b.PRESS, b.UNCOVERED, b.UNCOVERED])

    def test_a_control_with_no_line_fails_once_however_often_it_is_seen(self):
        self.assertEqual(self.press(answers={b.UNCOVERED: ["<button> New"]}), ["no line of CONTROLS covers <button> New"])

    def test_a_control_with_no_line_that_only_a_press_shows_fails(self):
        seen = iter([["<button> Late"], ["<button> Later"], []])
        with mock.patch.object(b, "open_page", return_value=[]), \
                mock.patch.object(b, "run_in_page", side_effect=lambda ws, f, *a: "" if f == b.PRESS else next(seen)):
            found = b.press_controls(mock.Mock(events=[answered()]), URL, self.CONTROLS)
        self.assertEqual(found, ["no line of CONTROLS covers <button> Late", "no line of CONTROLS covers <button> Later"])

    def test_the_last_load_counts_too(self):
        self.assertEqual(self.press(loads=[["shut"]], controls=[]), ["shut"])

    def test_the_lines_name_pages_that_exist_and_each_control_once(self):
        for path, controls in b.CONTROLS.items():
            self.assertIn(path.strip("/"), b.slugs())
            for column in (0, 2):
                self.assertEqual(len({c[column] for c in controls}), len(controls))


class CheckAnswers(unittest.TestCase):
    def check(self, loaded=(), wrong=(), events=()):
        ws = mock.Mock(events=[answered(), *events])
        with mock.patch.object(b, "open_page", return_value=list(loaded)) as self.opened, \
                mock.patch.object(b, "run_in_page", return_value=list(wrong)) as self.ran:
            return b.check_answers(ws, URL, "#a", ["one"])

    def test_it_presses_on_a_fresh_page_and_passes_when_every_answer_came_up(self):
        self.assertEqual(self.check(), [])
        self.assertEqual(self.opened.call_args.args[1:], (URL, 0))
        self.assertEqual(self.ran.call_args.args[1:], (b.ANSWER, "#a", ["one"]))

    def test_a_wrong_answer_and_an_error_after_a_press_both_count(self):
        self.assertEqual(self.check(wrong=["no"], events=[log("bad")]), ["no", "browser error: bad"])

    def test_a_page_that_does_not_open_is_not_pressed(self):
        self.assertEqual(self.check(loaded=["shut"]), ["shut"])
        self.ran.assert_not_called()


class Answers(unittest.TestCase):
    def test_the_power_page_says_1_trip_for_the_battery_and_counts_the_rest(self):
        # The button for Battery, then one for each length.
        self.assertEqual(b.ANSWERS["/backup-power/"], (".sbrow .g2 .sbchip:nth-child(3), .sbrow .g4 .sbchip", [
            "1 week, at home: 1 trip outside", "Compared with the standby: 1 more trip outside, ",
            "Compared with the standby: 1 fewer trip, ", "Compared with the standby: 5 fewer trips, ",
            "Battery (13.6 days dark, 1 trip)"]))


class LookOnPhone(unittest.TestCase):
    PARTS = [("one", "#a", 5)]

    def look(self, loads=(), seen=()):
        """look_on_phone() with the page's load problems and what its script sees, and the order of the calls."""
        ws, calls = mock.Mock(), []
        ws.call.side_effect = lambda method, **params: calls.append((method, params))
        with mock.patch.object(b, "open_page", side_effect=lambda *a: calls.append(("open", a[1:])) or list(loads)), \
                mock.patch.object(b, "run_in_page", side_effect=lambda ws, *a: calls.append(("look", a)) or list(seen)):
            return b.look_on_phone(ws, URL, self.PARTS, 2), calls

    def test_it_opens_the_page_at_the_phones_size_looks_and_puts_the_size_back(self):
        found, calls = self.look(seen=["one is low"])
        self.assertEqual(found, ["one is low"])
        self.assertEqual(calls, [
            ("Emulation.setDeviceMetricsOverride", {"width": 375, "height": 667, "deviceScaleFactor": 2, "mobile": True}),
            ("open", (URL, 2)), ("look", (b.LOOK, self.PARTS)), ("Emulation.clearDeviceMetricsOverride", {})])

    def test_a_page_that_does_not_open_is_not_looked_at(self):
        found, calls = self.look(loads=["bad"], seen=["one is low"])
        self.assertEqual((found, [name for name, _ in calls][1:]), (["bad"], ["open", "Emulation.clearDeviceMetricsOverride"]))

    def test_the_lines_name_pages_that_exist_and_parts_with_a_height(self):
        for path, parts in b.FIRST_SCREEN.items():
            self.assertIn(path.strip("/"), b.slugs())
            self.assertTrue(parts)
            self.assertTrue(all(least > 0 for _, _, least in parts))

    def test_the_power_page_must_show_its_clock_play_button_and_first_home(self):
        # 44 px is the button's own size on a phone. Dropping a part, or its least height, is a decision.
        self.assertEqual(b.FIRST_SCREEN["/backup-power/"], [
            ("the clock", '[data-t="clock"]', 20), ("the play button", '[data-on-click="togglePlay"]', 44),
            ("the first home", '[role="list"] > [role="listitem"]', 150)])


class CheckEnding(unittest.TestCase):
    def check(self, loaded=(), wrong=(), events=()):
        ws, calls = mock.Mock(events=[answered(), *events]), []
        ws.call.side_effect = lambda method, **params: calls.append((method, params))
        with mock.patch.object(b, "open_page", side_effect=lambda *a: calls.append(("open", a[1:])) or list(loaded)), \
                mock.patch.object(b, "run_in_page", side_effect=lambda ws, *a: calls.append(("end", a)) or list(wrong)):
            return b.check_ending(ws, URL, ("a", "b", "c", "d", "e", "f")), calls

    def test_it_runs_the_clock_out_on_a_fresh_page_at_the_phones_size(self):
        found, calls = self.check()
        self.assertEqual(found, [])
        self.assertEqual([name for name, _ in calls], ["Emulation.setDeviceMetricsOverride", "open", "end",
                                                       "Emulation.clearDeviceMetricsOverride"])
        self.assertEqual((calls[0][1]["width"], calls[1][1], calls[2][1]), (375, (URL, 0), (b.END, "a", "b", "c", "d", "e", "f")))

    def test_a_wrong_table_and_an_error_on_the_way_both_count(self):
        self.assertEqual(self.check(wrong=["no table"], events=[log("bad")])[0], ["no table", "browser error: bad"])

    def test_a_page_that_does_not_open_is_not_run(self):
        found, calls = self.check(loaded=["shut"], wrong=["no table"])
        self.assertEqual((found, [name for name, _ in calls][1:]), (["shut"], ["open", "Emulation.clearDeviceMetricsOverride"]))

    def test_the_power_page_must_end_on_its_table(self):
        # Dropping the page, or pointing at other homes, is a decision.
        self.assertEqual(b.ENDINGS, {"/backup-power/": (
            "#clock-range", ".tally", '[role="list"] > [role="listitem"]', '[data-t="o.short"]', '[data-t="o.outs"]',
            '[data-t="o.now"]')})


class CheckFit(unittest.TestCase):
    def check(self, loaded=(), over=(), events=()):
        ws, calls = mock.Mock(events=[answered(), *events]), []
        ws.call.side_effect = lambda method, **params: calls.append((method, params))
        with mock.patch.object(b, "open_page", side_effect=lambda *a: calls.append(("open", a[1:])) or list(loaded)), \
                mock.patch.object(b, "run_in_page", side_effect=lambda ws, *a: calls.append(("fit", a)) or list(over)):
            return b.check_fit(ws, URL, ["#a"], (300, 600)), calls

    def test_it_measures_a_fresh_page_at_the_size_it_is_given(self):
        found, calls = self.check()
        self.assertEqual(found, [])
        self.assertEqual(calls, [
            ("Emulation.setDeviceMetricsOverride", {"width": 300, "height": 600, "deviceScaleFactor": 2, "mobile": True}),
            ("open", (URL, 0)), ("fit", (b.FIT, ["#a"])), ("Emulation.clearDeviceMetricsOverride", {})])

    def test_each_button_over_its_edge_and_an_error_on_the_way_count(self):
        self.assertEqual(self.check(over=["One", "Two"], events=[log("bad")])[0], [
            'at 300 px wide, the text of "One" crosses its button\'s edge',
            'at 300 px wide, the text of "Two" crosses its button\'s edge', "browser error: bad"])

    def test_a_page_that_does_not_open_is_not_measured(self):
        found, calls = self.check(loaded=["shut"], over=["One"])
        self.assertEqual((found, [name for name, _ in calls][1:]), (["shut"], ["open", "Emulation.clearDeviceMetricsOverride"]))

    def test_every_explainer_is_measured_at_both_widths_and_after_each_press_that_changes_a_button(self):
        # Dropping a page, a width or the press is a decision.
        self.assertEqual(b.NARROW, [(320, 667), (340, 667)])
        self.assertEqual(b.FITS, {"/backup-power/": ['[data-on-click="toggleAuto"]'], "/super-element/": [".w-pick:not(.is-tried)"] * 6})
        self.assertEqual({path.strip("/") for path in b.FITS}, set(b.slugs()))
        self.assertTrue(b.FIT.startswith("(async (presses) => {\n") and b.FIT.endswith("  return [...new Set(found)];\n})"))


class SelfTest(unittest.TestCase):
    def run_with(self, answers, pressed=b.BUTTON_PROBLEMS, said=b.ANSWER_PROBLEMS, seen=b.PHONE_PROBLEMS, ended=None,
                 over=b.NARROW_PROBLEMS):
        """self_test() with open_page() answering each path from answers."""
        with mock.patch.object(b, "open_page", side_effect=lambda ws, url, settle: answers["/" + url.rsplit("/", 1)[1]]) as opened, \
                mock.patch.object(b, "check_answers", side_effect=[said[:1], said[1:]]) as checking, \
                mock.patch.object(b, "look_on_phone", return_value=list(seen)) as looking, \
                mock.patch.object(b, "check_ending", side_effect=list((ended or b.ENDING_PROBLEMS).values())) as ending, \
                mock.patch.object(b, "check_fit", return_value=list(over)) as fitting, \
                mock.patch.object(b, "press_controls", return_value=pressed) as pressing:
            wrong = b.self_test(mock.Mock(), 1)
        self.assertEqual(opened.call_count, len(b.SELF_TEST))
        self.assertTrue(pressing.call_args.args[1].endswith("/buttons"))
        self.assertEqual(pressing.call_args.args[2], b.SELF_TEST_CONTROLS)
        self.assertEqual([c.args[1:] for c in checking.call_args_list],
                         [(pressing.call_args.args[1], *asked) for asked in b.SELF_TEST_ANSWERS])
        self.assertTrue(looking.call_args.args[1].endswith("/phone"))
        self.assertEqual(looking.call_args.args[2:], (b.SELF_TEST_PARTS, 1))
        self.assertTrue(fitting.call_args.args[1].endswith("/narrow"))
        self.assertEqual(fitting.call_args.args[2:], (["#grow"], (320, 667)))
        self.assertEqual([(c.args[1].rsplit("/", 1)[1], c.args[2]) for c in ending.call_args_list],
                         [(path[1:], b.SELF_TEST_ENDING) for path in b.ENDING_PROBLEMS])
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

    def test_a_button_page_that_reports_anything_else_is_wrong(self):
        self.assertEqual(self.run_with(self.good(), pressed=["odd"]),
                         [f"self-test page /buttons should report {b.BUTTON_PROBLEMS}, and reported ['odd']"])

    def test_answers_that_do_not_fail_as_they_should_are_wrong(self):
        self.assertEqual(self.run_with(self.good(), said=["odd"]),
                         [f"self-test page /buttons should answer {b.ANSWER_PROBLEMS}, and reported ['odd']"])
        self.assertEqual(b.SELF_TEST_ANSWERS, [("#working, #dead", ["New", "Newer"]), ("#working", ["New", "New"])])
        self.assertEqual(b.ANSWER_PROBLEMS, ["button 2 does not bring up: Newer", "#working matches 1 buttons, not 2"])

    def test_a_phone_page_that_reports_anything_else_is_wrong(self):
        self.assertEqual(self.run_with(self.good(), seen=["odd"]),
                         [f"self-test page /phone should report {b.PHONE_PROBLEMS}, and reported ['odd']"])

    def test_a_narrow_page_that_reports_anything_else_is_wrong(self):
        self.assertEqual(self.run_with(self.good(), over=["odd"]),
                         [f"self-test page /narrow should report {b.NARROW_PROBLEMS}, and reported ['odd']"])

    def test_the_narrow_page_has_a_button_that_fits_one_that_does_not_and_one_that_stops_fitting(self):
        self.assertEqual(b.NARROW_PROBLEMS, [f'at 320 px wide, the text of "{said}" crosses its button\'s edge'
                                             for said in ("Too long", "Too long now")])
        self.assertTrue(b.SELF_TEST_FILES["/narrow"][1].endswith(
            '<body><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="/narrow.css">'
            '<button>Ok</button><button>Too long</button><button id="grow">Go</button>'
            '<script src="/narrow.js"></script></body></html>'))
        self.assertEqual(b.SELF_TEST_FILES["/narrow.css"], (
            "text/css; charset=utf-8", "button { width: 40px; padding: 0; white-space: nowrap; }"))
        self.assertEqual(b.SELF_TEST_FILES["/narrow.js"], (
            b.JS, 'document.getElementById("grow").onclick = (e) => { e.target.textContent = "Too long now"; };'))

    def test_an_ending_that_reports_anything_else_is_wrong(self):
        for path, problems in b.ENDING_PROBLEMS.items():
            self.assertEqual(self.run_with(self.good(), ended={**b.ENDING_PROBLEMS, path: ["odd"]}),
                             [f"self-test page {path} should report {problems}, and reported ['odd']"])

    def test_the_ending_pages_are_one_right_one_all_wrong_and_one_with_no_table(self):
        self.assertEqual(b.ENDING_PROBLEMS, {
            "/ending-right": [],
            "/ending-wrong": ["the table shows before the last hour",
                              "the table says B: 4, A: 3, and the homes say A: 3, B: 5",
                              "the fewest trips do not come first", 'A has no time dark: ""',
                              'B is dark for 2 h in the table, and its home says "Dark for 2.5 days"', "cut off: A"],
            "/ending-missing": ["no table shows at the last hour"]})
        self.assertEqual(b.SELF_TEST_ENDING, ("#clock", "#end", ".home", "b", "i", "u"))
        self.assertTrue(b.END.startswith("(async (clock, ") and b.END.endswith("  return wrong;\n})"))
        pages = {path: b.SELF_TEST_FILES[path][1].partition("<body>")[2] for path in b.ENDING_PROBLEMS}
        for body in pages.values():
            self.assertRegex(body, "^<input.*(</p>|</script>|</table>)</body></html>$")
            self.assertIn('<input id="clock" type="range" max="9"><p class="home"><b>A</b><i>1 and 2</i><u>On</u></p>'
                          '<p class="home"><b>B</b><i>5</i><u>Dark for 2.5 days</u></p><', body)
        self.assertEqual({path for path, body in pages.items() if '</p><link rel="stylesheet" href="/ending.css"><table id="end"><tbody><tr><td>B</td>' in body}, {"/ending-wrong"})
        self.assertIn('<tr><td class="off">A</td><td>3</td><td></td></tr></tbody></table>', pages["/ending-wrong"])
        self.assertIn('</p><div id="put"></div><script src="/ending.js"></script>', pages["/ending-right"])
        kind, script = b.SELF_TEST_FILES["/ending.js"]
        self.assertEqual((kind, script[:9], script[-2:]), (b.JS, "document.", "};"))
        self.assertEqual(b.SELF_TEST_FILES["/ending.css"], ("text/css; charset=utf-8", ".off { position: relative; left: -100px; }"))

    def test_the_phone_page_has_one_part_that_is_right_and_three_that_are_not(self):
        self.assertEqual(b.PHONE_PROBLEMS, ["low runs from 600 to 700 px, off a screen 667 px tall",
                                            "squashed is 10 px tall, less than 50", "gone: nothing matches #gone"])
        (kind, body), (css, style) = b.SELF_TEST_FILES["/phone"], b.SELF_TEST_FILES["/phone.css"]
        self.assertEqual((kind, css), ("text/html; charset=utf-8", "text/css; charset=utf-8"))
        self.assertEqual([css[1:] for _, css, _ in b.SELF_TEST_PARTS if f'id="{css[1:]}"' in body], ["shown", "low", "squashed"])
        self.assertEqual(b.SELF_TEST_PARTS, [(name, f"#{name}", 50) for name in ("shown", "low", "squashed", "gone")])
        self.assertIn('href="/phone.css"', body)
        self.assertIn("#low { top: 600px; }", style)
        self.assertIn(" width: 600px;", style)  # wider than the phone, which must not hide the low part

    def test_the_button_page_has_a_dead_button_a_late_one_and_two_with_no_line(self):
        self.assertEqual(b.BUTTON_PROBLEMS, ["dead: pressing it changed no words on the page",
                                             "late: console error: broken later",
                                             "no line of CONTROLS covers <button> Extra",
                                             "no line of CONTROLS covers <button> Shown later"])
        body, script = b.SELF_TEST_FILES["/buttons"][1], b.SELF_TEST_FILES["/buttons.js"]
        self.assertEqual(body.count("<button"), 4)
        for _, first, target in b.SELF_TEST_CONTROLS:
            self.assertEqual(first, [])
            self.assertIn(f'id="{target[1:]}"', body)
        self.assertIn('getElementById("working").onclick', script[1])
        self.assertIn('getElementById("late").onclick', script[1])
        self.assertNotIn("dead", script[1])
        self.assertEqual(script[0], b.JS)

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
        with mock.patch.object(b, "open_page", side_effect=fetch), mock.patch.object(b, "press_controls"), \
                mock.patch.object(b, "check_answers", return_value=[]), mock.patch.object(b, "look_on_phone"), \
                mock.patch.object(b, "check_ending"), mock.patch.object(b, "check_fit"):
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
    def run_main(self, argv, wrong=(), pages=None, presses=None, answers=(), phone=(), ended=(), over=()):
        ws, out = mock.Mock(), io.StringIO()

        @contextlib.contextmanager
        def browser(chrome):
            self.chrome = chrome
            yield ws
        with mock.patch.object(sys, "argv", ["browser_check.py", *argv]), \
                mock.patch.object(b, "find_chrome", side_effect=lambda given: given or "found"), \
                mock.patch.object(b, "browser", browser), mock.patch.object(b, "slugs", return_value=["one", "two"]), \
                mock.patch.object(b, "CONTROLS", {"/two/": ["its controls"]}), \
                mock.patch.object(b, "ANSWERS", {"/two/": ("#a", ["one", "two"])}), \
                mock.patch.object(b, "check_answers", return_value=list(answers)) as checked, \
                mock.patch.object(b, "press_controls", side_effect=lambda ws, url, c: (presses or {}).get(url, [])) as pressed, \
                mock.patch.object(b, "FIRST_SCREEN", {"/one/": ["its parts"], "/two/": ["more"]}), \
                mock.patch.object(b, "look_on_phone", return_value=list(phone)) as looked, \
                mock.patch.object(b, "ENDINGS", {"/one/": "its table", "/two/": "its ending"}), \
                mock.patch.object(b, "check_ending", return_value=list(ended)) as ending, \
                mock.patch.object(b, "FITS", {"/one/": [], "/two/": ["#a"]}), \
                mock.patch.object(b, "check_fit", return_value=list(over)) as fitted, \
                mock.patch.object(b, "self_test", return_value=list(wrong)) as self_test, \
                mock.patch.object(b, "open_page", side_effect=lambda ws, url, settle: (pages or {}).get(url, [])) as opened, \
                contextlib.redirect_stdout(out):
            code = b.main()
        self.settles = {self_test.call_args.args[1], *(c.args[2] for c in opened.call_args_list)}
        self.looked = [c.args[1:] for c in looked.call_args_list]
        self.ended = [c.args[1:] for c in ending.call_args_list]
        self.fitted = [c.args[1:] for c in fitted.call_args_list]
        self.pressed = [c.args[1:] for c in pressed.call_args_list]
        self.checked = [c.args[1:] for c in checked.call_args_list]
        return code, out.getvalue(), ws, [c.args[1] for c in opened.call_args_list]

    def test_it_opens_the_landing_page_every_explainer_and_the_404_page(self):
        code, out, ws, opened = self.run_main(["http://h:1/"])
        self.assertEqual(code, 0)
        self.assertEqual(opened, ["http://h:1/", "http://h:1/one/", "http://h:1/two/", "http://h:1/404.html"])
        self.assertTrue(out.startswith("Browser check passed against http://h:1: 4 page(s) opened"), out)
        self.assertIn("(/, /one/, /two/, /404.html)", out)
        self.assertIn("4 broken pages", out)
        self.assertIn("Pressed 1 kinds of control", out)
        self.assertIn("\n2 buttons brought up the exact answer", out)
        self.assertEqual(self.checked, [("http://h:1/two/", "#a", ["one", "two"])])
        self.assertIn("At 375 by 667, the first screen of /one/, /two/ shows what it must.", out)
        self.assertEqual(self.looked, [("http://h:1/one/", ["its parts"], 1), ("http://h:1/two/", ["more"], 1)])
        self.assertIn("The clock of /one/, /two/ ends on its table, in step with the homes.", out)
        self.assertTrue(out.endswith("\nAt 320 and 340 px wide, every button of /one/, /two/ holds its text.\n"), out)
        self.assertEqual(self.fitted, [("http://h:1/one/", [], (320, 667)), ("http://h:1/one/", [], (340, 667)),
                                       ("http://h:1/two/", ["#a"], (320, 667)), ("http://h:1/two/", ["#a"], (340, 667))])
        self.assertEqual(self.ended, [("http://h:1/one/", "its table"), ("http://h:1/two/", "its ending")])
        self.assertEqual(self.pressed, [("http://h:1/", []), ("http://h:1/one/", []), ("http://h:1/two/", ["its controls"]),
                                        ("http://h:1/404.html", [])])
        self.assertEqual((self.chrome, self.settles), ("found", {1}))
        ws.sock.settimeout.assert_called_once_with(b.LOAD_SECONDS)
        self.assertEqual([c.args[0] for c in ws.call.call_args_list],
                         ["Page.enable", "Network.enable", "Log.enable", "Runtime.enable", "Network.setCacheDisabled",
                          "Emulation.setEmulatedMedia"])
        self.assertEqual([c.kwargs for c in ws.call.call_args_list[4:]], [
            {"cacheDisabled": True}, {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]}])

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
        self.assertEqual(self.pressed, [])

    def test_a_control_that_does_nothing_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], presses={"http://h:1/two/": ["play: dead"]})
        self.assertEqual(code, 1)
        self.assertIn("(1 problem(s))", out)
        self.assertIn("  - /two/: play: dead\n", out)
        self.assertEqual((self.checked, self.looked), ([], []))

    def test_a_wrong_answer_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], answers=["button 1"])
        self.assertEqual(code, 1)
        self.assertIn("  - /two/: button 1\n", out)
        self.assertEqual(self.looked, [])

    def test_a_part_off_a_phones_first_screen_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], phone=["the first home is low"])
        self.assertEqual(code, 1)
        self.assertIn("  - /one/ on a phone: the first home is low\n", out)
        self.assertEqual(self.ended, [])

    def test_a_wrong_ending_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], ended=["no table"])
        self.assertEqual(code, 1)
        self.assertIn("  - /two/ at the end: no table\n", out)
        self.assertEqual(self.fitted, [])

    def test_text_over_a_buttons_edge_fails_and_names_the_page(self):
        code, out, _, _ = self.run_main(["http://h:1"], over=["too long"])
        self.assertEqual(code, 1)
        self.assertIn("(4 problem(s))", out)
        self.assertIn("  - /two/: too long\n", out)

    def test_a_failed_self_test_fails_the_run_and_opens_no_page(self):
        code, out, _, opened = self.run_main(["http://h:1"], wrong=["self-test page broke"])
        self.assertEqual((code, opened, self.pressed), (1, [], []))
        self.assertIn("  - self-test page broke\n", out)


if __name__ == "__main__":
    unittest.main()
