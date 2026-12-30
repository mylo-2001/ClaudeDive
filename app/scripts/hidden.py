"""/hidden: a job on web pages in a browser of ClaudeDive's own, on a desktop that is not shown. The person keeps the mouse and the keyboard; a small porthole shows what happens there.
That browser has no accounts of the person. Before something is sent it asks, whatever else is going on; paying, buying, accepting terms and passwords it never does."""
from __future__ import annotations

import base64
import json
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import lang
import local
import papers
import screen as s

say = lang.say
ROOM = Path.home() / ".claude/skills-data/room"
NOW: list = []  # the job that runs, at most one
LOCK = threading.Lock()


def parse(raw: str) -> str:
    """The job, when they ask for it out of sight; else ''."""
    t = s.plain(raw)
    if len(t) != len(raw):
        return ""
    how = r"(?:στα κρυφα|κρυφα|στο παρασκηνιο|χωρισ (?:να (?:μου )?παρεισ |το )?(?:το )?ποντικι(?: μου)?|sta krifa|sta kryfa|krifa|kryfa|sto paraskinio|out of sight|in the background|behind the scenes|without (?:taking )?my mouse)"
    m = re.match(rf"\s*(?:claude,? )?{how}[\s,:]+(.{{8,}})", t, re.S) or re.match(rf"\s*(?:claude,? )?(.{{8,}}?)[\s,]+{how}\s*[.!]*\s*$", t, re.S)
    if not m or not re.search(r"ψαξ|βρεσ|βρησ|βρειτ|κοιτα|δεσ|μαθε|συγκριν|συμπληρ|μαζεψ|psax|vres|koita|sigkrin|sygkrin|simplir|mazeps|search|find|look|check|compare|collect|fill|browse|σελιδα|\bsite|web|https?:", m[1]):
        return ""  # music or a timer in the background is something else
    return raw[m.start(1):m.end(1)].strip(" ,.")


class Job:
    def __init__(self, live, words: str, name: str = "", after=lambda said: said):
        self.name, self.after = name, after  # the short name of a longer order; what becomes of the finished text
        self.live, self.words, self.on, self.ask, self.hole = live, words, True, None, None

    def going(self) -> bool:
        return self.on

    def send(self, **m) -> None:
        try:
            self.hole.stdin.write(json.dumps(m).encode() + b"\n")
            self.hole.stdin.flush()
        except (OSError, ValueError, AttributeError):
            pass  # the porthole is closed; the job goes on

    def tell(self, what: str, at, picture) -> None:
        m = {}
        if what:
            m["say"] = " ".join(what.split())[:90]
        if at:
            m["at"] = [round(at[0]), round(at[1])]
        if picture:
            m["pic"] = base64.b64encode(picture).decode()
        self.send(**m)

    def yes(self, name: str, where: str, text: str) -> bool:
        """Only a click counts here: the person is busy with something else, so a word in the room must not be enough."""
        live = self.live
        if not live.face or not live.face.at:
            return False
        self.send(say=say("Περιμένω το ναι σου", "Waiting for your yes"))
        x, y = live.face.at
        what = f"{name}\n{where[:200]}" + (f"\n\n{text}" if text else "")
        self.ask = live.window(mode="ask", what=what, kind="hidden", app=say("Από τον κρυφό browser, χωρίς λογαριασμό σου", "From the hidden browser, without an account of yours"), at=[x + live.face.w // 2, y])
        end = time.time() + 180
        try:
            while self.ask.poll() is None and self.on and time.time() < end:
                time.sleep(.05)
            return self.on and self.ask.poll() is not None and '"yes"' in self.ask.stdout.read()
        finally:
            if self.ask.poll() is None:
                self.ask.kill()
            self.ask = None

    def work(self) -> None:
        import brain
        import chrome
        import limits
        import surf
        web = talk = None
        live, mood, words = self.live, "stop", ""
        try:
            self.hole = s.tie(subprocess.Popen([sys.executable, str(Path(__file__).with_name("porthole.py")), "show"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000))
            s.STATE.mkdir(exist_ok=True)
            rules = s.STATE / "hidden-rules.txt"
            rules.write_text(surf.RULES, encoding="utf-8")
            talk = surf.Talk(brain.launch("sonnet", "low", rules), limits.saw)
            web = chrome.Chrome(ROOM)
            what = papers.kind(self.name or self.words)
            note = f"Today is {time.strftime('%A %Y-%m-%d')}." + (" The program saves what you write in done as the file they want, so write its whole content there (rows with cells between | for a table) and never say that you cannot make files." if what else "")
            got = surf.surf(self.words, talk, self.tell, self.yes, self.going, web, note)
            words, mood = got["text"], "done" if got["ok"] else "stop"
            if got["ok"]:
                words = self.after(words)
            if got["ok"] and what:
                import coder
                f = papers.save(what, " ".join(re.sub(r"\S*(?:://|www\.)\S*", "", self.name or self.words).split()[:7]), re.sub(r"(?m)^#+\s*|\*\*", "", words), coder.home() / "Hidden")
                words = say(f"Έτοιμο: {f}", f"Done: {f}")
        except surf.Over as e:
            words = {"stopped": "", "limit": say("Το πλάνο σου έφτασε στο όριο, η κρυφή δουλειά σταμάτησε", "Your plan reached its limit, the hidden job stopped"),
                     "too slow": say("Αργούσε πολύ και το σταμάτησα", "It took too long, so I stopped it"), "too many steps": say("Ήθελε πάρα πολλά βήματα, πες το πιο συγκεκριμένα", "It needed too many steps, say it more exactly"),
                     }.get(str(e), say("Η κρυφή δουλειά κόπηκε στη μέση, πες το ξανά", "The hidden job broke off, say it again"))
        except chrome.Trouble as e:
            words = say("Δεν βρήκα Chrome ή Edge για την κρυφή δουλειά", "I found no Chrome or Edge for the hidden job") if "no Chrome" in str(e) else say("Ο κρυφός browser δεν άνοιξε, πες το ξανά", "The hidden browser did not open, say it again")
        except (s.Stop, OSError) as e:
            words = str(e) or say("Κάτι δεν πήγε καλά", "Something went wrong")
        finally:
            for x in (talk, web):
                try:
                    x and x.close()
                except (OSError, chrome.Trouble):
                    pass
            self.send(say=say("Έτοιμο", "Done") if mood == "done" else say("Σταμάτησα", "Stopped"), mood=mood)
            try:
                self.hole and self.hole.stdin.close()  # it leaves by itself
            except OSError:
                pass
            with LOCK:
                NOW[:] = [x for x in NOW if x is not self]
        if words and live.on:
            live.answer(words, hold=20)

    def stop(self) -> None:
        self.on = False


def stop() -> bool:
    """The word 'stop' reaches it too."""
    with LOCK:
        got = list(NOW)
    for x in got:
        x.stop()
    return bool(got)


def do(live, text: str, name: str = "", after=lambda said: said) -> None:
    words = text.strip()
    if s.plain(words) in ("stop", "off", "σταματα", "στοπ", "κλεισε"):
        return live.show(say("Σταμάτησα την κρυφή δουλειά", "I stopped the hidden job") if stop() else say("Δεν τρέχει κρυφή δουλειά", "No hidden job is running"), "done")
    if len(words) < 8:
        raise s.Stop(say("Γράψε τη δουλειά, π.χ. /κρυφά βρες τρία ξενοδοχεία στο Ναύπλιο και σύγκρινέ τα", "Write the job, for example /hidden find three hotels in Nafplio and compare them"))
    if s.hush(words):
        raise s.Stop(say("Έχει μέσα κάτι που μοιάζει με κωδικό, δεν το δίνω σε σελίδες", "It has something like a password in it, I do not give it to web pages"))
    if local.ON:
        raise s.Stop(say("Η κρυφή δουλειά θέλει το Claude, όχι το δικό σου μοντέλο. Γράψε /τοπικό off", "The hidden job needs Claude, not your own model. Write /local off"))
    with LOCK:
        if NOW:
            raise s.Stop(say("Τρέχει ήδη μια κρυφή δουλειά. Πες «στοπ» για να τη σταματήσω", "A hidden job is already running. Say “stop” to end it"))
        job = Job(live, words, name, after)
        NOW.append(job)
    threading.Thread(target=job.work, daemon=True).start()
    live.show(say("Το κάνω στα κρυφά, το ποντίκι μένει δικό σου", "I do it out of sight, the mouse stays yours"), "done")
