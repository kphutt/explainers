#!/usr/bin/env python3
"""Open every page in a real browser and fail on anything the browser blocked or complained about.

The file checks (scripts/check.py) and the smoke test (scripts/smoke.py) read pages; neither runs
one. This does. The site's headers make a browser block inline styles, HTML strings and loads
from elsewhere, and only a browser shows what that breaks.

    python scripts/browser_check.py http://127.0.0.1:8080 [--chrome PATH] [--settle 1]

It opens the landing page, every pages/<slug>/ and 404.html of the copy running at the address.
A page passes when it answers 200, finishes loading, and by a short wait after that has logged no console
error, thrown no exception and had no load fail. It does not judge how a page looks.

Then it uses the controls. CONTROLS says how to press each kind of control a page has. Each press
starts from a fresh copy of the page, and fails if the words on the page stay the same or the browser
complains. A button, field or list that no line of CONTROLS covers fails too, so a new one needs a line.
It presses from script, so it does not notice a control that something else on the page covers up.
ANSWERS holds the exact words some buttons must bring up, for a page whose point is a number.

Last it opens the pages in FIRST_SCREEN at the size of a small phone, and fails unless the parts named
there are whole and on screen before any scrolling.

And it runs each page in ENDINGS to the last hour of its clock on that phone, and fails unless the
closing table is there, whole, in order and in step with the homes on the page, and only then.

And it opens each page in FITS on the narrowest phones, and fails if a button's text crosses its left or
right edge, before or after the presses listed there.

First it checks itself: it serves small pages of its own, with the headers from server/sws.toml,
and stops unless the broken ones fail and the sound one passes. So a browser that stopped
reporting problems fails the run rather than passing every page.

It needs a Chrome or Chromium and nothing else, and finds one as scripts/measure_idle_cpu.py does.
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import json
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from measure_idle_cpu import WebSocket, browser, find_chrome  # noqa: E402
from smoke import expected_headers, slugs  # noqa: E402

LOAD_SECONDS = 30  # how long a page may take to finish loading, and the browser to answer
PRESS_SECONDS = 3  # how long a page may take to show what a press changed
LATE_SECONDS = 0.5  # how long to keep listening after that, for what the press set off for later

# Page path to its controls: a name, the CSS selectors to press first, and the selector to press. The
# first match is pressed; a slider is moved to HOURS. The last selector also says which controls the
# line covers.
HOURS = 100
CLOCK = "#clock-range"
CHORES = '[data-on-click="toggleAuto"]'
CONTROLS: dict[str, list[tuple[str, list[str], str]]] = {
    "/backup-power/": [
        ("clock slider", [], CLOCK),
        ("play", [], '[data-on-click="togglePlay"]'),
        ("chores: auto or by hand", [], CHORES),
        ("reset", [CLOCK], '[data-on-click="reset"]'),
        ("jump to a time", [CLOCK], '[data-on-click="p.pick"]'),
        ("vacation", [], '[data-on-click="toggleAway"]'),
        ("the waiting chores' button", [CHORES, CLOCK], '[data-on-click="promptAct"]'),
        ("one home's chore", [CHORES, CLOCK], '[data-on-click="o.tap"]'),
        ("try: vacation", [], '[data-on-click="nudgeVacation"]'),
        ("try: do the chores", [], '[data-on-click="nudgeChores"]'),
        ("try: day 7", [], '[data-on-click="nudgeWeek"]'),
        ("numbers: option", [], '.sbrow .g2 [data-on-click="c.pick"]'),
        ("numbers: length", [], '.sbrow .g4 [data-on-click="c.pick"]'),
        ("numbers: who is home", [], '.sbrow .g3 [data-on-click="c.pick"]'),
        ("what matters most", [], '.sbopts:not(.sbrow *) [data-on-click="c.pick"]'),
    ],
    "/super-element/": [("take out a panel", [], ".w-pick")],
}

# Page path to a CSS selector and what the page must say after each button that matches it, in page order.
# The wall's figures are the thesis's; scripts/test_super_element.py works these lines out from its table.
ANSWERS: dict[str, tuple[str, list[str]]] = {
    "/super-element/": (".w-pick", [
        "Middle panel out, floors 10 to 11. The top moves no farther, and each sway takes no longer.",
        "Outside panel out, floors 10 to 11. The top moves 2% farther, and each sway takes no longer.",
        "Middle panel out, floors 6 to 7. The top moves 2% farther, and each sway takes 1% longer.",
        "Outside panel out, floors 6 to 7. The top moves 17% farther, and each sway takes 11% longer.",
        "Middle panel out, floors 2 to 3. The top moves 3% farther, and each sway takes 2% longer.",
        "Outside panel out, floors 2 to 3. The top moves 58% farther, and each sway takes 47% longer.",
    ]),
    # The battery, then each length. One trip is "1 trip", never "1 trips".
    "/backup-power/": (".sbrow .g2 .sbchip:nth-child(3), .sbrow .g4 .sbchip", [
        "1 week, at home: 1 trip outside",
        "Compared with the standby: 1 more trip outside, ",
        "Compared with the standby: 1 fewer trip, ",
        "Compared with the standby: 5 fewer trips, ",
        "Battery (13.6 days dark, 1 trip)",
    ]),
}

# Runs in the page. Presses each button that matches, and returns each answer that did not come up.
ANSWER = """(async (css, said) => {
  const buttons = [...document.querySelectorAll(css)];
  if (buttons.length !== said.length) return [`${css} matches ${buttons.length} buttons, not ${said.length}`];
  const wrong = [];
  for (const [i, words] of said.entries()) {
    buttons[i].click();
    await new Promise((done) => setTimeout(done, 50));
    if (!document.body.textContent.includes(words)) wrong.push(`button ${i + 1} does not bring up: ${words}`);
  }
  return wrong;
})"""

# Page path to what a small phone must show before any scrolling: a name, a CSS selector (the first match
# counts) and the least height in pixels, so nothing passes by being squashed.
PHONE = (375, 667)
FIRST_SCREEN: dict[str, list[tuple[str, str, int]]] = {
    "/backup-power/": [
        ("the clock", '[data-t="clock"]', 20),
        ("the play button", '[data-on-click="togglePlay"]', 44),
        ("the first home", '[role="list"] > [role="listitem"]', 150),
    ],
}

# Runs in the page. Returns what is wrong with each part of FIRST_SCREEN.
LOOK = """((parts) => parts.flatMap(([name, css, least]) => {
  const el = document.querySelector(css);
  if (!el) return [`${name}: nothing matches ${css}`];
  const { top, bottom, height } = el.getBoundingClientRect();
  if (height < least) return [`${name} is ${Math.round(height)} px tall, less than ${least}`];
  const screen = document.documentElement.clientHeight;  // innerHeight grows when the page is too wide and zooms out
  if (top < 0 || bottom > screen)
    return [`${name} runs from ${Math.round(top)} to ${Math.round(bottom)} px, off a screen ${screen} px tall`];
  return [];
}))"""

# Page path to the buttons to press, one after another, while every button's text must stay inside it.
NARROW = [(320, 667), (340, 667)]
FITS: dict[str, list[str]] = {"/backup-power/": [CHORES], "/super-element/": [".w-pick:not(.is-tried)"] * 6}

# Runs in the page. Returns each button whose text crosses its left or right edge, now or after a press.
FIT = """(async (presses) => {
  for (const el of document.querySelectorAll("body *"))
    if (getComputedStyle(el).contentVisibility === "auto") el.style.contentVisibility = "visible";
  const over = () => [...document.querySelectorAll("button")].filter((b) => {
    const words = document.createRange();
    words.selectNodeContents(b);
    const text = words.getBoundingClientRect(), edge = b.getBoundingClientRect();
    return text.width && (text.left < edge.left || text.right > edge.right);
  }).map((b) => b.textContent.trim());
  const found = over();
  for (const css of presses) {
    document.querySelector(css).click();
    await new Promise((done) => setTimeout(done, 100));
    found.push(...over());
  }
  return [...new Set(found)];
})"""

# Page path to its closing table: the clock slider, the table, the homes it sums up, and in each home its
# name, its trips, a line whose numbers add up to the table's, and its state. A state that says for how many
# days must say the table's days.
ENDINGS: dict[str, tuple[str, str, str, str, str, str]] = {
    "/backup-power/": (CLOCK, ".tally", '[role="list"] > [role="listitem"]',
                       '[data-t="o.short"]', '[data-t="o.outs"]', '[data-t="o.now"]'),
}

# Runs in the page. Moves the clock to its last hour but one and then its last, and returns what is wrong.
END = """(async (clock, table, home, name, trips, state) => {
  const slider = document.querySelector(clock);
  const last = Number(slider.max);
  const goTo = async (hour) => {
    slider.value = hour;
    slider.dispatchEvent(new Event("input", { bubbles: true }));
    await new Promise((done) => setTimeout(done, 100));
  };
  await goTo(last - 1);
  const wrong = document.querySelector(table) ? ["the table shows before the last hour"] : [];
  await goTo(last);
  const end = document.querySelector(table);
  if (!end || !end.getClientRects().length) return [...wrong, "no table shows at the last hour"];
  const sum = (text) => (text.match(/\\d+/g) || []).reduce((a, n) => a + Number(n), 0);
  const homes = [...document.querySelectorAll(home)]
    .map((h) => `${h.querySelector(name).textContent}: ${sum(h.querySelector(trips).textContent)}`);
  const rows = [...end.tBodies[0].rows].map((r) => [...r.cells].map((c) => c.textContent.trim()));
  const told = rows.map(([who, count]) => `${who}: ${count}`);
  if ([...told].sort().join() !== [...homes].sort().join())
    wrong.push(`the table says ${told.join(", ")}, and the homes say ${homes.join(", ")}`);
  if (rows.some((r, i) => i && Number(r[1]) < Number(rows[i - 1][1]))) wrong.push("the fewest trips do not come first");
  for (const [who, , dark] of rows)
    if (!/^(never|under 1 h|\\d+ h|[\\d.]+ days)$/.test(dark)) wrong.push(`${who} has no time dark: "${dark}"`);
  for (const h of document.querySelectorAll(home)) {
    const who = h.querySelector(name).textContent, said = h.querySelector(state).textContent;
    const [days] = said.match(/[\\d.]+ days/) || [], row = rows.find((r) => r[0] === who);
    if (days && row && row[2] !== days) wrong.push(`${who} is dark for ${row[2]} in the table, and its home says "${said}"`);
  }
  const wide = document.documentElement.clientWidth;
  for (const cell of end.querySelectorAll("caption, th, td")) {
    const { left, right } = cell.getBoundingClientRect();
    if (left < 0 || right > wide || cell.scrollWidth > cell.clientWidth) wrong.push(`cut off: ${cell.textContent.trim()}`);
  }
  return wrong;
})"""

# Runs in the page. Presses first, then target, and returns what went wrong, or "" if the words on the
# page changed. Of several matches it takes the first one shown that is not already chosen.
PRESS = """(async (first, target, hours, ms, late) => {
  const wait = (n) => new Promise((done) => setTimeout(done, n));
  const press = (css) => {
    const el = [...document.querySelectorAll(css)].find((e) =>
      e.getClientRects().length && (e.getAttribute("aria-pressed") !== "true" || !e.matches(".sbchip")));
    if (!el) return `nothing to press matches ${css}`;
    if (el.type === "range") {
      el.value = hours;
      el.dispatchEvent(new Event("input", { bubbles: true }));
    } else el.click();
    return "";
  };
  // A section the browser skips while it is off screen has no words to read, and scrolling would change that.
  for (const el of document.querySelectorAll("body *"))
    if (getComputedStyle(el).contentVisibility === "auto") el.style.contentVisibility = "visible";
  for (const css of first) {
    const wrong = press(css);
    if (wrong) return wrong;
    await wait(100);
  }
  const before = document.body.innerText;
  await wait(300);
  if (document.body.innerText !== before) return "the page changes by itself, so a press shows nothing";
  const wrong = press(target);
  if (wrong) return wrong;
  for (const end = Date.now() + ms; Date.now() < end; await wait(50))
    if (document.body.innerText !== before) {
      await wait(late);
      return "";
    }
  return "pressing it changed no words on the page";
})"""

# Runs in the page. Returns each control that none of the selectors covers.
UNCOVERED = """((covered) => [...document.querySelectorAll("button, input, select, textarea")]
  .filter((e) => !covered.some((css) => e.matches(css)))
  .map((e) => `<${e.localName}> ${e.getAttribute("aria-label") || e.innerText || e.id}`.trim()))"""

HTML = "text/html; charset=utf-8"
JS = "text/javascript; charset=utf-8"


def document(body: str) -> tuple[str, str]:
    return HTML, f'<!doctype html><html lang="en"><meta charset="utf-8"><title>Self-test</title><body>{body}</body></html>'


# The self-test's pages. /sound must pass; each other one must fail with its text in BROKEN.
SOUND = "/sound"
SELF_TEST = {
    SOUND: document('<p id="p">Text</p><script src="/sound.js"></script>'),
    "/inline-style": document('<p style="color: red">Text</p>'),
    "/html-string": document('<p id="p">Text</p><script src="/html-string.js"></script>'),
    "/console-error": document('<script src="/console-error.js"></script>'),
    "/missing-file": document('<img src="/no-such-file.png" alt="">'),
}
# One more self-test page has a button that works, one that does nothing, one no line covers, and one
# that works but a moment later reports an error and shows another button no line covers.
BUTTONS = "/buttons"
SELF_TEST_CONTROLS = [("working", [], "#working"), ("dead", [], "#dead"), ("late", [], "#late")]
BUTTON_PROBLEMS = [
    "dead: pressing it changed no words on the page",
    "late: console error: broken later",
    "no line of CONTROLS covers <button> Extra",
    "no line of CONTROLS covers <button> Shown later",
]
# The same page, asked for a wrong answer and then for a button too many.
SELF_TEST_ANSWERS = [("#working, #dead", ["New", "Newer"]), ("#working", ["New", "New"])]
ANSWER_PROBLEMS = ["button 2 does not bring up: Newer", "#working matches 1 buttons, not 2"]
# And one, opened at the phone's size, with a part on screen and three that are not right. It is
# wider than the phone, so the browser zooms out, and the low part must still count as low.
PHONE_PAGE = "/phone"
SELF_TEST_PARTS = [("shown", "#shown", 50), ("low", "#low", 50), ("squashed", "#squashed", 50), ("gone", "#gone", 50)]
PHONE_PROBLEMS = [
    "low runs from 600 to 700 px, off a screen 667 px tall",
    "squashed is 10 px tall, less than 50",
    "gone: nothing matches #gone",
]
# Three with a clock and two homes. One table is right. One shows early and gets everything else wrong,
# and one never shows.
SELF_TEST_ENDING = ("#clock", "#end", ".home", "b", "i", "u")
ENDING_PROBLEMS = {
    "/ending-right": [],
    "/ending-wrong": [
        "the table shows before the last hour",
        "the table says B: 4, A: 3, and the homes say A: 3, B: 5",
        "the fewest trips do not come first",
        'A has no time dark: ""',
        'B is dark for 2 h in the table, and its home says "Dark for 2.5 days"',
        "cut off: A",
    ],
    "/ending-missing": ["no table shows at the last hour"],
}
# And one, opened on a narrow phone, with a button that holds its text, one that does not, and one that
# stops holding it once pressed.
NARROW_PAGE = "/narrow"
NARROW_PROBLEMS = [
    "at 320 px wide, the text of \"Too long\" crosses its button's edge",
    "at 320 px wide, the text of \"Too long now\" crosses its button's edge",
]
BROKEN = {
    "/inline-style": "inline style",
    "/html-string": "TrustedHTML",
    "/console-error": "console error: broken",
    "/missing-file": "/no-such-file.png",
}
HOMES = ('<input id="clock" type="range" max="9"><p class="home"><b>A</b><i>1 and 2</i><u>On</u></p>'
         '<p class="home"><b>B</b><i>5</i><u>Dark for 2.5 days</u></p>')
SELF_TEST_FILES = {
    "/ending-right": document(HOMES + '<div id="put"></div><script src="/ending.js"></script>'),
    "/ending.js": (JS, """document.getElementById("clock").oninput = (e) => {
  if (e.target.value !== "9") return;
  const table = document.getElementById("put").appendChild(document.createElement("table"));
  table.id = "end";
  for (const cells of [["A", "3", "never"], ["B", "5", "2.5 days"]]) {
    const row = (table.tBodies[0] || table.createTBody()).insertRow();
    for (const text of cells) row.insertCell().textContent = text;
  }
};"""),
    "/ending-wrong": document(HOMES + '<link rel="stylesheet" href="/ending.css"><table id="end"><tbody>'
                              '<tr><td>B</td><td>4</td><td>2 h</td></tr><tr><td class="off">A</td><td>3</td><td></td></tr>'
                              '</tbody></table>'),
    "/ending.css": ("text/css; charset=utf-8", ".off { position: relative; left: -100px; }"),
    "/ending-missing": document(HOMES),
    "/favicon.ico": ("image/x-icon", ""),  # Chrome asks for it, and a 404 would fail every page
    BUTTONS: document('<p id="p">Text</p><button id="working">Working</button><button id="dead">Dead</button>'
                      '<button id="late">Late</button><button>Extra</button><script src="/buttons.js"></script>'),
    "/buttons.js": (JS, """const change = () => { document.getElementById("p").textContent = "New"; };
document.getElementById("working").onclick = change;
document.getElementById("late").onclick = () => {
  change();
  setTimeout(() => {
    document.body.appendChild(document.createElement("button")).textContent = "Shown later";
    console.error("broken later");
  }, 200);
};"""),
    PHONE_PAGE: document('<meta name="viewport" content="width=device-width"><link rel="stylesheet" href="/phone.css">'
                         '<p id="shown">Text</p><p id="low">Text</p><p id="squashed">Text</p>'),
    "/phone.css": ("text/css; charset=utf-8", "p { position: absolute; margin: 0; top: 0; width: 600px; height: 100px; }"
                                              "#low { top: 600px; } #squashed { height: 10px; }"),
    NARROW_PAGE: document('<meta name="viewport" content="width=device-width"><link rel="stylesheet" href="/narrow.css">'
                          '<button>Ok</button><button>Too long</button><button id="grow">Go</button>'
                          '<script src="/narrow.js"></script>'),
    "/narrow.css": ("text/css; charset=utf-8", "button { width: 40px; padding: 0; white-space: nowrap; }"),
    "/narrow.js": (JS, 'document.getElementById("grow").onclick = (e) => { e.target.textContent = "Too long now"; };'),
    "/sound.js": (JS, 'document.getElementById("p").style.color = "red";'),
    "/html-string.js": (JS, 'document.getElementById("p").innerHTML = "<b>Text</b>";'),
    "/console-error.js": (JS, 'console.error("broken");'),
}


@contextlib.contextmanager
def serve(files: dict[str, tuple[str, str]], headers: dict[str, str]):
    """Serve files (path to content type and body) with the headers. Yields the base URL."""

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802 -- the name http.server calls
            kind, body = files.get(self.path, (HTML, "Not found"))
            self.send_response(200 if self.path in files else 404)
            for name, value in {**headers, "Content-Type": kind}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()


def problems_in(events: list[dict], url: str) -> list[str]:
    """What the browser reported while it loaded url, in the order it came."""
    problems = []
    requests: dict[str, str] = {}
    status = None
    for event in events:
        p = event.get("params", {})
        match event.get("method"):
            case "Network.requestWillBeSent":
                requests[p["requestId"]] = p["request"]["url"]
            case "Network.responseReceived" if p["type"] == "Document" and p["response"]["url"] == url:
                status = p["response"]["status"]
            case "Network.loadingFailed" if not p.get("canceled"):
                reason = p.get("blockedReason") or p["errorText"]
                problems.append(f"load failed: {requests.get(p['requestId'], 'unknown URL')} ({reason})")
            case "Log.entryAdded" if p["entry"]["level"] == "error":
                problems.append(f"browser error: {p['entry']['text']} {p['entry'].get('url', '')}".rstrip())
            case "Runtime.consoleAPICalled" if p["type"] in ("error", "assert"):
                said = " ".join(str(a.get("value", a.get("description", ""))) for a in p["args"])
                problems.append(f"console error: {said}")
            case "Runtime.exceptionThrown":
                detail = p["exceptionDetails"]
                problems.append(f"exception: {detail.get('exception', {}).get('description') or detail['text']}")
    if status != 200:
        problems.append(f"the page answered {status}, expected 200")
    return problems


def open_page(ws: WebSocket, url: str, settle: float) -> list[str]:
    """Open url, wait for it to load and settle, and return its problems."""
    ws.events.clear()
    try:
        ws.call("Page.navigate", url=url)  # returns once the page starts to answer
    except TimeoutError:
        return [f"did not answer in {LOAD_SECONDS} seconds"]
    loaded = ws.wait_for("Page.loadEventFired", LOAD_SECONDS)
    ws.wait_for("(no such event: read whatever arrives)", settle)
    problems = problems_in(ws.events, url)
    if not loaded:
        problems.append(f"did not finish loading in {LOAD_SECONDS} seconds")
    return problems


def run_in_page(ws: WebSocket, function: str, *args):
    """Call a JavaScript function in the open page and return its value."""
    call = f"{function}({', '.join(json.dumps(a) for a in args)})"
    answer = ws.call("Runtime.evaluate", expression=call, awaitPromise=True, returnByValue=True)
    if "exceptionDetails" in answer:
        raise RuntimeError(f"the check's own script failed in the page: {answer['exceptionDetails']}")
    return answer["result"]["value"]


def press_controls(ws: WebSocket, url: str, controls: list[tuple[str, list[str], str]]) -> list[str]:
    """Press each control on its own fresh copy of the page. Before and after, look for controls with no line."""
    problems, loose = [], []
    covered = [target for _, _, target in controls]
    for name, first, target in controls:
        found = open_page(ws, url, 0)
        if not found:
            wrong = run_in_page(ws, PRESS, first, target, HOURS, PRESS_SECONDS * 1000, LATE_SECONDS * 1000)
            found = ([wrong] if wrong else []) + problems_in(ws.events, url)
            loose += run_in_page(ws, UNCOVERED, covered)
        problems += [f"{name}: {p}" for p in found]
    found = open_page(ws, url, 0)
    loose += run_in_page(ws, UNCOVERED, covered)
    return problems + found + [f"no line of CONTROLS covers {c}" for c in dict.fromkeys(loose)]


def check_answers(ws: WebSocket, url: str, css: str, said: list[str]) -> list[str]:
    """Open url, press each button that matches css, and return each line of said that did not come up."""
    return open_page(ws, url, 0) or run_in_page(ws, ANSWER, css, said) + problems_in(ws.events, url)


@contextlib.contextmanager
def phone(ws: WebSocket, size: tuple[int, int] = PHONE):
    """Give the page the size of a phone, a small one unless told, and take it back after."""
    width, height = size
    ws.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=2, mobile=True)
    try:
        yield
    finally:
        ws.call("Emulation.clearDeviceMetricsOverride")


def look_on_phone(ws: WebSocket, url: str, parts: list[tuple[str, str, int]], settle: float) -> list[str]:
    """Open url at the size of a small phone, and return each part that is not whole and on its first screen."""
    with phone(ws):
        return open_page(ws, url, settle) or run_in_page(ws, LOOK, parts)


def check_ending(ws: WebSocket, url: str, ending: tuple[str, str, str, str, str, str]) -> list[str]:
    """Open url at the size of a small phone, run its clock out, and return what is wrong with its closing table."""
    with phone(ws):
        return open_page(ws, url, 0) or run_in_page(ws, END, *ending) + problems_in(ws.events, url)


def check_fit(ws: WebSocket, url: str, presses: list[str], size: tuple[int, int]) -> list[str]:
    """Open url on a phone of that size, and return each button whose text crosses its edge."""
    with phone(ws, size):
        return open_page(ws, url, 0) or [f'at {size[0]} px wide, the text of "{said}" crosses its button\'s edge'
                                         for said in run_in_page(ws, FIT, presses)] + problems_in(ws.events, url)


def self_test(ws: WebSocket, settle: float) -> list[str]:
    """Problems with the check itself: a broken page that passed, or the sound one that failed."""
    wrong = []
    with serve({**SELF_TEST, **SELF_TEST_FILES}, expected_headers()) as base:
        # First, because it moves on quickly: a load still running when the server stops would count later.
        found = press_controls(ws, base + BUTTONS, SELF_TEST_CONTROLS)
        if found != BUTTON_PROBLEMS:
            wrong.append(f"self-test page {BUTTONS} should report {BUTTON_PROBLEMS}, and reported {found}")
        found = [p for css, said in SELF_TEST_ANSWERS for p in check_answers(ws, base + BUTTONS, css, said)]
        if found != ANSWER_PROBLEMS:
            wrong.append(f"self-test page {BUTTONS} should answer {ANSWER_PROBLEMS}, and reported {found}")
        found = look_on_phone(ws, base + PHONE_PAGE, SELF_TEST_PARTS, settle)
        if found != PHONE_PROBLEMS:
            wrong.append(f"self-test page {PHONE_PAGE} should report {PHONE_PROBLEMS}, and reported {found}")
        found = check_fit(ws, base + NARROW_PAGE, ["#grow"], NARROW[0])
        if found != NARROW_PROBLEMS:
            wrong.append(f"self-test page {NARROW_PAGE} should report {NARROW_PROBLEMS}, and reported {found}")
        for path, problems in ENDING_PROBLEMS.items():
            found = check_ending(ws, base + path, SELF_TEST_ENDING)
            if found != problems:
                wrong.append(f"self-test page {path} should report {problems}, and reported {found}")
        for path in SELF_TEST:
            found = open_page(ws, base + path, settle)
            if path == SOUND:
                wrong += [f"self-test page {path} should pass: {p}" for p in found]
            elif not any(BROKEN[path] in p for p in found):
                wrong.append(f"self-test page {path} should fail with {BROKEN[path]!r}, and reported {found}")
    return wrong


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("base", help="address of a running copy, such as http://127.0.0.1:8080")
    ap.add_argument("--chrome", help="path to Chrome or Chromium")
    ap.add_argument("--settle", type=float, default=1, help="seconds to keep listening after a page loads")
    a = ap.parse_args()
    base = a.base.rstrip("/")
    paths = ["/", *(f"/{slug}/" for slug in slugs()), "/404.html"]
    with browser(find_chrome(a.chrome)) as ws:
        ws.sock.settimeout(LOAD_SECONDS)
        for domain in ("Page", "Network", "Log", "Runtime"):
            ws.call(f"{domain}.enable")
        ws.call("Network.setCacheDisabled", cacheDisabled=True)
        # Pages start nothing by themselves for a reader who asks for less motion, so a change is the press.
        ws.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        failures = self_test(ws, a.settle)
        if not failures:
            failures = [f"{path}: {p}" for path in paths for p in open_page(ws, base + path, a.settle)]
        if not failures:
            failures = [f"{path}: {p}" for path in paths
                        for p in press_controls(ws, base + path, CONTROLS.get(path, []))]
        if not failures:
            failures = [f"{path}: {p}" for path, answers in ANSWERS.items()
                        for p in check_answers(ws, base + path, *answers)]
        if not failures:
            failures = [f"{path} on a phone: {p}" for path, parts in FIRST_SCREEN.items()
                        for p in look_on_phone(ws, base + path, parts, a.settle)]
        if not failures:
            failures = [f"{path} at the end: {p}" for path, ending in ENDINGS.items()
                        for p in check_ending(ws, base + path, ending)]
        if not failures:
            failures = [f"{path}: {p}" for path, presses in FITS.items() for size in NARROW
                        for p in check_fit(ws, base + path, presses, size)]
    if failures:
        print(f"Browser check FAILED against {base} ({len(failures)} problem(s)):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(f"Browser check passed against {base}: {len(paths)} page(s) opened with no console error and no")
    print(f"failed load ({', '.join(paths)}); the self-test's {len(BROKEN)} broken pages all failed.")
    print(f"Pressed {sum(map(len, CONTROLS.values()))} kinds of control, and each changed its page.")
    print(f"{sum(len(said) for _, said in ANSWERS.values())} buttons brought up the exact answer they must.")
    print(f"At {PHONE[0]} by {PHONE[1]}, the first screen of {', '.join(FIRST_SCREEN)} shows what it must.")
    print(f"The clock of {', '.join(ENDINGS)} ends on its table, in step with the homes.")
    print(f"At {' and '.join(str(w) for w, _ in NARROW)} px wide, every button of {', '.join(FITS)} holds its text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
