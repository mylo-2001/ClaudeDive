"""Two free apps that make ClaudeDive better: Obsidian (a memory the person can read) and Photo Booth Pro (photos and effects by voice).
Nobody has to know how to get them: Claude Code opens in a window of its own, explains, installs with the person and shows the first steps.
The terms of each app are accepted by the person, never by ClaudeDive or Claude."""
from __future__ import annotations

import re
import shutil
import time

import coder
import screen as s

say = __import__("laptop").say
OBSIDIAN, BOOTH = r"obsidian|ομπσιντιαν|οψιντιαν|οπσιντιαν|οψιδιαν", r"(?:φ[οω]τ[οω]|foto|photo) ?(?:μπουθ|booth|mpouth)(?: pro| προ)?"
APPS = {
    "obsidian": ("Obsidian", """1. See whether it is there: `winget list --id Obsidian.Obsidian -e`. If it is, go to step 3.
2. Say what it is (notes as plain files on this computer, free for personal use, made by Obsidian, terms at https://obsidian.md/terms) and ask whether to install it. After a yes run exactly `winget install --id Obsidian.Obsidian -e --source winget`. Do not add options that accept agreements: when a question about terms appears, the person answers it. If winget is missing or fails, open https://obsidian.md/download and guide them.
3. Let the person open Obsidian and create a vault: "Create new vault", a name, a folder of their own. Wait until they say it is there. An existing vault is fine too. Do not read their notes.
4. Tell them to say or type to ClaudeDive: "keep the memory in Obsidian". It then writes only in the folder ClaudeDive of that vault.
5. Show three things: open the note with the memory, change a line, search."""),
    "booth": ("Photo Booth Pro", """1. See whether it is there: `winget list --id 9WZDNCRFJCC9`. If it is, go to step 3.
2. Say what it is (a camera app from the Microsoft Store, by another maker; it may show ads or sell extras) and ask whether to open its page. After a yes run `start ms-windows-store://pdp/?ProductId=9WZDNCRFJCC9`. The person presses Get and signs in if the Store asks; you do not install it from the command line and you accept nothing for them.
3. Let them open it and allow the camera when Windows asks.
4. Tell them what to say to ClaudeDive while it is open: "take my photo", "record a video", "use the fisheye effect", "how do I look?". Photos and videos stay in the gallery of Photo Booth Pro.
5. No camera on this computer: say so, and that the app is then of no use."""),
}


def parse(text: str) -> str:
    """'obsidian' or 'booth' when they want to get it or to learn it; '' otherwise."""
    t = re.sub(r"\W+$", "", s.plain(text)).strip()
    if not re.search(r"\b(?:κατεβασ\w*|εγκαταστησ\w*|εγκατασταση|στησε|(?:πωσ|να) (?:να )?(?:το )?(?:βαλω|χρησιμοποιησω|δουλευει)|πωσ χρησιμοποι\w+|δεν (?:το )?εχω|δεν ξερω|instal\w*|download|telecharg\w*|herunterlad\w*|descarg\w*|baix\w*|scaric\w*|set up|how (?:do i|to) (?:use|get)|katevas\w*|egkatast\w*)\b", t) or re.search(r"μνημη|memory", t):
        return ""
    return "obsidian" if re.search(OBSIDIAN, t) else "booth" if re.search(BOOTH, t) else ""


def do(live, which: str) -> None:
    import lang
    name, steps = APPS[which]
    claude = shutil.which("claude")
    if not claude:
        raise s.Stop(say("Δεν βρίσκω το Claude Code σε αυτόν τον υπολογιστή", "I do not find Claude Code on this computer"))
    if not live.sure("claude", say(f"Βοήθησέ με να βάλω και να μάθω το {name}. Ρώτα με πριν από κάθε βήμα.", f"Help me install and learn {name}. Ask me before every step.")):
        raise s.Stop(say("Εντάξει, δεν έκανα τίποτα", "All right, I did nothing"))
    s.STATE.mkdir(exist_ok=True)
    f = s.STATE / f"help-{which}.md"
    f.write_text(f"""# Help a person to get {name} ({time.strftime('%Y-%m-%d')})

Talk {lang.NAME}, in short plain sentences: the person may never have used a terminal. One step at a time, and wait for them.
Do only this. Change no other setting, program or file. Never type a password, never accept terms and never sign in for them.

{steps}
""", encoding="utf-8")
    coder.window([claude, f"Read {f.as_posix()} and help me as it says."], s.STATE)
    live.show(say("Το Claude Code σε περιμένει", "Claude Code is waiting for you"), "done")
