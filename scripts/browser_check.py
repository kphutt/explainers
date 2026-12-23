#!/usr/bin/env python3
"""Open every page in a real browser and fail on anything the browser blocked or complained about.

The file checks (scripts/check.py) and the smoke test (scripts/smoke.py) read pages; neither runs
one. This does. The site's headers make a browser block inline styles, HTML strings and loads
from elsewhere, and only a browser shows what that breaks.

    python scripts/browser_check.py http://127.0.0.1:8080 [--chrome PATH] [--settle 1]

It opens the landing page, every pages/<slug>/ and 404.html of the copy running at the address.
A page passes when it answers 200, finishes loading, and by a short wait after that has logged no console
error, thrown no exception and had no load fail. It does not click anything, and it does not judge
how a page looks.

First it checks itself: it serves small pages of its own, with the headers from server/sws.toml,
and stops unless the broken ones fail and the sound one passes. So a browser that stopped
reporting problems fails the run rather than passing every page.

It needs a Chrome or Chromium and nothing else, and finds one as scripts/measure_idle_cpu.py does.
"""

from __future__ import annotations

import argparse
import contextlib
import http.server
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from measure_idle_cpu import WebSocket, browser, find_chrome  # noqa: E402
from smoke import expected_headers, slugs  # noqa: E402

LOAD_SECONDS = 30  # how long a page may take to finish loading, and the browser to answer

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
BROKEN = {
    "/inline-style": "inline style",
    "/html-string": "TrustedHTML",
    "/console-error": "console error: broken",
    "/missing-file": "/no-such-file.png",
}
SELF_TEST_FILES = {
    "/favicon.ico": ("image/x-icon", ""),  # Chrome asks for it, and a 404 would fail every page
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


def self_test(ws: WebSocket, settle: float) -> list[str]:
    """Problems with the check itself: a broken page that passed, or the sound one that failed."""
    wrong = []
    with serve({**SELF_TEST, **SELF_TEST_FILES}, expected_headers()) as base:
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
        failures = self_test(ws, a.settle)
        if not failures:
            failures = [f"{path}: {p}" for path in paths for p in open_page(ws, base + path, a.settle)]
    if failures:
        print(f"Browser check FAILED against {base} ({len(failures)} problem(s)):")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print(f"Browser check passed against {base}: {len(paths)} page(s) opened with no console error and no")
    print(f"failed load ({', '.join(paths)}); the self-test's {len(BROKEN)} broken pages all failed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
