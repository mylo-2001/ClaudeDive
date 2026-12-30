"""Linux and Mac: /meeting takes the notes of a talk, /live keeps its eyes on one window. Both are jobs that go on until the person ends them.
The sound is turned into words on this computer and is not kept. A window is compared here, and Claude gets a picture only when something changed."""
from __future__ import annotations

import io
import json
import re
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

import ear
import lang
import rules
import stream
from rules import Stop, plain

say = lang.say
MAC = sys.platform == "darwin"
PIECE, REST, HOURS = 25.0, .9, 3 * 3600  # the longest piece in seconds, the pause that ends one, and the longest talk
ENDS = r"(?:off|stop|end|finish|done|κλεισ\w*|σταματ\w*|τελ\w*|kleis\w*|telos|aus|ende|arret\w*|fin|fine|fim)\b"
NOW: list = []  # the notes that are taken at this moment


# ---------- /meeting
def speakers():
    """What comes out of the speakers, the others in a call: a program that gives it, or on a Mac a source of its own, when it may look at the screen (that is one permission there)."""
    import shutil
    if MAC:
        import Quartz
        import scenes
        return scenes.others if Quartz.CGPreflightScreenCaptureAccess() else []
    at = shutil.which("parec")
    return [at, "--device=@DEFAULT_MONITOR@", "--format=s16le", f"--rate={ear.RATE}", "--channels=1", "--latency-msec=60", "--client-name=ClaudeDive"] if at else []


class Notes:
    def __init__(self, title: str, model: Path, save):
        self.title, self.model, self.save, self.rows, self.start, self.off = title, model, save, [], time.time(), threading.Event()
        self.lock, self.heard, self.wrong = threading.Lock(), 0.0, ""
        self.all = [threading.Thread(target=self.listen, args=a, daemon=True) for a in (("me", None), *((("others", speakers()),) if speakers() else ()))]
        for t in self.all:
            t.start()

    def listen(self, who: str, order: list[str] | None) -> None:
        """Cuts the sound into pieces at the pauses. Silence is never given to the speech model: it makes words up from it."""
        import numpy as np
        one, floor, talk, last, n = [], None, 0, 0.0, 0
        work: list[threading.Thread] = []

        def cut() -> None:
            nonlocal one, talk
            if talk >= ear.SPOKEN:
                begin = self.start + max(0.0, self.at(n) - len(one) * .03)
                work[:] = [t for t in work if t.is_alive()] + [threading.Thread(target=self.words, args=(who, begin, b"".join(one), work[-1] if work else None), daemon=True)]
                work[-1].start()
            one, talk = [], 0
        try:
            for b in order(self.off) if callable(order) else ear.pieces(self.off, HOURS, order):
                x = np.frombuffer(b[:len(b) // 2 * 2], np.int16).astype(np.float32)
                loud = float(np.sqrt((x * x).mean())) if len(x) else 0.0
                n += 1
                if loud:
                    self.heard = time.time()
                    floor = loud if floor is None else min(loud, floor * 1.004 + .05)
                one.append(b)
                if loud > max(180.0, (floor or 0) * 3):
                    talk, last = talk + 1, n
                if not talk and len(one) > 20:
                    one = one[-17:]  # half a second before the first word
                elif talk and ((n - last) * .03 > REST and len(one) * .03 > 6 or len(one) * .03 > PIECE):
                    cut()
        except ear.Trouble as e:
            self.wrong = self.wrong or (str(e) if who == "me" else "")
        cut()
        for t in work:
            t.join()

    def at(self, n: int) -> float:
        return n * .03

    def words(self, who: str, begin: float, pcm: bytes, before: threading.Thread | None) -> None:
        if before:
            before.join()  # in their order, and never two readings of one voice at once
        try:
            text = ear.words(pcm, self.model, lang.SPEECH)
        except ear.Trouble:
            return
        with self.lock:
            self.rows.append((begin - self.start, who, text))
            self.save(self.text())

    def text(self) -> str:
        me, others = say("Εγώ", "Me"), say("Άλλοι", "Others")
        return "\n".join(f"[{int(t) // 60:02}:{int(t) % 60:02}] {me if w == 'me' else others}: {x}" for t, w, x in sorted(self.rows))


def meeting(live, text: str, model: Path, mic) -> None:
    t = plain(text).strip()
    if re.match(ENDS, t):
        if not NOW:
            raise Stop(say("Δεν κρατάω σημειώσεις τώρα", "I am not taking notes now"))
        NOW[0].off.set()
        return live.answer(say("Τελειώνω και γράφω τις σημειώσεις. Θα τις δεις στη δουλειά της σύσκεψης.", "I finish and write the notes. You will see them in the job of the meeting."))
    if NOW:
        return live.answer(say(f"Κρατάω σημειώσεις εδώ και {int(time.time() - NOW[0].start) // 60} λεπτά.\nΤελειώνει με /meeting off", f"I have been taking notes for {int(time.time() - NOW[0].start) // 60} min.\n/meeting off ends it"))
    if not mic():
        live.permit()
        raise Stop(say("Θέλω το μικρόφωνο ανοιχτό στις άδειες", "I need the microphone on in the permissions"))
    if ear.missing(model):
        raise Stop(say("Πάτα πρώτα μία φορά το κουμπί του μικροφώνου, για να κατέβει το μοντέλο ομιλίας.", "First press the button of the microphone once, to fetch the speech model."))
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", " ".join(text.split()))[:46]
    if not live.sure("meeting", (title + "\n" if title else "") + say("Το ξέρουν και συμφωνούν όλοι όσοι θα ακουστούν; Σε πολλές χώρες αυτό το ζητάει ο νόμος.\n", "Does everybody who will be heard know, and agree? In many countries the law asks for that.\n")
                     + (say("Ακούω το μικρόφωνο και τον ήχο του υπολογιστή", "I hear the microphone and the sound of the computer") if speakers() else say("Ακούω μόνο το μικρόφωνο", "I hear only the microphone"))
                     + say(", γράφω τα λόγια εδώ και δεν αποθηκεύω ήχο. Στο τέλος τα λόγια πάνε μία φορά στο Claude, με τον λογαριασμό σου, για την περίληψη.\nΤελειώνει με /meeting off.",
                           ", write the words here and save no sound. At the end the words go to Claude once, on your account, for the summary.\n/meeting off ends it.")):
        raise Stop(say("Εντάξει, δεν ακούω", "All right, I do not listen"))
    import meeting as rules_
    import papers
    import skills
    at, name, whole = sys.modules["coder"].home() / "Meetings", title or say("Σύσκεψη", "Meeting"), []
    at.mkdir(mode=0o700, parents=True, exist_ok=True)
    at.chmod(0o700)  # what people said is only for this person

    def save(words: str) -> None:
        called = name + say(" όλα τα λόγια", " all words")
        if whole:
            papers.txt(whole[0], called, papers.cells(words))
        else:
            whole.append(papers.save("txt", called, words, at))
    m = Notes(title, model, save)
    NOW[:] = [m]
    try:
        __import__("home").moment(live, "meeting")
        while not m.off.is_set() and live.turn == 0 and time.time() - m.start < HOURS and any(x.is_alive() for x in m.all):
            live.show(say(f"Κρατάω σημειώσεις, {int(time.time() - m.start) // 60} λεπτά. Τέλος με /meeting off", f"Taking notes, {int(time.time() - m.start) // 60} min. /meeting off ends it"))
            if not mic():
                m.wrong = "shut"
                break
            if time.time() - m.start > 12 and not m.heard:
                m.wrong = "closed"
                break
            time.sleep(.3)
    finally:
        m.off.set()
        NOW.clear()
    live.show(say("Γράφω όσα ακούστηκαν", "Writing what was said"))
    end = time.time() + 600
    for x in m.all:
        x.join(max(0, end - time.time()))
    text = m.text()
    if not mic():
        m.wrong = "shut"
    if m.wrong == "shut" and not whole:
        raise Stop(say("Σταμάτησα, γιατί έκλεισες το μικρόφωνο.", "I stopped, because you switched the microphone off."))
    if m.wrong and not text:
        raise Stop(say("Το μικρόφωνο δεν δίνει ήχο. Δες αν επιτρέπεται στις ρυθμίσεις, στο απόρρητο.", "The microphone gives no sound. See in the settings, under privacy, whether it is allowed."))
    if len(text) < 40 or not whole:
        raise Stop(say("Δεν άκουσα αρκετά λόγια για σημειώσεις", "I did not hear enough words for notes"))
    here = say(f"Τα λόγια είναι εδώ:\n{whole[0]}", f"The words are here:\n{whole[0]}")
    if live.turn:
        raise Stop(here)
    if m.wrong == "shut":  # they took the permission back: nothing more is done with it
        raise Stop(say("Σταμάτησα, γιατί έκλεισες το μικρόφωνο. ", "I stopped, because you switched the microphone off. ") + here)
    live.show(say("Φτιάχνω τις σημειώσεις", "Making the notes"))
    got = skills.talk(rules_.rules(), "The transcript:\n" + text[-300_000:], lambda: live.turn == 0 and mic(), "sonnet", 240).strip()
    if not mic():
        raise Stop(say("Σταμάτησα, γιατί έκλεισες το μικρόφωνο. ", "I stopped, because you switched the microphone off. ") + here)
    if not got:
        return live.answer(say("Οι σημειώσεις δεν βγήκαν. ", "The notes did not come. ") + here)
    f = papers.save("docx", name, got, at)
    live.answer(f"{got}\n\n" + say(f"Το αρχείο: {f}\nΈλεγξέ τες, η ομιλία ακούγεται και λάθος.", f"The file: {f}\nCheck them, speech is also heard wrong.") + "\n" + here)


# ---------- /live
LONG, CALM, MOST, MINUTE = 1800, 480, 300, 15  # seconds in all, seconds without any change, looks in all, looks in one minute
SMALL, TINY = (96, 54), 4 / (96 * 54)  # four cells: a written word counts, a blinking cursor does not


def cells(im):
    import numpy as np
    return np.asarray(im.convert("L").resize(SMALL), np.int16)


def moved(a, b) -> float:
    return 1.0 if a is None else float((abs(a - b) > 12).mean())


def spot(box, size: tuple) -> tuple | None:
    """A place in a picture as parts of it, or None when it is not a real one."""
    if not isinstance(box, list) or len(box) != 4 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v != v for v in box):
        return None
    x, y, w, h = box[0] / size[0], box[1] / size[1], box[2] / size[0], box[3] / size[1]
    return (x, y, w, h) if x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= 1.02 and y + h <= 1.02 and w * h < .6 else None


def watch(j: dict, picture, talk, going, tell, today: str, film=lambda: True) -> str:
    """picture() gives the window now, or None while it shows something private. tell(words) shows them to the person."""
    flow = stream.Flow(lambda: picture() if film() else None, each=.4 if sys.platform == "darwin" else .2)
    flow.start()
    try:
        return "\n".join(looking(j, picture, talk, going, tell, today, flow, film)[-12:]) or say("Κοίταζα, και δεν χρειάστηκε να σου πω κάτι.", "I watched, and there was nothing I had to tell you.")
    finally:
        flow.stop()


def looking(j: dict, picture, talk, going, tell, today: str, flow, film) -> list[str]:
    seen = still = None
    log, told, times, born, change, looks = deque(maxlen=40), [], deque(maxlen=MINUTE), time.time(), time.time(), 0
    while going() and time.time() - born < LONG and time.time() - change < CALM and looks < MOST:
        t0 = time.time()
        if seen is not None and flow.film and flow.film[-1][0] < flow.at and time.time() - flow.at < 15:  # nothing moved since the last look: no large picture is needed to know that
            time.sleep(.2)
            continue
        im = picture()
        if im is None:
            seen = still = None
            time.sleep(1.5)
            continue
        now = cells(im)
        calm, still = moved(still, now) < TINY, now
        if moved(seen, now) > TINY and (calm or t0 - change > 3) and (len(times) < MINUTE or t0 - times[0] > 60):  # it changed, and it came to rest
            change = t0
            seen, looks = now, looks + 1
            times.append(t0)
            im.thumbnail((1280, 1280))
            b = io.BytesIO()
            im.convert("RGB").save(b, "JPEG", quality=80)
            between = flow.between(im) if film() else []  # what came and went needs the yes to the text that names it
            flow.sent()
            flow.at = t0  # what came while this picture was made ready is still news
            said = talk.ask(f"{today}\nWhat happened so far:\n" + "\n".join(log) + ("\nYou said last: " + told[-1] if told else "") + (f"\nThe first {len(between)} small pictures show what came and went since your last look; the last one is" if between else "\nThe picture is") + " the window now. A box belongs to the last picture:", [*between, b.getvalue()], going, 60)
            try:
                x = json.loads(said[said.index("{"):said.rindex("}") + 1])
            except ValueError:
                x = {}
            box = x.get("box") if isinstance(x, dict) else None
            see, words = (" ".join(str(x.get(n) or "").split())[:200] if isinstance(x, dict) else "" for n in ("see", "say"))
            if see:
                log.append(see)
                j["now"] = see[:110]
            if words and words not in told and not rules.hush(words):
                told.append(words)
                tell(words, spot(box, im.size))
            if isinstance(x, dict) and x.get("end") is True:
                break
        time.sleep(max(.1, .45 - (time.time() - t0)))
    return told
