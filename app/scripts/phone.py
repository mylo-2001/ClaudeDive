"""The person's own phone talks to ClaudeDive over the home network: no account, no app and nothing outside the house.
  phone.py show     shows the code for the camera of the phone (the address comes from stdin, so it is not in the list of processes)

The secret is in the part of the address after '#', which a browser never sends. Every message is encrypted and signed with it, and an
old message is refused. The phone can write, stop and read the answers. It can not give the yes for sending, deleting or permissions:
that question stays on the screen of the computer."""
import collections
import hashlib
import hmac
import http.server
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import lang

PORT = 47615
HOME = [ipaddress.ip_network(x) for x in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]


def parse(t: str) -> str:
    """'on', 'off' or '' for plain words without accents."""
    if not re.search(r"\b(?:κινητο|τηλεφωνο|phone|mobile|kinhto|kinito)\b", t):
        return ""
    if re.match(r"(?:αποσυνδεσε|ξεσυνδεσε|βγαλε|disconnect|unpair|aposundese|aposyndese)\b", t):
        return "off"
    return "on" if re.match(r"(?:συνδεσε|συνδεσου|συνδεση|ζευγαρωσε|connect|pair|sundese|syndese|sindese)\b", t) else ""


def address() -> str:
    """The address of this computer in the home network, or '' when there is none. Nothing is sent: the socket only picks a route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as k:
        try:
            k.connect(("192.0.2.1", 9))
            ip = k.getsockname()[0]
        except OSError:
            return ""
    return ip if any(ipaddress.ip_address(ip) in n for n in HOME) else ""


class Seal:
    """Encrypts and signs with HMAC-SHA256 only, because a page without https has no crypto of its own."""

    def __init__(self, key: str):
        k = bytes.fromhex(key)
        self.enc, self.mac = (hmac.digest(k, x, "sha256") for x in (b"enc", b"mac"))

    def mix(self, way: bytes, n: bytes, data: bytes) -> bytes:
        pad = b"".join(hmac.digest(self.enc, way + n + i.to_bytes(4, "big"), "sha256") for i in range(len(data) // 32 + 1))
        return bytes(a ^ b for a, b in zip(data, pad))

    def close(self, way: bytes, m: dict) -> dict:
        n = secrets.token_bytes(16)
        c = self.mix(way, n, json.dumps(m).encode())
        return {"n": n.hex(), "c": c.hex(), "t": hmac.digest(self.mac, way + n + c, "sha256").hex()}

    def read(self, raw: object) -> dict | None:
        """A message as it comes from outside. Anything nested is not even parsed."""
        if not isinstance(raw, str) or len(raw) > 20000 or raw.count("{") != 1 or "[" in raw:
            return None
        try:
            return self.open(b"up", json.loads(raw))
        except (ValueError, RecursionError):
            return None

    def open(self, way: bytes, m: dict) -> dict | None:
        try:
            n, c, t = (bytes.fromhex(m[x]) for x in "nct")
            if len(n) != 16 or not hmac.compare_digest(t, hmac.digest(self.mac, way + n + c, "sha256")):
                return None
            got = json.loads(self.mix(way, n, c))
        except (KeyError, TypeError, ValueError):
            return None
        return got if isinstance(got, dict) else None


class Phone:
    def __init__(self, key: str, put, seen=lambda: None, port: int = PORT):
        """put gets {"text": ...} or {"halt": 1}; seen is called at the first message of a phone."""
        self.seal, self.key, self.put, self.seen = Seal(key), key, put, seen
        self.boot, self.last, self.lock = secrets.token_hex(8), {}, threading.Lock()
        self.said: collections.deque = collections.deque(maxlen=40)
        self.n, self.port, self.srv = 0, port, None

    def start(self) -> bool:
        self.ip = address()
        if not self.ip:
            return False
        me = self

        class Page(http.server.BaseHTTPRequestHandler):
            timeout = 8

            def log_message(self, *a) -> None:
                pass

            def reply(self, code: int, kind: str, body: bytes) -> None:
                self.send_response(code)
                for k, v in (("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                             ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
                             ("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:")):
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self) -> None:
                if self.path != "/":
                    return self.reply(404, "text/plain", b"")
                self.reply(200, "text/html; charset=utf-8", PAGE.encode())

            def do_POST(self) -> None:
                size = self.headers.get("Content-Length", "")
                if self.path != "/m" or not size.isdigit() or int(size) > 20000:
                    return self.reply(404, "text/plain", b"")
                try:
                    m = me.seal.read(self.rfile.read(int(size)).decode("ascii", "replace"))
                except OSError:
                    m = None
                if m is None:
                    return self.reply(403, "text/plain", b"")
                self.reply(200, "application/json", json.dumps(me.seal.close(b"down", me.take(m))).encode())

        class Server(http.server.ThreadingHTTPServer):
            daemon_threads, allow_reuse_address = True, False  # on Windows a reused address would let another program share the port

            def handle_error(self, *a) -> None:
                pass
        try:
            self.srv = Server((self.ip, self.port), Page)
        except OSError:
            return False
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        return True

    def stop(self) -> None:
        if self.srv:
            self.srv.shutdown()
            self.srv.server_close()
            self.srv = None

    def url(self) -> str:
        return f"http://{self.ip}:{self.port}/#{self.key}"

    def say(self, text: str, mood: str = "") -> None:
        text = str(text or "").strip()
        with self.lock:
            if text and (not self.said or self.said[-1]["say"] != text):
                self.n += 1
                self.said.append({"i": self.n, "say": text[:2000], "mood": mood})

    def take(self, m: dict) -> dict:
        who, seq = str(m.get("id"))[:16], m.get("seq")
        with self.lock:
            fresh = m.get("boot") == self.boot and isinstance(seq, int) and seq > self.last.get(who, 0) and (who in self.last or len(self.last) < 8)
            first = fresh and not self.last
            if fresh:
                self.last[who] = seq
        if not fresh:  # an old message, or the program started again: the phone asks once more with the new number
            return {"re": m.get("seq"), "boot": self.boot}
        if first:
            self.seen()
        if m.get("halt"):
            self.put({"halt": 1})
        elif isinstance(m.get("text"), str) and m["text"].strip():
            self.put({"text": m["text"].strip()[:2000]})
        since = m.get("since") if isinstance(m.get("since"), int) else 0
        with self.lock:
            return {"re": seq, "boot": self.boot, "ok": 1, "n": self.n, "new": [x for x in self.said if x["i"] > since or since > self.n]}


class Away(Phone):
    """The same phone from anywhere. The person's own server passes the locked messages on; the key is only in the address on the phone and here."""

    def __init__(self, key: str, put, seen, url: str):
        super().__init__(key, put, seen)
        self.at, self.off, self.turn = url, threading.Event(), ""
        self.path = hmac.digest(bytes.fromhex(key), b"path", "sha256").hex()[:16]  # strangers do not even find the page

    def start(self) -> bool:
        threading.Thread(target=self.wait, daemon=True).start()
        return True

    def wait(self) -> None:
        import away
        pause = 1
        while not self.off.is_set():
            try:
                if not self.turn:
                    turn = str(away.call(self.at, "PUT", f"/relay/{self.path}", PAGE.encode()).get("turn"))
                    if not re.fullmatch(r"[0-9a-f]{16}", turn):
                        raise ValueError
                    self.turn = turn
                    if self.off.is_set():  # closed in the meantime
                        return self.stop()
                got = away.call(self.at, "GET", f"/relay/{self.turn}", wait=30)
                pause = 1
                if self.off.is_set() or not re.fullmatch(r"[0-9a-f]{16}", str(got.get("id"))):
                    continue
                m = self.seal.read(got.get("m"))
                away.call(self.at, "POST", f"/relay/{got['id']}", json.dumps(self.seal.close(b"down", self.take(m))).encode() if m else b"")
            except Exception:  # one strange answer must not end the way. The server or the network is away: slower and slower, and its page may be gone after a new start
                self.turn = ""
                self.off.wait(pause)
                pause = min(60, pause * 2)

    def stop(self) -> None:
        import away
        import screen as s

        def end() -> None:
            try:
                if self.turn:
                    away.call(self.at, "DELETE", f"/relay/{self.turn}")
            except s.Stop:
                pass
        self.off.set()
        threading.Thread(target=end, daemon=True).start()

    def url(self) -> str:
        return f"{self.at}/p/{self.path}/#{self.key}"


def show(url: str) -> subprocess.Popen:
    p = subprocess.Popen([sys.executable, __file__, "show"], stdin=subprocess.PIPE, creationflags=0x08000000, encoding="utf-8")
    p.stdin.write(url + "\n")
    p.stdin.flush()
    return p


def code(url: str):
    import cv2
    from PIL import Image
    im = Image.fromarray(cv2.QRCodeEncoder_create().encode(url)).convert("L")
    return im.resize((im.width * 7, im.height * 7), Image.NEAREST)


def window() -> None:
    import sheet
    url = sys.stdin.readline().strip()
    far = bool(re.search(r"/p/[0-9a-f]{16}/#", url))
    sheet.Sheet(lang.say("Σκάναρε με την κάμερα του κινητού", "Scan with the camera of your phone"),
                (lang.say("Δουλεύει από παντού, όσο αυτός ο υπολογιστής είναι ανοιχτός.\nΌποιος έχει αυτόν τον κωδικό δίνει εντολές εδώ, οπότε μην τον μοιραστείς. Για νέο κωδικό: /server κινητό",
                          "Works from anywhere while this computer is on.\nWhoever has this code can give commands here, so do not share it. For a new code: /server phone") if far else
                 lang.say("Το κινητό πρέπει να είναι στο ίδιο Wi-Fi.\nΌποιος έχει αυτόν τον κωδικό δίνει εντολές στον υπολογιστή, οπότε μην τον στείλεις σε άλλον.",
                         "The phone must be on the same Wi-Fi.\nWhoever has this code can give commands to this computer, so do not share it.")),
                [("yes", lang.say("Κλείσε", "Close"))], lambda _: True, picture=code(url), most=180).root.mainloop()


PAGE = lang.page(Path(__file__).with_name("phone.html").read_text(encoding="utf-8")).replace("LANG", lang.CODE)

if __name__ == "__main__" and sys.argv[1:] == ["show"]:
    window()
