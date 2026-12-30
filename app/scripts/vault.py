"""The memory as notes in the person's own Obsidian vault: what it knows about them, and what they talked about, one note a day.
It touches only its own folder "ClaudeDive" in the vault they chose. The notes are the truth: a line they change or delete in Obsidian is changed or forgotten here."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import screen as s

say = __import__("laptop").say
SECRET = re.compile(s.HUSH.pattern + r"|κωδικ|καρτα[σ]? (?:μου|τραπεζ)|αφμ|\d{6,}")
FOLDER, OLD = "ClaudeDive", 400


LISTS = [Path(os.environ.get("APPDATA", "")) / "obsidian" / "obsidian.json"] if os.name == "nt" else [Path.home() / x / "obsidian" / "obsidian.json" for x in (
    ("Library/Application Support",) if sys.platform == "darwin" else (".config", ".var/app/md.obsidian.Obsidian/config", "snap/obsidian/current/.config"))]


def vaults() -> dict[str, tuple[Path, bool]]:
    """Name -> (folder, open now). Obsidian keeps the list itself."""
    f = next((x for x in LISTS if x.is_file()), LISTS[0])
    try:
        got = json.loads(f.read_text(encoding="utf-8")).get("vaults", {})
        return {Path(v["path"]).name: (Path(v["path"]), bool(v.get("open"))) for v in got.values() if Path(v["path"]).is_dir()}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def parse(text: str) -> str:
    """'on|name', 'off', 'open', 'find|words'; '' when it is something else."""
    t = re.sub(r"\W+$", "", s.plain(text)).strip()
    t = re.sub(r"^(?:claude|κλοντ|κλωντ)\W+", "", t)
    if re.search(r"obsidian|ομπσιντιαν|οψιντιαν|οπσιντιαν|οψιδιαν", t):
        if re.search(r"^(?:μην?|σταματα|don.?t|stop)\b.{0,30}(?:κρατ|αποθηκευ|γραφ|keep|sav|writ|krat|apothikeu)", t):
            return "off"
        if re.search(r"μνημη|θυμασαι|mnimi|memory|remember", t):
            if re.search(r"^(?:ανοιξε|δειξε|open|show|anoikse|deikse)", t):
                return "open"
            m = re.search(r"(?:vault|βολτ|στο(?:ν)? φακελο|φακελοσ?|in the vault)\s+([\w -]{2,40})$", t) or re.search(r"(?:obsidian|ομπσιντιαν)\s+(?:στο |στην? |sto |in )?([\w -]{2,40})$", t)
            return "on|" + (m[1].strip() if m else "")
    if m := re.search(r"^(?:τι (?:λεγαμε|ειπαμε|ειχαμε πει|συζητησαμε|σου ειπα)|what did we (?:say|talk)|ti (?:legame|eipame))\s*(?:για |about |gia )?(?:την? |το |τον |τα |τισ |the )?(.*)$", t):
        return "find|" + m[1].strip()
    return ""


def home(live) -> Path | None:
    p = live.keep.get("vault")
    p = Path(p) if p else None
    return p / FOLDER if p and p.is_dir() and live.allowed("memory") and live.allowed("obsidian") else None


def note(live) -> Path | None:
    return (h := home(live)) and h / (say("Μνήμη", "Memory") + ".md")


def lines(f: Path) -> list[str]:
    """Raises when the note is there but cannot be read: an unreadable note is not an empty one."""
    return [" ".join(m[1].split())[:200] for x in f.read_text(encoding="utf-8-sig").splitlines() if (m := re.match(r"\s*[-*] (?:\[.\] )?(.+)", x))] if f.exists() else []


def sync(live) -> None:
    """New facts go into the note, then the note is read back: what the person changed there counts."""
    f, keep = note(live), live.keep
    if not f:
        return
    try:
        f.parent.mkdir(exist_ok=True)
        now, seen = lines(f), keep.get("vault_seen", []) if f.exists() else []  # the whole note is gone: written again from what is known
        new = [x for x in keep["remember"] if x not in seen and x not in now and not s.hush(x) and not SECRET.search(s.plain(x))]
        if not f.exists():
            f.write_text(say("# Τι θυμάμαι για σένα\n\nΆλλαξε ή σβήσε ό,τι θέλεις: ισχύει αυτό που γράφει εδώ.\n\n", "# What I remember about you\n\nChange or delete what you like: what stands here counts.\n\n"), encoding="utf-8")
        if new:
            old = f.read_text(encoding="utf-8-sig")
            with f.open("a", encoding="utf-8", newline="\n") as o:
                o.write(("" if old.endswith("\n") else "\n") + "".join(f"- {x}\n" for x in new))
        keep["vault_seen"] = list(dict.fromkeys([*now, *new]))[-OLD:]
        keep["remember"] = keep["vault_seen"][-30:]
    except (OSError, UnicodeDecodeError) as e:  # the vault is away or locked: the memory on this computer goes on
        print("   vault", type(e).__name__, flush=True)


def stems(t: str) -> set[str]:
    return {w[:5] for w in re.findall(r"\w{4,}", s.plain(t))}


def facts(live, text: str, most: int = 14) -> list[str]:
    """What fits these words first, then the newest."""
    sync(live)
    known = (live.keep.get("vault_seen") if home(live) else None) or live.keep["remember"]
    known = [x for x in known if not s.hush(x)]  # the person can write there too, and a password does not go along with a question
    want = stems(text)
    first = [x for x in known if want & stems(x)][-most:]
    return [*first, *[x for x in known[-most:] if x not in first]][:most]


def talked(live, they: str, it: str) -> None:
    """One talk, a few lines, in the note of the day."""
    if not (h := home(live)) or s.hush(they + " " + it) or SECRET.search(s.plain(they + " " + it)):
        return
    try:
        d = h / say("Συζητήσεις", "Talks")
        d.mkdir(parents=True, exist_ok=True)
        with (d / f"{time.strftime('%Y-%m-%d')}.md").open("a", encoding="utf-8", newline="\n") as o:
            o.write(f"**{time.strftime('%H:%M')}** {' '.join(they.split())[:300]}\n\n> " + it.strip()[:900].replace("\n", "\n> ") + "\n\n")
    except OSError as e:
        print("   vault", type(e).__name__, flush=True)


def find(live, words: str) -> str:
    """The talks of before that fit, newest first. Only the notes in its own folder."""
    h, want, out = home(live), stems(words), []
    if not h:
        return ""
    for f in sorted((h / say("Συζητήσεις", "Talks")).glob("*.md"), reverse=True)[:200]:
        try:
            for part in reversed(re.split(r"\n(?=\*\*\d\d:\d\d\*\*)", f.read_text(encoding="utf-8-sig"))):
                if part.strip() and (not want or want & stems(part)):
                    out.append(f"{f.stem} " + re.sub(r"\*\*|^> ?", "", part.strip(), flags=re.M))
        except (OSError, UnicodeDecodeError):
            continue
        if len(out) > 5:
            break
    return "\n\n".join(out[:6])[:5000]


def forget(live) -> None:
    """Everything it wrote goes to the vault's own bin, where the person can take it back."""
    h = Path(live.keep["vault"]) / FOLDER if live.keep.get("vault") else None  # also when the switch is off now: "everything" is everything
    if h and h.is_dir():
        to = h.parent / ".trash" / f"{FOLDER} {time.strftime('%Y-%m-%d %H.%M.%S')}"
        to.parent.mkdir(exist_ok=True)
        h.rename(to)
    live.keep.pop("vault_seen", None)


def do(live, how: str) -> None:
    how, _, rest = how.partition("|")
    if how == "off":
        live.keep.pop("vault", None)
        live.save()
        return live.answer(say("Εντάξει, δεν γράφω άλλο στο Obsidian. Οι σημειώσεις που έχεις μένουν εκεί.", "All right, I write no more to Obsidian. The notes you have stay there."))
    if how == "find":
        got = find(live, rest)
        if not got:
            return live.answer(say("Δεν βρήκα κάτι που είπαμε γι' αυτό.", "I found nothing we said about that."))
        return live.answer(got[:700], hold=40)
    if how == "open":
        if not (f := note(live)) or not f.exists():
            raise s.Stop(say("Πες πρώτα «κράτα τη μνήμη στο Obsidian»", "First say “keep the memory in Obsidian”"))
        to = "obsidian://open?path=" + quote(str(f))
        os.startfile(to) if os.name == "nt" else subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", to], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        return live.show(say("Το ανοίγω", "Opening it"), "done")
    if not live.allowed("memory") or not live.allowed("obsidian"):
        live.permit()
        raise s.Stop(say("Άνοιξε τη «Μνήμη» και τη «Μνήμη στο Obsidian» στις άδειες και πες το ξανά", "Turn on “Memory” and “Memory in Obsidian” in the permissions and say it again"))
    all_ = vaults()
    if not all_:
        raise s.Stop(say("Δεν βρήκα το Obsidian. Πες «βοήθησέ με να εγκαταστήσω το Obsidian»", "I did not find Obsidian. Say “help me install Obsidian”"))
    fit = [n for n in all_ if rest and s.plain(rest) in s.plain(n)] or ([] if rest else [n for n in all_ if len(all_) == 1 or all_[n][1]])
    if len(fit) != 1:
        return live.answer(say("Σε ποιο vault; Πες «κράτα τη μνήμη στο Obsidian vault» και το όνομα: ", "In which vault? Say “keep the memory in the Obsidian vault” and its name: ") + ", ".join(list(all_)[:8]), hold=20)
    live.keep["vault"] = str(all_[fit[0]][0])
    live.keep.pop("vault_seen", None)
    live.save()
    live.answer(say(f"Έγινε. Από εδώ και πέρα θυμάμαι στο Obsidian: vault «{fit[0]}», φάκελος ClaudeDive. Εκεί γράφω όσα μαθαίνω για σένα και τι συζητάμε.",
                    f"Done. From now on I remember in Obsidian: vault “{fit[0]}”, folder ClaudeDive. There I write what I learn about you and what we talk about."), hold=18)
