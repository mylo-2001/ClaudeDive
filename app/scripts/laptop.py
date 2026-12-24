"""What the keys of the laptop do: keyboard light, brightness, volume, microphone, screens, wireless, sleep. No administrator needed.
  laptop.py state              reads everything, changes nothing
  laptop.py do "φωτεινότητα 40" """
from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
import sys
import time
import uuid

import card
import lang
import screen as s

u, k32 = ctypes.windll.user32, ctypes.windll.kernel32
GREEK = s.Companion.GREEK
say = lang.say
OFF = re.compile(r"κλεισ|σβησ|απενεργ|βγαλε|\boff\b|disable|χωρισ")
MAX, MIN = re.compile(r"τερμα|μεγιστ|\bmax|δυνατα|φουλ|\bfull|\bhigh"), re.compile(r"ελαχιστ|\bmin|\blow\b|σιγανα|απαλα|χαμηλα")
UP, DOWN = re.compile(r"ανεβ|αυξ|πιο (φωτειν|δυνατ)|δυναμωσ|περισσοτερ|\bup|raise|increase|brighter"), \
    re.compile(r"κατεβ|χαμηλωσ|μειωσ|πιο (σκοτειν|σκουρ|χαμηλ)|λιγοτερ|\bdown|lower|decrease|dimmer")
SAFE = {"light", "brightness", "volume", "mic"}  # the fast Claude may use these; the rest only the person's own words


POWER = {"saver": "961cc777-2547-4f9d-8174-7d86181b8a7a", "balanced": "00000000-0000-0000-0000-000000000000", "fast": "ded574b5-45a0-4f42-8737-46345c09c238"}
KEYS = {"εντερ": "enter", "ενταρ": "enter", "εσκειπ": "esc", "escape": "esc", "ταμπ": "tab", "κενο": "space", "μενου": "menu", "context": "menu", "παυση": "pause",
        "διακοπη": "break", "αρχη": "home", "τελοσ": "end", "control": "ctrl", "κοντρολ": "ctrl", "del": "delete", "ins": "insert", "σιφτ": "shift", "αλτ": "alt",
        "πανω": "up", "κατω": "down", "δεξια": "right", "αριστερα": "left"}


def key(words: str) -> str:
    """'ctrl και s', 'f 5', 'page down' -> 'ctrl+s', 'f5', 'pagedown'; "" when it names no key."""
    t = re.sub(r"\b(page|scroll) (up|down|lock)\b", r"\1\2", re.sub(r"\bf (\d)", r"f\1", words))
    parts = [KEYS.get(p, p) for p in re.split(r"[\s+,.]+", t) if p and p not in ("και", "συν", "and", "plus", "μαζι", "το")]
    ok = parts and all(p in s.VK or len(p) == 1 and p.isascii() and p.isalnum() for p in parts)
    return "+".join(parts) if ok else ""


def parse(text: str) -> tuple[str, str] | None:
    """('brightness', '40') from a sentence that is only about the laptop, or None."""
    t = s.plain(text).strip(" .!;,·")
    if (m := re.search(r"^(?:πατα|πατησε|press|hit)(?: (?:το|τα|the))? (?:πληκτρ[οα]|keys?) (.+)$", t)) and (combo := key(m[1])):
        return "key", combo
    if len(t.split()) > 9 or re.search(r" και | and |φωτογραφι|εικονα του|βιντεο|photo|video|image|κειμενο|παραγραφ|ρυθμισ|settings", t):
        return None
    number = re.search(r"\d{1,3}", t)
    way = lambda a="on": "off" if OFF.search(t) else a
    amount = lambda: number[0] if number else "max" if MAX.search(t) else "up" if UP.search(t) else "down" if DOWN.search(t) \
        else "min" if MIN.search(t) else ""
    keys = re.search(r"πληκτρ|backlight|keyboard|κουμπια (του|στο) (λαπτοπ|laptop)", t)
    if keys and re.search(r"φωσ|φωτ|αναψ|σβησ|light|αναβοσβ|blink|χρωμα|colou?r", t) or keys and card.color(t):
        if card.color(t) or re.search(r"χρωμα|colou?r", t):
            return "light", "color"
        if re.search(r"αναβοσβ|blink|παλμ|pulse", t):
            return "light", "blink"
        n = amount()
        return "light", "off" if OFF.search(t) else "high" if n in ("max", "up", "2") else "low" if n in ("min", "down", "1") else "next" if re.search(r"αλλαξ|change", t) else "high"
    if re.search(r"λειτουργια|mode|ισχυ|ρευμα|μπαταρι|λαπτοπ|laptop|υπολογιστ", t) and (
            m := re.search(r"(εξοικονομηση|efficiency|saver)|(ισορροπ|balanced)|(αποδοση|performance)", t)):
        return "power", "saver" if m[1] else "balanced" if m[2] else "fast"
    if re.search(r"(αλλαξε|επομενη|change|next).*(λειτουργια ισχυοσ|power mode)", t):
        return "power", "next"
    if re.search(r"context menu|μενου επιλογων|μενου του δεξι", t):
        return "key", "menu"
    if m := re.search(r"(αρχη|τελοσ|start|end) (?:τησ |of the )?(?:γραμμησ|line)", t):
        return "key", "home" if m[1] in ("αρχη", "start") else "end"
    if re.search(r"scroll ?lock", t):
        return "key", "scrolllock"
    if re.search(r"^(claude )?(ελεγξε|διαβασε|δεσ|check|read|elegkse|elenkse|diavase) (τον |the |this |my |ton )?(υπολογιστη|λαπτοπ|laptop|pc|computer|upologisth|ypologisti)( μου| mou)?$"
                 r"|(τι|what) (δουλευει|λειτουργει|works|doulevei|leitourgei) (σε |εδω|on |here|se )", t) and re.search(r"υπολογιστ|λαπτοπ|laptop|\bpc\b|computer|upologist|ypologist|εδω$|here$", t):
        return "check", ""
    if re.search(r"(πληροφοριεσ|στοιχεια) (του )?(συστηματοσ|υπολογιστη|λαπτοπ|laptop)|system info", t):
        return "about", ""
    if re.search(r"(αναζητηση|ψαξε|search) (στα |των |in )?windows|windows search", t):
        return "search", ""
    if re.search(r"φωτεινοτητ|brightness|οθονη.*(φωτειν|σκοτειν|σκουρ)|(φωτειν|σκοτειν)\w* .*οθονη", t) and (n := amount()):
        return "brightness", n
    if re.search(r"ενταση|volume|ηχο", t) and number:
        return "volume", number[0]
    if re.search(r"(σιγαση|mute|βουβ).*(μικροφων|\bmic)|(μικροφων|\bmic).*(σιγαση|mute|βουβ)", t):
        return "mic", "on" if re.search(r"unmute|βγαλε|απενεργ|off", t) else "off"
    if re.search(r"οθον|screen|display", t):
        alone = re.search(r"μονο|only", t)
        if alone and re.search(r"λαπτοπ|laptop|πρωτη|first", t):
            return "screens", "laptop"
        if alone and re.search(r"δευτερη|εξωτερικη|second|external", t):
            return "screens", "second"
        if re.search(r"επεκτ|extend", t):
            return "screens", "extend"
        if re.search(r"ιδια εικονα|ιδιο|duplicate|mirror|διπλασιασ", t):
            return "screens", "same"
    if re.search(r"αεροπλαν|πτησησ|airplane", t):
        return "airplane", way()
    if re.search(r"bluetooth|μπλουτουθ", t) and re.search(r"ανοι|αναψ|ενεργ|κλεισ|σβησ|turn|\bon\b|\boff\b", t):
        return "bluetooth", way()
    if re.search(r"\bwi-?fi\b|γουαιφαι|ασυρματο", t) and re.search(r"ανοι|αναψ|ενεργ|κλεισ|σβησ|turn|\bon\b|\boff\b", t):
        return "wifi", way()
    if re.search(r"screenshot|σκρινσοτ|στιγμιοτυπο", t) and re.search(r"βγαλ|καν|παρ|τραβ|αποθηκευ|take|make|save", t):
        return "snip", "all" if re.search(r"αποθηκευ|ολοκληρ|ολη|save|whole|full", t) else ""
    if re.search(r"μεγεθυντικο|magnifier", t):
        return "magnifier", way()
    if re.search(r"caps ?lock|num ?lock", t):
        return "caps" if "caps" in t else "num", way()
    if re.search(r"\bsleep\b|υπνο|αναστολη", t) and re.search(r"υπολογιστ|λαπτοπ|laptop|\bpc\b|computer|mode", t):
        return "sleep", ""
    if re.fullmatch(r"(κλειδωσε|lock)( (το|τον|την|the|my|μου|υπολογιστη|λαπτοπ|laptop|pc|οθονη|computer|screen))*", t):
        return "lock", ""
    if re.search(r"μπαταρια|battery", t) and re.search(r"ποσ|τι |how|what|δειξ|show", t):
        return "battery", ""
    return None


# ---------- keyboard light ----------
def light(level: int | None = None) -> int:
    """0 off, 1 low, 2 high; without a level it only reads. The interface of the Lenovo power driver is not documented; these two
    codes are the ones that pspatel321/auto-backlight-for-thinkpad (Apache-2.0) and valinet/kb_light use on ThinkPads."""
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(r"\\.\IBMPmDrv", 0x80000000, 1, None, 3, 0x80, None)
    if h in (None, ctypes.c_void_p(-1).value):
        raise s.Stop(say("Αυτό το laptop δεν αφήνει να αλλάξω το φως", "This laptop has no light I can change"))
    h = ctypes.c_void_p(h)

    def talk(code: int, value: int) -> int:
        give, got, n = ctypes.c_uint32(value), ctypes.c_uint32(0), ctypes.c_uint32(0)
        if not k32.DeviceIoControl(h, code, ctypes.byref(give), 4, ctypes.byref(got), 4, ctypes.byref(n), None) or not n.value:
            raise s.Stop("the keyboard light did not answer")
        return got.value
    try:
        now = talk(0x222680, 0)
        if not now & 0x50000:
            raise s.Stop(say("Το πληκτρολόγιο δεν έχει φως", "The keyboard has no light"))
        if level is not None and level != now & 0xF:
            talk(0x222684, (0x100 if now & 0x200000 else 0) | now & 0xF0 | max(0, min(2, level)))
            now = talk(0x222680, 0)
        return now & 0xF
    finally:
        k32.CloseHandle(h)


def blink(times: int = 3) -> None:
    was = light()
    try:
        for level in (0, 1, 2, 1) * times:
            light(level)
            time.sleep(0.16)
    finally:
        light(was)


# ---------- brightness ----------
def brightness(value: int | None = None) -> int:
    """The screen of the laptop, 0-100."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    wmi = win32com.client.GetObject(r"winmgmts:\\.\root\wmi")
    try:
        now = [m.CurrentBrightness for m in wmi.InstancesOf("WmiMonitorBrightness")][0]
        if value is not None:
            value = max(0, min(100, value))
            for m in wmi.InstancesOf("WmiMonitorBrightnessMethods"):
                for part in (0.35, 0.7, 1):  # in three steps, softer for the eyes
                    give = m.Methods_("WmiSetBrightness").InParameters.SpawnInstance_()
                    give.Properties_("Timeout").Value, give.Properties_("Brightness").Value = 0, round(now + (value - now) * part)
                    m.ExecMethod_("WmiSetBrightness", give)
                break
            now = value
        return now
    except (IndexError, pythoncom.com_error) as e:
        raise s.Stop(say("Δεν μπορώ να αλλάξω αυτή την οθόνη", "I cannot change this screen")) from e


# ---------- sound ----------
class Sound:
    """The default speaker (0) or microphone (1), through Windows Core Audio."""

    def __init__(self, which: int):
        ole = ctypes.windll.ole32
        ole.CoInitializeEx(None, 0)
        guid = lambda t: (ctypes.c_byte * 16)(*[b - 256 if b > 127 else b for b in uuid.UUID(t).bytes_le])
        many, one, self.p = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        if ole.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(many)) \
                or self.call(many, 4, ctypes.c_int(which), ctypes.c_int(0), ctypes.byref(one)) \
                or self.call(one, 3, guid("5CDF2C82-841E-4546-9722-0CF74078229A"), ctypes.c_uint32(23), None, ctypes.byref(self.p)):
            raise s.Stop(say("Δεν βρίσκω συσκευή ήχου", "No sound device"))
        self.call(one, 2)
        self.call(many, 2)

    @staticmethod
    def call(p, i: int, *a) -> int:
        table = ctypes.cast(ctypes.cast(p, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        kinds = [type(x) if isinstance(x, ctypes._SimpleCData) else ctypes.c_void_p for x in a]
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[i])(p, *a)

    def volume(self, n: int | None = None) -> int:
        v = ctypes.c_float()
        if n is not None:
            self.call(self.p, 7, ctypes.c_float(max(0, min(100, n)) / 100), None)
        self.call(self.p, 9, ctypes.byref(v))
        return round(v.value * 100)

    def muted(self, on: bool | None = None) -> bool:
        v = ctypes.c_int()
        if on is not None:
            self.call(self.p, 14, ctypes.c_int(on), None)
        self.call(self.p, 15, ctypes.byref(v))
        return bool(v.value)


# ---------- screens, wireless, keys ----------
def screens(way: str, only_check: bool = False) -> int:
    return u.SetDisplayConfig(0, None, 0, None, {"laptop": 1, "same": 2, "extend": 4, "second": 8}[way] | (0x40 if only_check else 0x80))


def power(way: str | None = None) -> str:
    """The power mode of Windows, the one the F8 key changes: saver, balanced or fast."""
    api, g = ctypes.windll.powrprof, (ctypes.c_ubyte * 16)()
    if way:
        g[:] = uuid.UUID(POWER[way]).bytes_le
        if api.PowerSetActiveOverlayScheme(g):
            raise s.Stop(say("Τα Windows δεν άλλαξαν την ισχύ", "Windows did not change the power mode"))
    api.PowerGetActualOverlayScheme(g)
    now = str(uuid.UUID(bytes_le=bytes(g)))
    return next((a for a, b in POWER.items() if b == now), now)


RADIO = r"""[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);Add-Type -A System.Runtime.WindowsRuntime
$m=([WindowsRuntimeExtensions].Assembly.GetType('System.WindowsRuntimeSystemExtensions').GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function W($o,$t){$k=$m.MakeGenericMethod($t).Invoke($null,@($o));[void]$k.Wait(8000);$k.Result}
$null=[Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime]
$null=[Windows.Devices.Radios.RadioAccessStatus,Windows.System.Devices,ContentType=WindowsRuntime]
$r=W ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]])
if($args.Count){ $null=W ([Windows.Devices.Radios.Radio]::RequestAccessAsync()) ([Windows.Devices.Radios.RadioAccessStatus])
 foreach($x in $r){ if($args[0].Split(',') -contains "$($x.Kind)"){ $null=W ($x.SetStateAsync($args[1])) ([Windows.Devices.Radios.RadioAccessStatus]) } } }
$r|%{"$($_.Kind)=$($_.State)"}"""


def radio(kinds: str = "", on: bool = True) -> dict[str, bool]:
    """Wi-Fi and Bluetooth, the same switches as in the Windows settings."""
    code = RADIO.replace("[WindowsRuntimeExtensions].Assembly.GetType('System.WindowsRuntimeSystemExtensions')", "[System.WindowsRuntimeSystemExtensions]")
    order = f"& {{{code}}} {kinds and repr(kinds)} {('On' if on else 'Off') if kinds else ''}"
    r = subprocess.run(["powershell", "-NoProfile", "-Command", order], capture_output=True, timeout=30, creationflags=0x08000000)
    return {a: b == "On" for a, _, b in (x.partition("=") for x in r.stdout.decode("utf-8", "replace").split()) if b}


def tap(*codes: int) -> None:
    for c in codes:
        u.keybd_event(c, 0, 0, 0)
    for c in reversed(codes):
        u.keybd_event(c, 0, 2, 0)
    s.Hands.mine = s.Hands.last_input()


def battery() -> str:
    b = (ctypes.c_ubyte * 12)()
    k32.GetSystemPowerStatus(b)
    left = int.from_bytes(bytes(b[4:8]), "little")
    if b[2] > 100:
        return say("Δεν βλέπω μπαταρία", "No battery here")
    more = say("στο ρεύμα", "plugged in") if b[0] == 1 else "" if left > 10 ** 6 else say(f"περίπου {left // 3600} ώρες και {left % 3600 // 60} λεπτά ακόμα", f"about {left // 3600} h {left % 3600 // 60} min left")
    return say("Μπαταρία ", "Battery ") + f"{b[2]}%" + (f", {more}" if more else "")


def do(what: str, arg: str) -> str:
    """Does it and returns what is true now, in few words."""
    if what == "light":
        if arg == "color":
            return say("Το πληκτρολόγιό σου έχει μόνο λευκό φως. Μπορώ: σβηστό, χαμηλό, δυνατό ή να αναβοσβήνει.",
                       "Your keyboard has white light only. I can do: off, low, high or blink.")
        if arg == "blink":
            blink()
            return say("Έτοιμο", "Done")
        n = light((light() + 1) % 3 if arg == "next" else ["off", "low", "high"].index(arg))
        return say("Φως πληκτρολογίου: ", "Keyboard light: ") + say(("σβηστό", "χαμηλό", "δυνατό")[n], ("off", "low", "high")[n])
    if what == "brightness":
        now = brightness()
        return say("Φωτεινότητα ", "Brightness ") + f"{brightness({'max': 100, 'min': 10, 'up': now + 20, 'down': max(10, now - 20)}[arg] if not arg.isdigit() else max(5, int(arg)))}%"
    if what == "volume":
        return say("Ένταση ", "Volume ") + f"{Sound(0).volume(int(arg))}%"
    if what == "mic":
        return say("Μικρόφωνο κλειστό", "Microphone muted") if Sound(1).muted(arg == "off") else say("Μικρόφωνο ανοιχτό", "Microphone on")
    if what == "screens":
        if screens(arg):
            raise s.Stop(say("Δεν γίνεται με τις οθόνες που έχεις τώρα", "Not possible with the screens you have now"))
        return say("Έτοιμες οι οθόνες", "Screens are set")
    if what in ("wifi", "bluetooth", "airplane"):
        kind, on = {"wifi": "WiFi", "bluetooth": "Bluetooth", "airplane": "WiFi,Bluetooth"}[what], (arg == "on") != (what == "airplane")
        have = radio(kind, on)
        if any(have.get(x) != on for x in kind.split(",")):
            raise s.Stop(say("Τα Windows δεν το άλλαξαν", "Windows did not change it"))
        return " ".join(f"{a}: {say('ανοιχτό', 'on') if b else say('κλειστό', 'off')}" for a, b in have.items() if a in kind)
    if what == "power":
        n = power(["saver", "balanced", "fast"][(["saver", "balanced", "fast"].index(power()) + 1) % 3] if arg == "next" else arg)
        return say("Ισχύς: ", "Power: ") + {"saver": say("εξοικονόμηση", "best efficiency"), "balanced": say("ισορροπημένη", "balanced"), "fast": say("μέγιστη απόδοση", "best performance")}.get(n, n)
    if what == "check":
        import system
        return system.report(system.facts(True))
    if what == "about":
        os.startfile("ms-settings:about")
        return say("Στοιχεία υπολογιστή", "System information")
    if what == "search":
        tap(0x5B, 0x53)
        return say("Αναζήτηση", "Search")
    if what == "snip" and arg:
        tap(0x5B, 0x2C)
        return say("Στις Εικόνες, Στιγμιότυπα", "Saved in Pictures")
    if what == "snip":
        os.startfile("ms-screenclip:")
        return say("Διάλεξε το κομμάτι", "Choose the area")
    if what == "magnifier":
        tap(0x5B, 0xBB if arg == "on" else 0x1B)
        return say("Μεγεθυντικός φακός", "Magnifier")
    if what in ("caps", "num"):
        key = 0x14 if what == "caps" else 0x90
        if bool(u.GetKeyState(key) & 1) != (arg == "on"):
            tap(key)
        return f"{what.title()} Lock: " + (say("ανοιχτό", "on") if arg == "on" else say("κλειστό", "off"))
    if what == "lock":
        u.LockWorkStation()
        return say("Κλείδωσα", "Locked")
    if what == "sleep":
        ctypes.windll.powrprof.SetSuspendState(0, 0, 0)
        return ""
    return battery()


def state() -> dict:
    got = {}
    for name, f in (("light", light), ("brightness", brightness), ("volume", lambda: Sound(0).volume()), ("muted", lambda: Sound(0).muted()),
                    ("mic muted", lambda: Sound(1).muted()), ("radio", radio), ("battery", battery), ("power", power),
                    ("screens possible", lambda: [w for w in ("laptop", "same", "extend", "second") if not screens(w, True)])):
        try:
            got[name] = f()
        except Exception as e:
            got[name] = f"{type(e).__name__}: {e}"
    return got


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "state":
        print(json.dumps(state(), ensure_ascii=False, indent=1))
    else:
        order = parse(sys.argv[2])
        if not order or order[0] in ("sleep", "lock", "wifi", "airplane"):
            sys.exit("STOPPED: not a laptop command for this way of use")
        print(order, "->", do(*order))
