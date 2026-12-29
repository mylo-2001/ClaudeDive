"""/tv: the remote of a TV with Google TV or Android TV (TCL, Sony, Philips, Xiaomi, Chromecast with Google TV...) over the wifi, with the same service that Google's own phone remote uses.
The TV shows a code once and the person writes it here. From then on only that TV, known by its certificate, gets keys. It is a remote and nothing more: no developer mode,
nothing is installed or removed. Only the person's own words press something, never Claude.
The messages follow the open description of the protocol in tronikos/androidtvremote2 (Apache 2.0); this is an own, smaller writing of it."""
from __future__ import annotations

import difflib
import base64
import hashlib
import ipaddress
import os
import re
import secrets
import socket
import ssl
import struct
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

import lang
import screen as s

say = lang.say
HOME = lang.DATA / "tv"
KEYS = {"home": 3, "back": 4, "up": 19, "down": 20, "left": 21, "right": 22, "ok": 23, "louder": 24, "quieter": 25, "power": 26, "pause": 127, "play": 126, "stop": 86, "next": 87, "previous": 88, "rewind": 89, "forward": 90, "mute": 164,
        "channel_up": 166, "channel_down": 167, "settings": 176, "source": 178}
APPS = {"netflix": "https://www.netflix.com/title", "youtube": "https://www.youtube.com", "disney": "https://www.disneyplus.com", "prime": "https://app.primevideo.com", "spotify": "market://launch?id=com.spotify.tv.android", "plex": "plex://",
        "kodi": "market://launch?id=org.xbmc.kodi", "twitch": "twitch://home", "ertflix": "market://launch?id=gr.ert.ertflix", "max": "https://play.max.com", "vlc": "market://launch?id=org.videolan.vlc", "apple tv": "https://tv.apple.com"}
TITLES = {"netflix": r"https://www\.netflix\.com/title/\d{5,12}", "disney": r"https://www\.disneyplus\.com/(?:browse/entity-|series/|movies/)[\w/-]{3,120}", "prime": r"https://(?:app|www)\.primevideo\.com/detail/[\w./-]{5,120}"}
NAMES = {"νετφλιξ": "netflix", "γιουτουμπ": "youtube", "γιουτιουμπ": "youtube", "you tube": "youtube", "ντισνει": "disney", "disney plus": "disney", "disney+": "disney", "prime video": "prime", "amazon prime": "prime", "σποτιφαι": "spotify",
         "τουιτσ": "twitch", "ερτφλιξ": "ertflix", "hbo max": "max", "hbo": "max", "απλ τιβι": "apple tv"}
TV = r"(?:τηλεορασ\w*|τιλεορασ\w*|τηλεωρασ\w*|τηλευρα\w*|tileoras\w*|thleoras\w*|tilevras\w*|thlevras\w*|tilevra|thlevra|τιβι|tv|tele(?:vision)?|fernseher|televis\w+|televisor)"


# ---------- what was said ----------
def parse(raw: str) -> str:
    """'louder|3', 'app|netflix', 'on', 'off', 'find|words' when it is about the TV, else ''."""
    t = re.sub(r"\s+", " ", s.plain(raw)).strip(" .!;,·?")
    t = re.sub(r"^(?:claude|κλοντ),? ", "", t)
    t = " ".join("τηλεοραση" if len(w) > 6 and difflib.get_close_matches(w, ("τηλεοραση", "thleorasi", "tileorasi", "television"), 1, .8) else w for w in t.split())  # written in a hurry
    if not re.search("[α-ω]", t.replace("τηλεοραση", "")) and re.search(r"\b(?:ani|anoi|vale|bale|vlae|klei|kli|s[tb]?[vb]?[ih]se|anaps|d[iuy]nam|[xh]am|paus|sth|stin|mou|paikse|paixe)\w*", t):  # Greek written with Latin letters
        for a, b in ((r"s?th?[ie]?n|stin|sti|sth", "στην"), ("mou", "μου"), ("to", "το"), ("an(?:oi|i|h|oh)(?:ks|x|s|ksi|xi|k)(?:e|eis|ei)", "ανοιξε"), ("na", "να"), ("thelo|thelv|thelw", "θελω"), ("mporeis|mporis|boreis", "μπορεισ"), ("paikse|paixe|pekse", "παιξε"), ("kleise|klise", "κλεισε"), ("svise|sbhse|sbise", "σβησε"), ("anapse|anapsee", "αναψε"), ("dinamose|dynamwse|dunamose", "δυναμωσε"),
                     ("xamilose|xamhlwse|hamilose", "χαμηλωσε"), ("vale|bale|vlae|valeis", "βαλε"), ("pausi|paush", "παυση")):
            t = re.sub(rf"\b(?:{a})\b", b, t)
    t = re.sub(r"^(?:σε παρακαλω|παρακαλω|please|ελα|λοιπον) ", "", t)
    t = re.sub(r"^(?:(?:μπορεισ|θελω|θα ηθελα|γινεται)(?: να)?|να|για|can you|could you|i want you to)(?: μου)? (?=\w)", "", t)
    t = re.sub(r"^(ανοιξ|βαλ|κλεισ|σβησ|αναψ|παιξ|δυναμωσ|χαμηλωσ)εισ\b", r"\1ε", re.sub(r" (?:σε παρακαλω|παρακαλω|please)$", "", t))
    if not re.search(rf"\b{TV}\b", t) or len(t.split()) > 14 or re.search(r"\b(?:αγορ\w*|τιμη|ποια τηλεοραση|φωτογραφ\w*|κειμενο|email|mail|μηνυμα|βρεσ μου|προτειν\w*|buy|price|which tv|article)\b", t):
        return ""
    if re.fullmatch(rf"(?:(?:βγαλε|ανοιξε|δειξε|βαλε|στειλε|show|open|put)(?: (?:το|την|μου|the|my))* )?(?:claude ?dive|κλοντ ?νταιβ|οθονη(?: μου)?|υπολογιστη|laptop|λαπτοπ|screen)(?: μου)? (?:στην|στη|on the|on my|on) {TV}(?: μου)?", t):
        return "screen"
    if (m := re.fullmatch(rf"(?:γραψε|πληκτρολογησε|type|write)(?P<a> (?:στην|στη|on the|on my) {TV}(?: μου)?)? (?P<w>.+?)(?P<b> (?:στην|στη|on the|on my) {TV}(?: μου)?)?", t)) and (m["a"] or m["b"]) and not re.search(rf"\b(?:για|about) (?:την |τη |the )?{TV}", t):
        i = s.plain(raw).find(m["w"])
        return f"write|{raw[i:i + len(m['w'])] if i >= 0 and len(s.plain(raw)) == len(raw) else m['w']}"
    if re.match(r"(?:γραψε|πληκτρολογησε|type|write)\b", t):
        return ""
    who = ""
    if m := re.search(r" (?:με|στο|και (?:βαλε|διαλεξε|πατα)|with|as)(?: (?:το|τον|the))? (?:προφιλ|λογαριασμο|profile|account)(?: (?:του|τησ|of))? ([\w .-]{1,24}?)(?= (?:στην|στη|on) |$)", t):
        who, t = m[1].strip(), t[:m.start()] + t[m.end():]
    bare = re.sub(rf" ?(?:στην|στη|απο την|τησ|την|η|on the|on my|on|the|my|of the)? ?\b{TV}\b(?: μου)?", " ", t)
    bare = re.sub(r"\s+", " ", bare).strip()
    n = re.search(r"\b(\d{1,2})\b", bare)
    times = min(20, int(n[1])) if n else 0
    word = re.sub(r" ?(?:κατα |by )?\b\d{1,2}\b(?: (?:φορεσ|times|σκαλια|βηματα|steps))?", "", bare).strip()
    for what, rule in (("off", r"κλεισε|σβησε|απενεργοποιησε|turn off|switch off|close|shut"), ("on", r"ανοιξε|αναψε|ενεργοποιησε|turn on|switch on"), ("louder", r"δυναμωσε(?: ηχο| τον ηχο)?|πιο δυνατα|ανεβασε(?: τον| την)?(?: ηχο| ενταση)?|louder|volume up|turn up"),
                       ("quieter", r"χαμηλωσε(?: τον)?(?: ηχο)?|πιο σιγα|κατεβασε(?: τον| την)?(?: ηχο| ενταση)?|quieter|volume down|turn down"), ("mute", r"σιγαση|κλεισε (?:τον )?ηχο|ανοιξε (?:τον )?ηχο|βουβα|mute|unmute"),
                       ("pause", r"(?:βαλε |κανε )?παυση|σταματα|σταματησε|pause"), ("play", r"(?:βαλε |πατα )?play|συνεχισε|παιξε|resume"), ("home", r"(?:πηγαινε |γυρνα |βαλε )?(?:στην |την )?αρχικη(?: οθονη)?|go home|home(?: screen)?"),
                       ("back", r"πισω|γυρνα πισω|back|go back"), ("ok", r"οκ|ok|πατα (?:το )?(?:οκ|ok|enter)|select|επιλογη"), ("up", r"πανω|up"), ("down", r"κατω|down"), ("left", r"αριστερα|left"), ("right", r"δεξια|right"),
                       ("next", r"επομενο|next"), ("previous", r"προηγουμενο|previous"), ("forward", r"(?:πηγαινε )?μπροστα|forward|fast forward"), ("rewind", r"(?:πηγαινε )?(?:πιο )?πισω λιγο|rewind"),
                       ("channel_up", r"επομενο καναλι|next channel|channel up"), ("channel_down", r"προηγουμενο καναλι|previous channel|channel down"), ("settings", r"(?:ανοιξε )?(?:τισ )?ρυθμισεισ|(?:open )?settings"),
                       ("source", r"(?:αλλαξε |βαλε )?(?:πηγη|hdmi|εισοδο)|(?:change )?(?:source|input)")):
        if re.fullmatch(rf"(?:(?:πηγαινε|κανε|go) )?(?:{rule})", word):
            return what if what in ("on", "off") else f"{what}|{max(1, times)}"
    if re.fullmatch(r"(?:τι|what)(?: (?:βλεπω|παιζει|ειναι|εχω|am i watching|is (?:playing|on)|is))+(?: τωρα| now)?", bare):
        return "what"
    apps = "|".join(sorted(map(re.escape, [*APPS, *NAMES]), key=len, reverse=True))
    if m := re.fullmatch(rf"(?:ανοιξε|βαλε|παιξε|ξεκινα|open|start|put|play)(?: μου)?(?: (?:στο|απο το|in|on|from) (?P<a>{apps}))?(?: (?:το|τη|την|τον|the))? (?P<t>.+?)(?: (?:στο|απο το|in|on|from) (?P<b>{apps}))?", bare):
        app = NAMES.get(m["a"] or m["b"] or "", m["a"] or m["b"] or "")
        if app in TITLES and len(m["t"]) > 1:
            return f"title|{app}|{m['t'][:80]}" + (f"|{who}" if who else "")
    if m := re.fullmatch(r"(?:ανοιξε|βαλε|παιξε|ξεκινα|τρεξε|open|start|launch|put|play)(?: (?:το|τη|την|μου|the|on))* (.+)", bare):
        near = difflib.get_close_matches(m[1], [*APPS, *NAMES], 1, .78) if len(m[1]) > 4 and m[1] not in NAMES and m[1] not in APPS else []  # "ntflix"
        name = near[0] if near else m[1]
        name = NAMES.get(name, name)
        if name in APPS:
            return f"app|{name}" + (f"|{who}" if who else "")
        if y := re.fullmatch(r"(.+?) (?:στο|απο το|in|on|from) (youtube|γιουτουμπ|γιουτιουμπ)", m[1]):
            return f"find|{y[1]}"
    return ""


# ---------- messages: a few lines of the wire format of protocol buffers ----------
def varint(n: int) -> bytes:
    out = b""
    while n > 127:
        out += bytes([n & 127 | 128])
        n >>= 7
    return out + bytes([n])


def field(i: int, v) -> bytes:
    if isinstance(v, int):
        return varint(i << 3) + varint(v)
    v = v.encode() if isinstance(v, str) else v
    return varint(i << 3 | 2) + varint(len(v)) + v


def fields(b: bytes) -> dict[int, list]:
    out, at = {}, 0

    def number() -> int:
        nonlocal at
        n = k = 0
        while True:
            c = b[at]
            at += 1
            n |= (c & 127) << k
            k += 7
            if c < 128:
                return n
            if k > 63:
                raise ValueError
    while at < len(b):
        tag = number()
        kind = tag & 7
        if kind == 0:
            v = number()
        elif kind == 2:
            n = number()
            if n > len(b) - at:
                raise ValueError
            v, at = b[at:at + n], at + n
        elif kind in (1, 5):
            n = 8 if kind == 1 else 4
            v, at = b[at:at + n], at + n
        else:
            raise ValueError
        out.setdefault(tag >> 3, []).append(v)
    return out


# ---------- a key and a certificate of its own, without another package ----------
def der(tag: int, *parts: bytes) -> bytes:
    b = b"".join(parts)
    n = len(b)
    size = bytes([n]) if n < 128 else bytes([0x80 | (len(x := n.to_bytes((n.bit_length() + 7) // 8, "big")))]) + x
    return bytes([tag]) + size + b


def whole(n: int) -> bytes:
    return der(2, n.to_bytes(n.bit_length() // 8 + 1, "big"))


def prime(bits: int) -> int:
    small = [p for p in range(3, 2000, 2) if all(p % q for q in range(3, int(p ** .5) + 1, 2))]
    while True:
        n = secrets.randbits(bits) | 3 << bits - 2 | 1
        if any(n % p == 0 for p in small) or (n - 1) % 65537 == 0:
            continue
        d, r = n - 1, 0
        while d % 2 == 0:
            d, r = d // 2, r + 1
        for _ in range(40):
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1):
                continue
            if not any((x := x * x % n) == n - 1 for _ in range(r - 1)):
                break
        else:
            return n


def paper() -> tuple[Path, Path]:
    """The files with the certificate and the key of this computer; made once, readable only in the person's own folder."""
    cert, key = HOME / "cert.pem", HOME / "key.pem"
    if not cert.is_file() or not key.is_file():
        HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
        p, q, e = prime(1024), prime(1024), 65537
        n, d = p * q, pow(e, -1, (p - 1) * (q - 1))
        rsa, sha = der(0x30, der(6, bytes.fromhex("2a864886f70d010101")), der(5)), der(0x30, der(6, bytes.fromhex("2a864886f70d01010b")), der(5))
        name = der(0x30, der(0x31, der(0x30, der(6, bytes.fromhex("550403")), der(12, b"ClaudeDive"))))
        day = lambda t: der(0x18, time.strftime("%Y%m%d%H%M%SZ", time.gmtime(t)).encode())
        body = der(0x30, der(0xA0, whole(2)), whole(secrets.randbits(63) | 1), sha, name, der(0x30, day(time.time() - 86400), day(time.time() + 3650 * 86400)), name, der(0x30, rsa, der(3, b"\0", der(0x30, whole(n), whole(e)))))
        mark = der(0x30, der(0x30, der(6, bytes.fromhex("608648016503040201")), der(5)), der(4, hashlib.sha256(body).digest()))
        sign = pow(int.from_bytes(b"\0\1" + b"\xff" * (256 - 3 - len(mark)) + b"\0" + mark, "big"), d, n).to_bytes(256, "big")
        pem = lambda what, b: f"-----BEGIN {what}-----\n" + "\n".join(re.findall(".{1,64}", base64.b64encode(b).decode())) + f"\n-----END {what}-----\n"
        key.unlink(missing_ok=True)
        with open(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="ascii") as f:  # nobody else on this computer reads it
            f.write(pem("RSA PRIVATE KEY", der(0x30, whole(0), whole(n), whole(e), whole(d), whole(p), whole(q), whole(d % (p - 1)), whole(d % (q - 1)), whole(pow(q, -1, p)))))
        cert.write_text(pem("CERTIFICATE", der(0x30, body, sha, der(3, b"\0", sign))), encoding="ascii")
    return cert, key


def public(cert: bytes) -> tuple[bytes, bytes]:
    """Modulus and exponent of a certificate, as bytes without leading zeros."""
    i = cert.index(bytes.fromhex("06092a864886f70d010101"))  # "this is an RSA key"; the key itself comes after it
    at = i + 11 + 2
    if cert[at] != 3:
        raise ValueError

    def size(at: int) -> tuple[int, int]:
        n = cert[at]
        return (n, at + 1) if n < 128 else (int.from_bytes(cert[at + 1:at + 1 + (n & 127)], "big"), at + 1 + (n & 127))
    _, at = size(at + 1)
    _, at = size(at + 2)  # over the zero of the bit string and the tag of the sequence
    out = []
    for _ in range(2):
        n, at = size(at + 1)
        out.append(cert[at:at + n].lstrip(b"\0"))
        at += n
    return out[0], out[1]


# ---------- the line to the TV ----------
class Line:
    def __init__(self, host: str, port: int, known: str = ""):
        c = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        c.check_hostname, c.verify_mode = False, ssl.CERT_NONE  # a TV has no certificate of an authority: the one it showed when the code was written is the only good one
        c.load_cert_chain(*map(str, paper()))
        raw = socket.create_connection((host, port), 5)
        try:
            self.k = c.wrap_socket(raw)
        except OSError:
            raw.close()
            raise
        self.cert, self.buf = self.k.getpeercert(True), b""
        if known and hashlib.sha256(self.cert).hexdigest() != known:
            self.close()
            raise s.Stop(say("Σε αυτή τη διεύθυνση απαντάει άλλη συσκευή, δεν της στέλνω κάτι. Γράψε /τηλεόραση νέα", "Another device answers at this address, I send it nothing. Write /tv new"))

    def send(self, b: bytes) -> None:
        self.k.sendall(varint(len(b)) + b)

    def get(self, wait: float) -> dict[int, list] | None:
        """The next message; None when nothing came."""
        end = time.time() + wait
        while True:
            for i in range(1, min(4, len(self.buf)) + 1):
                if self.buf[i - 1] < 128:
                    n = sum((c & 127) << 7 * j for j, c in enumerate(self.buf[:i]))
                    if len(self.buf) >= i + n:
                        one, self.buf = self.buf[i:i + n], self.buf[i + n:]
                        return fields(one)
                    break
            left = end - time.time()
            if left <= 0:
                return None
            self.k.settimeout(left)
            try:
                got = self.k.recv(8192)
            except TimeoutError:
                return None
            if not got or len(self.buf) > 200_000:
                raise OSError("closed")
            self.buf += got

    def close(self) -> None:
        try:
            self.k.close()
        except OSError:
            pass


class Pairing:
    """From 'show the code' until the code is written."""

    def __init__(self, host: str, name: str):
        self.host, self.name, self.at = host, name, time.time()
        self.line = Line(host, 6467)
        self.say_(10, field(1, "atvremote") + field(2, "ClaudeDive"))
        self.hear(11)
        code = field(1, 3) + field(2, 6)
        self.say_(20, field(1, code) + field(3, 1))
        self.hear(20)
        self.say_(30, field(1, code) + field(2, 1))
        self.hear(31)

    def say_(self, i: int, body: bytes) -> None:
        self.line.send(field(1, 2) + field(2, 200) + field(i, body))

    def hear(self, i: int) -> None:
        got = self.line.get(10)
        if not got or got.get(2, [0])[0] != 200 or i not in got:
            raise OSError("pairing")

    def finish(self, code: str) -> str:
        """The fingerprint of the TV, when the code is right."""
        mine = ssl.PEM_cert_to_DER_cert(paper()[0].read_text(encoding="ascii"))
        h = hashlib.sha256(b"".join((*public(mine), *public(self.line.cert), bytes.fromhex(code[2:])))).digest()
        if h[0] != int(code[:2], 16):
            raise s.Stop(say("Δεν είναι αυτός ο κωδικός, δες τον ξανά στην τηλεόραση", "This is not the code, look at the TV again"))
        self.say_(40, field(1, h))
        self.hear(41)
        return hashlib.sha256(self.line.cert).hexdigest()


def talk(tv: dict, do) -> dict:
    """Opens the line, answers its greeting and lets do(line, state) send. state: on, volume, max, muted."""
    line, state = Line(tv["host"], 6466, tv["cert"]), {"on": None}
    try:
        def hear(wait: float, until=lambda: False) -> None:
            end = time.time() + wait
            while time.time() < end and not until():
                got = line.get(end - time.time())
                if got is None:
                    return
                if 1 in got:
                    code = fields(got[1][0]).get(1, [622])[0]
                    line.send(field(1, field(1, code & 0b1001100011) + field(2, field(3, 1) + field(4, "1") + field(5, "atvremote") + field(6, "1.0.0"))))
                elif 2 in got:
                    line.send(field(2, field(1, 0b1001100011)))
                elif 8 in got:
                    line.send(field(9, field(1, fields(got[8][0]).get(1, [0])[0])))
                elif 40 in got:
                    state["on"] = bool(fields(got[40][0]).get(1, [0])[0])
                elif 20 in got:  # which app is in front, and the numbers of its text field
                    v = fields(got[20][0])
                    app = fields(v.get(1, [b""])[0])
                    state.update(app=app.get(12, [b""])[0].decode("utf-8", "ignore")[:80], ime=app.get(1, [0])[0], place=fields(v.get(2, [b""])[0]).get(1, [0])[0])
                elif 22 in got:
                    state["place"] = fields(fields(got[22][0]).get(2, [b""])[0]).get(1, [0])[0]
                elif 50 in got:
                    v = fields(got[50][0])
                    state.update(max=v.get(6, [0])[0], volume=v.get(7, [0])[0], muted=bool(v.get(8, [0])[0]))
        hear(6, lambda: state["on"] is not None)
        if state["on"] is None:
            raise OSError("no greeting")
        do(line, state, hear)
        try:
            hear(.7)
        except OSError:
            pass  # everything was sent already
        return state
    finally:
        line.close()


def press(line: Line, what: str, times: int = 1, check=lambda: None) -> None:
    for i in range(times):
        check()
        line.send(field(10, field(1, KEYS[what]) + field(2, 3)))
        if i + 1 < times:
            time.sleep(.12)


# ---------- finding one ----------
def look() -> list[tuple[str, str]]:
    """(address, name) of the TVs in the person's own network that have this remote."""
    got: dict[str, str] = {}
    for ip in {i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)}:
        if not ipaddress.ip_address(ip).is_private or ip.startswith("169.254"):
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as k:
            try:
                k.bind((ip, 0))
                for _ in range(2):
                    for st in ("urn:dial-multiscreen-org:service:dial:1", "urn:schemas-upnp-org:device:MediaRenderer:1"):
                        k.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {st}\r\n\r\n'.encode(), ("239.255.255.250", 1900))
                end = time.time() + 3.2
                while (left := end - time.time()) > 0:
                    k.settimeout(left)
                    d, a = k.recvfrom(4096)
                    if a[0] in got or not ipaddress.ip_address(a[0]).is_private:
                        continue
                    where = re.search(rb"(?im)^location:\s*(http://\S+)", d)
                    got[a[0]] = title(where[1].decode("ascii", "ignore"), a[0]) if where else ""
            except OSError:
                pass
    out = []
    for ip, name in got.items():
        with socket.socket() as c:
            c.settimeout(.8)
            if c.connect_ex((ip, 6466)) == 0:
                out.append((ip, name or ip))
    return out


def title(url: str, ip: str) -> str:
    import local

    def read() -> str:
        with urllib.request.build_opener(urllib.request.ProxyHandler({}), local.Stay).open(url, timeout=3) as f:
            return f.read(60_000).decode("utf-8", "ignore")
    try:
        if urllib.parse.urlsplit(url).hostname != ip:
            return ""
        x = local.within(3.5, read)
    except (OSError, ValueError):
        return ""
    one = lambda t: "".join(c for c in (re.search(f"<{t}>([^<]{{1,60}})<", x) or ["", ""])[1] if c.isprintable()).strip()
    return " ".join(dict.fromkeys(f"{one('manufacturer')} {one('modelName')}".split()))[:50]


WAITS: list[Pairing] = []
BUSY = threading.Lock()  # one code at a time


def seek(live, app: str, name: str) -> str:
    """The page of a film or series in that service, found by Claude with a web search; '' when it is not sure. Only an address of the service itself is taken."""
    import crew
    known = live.keep["tv"].setdefault("titles", {})
    if (k := f"{app}|{s.plain(name)}") in known:
        return known[k]
    live.show(say("Το βρίσκω", "Finding it"), "work")
    out, turn = {}, live.turn
    crew.worker(0, {"web": True, "task": f"Find the page of the film or series “{name}” on {app}. Answer with its address only, nothing else, in the form of this pattern: {TITLES[app]} . "
                                         "When there are several, the best known one. When you are not sure that the number belongs to it, answer only: none"}, lambda *a: None, lambda: turn == live.turn, out)
    m = re.search(TITLES[app], re.sub(r"netflix\.com/[a-z]{2}(?:-[a-z]{2})?/title", "netflix.com/title", out.get(0, "")))
    if m:
        live.keep["tv"]["titles"] = dict([*known.items(), (k, m[0])][-60:])
        live.save()
    return m[0] if m else ""


def cast(live) -> None:
    """The TV as a second screen: Windows shows its own list and the person chooses there. Then the creature, its messages and the mouse are on the TV like on any screen."""
    import laptop
    laptop.tap(0x5B, 0x4B)
    live.answer(say("Διάλεξε την τηλεόραση από τη λίστα των Windows. Μετά πες «βάλε τις οθόνες δίπλα δίπλα» και με σέρνεις εκεί. Για τέλος πάτα Win+K, Αποσύνδεση.\nΑν δεν φαίνεται στη λίστα, δεν δέχεται ασύρματη οθόνη, και θέλει καλώδιο HDMI.",
                    "Choose the TV in the list of Windows. Then say “extend the screens” and drag me there. To end it press Win+K, Disconnect.\nWhen it is not in the list, it takes no wireless screen and needs an HDMI cable."), hold=25)


def pair(live, agreed: bool = False) -> None:
    """The TV shows a code and our window takes it. agreed: they turned it on in the permissions a moment ago, which is the yes."""
    import tvcode
    if BUSY.locked():
        return
    with BUSY:
        turn = live.turn
        live.show(say("Ψάχνω την τηλεόραση", "Looking for the TV"), "work")
        some = look()
        if turn != live.turn or not live.allowed("tv"):
            raise s.Stop("")
        if not some:
            raise s.Stop(say("Δεν βρήκα τηλεόραση με Google TV στο wifi. Είναι ανοιχτή και στο ίδιο δίκτυο;", "I found no TV with Google TV in the wifi. Is it on and in the same network?"))
        host, name = some[0]
        if len(some) > 1:  # which one: the first that gets a yes
            agreed = False
        if not agreed:
            host, name = next((x for x in some[:3] if live.sure("tv", x[1], say("Θα δείξει έναν κωδικό στην οθόνη της, για να γίνει το ClaudeDive τηλεχειριστήριό της", "It will show a code on its screen, so that ClaudeDive becomes its remote"))), ("", ""))
        if not host:
            raise s.Stop(say("Εντάξει, δεν τη συνέδεσα", "All right, not connected"))
        drop()
        try:
            WAITS.append(Pairing(host, name))
        except (OSError, ValueError):
            raise s.Stop(say("Η τηλεόραση δεν δέχτηκε τη σύνδεση, δοκίμασε ξανά", "The TV did not accept the connection, try again")) from None
        if turn != live.turn:
            drop()
            raise s.Stop("")
        try:
            done = tvcode.ask(name, lambda code: take(live, code), lambda: turn == live.turn)
        except (OSError, ValueError):
            raise s.Stop(say("Ο κωδικός έληξε. Γράψε /τηλεόραση νέα", "The code is over. Write /tv new")) from None
        finally:
            drop()
        live.show(say("Η τηλεόραση συνδέθηκε!", "The TV is connected!") if done else say("Δεν συνδέθηκε η τηλεόραση", "The TV is not connected"), "done" if done else "stop")


def take(live, code: str) -> bool:
    """False when it is not the code; the TV goes on showing it."""
    p = WAITS[-1]
    try:
        cert = p.finish(code)
    except s.Stop:
        return False
    live.keep["tv"] = {"host": p.host, "name": p.name, "cert": cert}
    live.save()
    return True


def profiles(live, app: str, words: str) -> None:
    """Their order on the screen, from the left, told once: the remote sends no picture of the TV."""
    tv = live.keep.get("tv")
    names_ = [x.strip(" «»\"'")[:24] for x in re.split(r",|\s+και\s+|\s+and\s+", words) if x.strip(" «»\"'")][:8]
    if not tv or not names_ or app not in APPS:
        raise s.Stop(say("Πες π.χ. /τηλεόραση τα προφίλ στο Netflix είναι Βασίλης, Μαρία, Παιδιά", "Say for example /tv the profiles in Netflix are Anna, Tom, Kids"))
    tv["profiles"] = {**tv.get("profiles", {}), app: names_}
    live.save()
    live.answer(say(f"Από αριστερά: {', '.join(names_)}. Πες «άνοιξε το {app.title()} στην τηλεόραση με το προφίλ {names_[0]}»", f"From the left: {', '.join(names_)}. Say “open {app.title()} on the TV with the profile {names_[0]}”"), hold=12)


def later(live, app: str, words: str) -> None:
    """What is pressed after an app has opened, like the profile in Netflix: 'right 2 and ok'. The TV cannot be seen from here, so the person counts the places."""
    tv = live.keep.get("tv")
    if not tv or app not in APPS:
        raise s.Stop(say("Σύνδεσε πρώτα την τηλεόραση, και πες μια εφαρμογή που ξέρω", "Connect the TV first, and name an app I know"))
    steps, way = [], {"δεξια": "right", "right": "right", "αριστερα": "left", "left": "left", "πανω": "up", "up": "up", "κατω": "down", "down": "down", "οκ": "ok", "ok": "ok"}
    for w, n in re.findall(r"([a-zα-ω]+)(?: (\d{1,2}))?", words):
        if w in way:
            steps.append([way[w], max(1, min(12, int(n or 1)))])
        elif w not in ("και", "and", "μετα", "then", "φορεσ", "times", "φορα"):
            raise s.Stop(say("Πες π.χ. /τηλεόραση όταν ανοίγεις το Netflix πάτα δεξιά 2 και οκ", "Say for example /tv when you open Netflix press right 2 and ok"))
    tv["after"] = {**tv.get("after", {}), app: steps[:12]}
    live.save()
    live.answer(say(f"Μόλις ανοίγει το {app.title()} θα πατάω: ", f"When {app.title()} opens I will press: ") + ", ".join(f"{a} {n}" for a, n in steps) if steps else say("Δεν θα πατάω κάτι μετά", "I will press nothing after it"))


def drop() -> None:
    while WAITS:
        WAITS.pop().line.close()


def rows(live) -> list[list[str]]:
    if not live.keep.get("tv"):
        return [[say("Σύνδεσε την τηλεόραση", "Connect the TV"), say("Google TV ή Android TV, στο ίδιο wifi", "Google TV or Android TV, in the same wifi"), "new"]]
    return [[n.title(), say("Άνοιξε το στην τηλεόραση", "Open it on the TV"), n] for n in APPS] + [[say("Άναψε", "Turn on"), "", "on"], [say("Σβήσε", "Turn off"), "", "off"], [say("Αρχική", "Home"), "", "home"], [say("Παύση", "Pause"), "", "pause"], [say("Πιο δυνατά", "Louder"), "", "louder"],
                                                                                                          [say("Πιο σιγά", "Quieter"), "", "quieter"], [say("Η οθόνη μου στην τηλεόραση", "My screen on the TV"), say("Σαν δεύτερη οθόνη, μαζί με το ζωάκι", "As a second screen, with the creature"), "screen"], [say("Άλλη τηλεόραση", "Another TV"), "", "new"], [say("Αποσύνδεση", "Disconnect"), "", "forget"]]


def about(raw: str) -> bool:
    """An order for the TV that no rule knows: it names the TV as a place or a thing to work, and is not about buying one or writing of one."""
    t = s.plain(raw)
    return bool(re.search(rf"\b(?:στην|στη|στιν|την|τησ|stin|sthn|sti|thn|tin|ths|tis|on (?:the|my)|the|my) {TV}\b", t)) and len(t.split()) < 25 and not re.search(
        r"\b(?:αγορ\w*|τιμ\w*|φωτογραφ\w*|κειμενο\w*|e?-?mail|μηνυμα\w*|βρεσ|ποια|προτειν\w*|καλυτερ\w*|φθην\w*|επισκευ\w*|buy|price|cheap|best|which|article|repair|agora\w*|timh)\b", t)


RULES = """You turn what a person says into ONE order for the remote control of their Google TV. They write Greek, English, both mixed, Greek with Latin letters, often misspelled, or a microphone wrote it badly.
Answer with one line and nothing else, one of:
app|NAME   open an app; NAME is one of: %s
app|NAME|PROFILE   the same, and then the profile with this name
title|APP|NAME OF THE FILM OR SERIES   only for APP netflix, disney or prime
find|WORDS   search a video on YouTube
on   off   what (what is playing)   screen (the computer's screen on the TV)
%s   each followed by |HOW MANY TIMES, for example louder|3
?   when it is something else than working this TV

It is always about the TV, so take the most likely meaning; read strange words aloud, they sound like the real ones ("ouan pis" is One Piece, "klisthn" is κλείσ' την: off).
"πιο δυνατά ρε δεν ακούω" -> louder|3    "mporeis na patiseis pafsi" -> pause|1    "pigene mia piso" -> back|1    "vale to stranger things" -> title|netflix|Stranger Things
"vale mou to X sto netflix me to profil anna" -> title|netflix|X|anna    buying something, or a question that is not about this TV -> ?"""


def guess(live, text: str) -> str:
    """Claude reads what no rule knows and names one order. Only an order from the list counts."""
    turn = live.turn
    live.show(say("Το σκέφτομαι", "Thinking"), "work")
    got = __import__("once").ask(RULES % (", ".join(APPS), " ".join(KEYS)), text[:300], lambda: turn == live.turn, wait=25)
    got = re.sub(r"\s*\|\s*", "|", (got.strip().splitlines() or [""])[0].strip(" `"))
    if (m := re.fullmatch(r"app\|(netflix|disney|prime)\|([^|\n]+)\|([^|\n]+)", got)):  # a film and a profile, only named wrongly
        got = f"title|{m[1]}|{m[2]}|{m[3]}"
    got = "off" if got.partition("|")[0] in ("close", "power") else got
    what, _, arg = got.partition("|")
    if what in ("on", "off", "what", "screen") and not arg:
        return what
    if what in KEYS and (not arg or re.fullmatch(r"\d{1,2}", arg)):
        return f"{what}|{min(20, max(1, int(arg or 1)))}"
    if what == "app" and re.fullmatch(r"[a-z ]+(?:\|[\w .-]{1,24})?", arg) and arg.split("|")[0] in APPS:
        return got
    if what == "title" and re.fullmatch(r"(?:netflix|disney|prime)\|[^|\n]{2,80}(?:\|[\w .-]{1,24})?", arg) or what == "find" and re.fullmatch(r"[^|\n]{2,80}", arg):
        return got
    return ""


def do(live, text: str) -> None:
    raw = text.strip()
    t = s.plain(raw)
    turn = live.turn
    if not live.allowed("tv"):
        live.permit()
        raise s.Stop(say("Άνοιξε την «Τηλεόραση» στις άδειες", "Turn on “TV” in the permissions"))
    if t in ("new", "νεα", "αλλη", "connect", "συνδεσε", "συνδεση"):
        return pair(live)
    if m := re.fullmatch(r"(?:οταν ανοιγ\w+|μετα|when (?:you )?open(?:ing)?|after)(?: (?:το|the))? ([\w+ ]+?),? (?:να )?(?:πατα\w*|πατησε|press|τιποτα|nothing) ?(.*)", t):
        return later(live, NAMES.get(m[1], m[1]), m[2])
    if m := re.fullmatch(r"(?:τα |the )?(?:προφιλ|profiles?)(?: (?:στο|του|in|of)(?: (?:the))?)? ([\w+]+)(?: (?:ειναι|are|is))?:? (.+)", t):
        i = t.find(m[2], m.start(2))
        return profiles(live, NAMES.get(m[1], m[1]), raw[i:] if len(raw) == len(t) else m[2])
    if t in ("forget", "αποσυνδεση", "ξεχασε", "disconnect"):
        live.keep.pop("tv", None)
        live.save()
        return live.show(say("Την ξέχασα", "Forgotten"), "done")
    tv = live.keep.get("tv")
    if not tv:
        return pair(live)
    if not t:
        return live.answer(say(f"Είμαι συνδεδεμένο με την {tv['name']}. Πες «άνοιξε το Netflix στην τηλεόραση», «παύση στην τηλεόραση», «σβήσε την τηλεόραση»", f"Connected to {tv['name']}. Say “open Netflix on the TV”, “pause the TV”, “turn off the TV”"), hold=12)
    how = raw if re.fullmatch(r"(?:on|off|screen|what|title\|.+|find\|.+|write\|.+|app\|.+|\w+\|\d+)", raw) else "screen" if t in ("screen", "οθονη") else NAMES.get(t, t) in APPS and f"app|{NAMES.get(t, t)}" or t in KEYS and f"{t}|1" or t in ("on", "off") and t or parse(f"{raw} στην τηλεοραση") or parse(raw) or guess(live, raw)
    if not how:
        return live.answer(say("Δεν κατάλαβα τι θέλεις στην τηλεόραση. Πες π.χ. «άνοιξε το Netflix», «βάλε το One Piece στο Netflix», «δυνάμωσε 3», «παύση», «σβήσε»", "I did not understand what you want on the TV. Say for example “open Netflix”, “put One Piece on Netflix”, “louder 3”, “pause”, “turn off”"))
    what, _, arg = how.partition("|")
    if what not in KEYS and what not in ("on", "off", "screen", "what", "title", "find", "write", "app") or what == "app" and arg.split("|")[0] not in APPS or what == "title" and arg.split("|")[0] not in TITLES:
        raise s.Stop(say("Δεν το ξέρω για την τηλεόραση. Γράψε /τηλεόραση για να δεις τι μπορώ", "I do not know this for the TV. Write /tv to see what I can do"))
    if what == "screen":
        return cast(live)
    last = tv.get("last") or {}
    if what == "what":
        return live.answer((say(f"Το τελευταίο που έβαλα εγώ: {last['name']}, στις {time.strftime('%H:%M', time.localtime(last['at']))}. ", f"The last thing I put on: {last['name']}, at {time.strftime('%H:%M', time.localtime(last['at']))}. ") if last else "")
                           + say("Η τηλεόραση δεν λέει τι παίζει, οπότε δεν ξέρω αν το άλλαξες.", "The TV does not tell what plays, so I do not know if you changed it."), hold=12)
    link = ""
    if what == "title":
        app, _, more = arg.partition("|")
        name, _, who = more.partition("|")
        if s.plain(name) == last.get("name") and time.time() - last.get("at", 0) < 3 * 3600 and not live.sure("again", name, say(
                f"Το έβαλα ήδη στις {time.strftime('%H:%M', time.localtime(last['at']))}. Να το ανοίξω από την αρχή;", f"I already put it on at {time.strftime('%H:%M', time.localtime(last['at']))}. Open it again?")):
            raise s.Stop(say("Εντάξει, το αφήνω όπως είναι", "All right, I leave it"))
        link = seek(live, app, name)
        if not link:
            raise s.Stop(say(f"Δεν βρήκα με σιγουριά το «{name}» στο {app.title()}", f"I did not surely find “{name}” on {app.title()}"))
        what, arg = "app", f"{app}|{who}"
    if what == "write" and s.hush(arg):
        raise s.Stop(say("Αυτό μοιάζει με κωδικό. Γράψ' το εσύ με το τηλεχειριστήριο", "This looks like a password. Write it yourself with the remote"))

    def check() -> None:
        if turn != live.turn or not live.allowed("tv"):
            raise s.Stop("")

    def go(line, state, hear) -> None:
        if what in ("on", "off"):
            if state["on"] != (what == "on"):
                press(line, "power", check=check)
                try:
                    hear(3, lambda: state["on"] == (what == "on"))
                except (OSError, s.Stop):
                    if what == "on" or turn != live.turn:
                        raise
                    state["on"] = False  # a TV that goes off may close the line at once, and then it did what was asked
            return
        if not state["on"]:
            press(line, "power", check=check)
            hear(6, lambda: state["on"])
            time.sleep(1.5)
        if what == "app":
            app, _, who = arg.partition("|")
            steps = tv.get("after", {}).get(app)
            if who:
                row = [s.plain(x) for x in tv.get("profiles", {}).get(app, [])]
                at = next((i for i, x in enumerate(row) if x == s.plain(who)), next((i for i, x in enumerate(row) if s.plain(who) in x), -1))
                if at < 0:
                    raise s.Stop(say(f"Πες μου μία φορά τη σειρά: /τηλεόραση τα προφίλ στο {app.title()} είναι …", f"Tell me their order once: /tv the profiles in {app.title()} are …"))
                steps = [["left", 8], *([["right", at]] if at else []), ["ok", 1]]  # from the left end, because the TV begins at the one that was used last
            check()
            line.send(field(90, field(1, APPS[app])))
            if link and not steps:
                hear(tv.get("slow", 9))
            if steps:
                hear(tv.get("slow", 9))  # the app needs its time until the profiles are there
                for key, n in steps:
                    press(line, key, n, check=check)
                    hear(.5)
            if link:  # first the app and its profile, then the page itself
                hear(4 if steps else .5)
                check()
                line.send(field(90, field(1, link)))
        elif what == "write":
            hear(1.2, lambda: state.get("place"))
            if not state.get("place"):
                raise s.Stop(say("Πήγαινε πρώτα στο πεδίο αναζήτησης της τηλεόρασης και πες το ξανά", "Go to the search field of the TV first and say it again"))
            text = arg[:200]
            check()
            line.send(field(21, field(1, state.get("ime", 0)) + field(2, state["place"]) + field(3, field(1, 1) + field(2, field(1, len(text)) + field(2, len(text)) + field(3, text)))))
        elif what == "find":
            line.send(field(90, field(1, "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(arg[:120]))))
        else:
            press(line, what, min(20, int(arg or 1)), check=check)
    try:
        state = talk(tv, go)
    except (OSError, ValueError, IndexError, struct.error):
        for host, _ in look():  # the router may have given it another address
            if host != tv["host"]:
                try:
                    state = talk({**tv, "host": host}, go)
                except (OSError, ValueError, IndexError, s.Stop):
                    continue
                tv["host"] = host
                live.save()
                break
        else:
            raise s.Stop(say("Δεν απαντάει η τηλεόραση. Είναι στο ίδιο wifi;", "The TV does not answer. Is it in the same wifi?")) from None
    if link:
        tv["last"] = {"name": s.plain(name), "at": time.time()}
        live.save()
    if what in ("on", "off") and state["on"] != (what == "on"):
        raise s.Stop(say("Της το έστειλα, αλλά δεν άλλαξε", "I sent it, but nothing changed"))
    live.show((say(f"Ήχος {state['volume']} από {state['max']}", f"Volume {state['volume']} of {state['max']}") if what in ("louder", "quieter") and state.get("max") else say("Έγινε στην τηλεόραση", "Done on the TV"))[:34], "done")
