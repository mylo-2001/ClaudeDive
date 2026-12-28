"""The browser of the server, in a container of its own: no Claude sign-in, no token and no files are here, so a page that breaks out of the browser finds nothing.
Only the other container reaches this door. It opens one browser at a time and passes on the few things that surf.py does with it."""
from __future__ import annotations

import base64
import http.server
import json
import shutil
import tempfile
import threading
import time
from pathlib import Path

import chrome

MAY = {"look", "picture", "go", "click", "key", "write", "run", "rest", "let", "careful"}
LOCK = threading.Lock()
NOW: dict = {"web": None, "at": 0.0, "dir": None}


def shut() -> None:
    if NOW["web"]:
        NOW["web"].close()
    if NOW["dir"]:
        shutil.rmtree(NOW["dir"], ignore_errors=True)
    NOW.update(web=None, dir=None)


def do(what: str, a: list) -> object:
    with LOCK:
        NOW["at"] = time.time()
        if what in ("open", "close"):
            shut()
            if what == "open":  # nothing of the last job is left for the next one
                NOW["dir"] = tempfile.mkdtemp(prefix="room")
                NOW["web"] = chrome.Chrome(Path(NOW["dir"]))
            return True
        if what not in MAY or not NOW["web"]:
            raise chrome.Trouble("no browser is open")
        got = getattr(NOW["web"], what)(*a)
        return base64.b64encode(got).decode() if isinstance(got, bytes) else got


class Door(http.server.BaseHTTPRequestHandler):
    timeout = 60

    def log_message(self, *a) -> None:
        pass

    def do_POST(self) -> None:
        size = self.headers.get("Content-Length", "")
        try:
            if not size.isdigit() or int(size) > 200_000 or self.headers.get("X-ClaudeDive") != "1" or self.headers.get("Origin"):
                raise ValueError
            m = json.loads(self.rfile.read(int(size)))
            out = {"ok": do(str(m["do"]), list(m.get("a", [])))}
        except chrome.Trouble as e:
            out = {"wrong": str(e)[:200], "gone": bool(not NOW["web"] or NOW["web"].gone)}
        except (ValueError, KeyError, TypeError):
            out = {"wrong": "bad request", "gone": False}
        b = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def idle() -> None:
    while True:
        time.sleep(20)
        with LOCK:
            if NOW["web"] and time.time() - NOW["at"] > 240:  # the job that wanted it is gone
                shut()


if __name__ == "__main__":
    import os
    threading.Thread(target=idle, daemon=True).start()
    http.server.ThreadingHTTPServer((os.environ.get("HOST", "0.0.0.0"), int(os.environ.get("PORT", "8788"))), Door).serve_forever()
