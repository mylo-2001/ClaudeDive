"""Editing a film the person made: cuts the pauses, writes subtitles into it, keeps a part, makes it upright for a phone.

  "κόψε τις παύσεις από το βίντεο και βάλε υπότιτλους"      the file selected in Explorer, else the newest film of today and yesterday
  "βάλε υπότιτλους στο αρχείο εκδρομή"  ·  "κράτα το βίντεο από 0:10 έως 0:45"  ·  "κάνε το τελευταίο βίντεο κάθετο"
The original is never changed: the result is a new file beside it. Everything happens on this computer."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np

import lang
import screen as s

say = lang.say
KINDS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
FILM = r"(?:βιντεο\w*|video\w*|vinteo|ταινι\w*|αρχει\w*|file|clip|κλιπ|film)"
PAUSE = r"(?:παυσ\w*|κεν\w*|σιωπ\w*|ησυχι\w*|paus\w*|silence\w*|gaps?|pafs\w*)"
SUBS = r"(?:υποτιτλ\w*|subtitl\w*|captions?|ipotitl\w*|upotitl\w*)"
MINE = rf"(?:αρχειο|file|(?:τελευταιο|last|latest|newest)(?: μου| my)? {FILM}|{FILM} (?:μου|που (?:εγραψα|τραβηξα|γυρισα)|i (?:made|recorded))|my {FILM})"
CLOCK = r"(\d{1,2}(?::\d{2}){1,2}|\d{1,4}(?= ?(?:δευτ\w*|sec\w*)))"
QUIET = 0x08000000


def seconds(t: str) -> float:
    n = 0
    for p in t.split(":"):
        n = n * 60 + int(p)
    return float(n)


def parse(raw: str) -> str | None:
    """'cut,subs,tall|from|to|name', or None. Subtitles alone need a file of theirs: else a player on the screen is meant."""
    t = re.sub(r"^(?:claude|κλοντ|κλωντ)[\s,.!]+", "", s.plain(raw).strip(" .!;,·"))
    if len(t) > 160 or re.search(r"\b(?:πωσ|how|email|mail|στειλε|send|youtube|netflix|word|excel|κειμεν\w*|εγγραφο\w*|κελι\w*|text|document|cells?)\b", t):
        return None
    if re.match(r"(?:σταματα|ακυρωσε|stop|cancel)\b.*\b(?:μονταζ|editing|edit)\b", t):
        return "stop"
    cut = re.search(rf"\b(?:κοψε|βγαλε|αφαιρεσε|σβησε|κοψτε|cut|remove|trim|delete|kopse)\b.{{0,24}}\b{PAUSE}\b", t)
    mine = re.search(rf"\b{MINE}\b|\.(?:mp4|mov|mkv|webm|m4v|avi)\b", t)
    subs = re.search(rf"\b(?:βαλε|προσθεσε|γραψε|φτιαξε|καψε|add|put|write|burn|make|vale)\b.{{0,24}}\b{SUBS}|\b(?:με|with|και|and) {SUBS}", t) and (cut or mine)
    part = re.search(rf"\b(?:κρατα|κρατησε|κοψε|keep|cut|trim)\b.*?\b(?:απο|from)(?: το| τα)? ?{CLOCK}.*?\b(?:εωσ|μεχρι|ωσ|στο|to|until|till)(?: το| τα)? ?{CLOCK}", t)
    part = part if part and re.search(rf"\b{FILM}\b|\.(?:mp4|mov|mkv|webm|m4v|avi)\b", t) else None
    tall = re.search(r"\b(?:καθετο|vertical|upright|portrait|9:16)\b", t) and re.search(rf"\b{FILM}\b", t) and (cut or mine or part or re.search(r"\b(?:κανε|γυρνα|make|turn)\b", t))
    if not (cut or subs or part or tall):
        return None
    name = ""
    if m := re.search(rf"\b(?:αρχειο|file|{FILM}) (?:με (?:το )?ονομα |named |called |το )?[«\"']?([\w][\w .()-]*?)[»\"']?(?= και | and | με | with | απο | from | καθετο| vertical|,|$)", t):
        name = m[1] if not re.match(r"(?:μου|που|και|my|απο|καθετο|vertical|στο|εωσ|αυτο|this)\b", m[1]) else ""
        name = raw[len(raw) - len(t) + m.start(1):][:len(name)] if name and len(s.plain(raw)) == len(raw) and raw and s.plain(raw).endswith(t) else name
    if m := re.search(r"([^\\/:*?\"<>|,«»]+\.(?:mp4|mov|mkv|webm|m4v|avi))\b", raw, re.I):
        name = re.sub(r"^.*\b(?:στο|από το|το|to|from|file|βίντεο|αρχείο|video)\s+", "", m[1], flags=re.I).strip()
    how = ",".join(a for a, b in (("cut", cut), ("subs", subs), ("tall", tall)) if b)
    return "|".join([how, *(str(seconds(x)) for x in (part[1], part[2])), name] if part else [how, "", "", name])


GIVEN = None  # a film that was dropped on the creature


def source(name: str) -> Path:
    import files
    if GIVEN:
        return GIVEN
    if name:
        got = [f for f in files.find(name, False) if f.suffix.lower() in KINDS]
        if not got:
            raise s.Stop(say(f"Δεν βρήκα βίντεο «{name}»", f"I found no video “{name}”"))
        return max(got, key=lambda f: f.stat().st_mtime)
    if got := [f for f in files.explorer()[1] if f.suffix.lower() in KINDS]:
        return got[0]
    new = [f for d in ("Videos", "Desktop", "Downloads", "Videos/ClaudeDive", "Videos/Captures", "Videos/Εγγραφές οθόνης", "Videos/Screen Recordings", "OneDrive/Desktop")
           if (Path.home() / d).is_dir() for f in (Path.home() / d).iterdir() if f.suffix.lower() in KINDS and time.time() - f.stat().st_mtime < 2 * 86400]
    if not new:
        raise s.Stop(say("Διάλεξε το βίντεο στον φάκελό του και πες το ξανά", "Select the video in its folder and say it again"))
    return max(new, key=lambda f: f.stat().st_mtime)


def facts(f: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,avg_frame_rate:stream_side_data=rotation:format=duration", "-of", "json", str(f)], capture_output=True, creationflags=QUIET)
    try:
        x = json.loads(r.stdout)
        v = next(i for i in x["streams"] if i["codec_type"] == "video")
        a, b = map(int, v["avg_frame_rate"].split("/"))
        turned = any(abs(int(float(d.get("rotation", 0)))) % 180 == 90 for d in v.get("side_data_list", []))
        w, h = (v["height"], v["width"]) if turned else (v["width"], v["height"])
        return {"w": w, "h": h, "rate": min(60, max(10, round(a / b) if b else 30)), "long": float(x["format"]["duration"]), "sound": any(i["codec_type"] == "audio" for i in x["streams"])}
    except (ValueError, KeyError, StopIteration, ZeroDivisionError):
        raise s.Stop(say("Αυτό το αρχείο δεν ανοίγει σαν βίντεο", "This file does not open as a video"))


def keep(mono: np.ndarray, rate: int, pause: float = .55, before: float = .12, after: float = .2) -> list[tuple[float, float]]:
    """The parts with a voice, in seconds. The line between voice and silence is measured in this very recording."""
    n = rate // 50  # 20 ms
    x = mono[:len(mono) // n * n].reshape(-1, n).astype(np.float32)
    if len(x) < 25:
        return [(0, len(mono) / rate)]
    db = 20 * np.log10(np.sqrt((x * x).mean(1)) + 1)
    db = np.convolve(np.pad(db, 1, "edge"), np.ones(3) / 3, "valid")
    low, high = np.percentile(db, 8), np.percentile(db, 92)
    if high - low < 12:  # music or noise all the way: nothing here is a pause
        return [(0, len(mono) / rate)]
    loud = np.flatnonzero(db > low + max(6, (high - low) * .32))
    parts = []
    for i in loud / 50:
        if parts and i - parts[-1][1] < pause:
            parts[-1][1] = i + .02
        else:
            parts.append([i, i + .02])
    end, out = len(mono) / rate, []
    for a, b in parts:
        if b - a < .08:
            continue  # a click, not a word
        a, b = max(0, a - before), min(end, b + after)
        if out and a - out[-1][1] < .1:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out or [(0, end)]


def join(sound: np.ndarray, parts: list[tuple[int, int]], rate: int, fps: int) -> np.ndarray:
    """The same parts of the sound, counted in pictures, with 6 ms of soft edge so that no cut clicks."""
    soft, out = np.linspace(0, 1, rate * 6 // 1000, dtype=np.float32)[:, None], []
    for a, b in parts:
        n, x = round((b - a) * rate / fps), sound[round(a * rate / fps):round(b * rate / fps)].astype(np.float32)
        x = np.pad(x, ((0, max(0, n - len(x))), (0, 0)))[:n]
        if len(x) > 2 * len(soft):
            x[:len(soft)] *= soft
            x[-len(soft):] *= soft[::-1]
        out.append(x.astype(np.int16))
    return np.concatenate(out)


def lines(rows: list[dict], most: int) -> list[tuple[float, float, str]]:
    """Whisper's sentences as lines that are read at a glance; a long one is shared out by its letters."""
    out = []
    for r in rows:
        t, a, b = " ".join(r["text"].split()), r["start"] / 1000, r["end"] / 1000
        if not t or b <= a:
            continue
        pieces, now = [], ""
        for w in t.split():
            if now and len(now) + 1 + len(w) > most or now and now[-1] in ".!;?·" and len(now) > most * .4:
                pieces.append(now)
                now = w
            else:
                now = f"{now} {w}".strip()
        pieces.append(now)
        if len(pieces) > 1 and len(pieces[-1]) < 6 and len(pieces[-2]) + len(pieces[-1]) < most * 1.3:
            pieces[-2:] = [pieces[-2] + " " + pieces[-1]]
        whole, at = sum(map(len, pieces)), a
        for p in pieces:
            to = at + (b - a) * len(p) / whole
            out.append((at, to, p))
            at = to
    fixed = []
    for i, (a, b, t) in enumerate(out):
        a = max(a, fixed[-1][1] if fixed else 0)
        nxt = out[i + 1][0] if i + 1 < len(out) else b + 1
        fixed.append((a, max(a + .2, min(max(b, a + .7), max(nxt, a + .2))), t))
    return fixed


def ass(rows: list, w: int, h: int) -> str:
    stamp = lambda t: f"{int(t // 3600)}:{int(t // 60) % 60:02}:{t % 60:05.2f}"
    size, up = round(min(w, h) * .062 if h > w else h * .062), round(h * (.2 if h > w else .07))
    head = f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n" \
           f"Style: S,Segoe UI Semibold,{size},&H00FFFFFF,&H00141210,&H90000000,0,1,{max(2, size / 14):.1f},{size / 30:.1f},2,{w // 12},{w // 12},{up},1\n\n[Events]\nFormat: Layer,Start,End,Style,Text\n"
    safe = lambda t: t.replace("\\", "/").replace("{", "(").replace("}", ")")
    return head + "".join(f"Dialogue: 0,{stamp(a)},{stamp(b)},S,{safe(t)}\n" for a, b, t in rows)


def srt(rows: list) -> str:
    stamp = lambda t: f"{int(t // 3600):02}:{int(t // 60) % 60:02}:{int(t % 60):02},{int(t * 1000) % 1000:03}"
    return "".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(rows, 1))


class Edit(threading.Thread):
    """One film at a time, in the background. step(text) tells how far it is; done(text, file) comes at the end, also after an error (file None)."""

    def __init__(self, order: str, step, done, f: Path | None = None):
        super().__init__(daemon=True)
        self.how, a, b, name = order.split("|", 3)
        self.a, self.b, self.step, self.done, self.p, self.off = float(a or 0), float(b or 0), step, done, None, False
        self.f = f or source(name)
        self.x = facts(self.f)
        if self.b and (self.a >= self.x["long"] or self.b <= self.a):
            raise s.Stop(say("Αυτό το κομμάτι δεν υπάρχει στο βίντεο", "That part is not in the video"))
        if "cut" in self.how and not self.x["sound"]:
            raise s.Stop(say("Το βίντεο δεν έχει ήχο, άρα δεν ξέρω πού είναι οι παύσεις", "The video has no sound, so I cannot tell where the pauses are"))
        if "subs" in self.how and not self.x["sound"]:
            raise s.Stop(say("Το βίντεο δεν έχει ήχο για υπότιτλους", "The video has no sound for subtitles"))
        if min(self.x["long"], (self.b or 1e9) - self.a) > 3600:
            raise s.Stop(say("Δέχομαι βίντεο ως μία ώρα", "I take videos up to one hour"))

    def stop(self) -> None:
        self.off = True
        if self.p and self.p.poll() is None:
            self.p.kill()

    def call(self, *order: str, cwd: Path | None = None, whole: float = 0, name: str = "") -> bytes:
        """Runs ffmpeg; with `whole` it reports how much of so many seconds is done."""
        self.p = s.tie(subprocess.Popen(["ffmpeg", "-y", "-v", "error", *(["-progress", "pipe:1", "-nostats"] if whole else []), *order], cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=QUIET))
        err: list[bytes] = []
        t = threading.Thread(target=lambda p: err.append(p.stderr.read()), args=(self.p,), daemon=True)
        t.start()
        out, last = b"", 0.0
        if whole:
            for line in self.p.stdout:
                if line.startswith(b"out_time_us=") and line[12:].strip().isdigit() and time.time() - last > .7:
                    last = time.time()
                    self.step(f"{name} {min(99, round(int(line[12:]) / 1e4 / whole))}%")
        else:
            out = self.p.stdout.read()
        self.p.wait()
        t.join(2)
        if self.off:
            raise s.Stop("")
        if self.p.returncode:
            print("  (editing:", b"".join(err).decode("utf-8", "replace")[-300:], ")", flush=True)
            raise s.Stop(say("Το μοντάζ σταμάτησε με λάθος", "The editing stopped with an error"))
        return out

    def run(self) -> None:
        d = Path(tempfile.mkdtemp(prefix="cuts-"))
        try:
            text, f = self.work(d)
        except s.Stop as e:
            text, f = str(e), None
        except Exception as e:
            print(f"  (editing: {type(e).__name__}: {e})", flush=True)
            text, f = say("Το μοντάζ σταμάτησε με λάθος", "The editing stopped with an error"), None
        finally:
            shutil.rmtree(d, ignore_errors=True)
        if not self.off:
            self.done(text, f)

    def work(self, d: Path) -> tuple[str, Path]:
        import files
        x, rate, fps = self.x, 48000, self.x["rate"]
        window = ["-ss", str(self.a), "-to", str(min(self.b, x["long"]))] if self.b else []
        long = min(self.b, x["long"]) - self.a if self.b else x["long"]
        parts, count, sound = [(0, max(1, round(long * fps)))], 0, None
        if x["sound"]:
            self.step(say("Ακούω το βίντεο", "Listening to it"))
            self.call(*window, "-i", str(self.f), "-vn", "-af", "aresample=async=1:first_pts=0", "-ac", "2", "-ar", str(rate), "-f", "s16le", str(d / "a.raw"))
            sound = np.memmap(d / "a.raw", np.int16, "r")
            sound = sound[:len(sound) // 2 * 2].reshape(-1, 2)
        if "cut" in self.how:
            mono = sound[::3].astype(np.int32).sum(1) // 2
            got = keep(mono.astype(np.int16), rate // 3)
            frames = [(max(0, int(a * fps)), min(parts[0][1], int(np.ceil(b * fps)))) for a, b in got]
            frames = [(a, b) for a, b in frames if b > a]
            total = sum(b - a for a, b in frames)
            gaps = [q[0] - p[1] for p, q in zip([(0, 0), *frames], [*frames, (parts[0][1],) * 2])]
            count = sum(g > fps * .12 for g in gaps)
            if not count or not total:
                if self.how == "cut" and not self.b:
                    raise s.Stop(say("Δεν βρήκα παύσεις: ή δεν έχει ή παίζει μουσική από κάτω", "I found no pauses: there are none, or music plays under the voice"))
                count = 0
            else:
                parts = frames
        whole = sum(b - a for a, b in parts) / fps
        if sound is not None:
            import wave
            new = join(sound, parts, rate, fps)
            with wave.open(str(d / "a.wav"), "wb") as o:
                o.setnchannels(2)
                o.setsampwidth(2)
                o.setframerate(rate)
                o.writeframes(new.tobytes())
            del sound, new
        w, h = x["w"] // 2 * 2, x["h"] // 2 * 2
        tall = "tall" in self.how and w > h * .6
        if tall:
            w, h = 1080, 1920
        rows = self.words(d, h > w) if "subs" in self.how else []
        look = f"fps={fps}"
        if len(parts) > 1 or parts[0][0]:
            look += ",select='" + "+".join(f"between(n,{a},{b - 1})" for a, b in parts) + f"',setpts=N/{fps}/TB"
        look += (f",split[p][q];[p]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=24:2,eq=brightness=-0.12[p];[q]scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2[q];[p][q]overlay=(W-w)/2:(H-h)/2" if tall else f",scale={w}:{h}")
        if rows:
            (d / "s.ass").write_text(ass(rows, w, h), encoding="utf-8")
            look += ",subtitles=s.ass"
        (d / "look.txt").write_text(f"[0:v]{look},format=yuv420p[v]", encoding="utf-8")
        self.call(*window, "-i", str(self.f), *(["-i", "a.wav"] if x["sound"] else []), "-/filter_complex", "look.txt", "-map", "[v]", *(["-map", "1:a", "-c:a", "aac", "-b:a", "192k"] if x["sound"] else []),
                  "-t", f"{whole:.3f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-movflags", "+faststart", "out.mp4", cwd=d, whole=whole, name=say("Μοντάζ", "Editing"))
        f = files.free(self.f.with_name(self.f.stem + say(" - μοντάζ", " - edited") + ".mp4"))
        shutil.move(d / "out.mp4", f)
        if rows:
            f.with_suffix(".srt").write_text(srt(rows), encoding="utf-8-sig")
        clock = lambda t: f"{int(t // 60)}:{int(t % 60):02}"
        told = []
        if "cut" in self.how:
            told.append(say(f"Έκοψα {count} {'παύση' if count == 1 else 'παύσεις'}: από {clock(long)} έγινε {clock(whole)}." if count else "Δεν βρήκα παύσεις για κόψιμο.", f"I cut {count} pause{'s' * (count != 1)}: {clock(long)} became {clock(whole)}." if count else "I found no pauses to cut."))
        if "subs" in self.how:
            told.append(say("Έβαλα υπότιτλους. Ρίξε τους μια ματιά, μπορεί να έχουν λάθος λέξη.", "The subtitles are in. Look through them, a word may be wrong.") if rows else say("Δεν άκουσα λόγια για υπότιτλους.", "I heard no words for subtitles."))
        if self.b:
            told.append(say(f"Κράτησα από {clock(self.a)} έως {clock(self.a + long)}.", f"I kept {clock(self.a)} to {clock(self.a + long)}."))
        if tall:
            told.append(say("Είναι κάθετο.", "It is upright."))
        return " ".join(told) + "\n" + f.name, f

    def words(self, d: Path, upright: bool) -> list[tuple[float, float, str]]:
        import voice
        model = next((m for m in ("turbo", "small") if (voice.DATA / f"{m}.bin").is_file()), "")
        if not model:
            raise s.Stop(say("Για υπότιτλους χρειάζεται η ομιλία. Τρέξε ξανά την εγκατάσταση και διάλεξέ την", "Subtitles need the speech part. Run the setup again and choose it"))
        self.step(say("Γράφω τους υπότιτλους", "Writing the subtitles"))
        self.call("-i", str(d / "a.wav"), "-ac", "1", "-ar", "16000", "-f", "s16le", str(d / "b.raw"))
        x, at, pieces = np.fromfile(d / "b.raw", np.int16), 0, []
        heard = keep(x, 16000, before=.05, after=.15)
        while at < len(x):  # one breath of the model is 30 s: cut before that, at the quietest place, never inside a word
            end = at + 28 * 16000
            if end < len(x):
                w = x[at + 16 * 16000:end].astype(np.float32)
                w = (w[:len(w) // 1600 * 1600].reshape(-1, 1600) ** 2).mean(1)
                end = at + 16 * 16000 + int(w.argmin()) * 1600 + 800
            pieces.append((at, min(end, len(x))))
            at = end
        with (d / "c.raw").open("wb") as o:
            for a, b in pieces:
                o.write(x[a:b].tobytes() + bytes(2 * (30 * 16000 - (b - a))))
        got = self.call("-f", "s16le", "-ar", "16000", "-ac", "1", "-i", str(d / "c.raw"), "-af", f"whisper=model={model}.bin:language={lang.SPEECH}:queue=30:format=json:destination=-", "-f", "null", "NUL", cwd=voice.DATA)
        rows = []
        for line in got.decode("utf-8", "replace").splitlines():
            try:
                r = json.loads(line)
                n = int(r["start"] // 30000)
            except (ValueError, KeyError, TypeError):
                continue
            if n >= len(pieces) or not r.get("text") or voice.NOISE.search(r["text"].strip()):
                continue
            a, b = (v / 16 for v in pieces[n])  # ms
            r["start"], r["end"] = r["start"] - n * 30000 + a, min(r["end"] - n * 30000 + a, b)
            said = [q for q in heard if q[1] * 1000 > r["start"] and q[0] * 1000 < r["end"]]  # only while somebody speaks
            if not said:
                continue
            r["start"], r["end"] = max(r["start"], said[0][0] * 1000), min(r["end"], said[-1][1] * 1000)
            rows.append(r)
        return lines(rows, 26 if upright else 42)
