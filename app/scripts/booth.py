"""Photo Booth Pro (Microsoft Store): photo, strip, video, GIF and its pages by voice, through its own buttons, without the mouse.
Nothing is recorded unless the person says so in that moment. The app keeps the pictures in its own gallery."""
from __future__ import annotations

import re
import time

import direct
import screen as s

say = __import__("laptop").say
NAME = r"(?:φ[οω]τ[οω]|foto|photo) ?(?:μπουθ|μπουτ|μπουφ|buth|booth|boot)(?: (?:προ|pro))?"
GO = r"(?:βγαλε|τραβα|τραβηξε|κανε|γραψε|ξεκινα|αρχισε|παρε|vgale|bgale|trava|kane|grapse|take|make|shoot|record|start)"
MODES = {"photo": "SingleModeButton", "strip": "StripModeButton", "video": "VideoModeButton", "gif": "GifModeButton"}
PAGES = {"camera": "CameraTab", "gallery": "GalleryTab", "build": "StripTab", "settings": "SettingsTab"}
KINDS = {"Warp": r"warp|γουορπ|παραμορφω\w+|στρεβλωσ\w+", "Backgrounds": r"backgrounds?|φοντο|φοντα|μπακγκραουντ\w*", "Painting": r"painting|ζωγραφικη|πινακασ", "Glow": r"glow|λαμψη|γκλοου",
         "Party": r"party|παρτι", "Sketch": r"sketch|σκιτσο|σκετσ", "Trippy": r"trippy|τριπι", "Pop Art": r"pop art|ποπ αρτ", "Aesthetic": r"aesthetic|αισθετικ", "Overlays": r"overlays?",
         "Glitch": r"glitch|γκλιτσ", "Retro": r"retro|ρετρο", "Portrait": r"portrait|πορτρετο|πορτραιτο", "Motion": r"motion|κινηση"}
SAID = {"fisheye": r"φισ ?αι|ψαροματι|fish ?eye", "mirror x": r"καθρεφτησ?|mirror|μιρορ", "heartbeat": r"καρδια|χαρτμπιτ", "earthquake": r"σεισμοσ?", "drunk": r"μεθυσμενοσ?", "wave": r"κυμα", "jelly": r"ζελεσ?|τζελι"}
EFFECT = r"(?:εφε|φιλτρο|effect|filter|efe|filtro)"
filming = 0.0
SEEN: dict[str, str] = {}  # effect -> its category, filled while looking


def window() -> int:
    """The main window: the app also opens small ones for its hints."""
    return next((h for h in s.windows() if s.plain(s.title(h)).strip() == "photo booth pro" and s.exe(h) not in s.BROWSERS), 0)


def parse(text: str) -> str:
    """'photo', 'strip', 'video', 'gif', 'stop', a page, 'filters', 'full', 'see'; '' when it is not for this app. Without its name it must be open."""
    t = re.sub(r"\W+$", "", s.plain(text)).strip()
    named = bool(re.search(NAME, t))
    t = re.sub(r"\s+", " ", re.sub(rf"\b(?:και |απο |με |στο |στην |μεσα |το |του |in |with |from |the |sto |me |to )*{NAME}", " ", t)).strip(" ,")
    how = ""
    if len(t.split()) > 9:
        return ""
    if re.search(r"^(?:σταματα|στοπ|τελοσ|κλεισε|stop|end|stamata)\b.{0,12}\b(?:βιντεο|video|εγγραφη|recording|γυρισμα)$", t):
        how = "stop"
    elif re.search(rf"\b{GO}\b.{{0,14}}\b(?:gif|γκιφ|τζιφ|γιφ)\b", t):
        how = "gif"
    elif re.search(rf"\b{GO}\b.{{0,14}}\b(?:strip|στριπ|λωριδα|τεσσερισ φωτογραφιεσ|four photos)\b", t) and "build" not in t:
        how = "strip"
    elif re.search(rf"\b{GO}\b(?: (?:με|μασ|μου|μια|ενα|λιγο|me|us|a|mia|ena|mou))* (?:βιντεο|video|vinteo)\b(?! (?:στο|απο|για|in|on|from|about)\b)", t):
        how = "video"
    elif re.search(rf"\b{GO}\b(?: (?:με|μασ|μου|μια|ενα|αλλη|ακομα|me|us|a|mia|another|my|mou))* (?:φωτο|φωτογραφια|σελφι|selfie|photo|picture|foto|fotografia)$", t):
        how = "photo"
    elif re.search(r"\b(?:gallery|γκαλερι|γκαλερυ|συλλογη|gkaleri)$", t):
        how = "gallery"
    elif re.search(r"\b(?:build strip|μπιλντ στριπ)$|^φτιαξε (?:μια )?λωριδα$", t):
        how = "build"
    elif re.search(rf"^(?:(?:βγαλε|σβησε|αφαιρεσε|remove|no|vgale)(?: μου)?(?: το| τα| the| to)?|χωρισ|xoris|without) {EFFECT}s?(?: τελειωσ)?$", t):
        how = "effect:"
    elif re.search(rf"\b(?:τυχαιο|αλλο|εκπληξη|random|another|surprise|tixaio|allo)\b.{{0,8}}{EFFECT}|^{EFFECT} στην τυχη$", t):
        how = "surprise"
    elif m := re.search(rf"^(?:βαλε|δοκιμασε|διαλεξε|put|use|try|vale)(?: μου| mou)?(?: το| ενα| την| the| a| to| ena)? {EFFECT}(?: το| του| the| to)? (.{{3,30}})$", t) or \
            re.search(rf"^(?:βαλε|δοκιμασε|διαλεξε|put|use|try|vale)(?: μου| on)?(?: το| ενα| την| the| a| to)? (.{{3,30}}?) {EFFECT}$", t):
        how = "effect:" + m[1]
    elif re.search(r"^(?:ανοιξε|κλεισε|δειξε|κρυψε|open|show|hide)\b.{0,10}\b(?:φιλτρα|εφε|filters?|effects?|filtra)$", t):
        how = "filters"
    elif named and re.search(r"\b(?:ρυθμισεισ|settings)\b", t):
        how = "settings"
    elif named and re.search(r"\b(?:πληρη οθονη|μεγαλη οθονη|full ?screen)\b", t):
        how = "full"
    elif re.search(r"\b(?:πισω|γυρνα|πηγαινε|παμε|back|go)\b.{0,12}\b(?:καμερα|camera)$", t):
        how = "camera"
    elif re.search(r"^(?:με βλεπεισ|τι (?:φοραω|φορω|κραταω|κρατω|κανω)|πωσ (?:φαινομαι|ειμαι)|do you see me|what am i (?:wearing|holding|doing)|how do i look|me vlepeis|ti (?:forao|foraw|kratao|krataw))\b", t):
        how = "see"
    return how if how and (named or window()) else ""


def press(h: int, button: str) -> bool:
    def use(e, _) -> bool:
        import uia
        p = direct.pattern(e, 10000)
        if not p:
            return False
        try:
            uia.call(p, 3)
            return True
        finally:
            uia.release(p)
    return bool(direct.each(h, lambda c: c["id"] == button and c["enabled"], use))


def label(h: int, button: str) -> str:
    return next((s.plain(c["name"]) for c in s.controls(h) if c["id"] == button), "")


def tiles(h: int) -> list[tuple[str, str]]:
    """The effects of the open category, also those that are scrolled away: (words, id)."""
    out: list[tuple[str, str]] = []
    direct.each(h, lambda c: c["type"] == "ListItem" and c["id"].startswith("tile_") and out.append((s.plain(re.sub(r", (?:new|selected|pro).*", "", c["name"])).strip(), c["id"])) or False, lambda e, _: None)
    return out


def category(h: int, name: str) -> bool:
    """These are switches: one that is on already stays as it is."""
    def use(e, _) -> bool:
        import uia
        p = direct.pattern(e, 10015)
        if not p:
            return False
        try:
            if direct.number(p, 4) != 1:
                uia.call(p, 3)
            return True
        finally:
            uia.release(p)
    return bool(direct.each(h, lambda c: c["id"] == "catv_" + name, use))


def effect(h: int, want: str) -> str:
    """Puts one effect on, or takes it off when `want` is empty. The name comes back as the app writes it."""
    if not label(h, "SurpriseMeButtonLeft"):
        press(h, "FilterToggleLeft")
        till(lambda: label(h, "SurpriseMeButtonLeft"), 3)
    if want == "?":
        return say("Τυχαίο εφέ", "A random effect") if press(h, "SurpriseMeButtonLeft") else ""
    if not want:
        if not press(h, "tile_$no_effect$"):  # it stands at the top, above the first category
            category(h, "Warp")
            till(lambda: any(i == "tile_$no_effect$" for _, i in tiles(h)), 2)
            if not press(h, "tile_$no_effect$"):
                return ""
        return say("Χωρίς εφέ", "No effect")
    if kind := next((k for k, r in KINDS.items() if re.fullmatch(r, want)), ""):
        category(h, kind)
        time.sleep(.5)
        return say("Διάλεξε από: ", "Choose from: ") + kind
    from desk import sound
    name = next((k for k, r in SAID.items() if re.fullmatch(r, want)), want)

    def among(have: list[str]) -> str:
        return next((x for x in have if x == name), "") or next((x for x in have if x.replace(" ", "") == name.replace(" ", "")), "") \
            or next((x for x in have if len(sound(name)) > 2 and sound(x) == sound(name)), "") or next((x for x in have if len(name) > 3 and x.startswith(name)), "")

    def find() -> tuple[str, str] | None:
        have = dict(tiles(h))
        return (x, have[x]) if (x := among(list(have))) else None
    hit = find()
    if not hit and (x := among([x for x in SEEN if x])):
        category(h, SEEN[x])
        till(lambda: find(), 2)
        hit = find()
    for k in KINDS if not hit and "" not in SEEN else ():
        if s.HALT.is_set():
            raise s.Stop("stopped by voice")
        category(h, k)
        time.sleep(.2)
        for x, _ in tiles(h):
            SEEN.setdefault(x, k)
        if hit := find():
            break
    else:
        if not hit:
            SEEN[""] = ""  # all of them were looked through once
    return hit[0].title() if hit and press(h, hit[1]) else ""


def till(ok, seconds: float) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if ok():
            return True
        time.sleep(.1)
    return False


def do(live, how: str) -> str:
    global filming
    h = window()
    if not h:
        live.act("open", "Photo Booth Pro")
        till(window, 12)
        h = window()
        if not h or not till(lambda: label(h, "CaptureButton"), 12):
            raise s.Stop(say("Το Photo Booth Pro δεν άνοιξε", "Photo Booth Pro did not open"))
    if s.u.IsIconic(h):
        s.u.ShowWindow(h, 9)
        time.sleep(.5)
    live.aim = live.last_h = h
    if how in PAGES:
        if not press(h, PAGES[how]):
            raise s.Stop(say("Δεν βρήκα αυτή τη σελίδα", "That page is not there"))
        return {"camera": say("Στην κάμερα", "At the camera"), "gallery": say("Οι φωτογραφίες σου", "Your pictures"),
                "build": say("Φτιάξε λωρίδα", "Build a strip"), "settings": say("Οι ρυθμίσεις", "The settings")}[how]
    if not label(h, "CaptureButton"):
        press(h, "CameraTab")
        if not till(lambda: label(h, "CaptureButton"), 5):
            raise s.Stop(say("Δεν βλέπω την κάμερα του Photo Booth", "The camera of Photo Booth is not there"))
    if how in ("filters", "full"):
        if not press(h, "FilterToggleLeft" if how == "filters" else "FullScreenButton"):
            raise s.Stop(say("Δεν βρήκα το κουμπί", "That button is not there"))
        return say("Έγινε", "Done")
    if how == "surprise" or how.startswith("effect:"):
        live.show(say("Ψάχνω το εφέ", "Looking for the effect"), "work")
        if not (got := effect(h, "?" if how == "surprise" else how[7:].strip())):
            raise s.Stop(say("Δεν βρήκα αυτό το εφέ", "That effect is not there"))
        return got
    running = "stop" in label(h, "CaptureButton") or time.time() - filming < 3600 and filming > 0
    if how == "stop":
        if not running:
            raise s.Stop(say("Δεν γράφει βίντεο τώρα", "No video is being recorded"))
        press(h, "CaptureButton")
        filming = 0.0
        return say("Σταμάτησα, είναι στη συλλογή", "Stopped, it is in the gallery")
    if running:
        raise s.Stop(say("Γράφει ακόμα βίντεο. Πες «σταμάτα το βίντεο»", "A video is still recording. Say “stop the video”"))
    was = label(h, "CaptureButton")
    if not press(h, MODES[how]):
        raise s.Stop(say("Δεν βρήκα το κουμπί", "That button is not there"))
    till(lambda: label(h, "CaptureButton") != was, .8)  # it is the same when that mode was on already
    if not press(h, "CaptureButton"):
        raise s.Stop(say("Δεν πάτησα τη λήψη", "The picture was not taken"))
    if how == "video":
        filming = time.time()
        return say("Γράφω. Πες «σταμάτα το βίντεο»", "Recording. Say “stop the video”")
    return say("Χαμογέλα!", "Smile!")
