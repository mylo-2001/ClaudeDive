"""The computer itself: how loud each program is, what uses it up, and programs that hang. Nothing here asks Claude. A program is asked to close as if the person pressed its X;
only when it does not, there is a second question before it is ended, because what is unsaved is lost then."""
from __future__ import annotations

import ctypes
import json
import os
import re
import subprocess
import time
from ctypes import wintypes as w

import duck
import lang
import screen as s

say = lang.say
NUMBER = r"(\d{1,3})(?: ?%| τοισ εκατο| percent)?"
UP, DOWN = r"δυναμωσε|ανεβασε|πιο δυνατα|louder|raise|turn up|volume up", r"χαμηλωσε|κατεβασε|πιο σιγα|quieter|lower|turn down|volume down"
MUTE, BACK = r"σιγαση|κλεισε (?:τον )?ηχο|βουβα\w*|mute|silence", r"ανοιξε (?:τον )?ηχο|unmute|βγαλε (?:τη )?σιγαση"
OF = r"(?: ?(?:στο|στον|στη|στην|του|τησ|το|τον|τη|την|of|on|for|the|in))+"
MASTER = re.compile(r"ηχοσ?|ενταση|volume|sound|μουσικη|music|τραγουδι|song|υπολογιστη?σ?|laptop|λαπτοπ|windows|φωνη|πληκτρ\w*|φωτειν\w*|brightness|οθονη|screen|φωτα?|light\w*|φωνη σου|your voice")
# never ended from here, whatever is asked: Windows itself, what protects it, and ClaudeDive
CORE = re.compile(r"(?:system|registry|idle|smss|csrss|wininit|winlogon|services|lsass|lsaiso|svchost|dwm|fontdrvhost|explorer|sihost|ctfmon|taskhostw|runtimebroker|conhost|dllhost|audiodg|spoolsv|searchhost|startmenuexperiencehost|"
                  r"shellexperiencehost|shellhost|textinputhost|applicationframehost|securityhealth\w*|msmpeng|nissrv|mpdefender\w*|smartscreen|memcompression|memory compression|secure system|vmmem\w*|lockapp|logonui|userinit|wudfhost|"
                  r"python|pythonw|claude|node)(?:\.exe)?", re.I)


def parse(text: str) -> tuple[str, str] | None:
    t = re.sub(r"\s+", " ", s.plain(text)).strip(" .!;,·?")
    t = re.sub(r"^(?:claude|κλοντ),? ", "", t)
    if re.fullmatch(r"(?:τι|ποιο(?: προγραμμα)?|ποια(?: προγραμματα)?|what|which(?: program| app)?)(?: ειναι αυτο που)? (?:τρωει|καιει|κολλαει|βαραινει|φορτωνει|γονατιζει|is eating|is using|uses|eats|slows(?: down)?|is slowing(?: down)?)"
                    r"(?: (?:τον|τη|την|το|τοση|τοσο|μου|my|the|so much|all))*(?: (?:υπολογιστη|επεξεργαστη|cpu|μνημη|ram|λαπτοπ|laptop|pc|computer|memory|processor|μπαταρια|battery))?", t) \
            or re.fullmatch(r"(?:γιατι (?:ειναι|παει|σερνεται) (?:τοσο )?(?:αργ\w+)?(?: ?(?:ο|το) (?:υπολογιστησ|λαπτοπ|pc|laptop))?|why is (?:my|the) (?:pc|computer|laptop) (?:so )?slow)", t):
        return "hogs", ""
    if m := re.fullmatch(r"(?:κλεισε|σκοτωσε|τερματισε|κλεισ' το|close|kill|end|quit)(?: (?:μου|το|αυτο|προγραμμα|ο,?τι|the|program|app|what|whatever|that|which))*? (?:που )?(?:κολλησε|εχει κολλησει|κολλαει|δεν (?:απανταει|ανταποκρινεται)|is (?:stuck|frozen|hanging)|hangs|froze|does not (?:answer|respond))", t):
        return "stuck", ""
    if (m := re.fullmatch(r"(?:σκοτωσε|τερματισε|κλεισε με το ζορι|kill|force (?:close|quit)|end)(?: (?:το|τον|τη|την|the|program|προγραμμα))* ([\w .+-]{2,40}?)(?: με το ζορι)?", t)) and len(m[1].split()) <= 3 and not re.search(r"\b(?:μου|σου|με|χρονο|ωρα|time|my|it|with|the)\b", m[1]):
        return "end", m[1]
    if re.fullmatch(r"(?:μικτησ|μειξη|μιξερ|(?:volume )?mixer|(?:δειξε(?: μου)?|show(?: me)?) (?:τον |the )?(?:μικτη|(?:volume )?mixer|ηχο (?:καθε|ανα) προγραμμα\w*)|ποια προγραμματα (?:εχουν|παιζουν) ηχο|which (?:apps|programs) (?:play|make) sound)", t):
        return "mixer", ""
    for verb, rule in (("back", BACK), ("mute", MUTE), ("up", UP), ("down", DOWN), ("set", r"βαλε|κανε|ρυθμισε|set|put|make")):
        if m := re.fullmatch(rf"(?:{rule})(?: (?:τον ηχο|την ενταση|ενταση|ηχο|sound|volume))?{OF} ([a-zα-ω][\w .+-]{{1,28}}?)(?:(?: στο| στα| σε| to| at)? {NUMBER})?(?: (?:ηχο|ενταση|volume|sound))?", t):
            name, n = m[1].strip(), m[2]
            if MASTER.fullmatch(name) or verb == "set" and (n is None or not re.search(r"ηχο|ενταση|volume|sound|%|τοισ εκατο|percent", t)) or (n and int(n) > 100) or not known(name):
                return None
            return "level", f"{name}|{n if n else verb}"
    return None


NICE = {"σποτιφαι": "spotify", "κρομ": "chrome", "φαιρφοξ": "firefox", "ντισκορντ": "discord", "ζουμ": "zoom", "τιμσ": "teams", "στιμ": "steam", "edge": "msedge", "βαιμπερ": "viber", "γουατσαπ": "whatsapp"}


def known(name: str) -> bool:
    """Only words that are a program: 'lower the price' is no order for the mixer."""
    n = NICE.get(name, name)
    return n in NICE.values() or n in {"spotify", "chrome", "firefox", "vlc", "opera", "brave", "slack", "obs", "potplayer", "foobar2000", "musicbee", "itunes", "netflix"} or n in {x.removesuffix(".exe") for x, _ in sounds()}


# ---------- how loud ----------
def sounds() -> list[tuple[str, object]]:
    try:
        return list(duck.programs(calls=True))  # the person names it, so a talk with people counts too
    except OSError:
        return []


def level(name: str, way: str):
    """Sets it and returns (program, now in %, back)."""
    want = NICE.get(name, name).replace(" ", "")
    some = [(n, v) for n, v in sounds() if want in n.removesuffix(".exe").replace(" ", "")]
    if not some:
        raise s.Stop(say(f"Το {name} δεν βγάζει ήχο τώρα", f"{name} plays no sound now"))
    old, now = [], 0
    for n, v in some:
        x, off = ctypes.c_float(), ctypes.c_int()
        duck.call(v, 4, ctypes.byref(x))
        duck.call(v, 6, ctypes.byref(off))
        old.append((v, x.value, off.value))
        if way in ("mute", "back"):
            duck.call(v, 5, ctypes.c_int(way == "mute"), None)
            now = 0 if way == "mute" else round(x.value * 100)
        else:
            now = max(0, min(100, round(x.value * 100) + (20 if way == "up" else -20) if way in ("up", "down") else int(way)))
            duck.call(v, 3, ctypes.c_float(now / 100), None)
            duck.call(v, 5, ctypes.c_int(0), None)
        duck.FREE.add(n)  # what they chose is not turned down or put back by the talk

    def undo() -> bool:
        for v, x, off in old:
            duck.call(v, 3, ctypes.c_float(x), None)
            duck.call(v, 5, ctypes.c_int(off), None)
        return True
    return some[0][0].removesuffix(".exe"), now, undo


def mixer() -> str:
    out = {}
    for n, v in sounds():
        x, off = ctypes.c_float(), ctypes.c_int()
        duck.call(v, 4, ctypes.byref(x))
        duck.call(v, 6, ctypes.byref(off))
        out[n.removesuffix(".exe")] = say("σίγαση", "muted") if off.value else f"{round(x.value * 100)}%"
    return "\n".join(f"{n}: {v}" for n, v in out.items()) or say("Κανένα πρόγραμμα δεν βγάζει ήχο τώρα", "No program plays sound now")


# ---------- what uses it up ----------
def table() -> list[dict]:
    """Every program of now, its processes together: {'name', 'cpu' (% of the whole computer), 'mb', 'pids'}."""
    code = ("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);$a=@{};Get-Process|%{$a[$_.Id]=$_.CPU};$t=[Diagnostics.Stopwatch]::StartNew();Start-Sleep -m 900;"
            "$s=(Get-Process -Id $PID).SessionId;$e=$t.Elapsed.TotalSeconds;Get-Process|?{$_.SessionId -eq $s -and $_.Id -ne $PID}|%{[pscustomobject]@{n=$_.ProcessName;i=$_.Id;m=$_.WorkingSet64;c=if($null -ne $_.CPU -and $null -ne $a[$_.Id]){($_.CPU-$a[$_.Id])/$e}else{0}}}|ConvertTo-Json -Compress")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", code], capture_output=True, encoding="utf-8", timeout=25, creationflags=0x08000000, stdin=subprocess.DEVNULL)
        rows = json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise s.Stop(say("Τα Windows δεν μου έδωσαν τη λίστα", "Windows did not give me the list")) from None
    out: dict[str, dict] = {}
    for x in rows if isinstance(rows, list) else [rows]:
        o = out.setdefault(x["n"].lower(), {"name": x["n"], "cpu": 0.0, "mb": 0, "pids": []})
        o["cpu"] += x["c"] / (os.cpu_count() or 1) * 100
        o["mb"] += x["m"] // 1_048_576
        o["pids"].append(x["i"])
    return list(out.values())


def hogs() -> str:
    some = table()
    line = lambda x: f"{x['name']}: {x['cpu']:.0f}% CPU, {x['mb'] / 1024:.1f} GB" + ("" if can(x["name"]) else say(" (των Windows, δεν κλείνει)", " (part of Windows, stays)") if CORE.fullmatch(x["name"]) and not re.match("python|claude|node", x["name"], re.I) else "")
    top = sorted((x for x in some if x["cpu"] >= 1), key=lambda x: -x["cpu"])[:4]
    big = [x for x in sorted(some, key=lambda x: -x["mb"])[:4] if x not in top]
    stuck = [s.exe(h) for h in hung()]
    return ((say("Κόλλησε: ", "Stuck: ") + ", ".join(stuck) + "\n" if stuck else "") + "\n".join(map(line, top + big))
            + say("\nΓια να κλείσει κάποιο: «τερμάτισε το …»", "\nTo end one: “kill …”"))


# ---------- closing ----------
def can(name: str) -> bool:
    return not CORE.fullmatch(name.lower().removesuffix(".exe"))


def windows() -> list[int]:
    out, kind = [], ctypes.WINFUNCTYPE(ctypes.c_bool, w.HWND, w.LPARAM)

    def each(h, _):
        if s.u.IsWindowVisible(h) and s.u.GetWindowTextLengthW(h):
            out.append(int(h))
        return True
    s.u.EnumWindows(kind(each), 0)
    return out


def hung() -> list[int]:
    return [h for h in windows() if s.u.IsHungAppWindow(w.HWND(h)) and can(s.exe(h))]


def pid(h: int) -> int:
    x = w.DWORD()
    s.u.GetWindowThreadProcessId(w.HWND(h), ctypes.byref(x))
    return x.value


def close(live, some: list[int]) -> str:
    """some: windows of one program. First its own X, with a yes; then, when it stays, ending it, with another."""
    name, title = s.exe(some[0]), s.title(some[0])[:60]
    whose = {pid(h): born(pid(h)) for h in some}
    if not can(name) or any(s.ours(h) for h in some) or os.getpid() in whose:
        raise s.Stop(say("Αυτό είναι των Windows ή δικό μου, δεν το κλείνω", "This belongs to Windows or to me, I do not close it"))
    frozen = any(s.u.IsHungAppWindow(w.HWND(h)) for h in some)
    if not live.sure("close", f"{name}\n{title}", say("Του ζητάω να κλείσει, όπως με το Χ", "I ask it to close, as with its X") if not frozen else say("Δεν απαντάει. Του ζητάω πρώτα να κλείσει μόνο του", "It does not answer. First I ask it to close by itself")):
        raise s.Stop(say("Εντάξει, μένει ανοιχτό", "All right, it stays open"))
    for h in some:
        s.u.PostMessageW(w.HWND(h), 0x10, 0, 0)
    end = time.time() + (4 if frozen else 6)
    while time.time() < end and any(s.u.IsWindow(w.HWND(h)) and s.u.IsWindowVisible(h) for h in some):
        time.sleep(.2)
    left = [h for h in some if s.u.IsWindow(w.HWND(h)) and s.u.IsWindowVisible(h)]
    if not left:
        return say(f"Έκλεισε το {name}", f"{name} is closed")
    if not frozen and not any(s.u.IsHungAppWindow(w.HWND(h)) for h in left):
        return say(f"Το {name} είναι ακόμα ανοιχτό, μάλλον σε ρωτάει κάτι", f"{name} is still open, it probably asks you something")
    if not live.sure("kill", f"{name}\n{title}", say("Δεν κλείνει. Αν το τερματίσω, ό,τι δεν έχεις αποθηκεύσει χάνεται", "It does not close. If I end it, what is not saved is lost")):
        raise s.Stop(say("Εντάξει, το αφήνω", "All right, I leave it"))
    for p in {pid(h) for h in left if s.u.IsWindow(w.HWND(h))}:
        if p and whose.get(p) and born(p) == whose[p]:  # the number may belong to another program by now
            stop(p)
    time.sleep(.6)
    return say(f"Τερματίστηκε το {name}", f"{name} was ended") if not any(s.u.IsWindow(w.HWND(h)) for h in left) else say(f"Τα Windows δεν με άφησαν να κλείσω το {name}", f"Windows did not let me close {name}")


def born(p: int) -> int:
    h = s.k.OpenProcess(0x1000, False, p)
    a = [ctypes.c_uint64() for _ in range(4)]
    ok = h and s.k.GetProcessTimes(w.HANDLE(h), *map(ctypes.byref, a))
    s.k.CloseHandle(w.HANDLE(h))
    return a[0].value if ok else 0


def stop(p: int) -> None:
    h = s.k.OpenProcess(1, False, p)
    if h:
        s.k.TerminateProcess(w.HANDLE(h), 1)
        s.k.CloseHandle(w.HANDLE(h))


def do(live, what: str, arg: str) -> None:
    if what == "level":
        name, way = arg.split("|")
        who, now, undo = level(name, way)
        live.back = undo
        return live.show(f"{who[:20]}: {now}%", "done")
    if what == "mixer":
        return live.answer(mixer(), hold=14)
    if what == "hogs":
        live.show(say("Κοιτάω τι τρέχει", "Looking what runs"), "work")
        return live.answer(hogs(), hold=20)
    if what == "stuck":
        some = hung()
        if not some:
            raise s.Stop(say("Δεν βλέπω κάτι κολλημένο", "I see nothing that hangs"))
        return live.answer(close(live, [h for h in some if pid(h) == pid(some[0])]))
    want = s.plain(NICE.get(arg.strip(), arg.strip())).replace(" ", "")
    some = [h for h in windows() if want in s.plain(s.exe(h)).replace(" ", "")] or [h for h in windows() if want in s.plain(s.title(h)).replace(" ", "")]
    if not some:
        raise s.Stop(say(f"Δεν βρήκα ανοιχτό το {arg}", f"{arg} is not open"))
    if len({s.exe(h) for h in some}) > 1:
        raise s.Stop(say("Ταιριάζουν δύο προγράμματα, πες το όνομά του", "Two programs fit, say its name"))
    live.answer(close(live, some))
