"""A short hello when something is connected: headphones, a phone, a drive, a monitor, the charger, another Wi-Fi. Windows is asked a few small questions every two seconds, here on this computer:
Claude never hears about it, nothing is spent, and no name is kept anywhere. The names are only shown; they are written by whoever made the device."""
from __future__ import annotations

import ctypes
import random
import re
import threading
import time
from ctypes import wintypes as w

import lang
import screen as s

say = lang.say
EVERY = 2.0


class DAY(ctypes.Structure):
    _fields_ = [(n, w.WORD) for n in "abcdefgh"]


class FOUND(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("address", ctypes.c_ulonglong), ("kind", ctypes.c_ulong), ("connected", w.BOOL), ("remembered", w.BOOL), ("trusted", w.BOOL), ("seen", DAY), ("used", DAY), ("name", w.WCHAR * 248)]


class ASK(ctypes.Structure):
    _fields_ = [("size", w.DWORD), ("trusted", w.BOOL), ("remembered", w.BOOL), ("unknown", w.BOOL), ("connected", w.BOOL), ("search", w.BOOL), ("most", ctypes.c_ubyte), ("radio", w.HANDLE)]


class POWER(ctypes.Structure):
    _fields_ = [("plug", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("percent", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("left", w.DWORD), ("full", w.DWORD)]


def tidy(name: str, most: int = 22) -> str:
    """A name from outside: one short line, and nothing when it looks like a secret."""
    name = " ".join("".join(c if c.isprintable() else " " for c in name).split())
    return "" if s.hush(name) else name if len(name) <= most else name[:most - 1].rstrip() + "…"


LIB: list = [None]  # loaded once


def bluetooth() -> dict[str, str]:
    """What is connected now; no search for new devices."""
    out: dict[str, str] = {}
    try:
        b = LIB[0] = LIB[0] or ctypes.WinDLL("bthprops.cpl")
    except OSError:
        return out
    b.BluetoothFindFirstDevice.restype = ctypes.c_void_p
    ask, one = ASK(ctypes.sizeof(ASK), 0, 0, 0, 1, 0, 0, None), FOUND()
    one.size = ctypes.sizeof(FOUND)
    h = b.BluetoothFindFirstDevice(ctypes.byref(ask), ctypes.byref(one))
    if not h:
        return out
    try:
        while len(out) < 20:
            if one.connected:
                major, minor = one.kind >> 8 & 31, one.kind >> 2 & 63
                kind = "speaker" if major == 4 and minor in (5, 7, 8, 10) else {4: "ears", 2: "phone"}.get(major) or ("pad" if major == 5 and minor & 15 in (1, 2) else "keys" if major == 5 and minor & 16 else "mouse" if major == 5 and minor & 32 else "blue")
                out[f"bt:{one.address:x}"] = f"{kind}|{one.name}"
            if not b.BluetoothFindNextDevice(ctypes.c_void_p(h), ctypes.byref(one)):
                break
    finally:
        b.BluetoothFindDeviceClose(ctypes.c_void_p(h))
    return out


def drives() -> dict[str, str]:
    k, out = ctypes.windll.kernel32, {}
    for i in range(26):
        if k.GetLogicalDrives() >> i & 1 and k.GetDriveTypeW(f"{chr(65 + i)}:\\") == 2:
            out[f"usb:{chr(65 + i)}"] = f"drive|{chr(65 + i)}:"
    return out


def power() -> dict[str, str]:
    p = POWER()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p))
    return {"plug": f"plug|{p.percent}%"} if p.plug == 1 and p.flag != 128 and p.percent <= 100 else {}


class Nets:
    """The names of the networks in use, from Windows itself: it needs no location permission."""

    def __init__(self):
        import win32com.client
        self.m = win32com.client.Dispatch("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}")

    def now(self) -> dict[str, str]:
        import pythoncom
        try:
            return {f"net:{n}": f"net|{n}" for x in self.m.GetNetworks(1) if x.IsConnectedToInternet and (n := x.GetName()) and not re.search(r"vethernet|virtual|unidentified|μη αναγνωρισ", n, re.I)}
        except pythoncom.com_error:
            return {}


def words(kind: str, name: str, came: bool) -> str:
    n = tidy(name)
    lines = {
        ("ears", True): [say("Σ’ ακούω στα ακουστικά!", "I am in your ears now!"), say("Ακουστικά μέσα. Χορεύουμε;", "Headphones on. Shall we dance?"), say("Τώρα μόνο εμείς οι δύο", "Just the two of us now")],
        ("ears", False): [say("Έφυγαν τα ακουστικά. Χαμηλά!", "Headphones gone. Volume down!"), say("Ακουστικά εκτός. Μας ακούν όλοι", "Headphones off. All can hear us")],
        ("speaker", True): [say("Ηχείο έτοιμο. Συγγνώμη, γείτονες", "Speaker ready. Sorry, neighbours"), say("Μεγάλος ήχος, μικρός κάβουρας", "Big sound, small crab")],
        ("phone", True): [say("Γεια σου, κινητό!", "Hello, phone!"), say("Το κινητό ήρθε στην παρέα", "The phone joined us")],
        ("pad", True): [say("Χειριστήριο! Ποιος χάνει πρώτος;", "Controller! Who loses first?")],
        ("mouse", True): [say("Νέο ποντίκι. Δεν το τρώω", "New mouse. I will not eat it")],
        ("keys", True): [say("Πληκτρολόγιο έτοιμο, γράφε!", "Keyboard ready, type away!")],
        ("blue", True): [say("Κάποιος νέος στο Bluetooth", "Someone new on Bluetooth")],
        ("drive", True): [say(f"Ήρθε ο δίσκος {n} Τι έχει μέσα;", f"Drive {n} is here. What is in it?")],
        ("drive", False): [say(f"Αντίο, δίσκε {n}", f"Goodbye, drive {n}")],
        ("plug", True): [say(f"Μμμ, ρεύμα! Είμαστε στο {n}", f"Mmm, power! We are at {n}")],
        ("plug", False): [say("Με μπαταρία τώρα. Κουράγιο!", "On battery now. Be brave!")],
        ("net", True): [say(f"Νέα νερά: {n}", f"New waters: {n}"), say(f"Κολυμπάω στο {n}", f"Swimming in {n}")],
        ("net", False): [say("Χάθηκε το ίντερνετ. Στέρεψα!", "No internet. I ran dry!")],
        ("screen", True): [say("Κι άλλη οθόνη! Χώρος να κολυμπήσω", "Another monitor! Room to swim")],
        ("screen", False): [say("Μία οθόνη λιγότερη. Στριμώχνομαι", "One monitor less. Bit tight here")],
    }.get((kind, came))
    return random.choice(lines) if lines else ""


class Door:
    """Two looks in a row must agree before it says something, and the same thing is not greeted again for five minutes."""

    def __init__(self, live):
        self.live, self.was, self.maybe, self.told, self.nets, self.at, self.busy = live, None, None, {}, None, 0.0, False

    def tick(self) -> None:
        if self.busy or time.time() - self.at < EVERY or self.live.keep.get("hello") is False:
            return
        self.busy, self.at = True, time.time()
        threading.Thread(target=self.look, daemon=True).start()

    def scene(self) -> dict[str, str]:
        import pythoncom
        pythoncom.CoInitialize()
        try:
            net = Nets().now()
        except Exception:  # noqa: BLE001 - without this list the rest still works
            net = {}
        finally:
            pythoncom.CoUninitialize()
        return {**bluetooth(), **drives(), **power(), **net, **{f"screen:{i}": "screen|" for i in range(1, ctypes.windll.user32.GetSystemMetrics(80))}}

    def look(self) -> None:
        try:
            now = self.scene()
            if text := self.change(now, time.time()):
                self.live.hello(text)
        finally:
            self.busy = False

    def change(self, now: dict[str, str], t: float) -> str:
        if self.was is None:  # what was there before ClaudeDive opened is not news
            self.was = self.maybe = now
            return ""
        if now.keys() != self.maybe.keys():
            self.maybe = now
            return ""
        came, gone = [x for x in now if x not in self.was], [x for x in self.was if x not in now]
        old, self.was = self.was, now
        if any(x.startswith("net:") for x in came) or any(x.startswith("net:") for x in now):  # another network is one piece of news, not two
            gone = [x for x in gone if not x.startswith("net:")]
        for x, here in [(x, True) for x in came] + [(x, False) for x in gone]:
            kind, _, name = (now if here else old)[x].partition("|")
            text = words(kind, name, here)
            if text and t - self.told.get((x, here), -999) > 300:
                self.told[x, here] = t
                n = tidy(name, 34)
                return text + (f"\n{n}" if here and n and kind not in ("net", "plug", "drive") else "")
        return ""


OFF = re.compile(r"(?:claude,? )?(?:μη μου λεσ|μην χαιρετασ|μη χαιρετασ|do ?n.t (?:tell me|say)|do not (?:tell me|say)|stop (?:telling me|saying|greeting))(?: (?:πια|οταν|τι|ποτε|when|what|hello|to|devices|συσκευεσ|συνδεω|συνδεθηκε|i|connect|connected|connecting))+")


def do(live, text: str) -> None:
    t = s.plain(text).strip()
    on = not re.fullmatch(r"off|κλειστο|κλεισε|οχι|no|stop|σταματα", t)
    live.keep["hello"] = on
    live.save()
    live.answer(say("Θα σου λέω όταν συνδέεται κάτι: ακουστικά, κινητό, δίσκος, οθόνη, φορτιστής ή άλλο Wi-Fi. Με «/γεια off» σταματάω", "I will say hello when something connects: headphones, phone, drive, monitor, charger or another Wi-Fi. “/hello off” stops it") if on
                else say("Εντάξει, δεν θα λέω τίποτα όταν συνδέεται κάτι", "All right, I say nothing when something connects"), hold=7)
