"""The volume inside Spotify itself: the same slider the person would move, on either screen."""
import ctypes
import json
import re
import time
from ctypes import wintypes as w

import duck
import screen as s

u = ctypes.windll.user32
LOUD = r"ενταση\w*|entash|entasi|volume|φωνη|ηχο\w*|hxo|ixo"
THE = r"(?: (?:λιγο|πολυ|μου|την?|τον?|thn?|tin?|to|the|up|down))*"
UP = r"δυναμω\w*|dynamos\w*|dinamos\w*|ανεβα[σζ]\w*|aneva[sz]\w*|αυξη\w*|αυξαν\w*|auks\w*|afks\w*|δυνατα|δυνατοτερα|louder|turn (?:it )?up|volume up|raise|increase"
DOWN = r"χαμηλω\w*|xamilo\w*|xamhlv\w*|κατεβα[σζ]\w*|kateva[sz]\w*|μειω\w*|mio[sn]\w*|meiv\w*|σιγα|σιγοτερα|χαμηλοτερα|quieter|turn (?:it )?down|volume down|lower|decrease"
OPEN = rf"(?:ανοι\w*|anoi\w*|open){THE} (?:{LOUD})"  # "open the volume" is how people say louder
SHUT = rf"(?:κλει\w*|klei\w*|μηδενισ\w*|mute){THE} (?:{LOUD})"


def level_words(t: str) -> str | None:
    """'+15', '-15' or '50' from the words about loudness, whatever program they are for."""
    if re.search(r"\b(?:γιατι|ποσ[οηα]|why|how loud)\b", t):
        return None  # a question
    t = re.sub(r"\b(?:μην?|οχι|don.?t|not) (?:(?:την?|τον?|μου|it) )*\w+", " ", t)  # "do not lower it, raise it"
    up, down, loud = re.search(rf"\b(?:{UP}|{OPEN})\b", t), re.search(rf"\b(?:{DOWN})\b", t), re.search(rf"\b(?:{LOUD})\b", t)
    if n := re.search(r"\b(\d{1,3})\b", t):
        return str(min(100, int(n[1]))) if loud or up or down else None
    if up and down:
        return None  # both ways in one sentence: Claude reads it
    if (up or down) and re.search(r"τερμα|μεγιστ|maximum|\bmax\b|οσο παει", t):
        return "100" if up else "0"
    if loud and re.search(r"\b(?:μιση|μισο|μεση|half)\b", t):
        return "50"
    little = re.search(r"\bλιγ\w*|\bbit\b|a little", t)
    return ("+5" if little else "+15") if up else ("-5" if little else "-15") if down else "0" if re.search(rf"\b(?:{SHUT})\b", t) else None


def parse(t: str) -> str | None:
    """The same, when the words are about how loud Spotify (or the music) is."""
    if not re.search(r"spotify|σποτιφα[ιη]|μουσικη|τραγουδι|\bsong\b|\bmusic\b", t) or len(t.split()) > 14 or re.match(r"(παιξε|play)\b", t):
        return None
    if re.search(rf"\b(?:{SITE})\b", t) and not re.search(r"spotify|σποτιφα[ιη]", t):
        return None  # "upload the song to TikTok"
    return level_words(t)


COMPUTER = r"(?: (?:στον?|του|τον|on|of|the|my|μου|ολου|ολο))* (?:υπολογιστη?|pc|computer|laptop|λαπτοπ)"
SOFT = r"(?:μπορεισ να |θελω να |σε παρακαλω |please |can you |λιγο |και )*"
TAIL = r"(?: (?:λιγο|πολυ|ακομα|κι|και|αλλο|παλι|τερμα|στο|μεχρι|\d{1,3}|τοισ|εκατο|%|more|again|a|bit|to|please|ρε|σε παρακαλω|και αλλο))*"


def parse_plain(t: str) -> str | None:
    """"Raise the volume", with no program named, or the computer: the whole sentence must be only that."""
    bare = r"δυναμω\w*|χαμηλω\w*|πιο (?:δυνατα|σιγα)|louder|quieter|turn it (?:up|down)|volume (?:up|down)"
    if re.fullmatch(rf"{SOFT}(?:(?:{UP}|{DOWN}){THE} (?:{LOUD})|{OPEN}|{SHUT}|{bare}){THE}(?:{COMPUTER})?{TAIL}\W*", t):
        return level_words(t)
    return None


THING = r"(?:tragoud\w*|mousik\w*|spotify|σποτιφα[ιη]|τραγουδι\w*|μουσικη\w*|κομματι|songs?|music|track)"


def parse_track(t: str) -> str | None:
    """'next' or 'previous' when they want another song and do not say which one."""
    end = rf"(?: (?:στο|απο το|του|on|in|παρακαλω|please|το|τη|the|{THING}))*\W*"
    if re.fullmatch(rf"{SOFT}(?:(?:βαλ\w*|παιξ\w*|πηγαιν\w*|πα\w*|δωσ\w*|go|play|put)(?: (?:στο|το|μου|to|the|on))* )?(?:επομενο|αλλο|next|another) {THING}{end}", t) \
            or re.fullmatch(rf"{SOFT}(?:αλλαξ\w*|αλλαζ\w*|alla[kxzg]\w*|αλλαγη|προσπερασ\w*|change|skip)(?: (?:το|τη|μου|the|this))* {THING}{end}", t) or re.fullmatch(rf"{SOFT}(?:επομενο|next){end}", t) \
            or len(t.split()) < 13 and re.search(r"\bαλλα[ξζ]\w* .*\bτραγουδι\b", t) and re.search(r"\b(?:βαλ\w*|παιξ\w*) (?:μου )?το επομενο\W*$", t):
        return "next"
    if re.fullmatch(rf"{SOFT}(?:(?:βαλ\w*|παιξ\w*|πηγαιν\w*|πα\w*|γυρν\w*|γυρισ\w*|go|play|put)(?: (?:στο|το|μου|to|the|on|back))* )?(?:προηγουμενο|previous){end}", t):
        return "previous"
    return None


def track(what: str, sure: bool = True) -> str | None:
    """next, previous, pause or play for Spotify alone, also minimised or in the tray. None: Spotify is not there, or not the one that plays."""
    import watch
    on = watch.player("list", who="spotify")
    if not on or not sure and on[0][1] != "Playing":
        return None
    old = on[0][-1]
    if (what == "pause") == (on[0][1] != "Playing") and what in ("pause", "play"):
        return old or "Spotify"  # it is so already
    if not any(p[2] == "True" for p in watch.player(what, who="spotify")):
        return None
    if what in ("pause", "play"):
        return old or "Spotify"
    for _ in range(3):
        if (now := watch.player("list", who="spotify")) and now[0][-1] != old:
            return now[0][-1]
    return "Spotify"  # previous in the middle of a song starts the same one again


def window() -> int:
    return next((h for h in s.windows() if s.exe(h) == "spotify"), 0)


def change(how: str) -> str | None:
    """Spotify's own slider. When it cannot be moved, Spotify's level in Windows; never the sound of the computer."""
    said = slider(how)
    if said:
        loud("spotify.exe")
        return said
    return other(how, ("spotify",))


def loud(file: str) -> None:
    """The person chose this level now: it is heard at once, not only when ClaudeDive stops listening."""
    from laptop import Sound
    duck.FREE.add(file)
    old = json.loads(duck.KEEP.read_text()) if duck.KEEP.exists() else {}
    if file in old:
        for name, _, c in sessions():
            if name + ".exe" == file:
                Sound.call(c, 3, ctypes.c_float(old[file]), None)


def own(how: str, h: int) -> str | None:
    """Sets the slider through Windows' accessibility: no mouse, and the window may be minimised or behind others. It moves in tens."""
    import tabs
    import uia

    def use(e, name, _, new=None):
        if name not in ("Αλλαγή έντασης ήχου", "Change volume"):
            return None
        p, v, most = ctypes.c_void_p(), ctypes.c_double(), ctypes.c_double()
        uia.call(e, 16, 10003, ctypes.byref(p))  # RangeValue
        if not p:
            return None
        try:
            uia.call(p, 4, ctypes.byref(v))
            uia.call(p, 6, ctypes.byref(most))
            if new is not None:
                f = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0][3]
                if ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_double)(f)(p, new / 100 * most.value) < 0:
                    return None
            return (round(100 * v.value / (most.value or 1)),)
        finally:
            uia.release(p)
    if not (now := tabs.each(h, 50015, use)):
        return None
    was, by = now[0], int(how)
    step = 10 if abs(by) < 10 else 20
    new = min(100, was // 10 * 10 + step) if how[0] == "+" and by else max(0, -(-was // 10) * 10 - step) if how[0] == "-" else was if how[0] == "+" else round(by / 10) * 10
    if new != was:
        for _ in range(2):  # a hidden window reports each value only when the next one arrives
            if not tabs.each(h, 50015, lambda e, n, r: use(e, n, r, new)):
                return None
            time.sleep(.2)
        end = time.time() + 1
        while (now := tabs.each(h, 50015, use)) and abs(now[0] - new) > 5:
            if time.time() > end:
                return None
            time.sleep(.1)
    change.was = was
    return f"Spotify {new}%"


def slider(how: str) -> str | None:
    """Moves Spotify's slider and says the new level; None when it cannot be moved. A minimised window stays minimised."""
    h = window()
    if not h:
        return None
    if said := own(how, h):
        return said
    if u.IsIconic(ctypes.c_void_p(h)):
        return None
    items = s.controls(h)
    bar = next((c for c in items if c["name"] in ("Αλλαγή έντασης ήχου", "Change volume")), None)
    mute = [c for c in items if c["type"] == "Button" and c["name"] in ("Σίγαση", "Αναίρεση σίγασης", "Κατάργηση σίγασης", "Mute", "Unmute")]
    if not bar:
        return None
    near = [c for c in mute if abs(c["rect"][1] - bar["rect"][1]) < 60]
    x0, y0, _, _ = s.rect(h)
    left = x0 + (near[0]["rect"][0] + near[0]["rect"][2] if near else bar["rect"][0] + 1)
    y = y0 + (near[0]["rect"][1] + near[0]["rect"][3] // 2 if near else bar["rect"][1] + 7)
    after = [c["rect"][0] for c in items if c["type"] == "Button" and c["rect"][0] > bar["rect"][0] + 40 and abs(c["rect"][1] - bar["rect"][1]) < 30]
    width = (x0 + min(after) - 8 if after else left + 93) - left
    p = ctypes.c_void_p
    try:
        u.SetWindowPos(p(h), p(-1), 0, 0, 0, 0, 0x13)  # on top until the click is done, the keyboard stays where it was
        time.sleep(.3)
        ours = lambda x: s.u.GetAncestor(p(s.u.WindowFromPoint(w.POINT(x, y))), 2) == h
        if not (ours(left + 1) and ours(left + width // 2) and ours(left + width - 1)):
            return None  # something covers the slider: a click would land in another program
        return press(how, left, y, width)
    finally:
        u.SetWindowPos(p(h), p(-2), 0, 0, 0, 0, 0x13)


def press(how: str, left: int, y: int, width: int) -> str | None:
    was = level(left, y, width)
    new = max(0, min(100, was + int(how) if how[0] in "+-" else int(how)))
    old = w.POINT()
    u.GetCursorPos(ctypes.byref(old))
    u.SetCursorPos(left + max(1, min(width - 1, round(width * new / 100))), y)
    time.sleep(.06)
    u.mouse_event(2, 0, 0, 0, 0)
    time.sleep(.03)
    u.mouse_event(4, 0, 0, 0, 0)
    time.sleep(.05)
    u.SetCursorPos(old.x, old.y)
    time.sleep(.3)
    now = level(left, y, width)
    change.was = was
    return f"Spotify {new}%" if abs(now - new) < 11 else None  # the round knob adds a little to what is read


def level(left: int, y: int, width: int) -> int:
    """How much of the slider is filled: the filled part is light, the rest grey."""
    from PIL import ImageGrab
    row = ImageGrab.grab((left, y, left + width, y + 1), all_screens=True).convert("L")
    back = row.getpixel((width - 2, 0))
    px = list(row.getdata())
    top = max(px)
    if top < 140:
        return 0
    if back > 140:
        return 100
    return round(100 * max(i for i, p in enumerate(px) if p > 140) / width)


# ---------- anything else that plays: each program has its own level in Windows ----------
BROWSERS = ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi")
SITE = r"youtube|γιουτουμπ\w*|tik ?tok|τικ ?τοκ|insta(?:gram)?|ινστα\w*|facebook|φεισμπουκ|φεησμπουκ|netflix|νετφλιξ|twitch|reels?|stories|βιντεο\w*|videos?|ταινια\w*|σειρασ?|movie|chrome|browser|σελιδα\w*"


def parse_other(t: str) -> str | None:
    """The same for a video or a page. "Put a video up on TikTok" is not about sound, so a word for sound must be there."""
    if not re.search(rf"\b(?:{SITE})\b", t) or len(t.split()) > 12 or re.match(r"(παιξε|play)\b", t):
        return None
    if not re.search(rf"\b(?:{LOUD}|δυναμω\w*|χαμηλω\w*|δυνατα|σιγα|δυνατοτερα|σιγοτερα|louder|quieter)\b", t):
        return None
    return level_words(t)


def sessions() -> list[tuple[str, int, object]]:
    """(program, is it playing now, its volume control) for every program with sound."""
    import uuid

    from laptop import Sound
    call, ole, ptr, ref = Sound.call, ctypes.windll.ole32, ctypes.c_void_p, ctypes.byref
    ole.CoInitializeEx(None, 0)
    g = lambda t: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(t).bytes_le)
    many, out, i = ptr(), [], 0
    if ole.CoCreateInstance(g("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 23, g("A95664D2-9614-4F35-A746-DE8DB63617E6"), ref(many)):
        return []
    one, manager, every, count = ptr(), ptr(), ptr(), ctypes.c_int()
    if call(many, 4, ctypes.c_int(0), ctypes.c_int(0), ref(one)) or call(one, 3, g("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), ctypes.c_uint32(23), None, ref(manager)) \
            or call(manager, 5, ref(every)) or call(every, 3, ref(count)):
        return []
    for i in range(count.value):
        c, c2, v, pid, st = ptr(), ptr(), ptr(), ctypes.c_uint32(), ctypes.c_int()
        if call(every, 4, ctypes.c_int(i), ref(c)) or call(c, 0, g("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"), ref(c2)) or call(c, 0, g("87CE5498-68D6-44E5-9215-6DA47EF883D8"), ref(v)):
            continue
        call(c2, 14, ref(pid))
        call(c, 3, ref(st))
        out.append((program(pid.value), st.value, v))
    return out


def program(pid: int) -> str:
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    p = k.OpenProcess(0x1000, False, pid)
    if not p:
        return ""
    b, n = ctypes.create_unicode_buffer(400), w.DWORD(400)
    k.QueryFullProcessImageNameW(ctypes.c_void_p(p), 0, b, ctypes.byref(n))
    k.CloseHandle(ctypes.c_void_p(p))
    return b.value.rsplit("\\", 1)[-1].lower().removesuffix(".exe")


def other(how: str, names=BROWSERS) -> str | None:
    """The browser's own level, for every tab that plays. Already at the top: the computer goes up as well."""
    from laptop import Sound
    mine = [x for x in sessions() if x[0] in names]
    mine = [x for x in mine if x[1] == 1] or mine
    if not mine:
        return None
    v = ctypes.c_float()
    Sound.call(mine[0][2], 4, ctypes.byref(v))
    was = round(v.value * 100)
    file = mine[0][0] + ".exe"  # while ClaudeDive listens the sound is turned down: the real level is in its file
    old = json.loads(duck.KEEP.read_text()) if duck.KEEP.exists() else {}
    was = other.was = round(old.get(file, was / 100) * 100)
    new = max(0, min(100, was + int(how) if how[0] in "+-" else int(how)))
    duck.FREE.add(file)
    if file in old:
        duck.KEEP.write_text(json.dumps({**old, file: new / 100}))
    for _, _, c in mine:
        Sound.call(c, 3, ctypes.c_float(new / 100), None)
    Sound.call(mine[0][2], 4, ctypes.byref(v))
    if "spotify" in names:
        change.was = was
        return f"Spotify {round(v.value * 100)}%"
    if how[0] == "+" and was == 100:
        all_ = Sound(0)
        return f"🔊 {all_.volume(all_.volume() + 10)}%"
    return f"{'Chrome' if mine[0][0] == 'chrome' else mine[0][0].capitalize()} {round(v.value * 100)}%"
