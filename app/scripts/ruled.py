"""/rule: what the person wants in one program only, like "in Outlook, sign with Best, Maria". Claude reads it while that program is in front, never elsewhere.
A rule is a wish about how to work. It never allows sending, deleting or paying: those questions do not read it."""
from __future__ import annotations

import re

import lang
from rules import Stop, hush, plain

say = lang.say
APPS, EACH, LONG = 10, 5, 200
OTHER = {"word": "winword", "powerpoint": "powerpnt", "outlook": "olk", "vscode": "code", "vs code": "code", "visual studio code": "code", "edge": "msedge", "teams": "ms-teams", "paint": "mspaint", "photoshop": "photoshop",
         "σημειωματαριο": "notepad", "υπολογιστησ": "calculatorapp", "calculator": "calculatorapp", "whatsapp": "whatsapp.root"}
KNOWN = sorted({*OTHER, "excel", "notepad", "gmail", "mail", "thunderbird", "chrome", "firefox", "safari", "brave", "opera", "spotify", "slack", "discord", "telegram", "viber", "messenger", "signal", "notion", "obsidian", "onenote", "figma", "canva", "illustrator",
                "premiere", "blender", "terminal", "powershell", "textedit", "pages", "numbers", "keynote", "finder", "libreoffice", "github", "youtube", "instagram", "facebook", "linkedin", "zoom", "skype", "claude", "chatgpt"}, key=len, reverse=True)
MARKS = re.compile(r"`{3,}|<\|[^|<>]*\|>|</?\s*(?:system|user|assistant|instructions?|tool)\b[^>]*>|^[#>\s]+|[-=_*]{3,}", re.I)


EVERY = "*"  # a wish for every program and every answer
ALWAYS = re.compile(r"(?:παντου|παντα|σε ολα|pantou|panta|everywhere|always|partout|toujours|ueberall|uberall|immer|siempre|en todas partes|sempre|ovunque|dappertutto|em todo lado)")


def clean(t: str) -> str:
    t = " ".join("".join(c for c in t if c.isprintable() or c.isspace()).split())
    while (new := " ".join(MARKS.sub(" ", t).split())) != t:
        t = new
    return t


def split(text: str) -> tuple[str, str]:
    """'Mail: sign with Maria' or 'in Mail, sign with Maria' -> program and rule. Without a program: ('', rule)."""
    t = text.strip()
    if (m := re.match(r"([^:,\n]{4,20}?)\s*[:,]\s+(.+)$", t, re.S)) and ALWAYS.fullmatch(plain(m[1]).strip()):
        return EVERY, m[2].strip()
    if m := re.match(r"([^:\n]{2,30}?)\s*:\s+(.+)$", t, re.S) or re.match(r"(?:στο|στη|στην|στα|in|on|sto|stin?|dans|im|en|nel|no)\s+([^,\n]{2,30}?)\s*,\s*(.+)$", t, re.S | re.I):
        return re.sub(r"^(?:στο|στη|στην|στα|in|on|sto|stin?)\s+", "", m[1].strip(), flags=re.I), m[2].strip()
    if m := re.match(r"(?:στο|στη|στην|στα|in|on|sto|stin?|dans|im|en|nel|no)\s+((?:\S+\s+){1,3})(\S.*)$", t, re.S | re.I):  # "in Outlook sign with my name": without a comma only a name that is known
        words = m[1].split()
        for n in range(len(words), 0, -1):
            if plain(" ".join(words[:n])).strip() in KNOWN:
                return " ".join(words[:n]), " ".join([*words[n:], m[2]]).strip()
    return "", t


def fits(app: str, exe: str, title: str) -> bool:
    """The program itself, or a page of the browser whose title ends with that name. A document that is only called like the program does not count."""
    a, e = plain(app).strip(), plain(exe).strip()
    if not a:
        return False
    if a == e or OTHER.get(a) == e or a == "outlook" and e == "outlook":
        return True
    parts = [p.strip() for p in re.split(r"\s[-–—|]\s", plain(title))]
    return len(parts) > 1 and a in parts[-2:]


def always(keep: dict) -> str:
    """The wishes for everything, as words for Claude."""
    got = ((keep.get("rules") or {}).get(EVERY) or [])[:EACH]
    return ("\n(The person ALWAYS wants this from you, in every answer and every step:\n- " + "\n- ".join(got) + "\nIt never allows sending, deleting, paying or leaving out a question.)") if got else ""


def here(keep: dict, exe: str, title: str) -> str:
    """The rules for the program in front, as words for Claude. What is wanted in one program comes last and wins."""
    got = [r for app, all_ in (keep.get("rules") or {}).items() if app != EVERY and fits(app, exe, title) for r in all_][:EACH]
    if not got:
        return always(keep)
    return always(keep) + ("\n(In this program the person ALWAYS wants this, also now, in every text you write and every step you do here:\n- " + "\n- ".join(got) + "\nIt never allows sending, deleting, paying or leaving out a question.)")


def table(keep: dict) -> str:
    n, out = 0, []
    for app, all_ in (keep.get("rules") or {}).items():
        out.append(say("Παντού", "Everywhere") if app == EVERY else app)
        for r in all_:
            n += 1
            out.append(f"  {n}. {r}")
    return "\n".join(out)


def do(live, text: str, app: str = "") -> None:
    """app: the program in front, when the person names none."""
    text, all_ = text.strip(), {a: list(b) for a, b in (live.keep.get("rules") or {}).items()}
    if not text:
        return live.answer(table(live.keep) or say("Δεν έχεις κανόνες ακόμα. Γράψε π.χ. /κανόνας Outlook: υπόγραφε με «Μαρία»", "You have no rules yet. Write for example /rule Outlook: sign with “Maria”"))
    if m := re.fullmatch(r"(?:remove|delete|σβησε|βγαλε|αφαιρεσε|sbise|vgale) (\d{1,2}|ολα|ολουσ|all)", plain(text)):
        n, flat = 0, [(a, r) for a, b in all_.items() for r in b]
        if m[1].isdigit():
            n = int(m[1])
            if not 1 <= n <= len(flat):
                raise Stop(say("Δεν υπάρχει κανόνας με αυτόν τον αριθμό", "There is no rule with that number"))
            all_[flat[n - 1][0]].remove(flat[n - 1][1])
            all_ = {a: b for a, b in all_.items() if b}
        else:
            all_ = {}
        live.keep["rules"] = all_
        live.save()
        return live.answer(table(live.keep) or say("Δεν έμεινε κανένας κανόνας", "No rules are left"))
    if not live.allowed("memory"):
        raise Stop(say("Η μνήμη είναι κλειστή. Γράψε «άδειες»", "Memory is off. Type “permissions”"))
    name, rule = split(text)
    name, rule = clean(name or app)[:30], clean(rule)
    if not name:
        raise Stop(say("Γράψε και το πρόγραμμα, π.χ. /κανόνας Outlook: υπόγραφε με «Μαρία»", "Write the program too, for example /rule Outlook: sign with “Maria”"))
    if hush(rule):
        raise Stop(say("Αυτό μοιάζει να έχει κωδικό μέσα. Δεν το κρατάω.", "This looks like it has a password in it. I do not keep it."))
    if not rule or len(rule) > LONG:
        raise Stop(say(f"Ένας κανόνας έχει ως {LONG} γράμματα", f"A rule has at most {LONG} letters"))
    at = next((a for a in all_ if plain(a) == plain(name)), name)
    if rule in all_.get(at, []):
        return live.answer(table(live.keep))
    if at not in all_ and len(all_) >= APPS or len(all_.get(at, [])) >= EACH:
        raise Stop(say(f"Χωράνε ως {EACH} κανόνες σε {APPS} προγράμματα. Σβήσε έναν με /κανόνας σβήσε 1", f"There is room for {EACH} rules in {APPS} programs. Remove one with /rule remove 1"))
    all_.setdefault(at, []).append(rule)
    live.keep["rules"] = all_
    live.save()
    live.answer(say(f"Θα το κάνω παντού έτσι: {rule}", f"I will do this everywhere: {rule}") if at == EVERY else say(f"Το κρατάω μόνο για το {at}: {rule}", f"I keep this for {at} only: {rule}"))


def all_of_it(live, text: str) -> None:
    """/preferences: everything that says how ClaudeDive works for this person, in one place. With words: one more wish for everything."""
    if text.strip():
        gone = re.fullmatch(r"(?:remove|delete|σβησε|βγαλε|αφαιρεσε|sbise|vgale) (?:\d{1,2}|ολα|ολουσ|all)", plain(text.strip()))
        name = split(text)[0]
        return do(live, text if gone or name == EVERY else f"{'παντού' if lang.GREEK else 'everywhere'}: {text.strip()}")
    keep = live.keep
    kept = [str(x) for x in keep.get("remember") or []]
    now = lambda x, other: str(x) if x else other
    out = [say("Τι θέλεις από μένα", "What you want from me"), table(keep) or say("  Τίποτα ακόμα. Γράψε π.χ. /προτιμήσεις σύντομες απαντήσεις", "  Nothing yet. Write for example /preferences short answers"), "",
           say("Πώς δουλεύω", "How I work"),
           "  " + say("Μοντέλο", "Model") + f": {now(keep.get('model'), 'haiku')}   /model",
           "  " + say("Σκέψη", "Thinking") + f": {now(keep.get('effort'), say('λίγη', 'low'))}   /effort",
           "  " + say("Γλώσσα", "Language") + f": {lang.CODE}   /language",
           "  " + say(f"Θυμάμαι: {len(kept)} πράγματα για σένα. Πες «τι θυμάσαι»", f"I remember {len(kept)} things about you. Say “what do you remember”"),
           "  " + say("Άδειες", "Permissions") + ": /permissions"]
    if keep.get("rules"):
        out += ["", say("Σβήσιμο: /προτιμήσεις σβήσε 1. Για ένα πρόγραμμα μόνο: /κανόνας Outlook: …", "To remove one: /preferences remove 1. For one program only: /rule Outlook: …")]
    live.answer("\n".join(out))
