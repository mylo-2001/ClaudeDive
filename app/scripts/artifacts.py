"""Claude's own artifacts by their name: "make 8 slides in Claude Slides", "φτιάξε ένα whiteboard με ιδέες", "open my artifacts".
The wish is written into a new chat of the Claude app and the person presses Enter there: each one counts toward their plan."""
from __future__ import annotations

import os
import re

import laptop
import screen as s

say = laptop.say
LINK = "https://claude.ai/artifacts"  # the app has no link of its own to the library: it opens in the browser
# kind: how it is called in a sentence (plain letters), what the request begins with
KINDS = {
    "3d": (r"(?:claude )?3 ?d ?-?builds?", "Use 3D Builds to design this: "),
    "whiteboard": (r"(?:claude )?white ?boards?", "Make this as a Whiteboard artifact: "),
    "slides": (r"(?:claude )?slides|σλαιντσ", "Make this as a Slides artifact: "),
    "sheets": (r"(?:claude )?sheets?", "Make this as a Sheets artifact: "),
    "docs": (r"(?:claude )?docs?", "Make this as a Docs artifact: "),
    "design": (r"claude design|design", "Make this as a Design artifact: "),
    "data": (r"claude data|data", "Make this as a Data artifact, a page of charts and numbers: "),
    "own": (r"make your own|(?:claude )?artifacts?|αρτιφακτσ?", "Make this as an artifact, a page of its own: "),
}
# the thing itself, when the sentence says that Claude should make it
THINGS = (("slides", r"παρουσιασ|διαφανει|presentation|deck"), ("whiteboard", r"πινακα (?:για |με )?(?:ιδε|σκεψ)|ιδεεσ .*πινακα|ασπροπινακ|brainstorm"),
          ("data", r"γραφημα|διαγραμμα|στατιστικ|dashboard|charts?\b"), ("sheets", r"πινακα|λογιστικο φυλλο|spreadsheet|table"),
          ("design", r"αφισ|λογοτυπ|προσκλησ|φυλλαδι|μακετ|poster|flyer|logo|mockup"), ("3d", r"\b3 ?d\b|τρισδιαστατ|για (?:3d )?εκτυπωσ"),
          ("docs", r"εγγραφο|αναφορα|προσφορα|κειμενο|επιστολη|report|document|proposal|memo"), ("own", r"εφαρμογ|σελιδα|παιχνιδι|λιστα|app\b|page|game|list"))
MAKE = r"(?:φτιαξε|φτιαξεισ|κανε|κανεισ|σχεδιασε|σχεδιασεισ|γραψε|γραψεισ|ετοιμασε|ετοιμασεισ|δημιουργησε|δημιουργησεισ|βαλε|βαλεισ|δειξε|δειξεισ|ftiakse|ftiaxe|kane|sxediase|grapse|make|create|build|design|draw|write|prepare|put|show)"
HEAD = re.compile(rf"^(?:claude[ ,]+|ελα |ωραια |και |τωρα |θελω να |μπορεισ να |μου |σε παρακαλω |please |can you |could you |i want you to )*{MAKE}\b")
IN = r"(?:sto|sta|sti|me to|me|se|στο|στα|στη|στην|με το|με τα|με|ωσ|σαν|in|with|using|as|as an?)"
BOX = re.compile(rf"\b{IN} (?:the |το )?claude(?: app)?\b(?! ?(?:code|κοντ))")
# a program or a site of somebody else, or something that is open already
ELSE = re.compile(r"\b(?:google|word|excel|power ?point|office|figma|canva|notion|miro|vs ?code|claude ?code|html|css|python|react|blender|obsidian|libre\w*|notepad|σημειωματαρι\w*)\b")
HERE = re.compile(r"\b(?:the|this|these|that|those|my) (?:slides?|sheets?|docs?|design|data|whiteboard|artifacts?)\b|\b(?:αυτ\w+) (?:τα |το |την? )?(?:slides?|sheets?|docs?|design|data|whiteboard|artifacts?)\b")
OPEN = re.compile(r"^(?:claude[ ,]+)?(?:ανοιξε|δειξε|πηγαινε|anoikse|deikse|open|show|go to)(?: μου| mou| me)?(?: στα| τα| τη| ta| the| my| all)*(?: ολα)?(?: my)? "
                  r"(?:artifacts?|αρτιφακτσ?|βιβλιοθηκη (?:του |στο )?claude|claude library|claude artifacts?)(?: μου| mou)?(?: (?:στο|στο app του|in) claude(?: app)?)?$")


def parse(raw: str) -> tuple[str, str] | None:
    """('open', ''), or a kind and the person's whole sentence; None when no artifact is named, so Word, Excel and PowerPoint stay as they are."""
    t = re.sub(r"\s+", " ", re.sub(r"\W+$", "", s.plain(raw))).strip()
    if OPEN.match(t):
        return "open", ""
    if not (m := HEAD.match(t)) or ELSE.search(t):
        return None
    rest, box = t[m.end():], BOX.search(t)
    if HERE.search(rest) and not box:
        return None
    for kind, (name, _) in KINDS.items():
        if kind in ("design", "data"):  # everyday words: only as the name of the thing to make, or of the place
            hit = re.search(rf"\b(?:{IN}|στο) (?:το )?(?:{name})(?: artifact)?\b(?! (?:from|of|απο|του|system))", rest) or re.match(rf"(?: μου| me)?(?: ενα| an?) (?:{name})\b(?! system)", rest) or re.search(rf"\b(?:{name}) artifact\b", rest)
        else:
            hit = re.search(rf"\b(?:{name})\b", rest)
        if hit:
            return kind, raw.strip()
    if box:
        return next((k for k, w in THINGS if re.search(w, rest)), None) and (next(k for k, w in THINGS if re.search(w, rest)), raw.strip())
    return None


def words(kind: str, text: str) -> str:
    return KINDS[kind][1] + text.strip()[:5800]


def do(live, kind: str, text: str) -> None:
    if kind == "open":
        os.startfile(LINK)
        return live.show(say("Άνοιξα τα artifacts σου", "Your artifacts are open"), "done")
    if kind not in KINDS or not text.strip():
        raise s.Stop(say("Πες μου τι να φτιάξει το Claude", "Tell me what Claude should make"))
    live.chat("draft", words(kind, text))
