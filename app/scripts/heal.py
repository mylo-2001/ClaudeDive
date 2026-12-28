"""A job that was learned and does not go as before: a button has another name or place. It is tried once more by a stronger Claude that looks closely. When it works in the end, the
words of the job are repaired: the person sees the old and the new ones and only their yes keeps it. A repair never adds an address, a program or a send that was not in it before."""
from __future__ import annotations

import re

import lang
import once
import recipes
import screen as s

say = lang.say
AGAIN = re.compile(r"no control called|matches \d+ controls|did not appear|is disabled|goes round in circles|too many looks|δεν βρίσκω|I do not see", re.I)
RULES = """A person taught an assistant a job on their computer, in words. Some step no longer fits, because a button or a menu changed. You get the words, what went wrong and the steps that worked in the end.
Write the words again with the smallest change that makes them right: the same language, the same goal, the same order. Change only names of controls or their place. Never add a step that sends, deletes, buys, installs, opens a page or a program.
Answer only {"what": "the whole new text", "why": "one short sentence for the person, in the language of the text"}. When the words are still right, answer {"what": ""}."""
SENDS = re.compile(r"προωθη|υποβολ|υποβαλ|απαντησ|\b(?:forward|reply|upload|email|e-mail|visit)\b|abschick|weiterleit|antworte|transfer|reenvi|inoltr|encaminh|στειλ|αποστολ|σβησ|διαγραφ|αγορ|πληρω|εγκαταστ|κατεβασ|\b(?:send|submit|delete|remove|erase|buy|order|pay|install|download|run|publish|post|share|transfer)\b|senden|loschen|kauf|envoy|supprim|achet|envia|borra|elimina|compra|invia|cancella|apaga")
PLACE = re.compile(r"(?:https?://|www\.)\S+|\b[\w-]+(?:\.[\w-]+)*\.(?:com|net|org|gr|io|dev|app|eu|de|fr|es|it|pt|uk|co|me|info|biz|xyz|ru|cn|tv|ai|online|site|shop|store|link|click|page|cloud|live|top|ly|to|sh|me|be|nl|eu|us|ca|au|in|ch|at|se|pl|cz|tk|gg|cc)\b(?:/\S*)?|\b[\w-]+\.[\w.-]*\w/\S*|[\w.+-]+@[\w-]+\.\w+|[a-z]:\\\S*", re.I)


def which(live, goal: str) -> tuple[str, str, bool] | None:
    """(name, its words, from somebody else) of the learned job that is running."""
    closed = live.brain.closed if live.brain else ""
    if closed:
        n = closed.split("\n")[0]
        got = live.keep.get("recipes", {}).get(n)
        return (n, got["what"], True) if got else None
    t = f" {s.plain(goal)} "
    some = [n for n in live.keep.get("routines", {}) if len(n) > 2 and re.search(rf"(?<!\w){re.escape(s.plain(n))}(?!\w)", t)]
    return (n := max(some, key=len), live.keep["routines"][n], False) if some else None


def added(old: str, new: str) -> str:
    """What the new words have that the old ones did not and a repair may not bring in, or ''."""
    a, b = s.plain(old), s.plain(new)
    for rule in (PLACE, SENDS, recipes.PATHS, recipes.FORMULA):
        was = [m.group(0).lower() for m in rule.finditer(a)]
        for m in rule.finditer(b):
            if (x := m.group(0).lower()) in was:
                was.remove(x)
            else:
                return x
    names = lambda t: set(re.findall(r"(?:ανοιξε|ανοιγω|ανοιγεισ|τρεξε|open|launch|start)(?: (?:το|τον|τη|την|the))? (\w+)", t))
    return next(iter(names(b) - names(a)), "")


def offer(live, job: tuple[str, str, bool], snags: list[str], done: list[str], turn: int) -> bool:
    """After a job that needed another way. True when the person kept the repair."""
    name, what, theirs = job
    try:
        got = once.found(once.ask(RULES, f"The words of the job:\n{what}\n\nWhat went wrong:\n- " + "\n- ".join(x[:200] for x in snags[-6:]) + "\n\nThe steps that were done in the end:\n" + "\n".join(done[-30:])[:5000],
                                  lambda: turn == live.turn, "sonnet", wait=60))
        new, why = recipes.clean(got.get("what"), recipes.MOST, True), recipes.clean(got.get("why"), 160)
    except s.Stop:
        return False
    if len(new) < 8 or s.plain(new) == s.plain(what) or added(what, new) or s.hush(new) and not s.hush(what):
        return False
    if not live.sure("heal", f"{name}\n" + say("Πριν: ", "Before: ") + what + "\n" + say("Μετά: ", "After: ") + new, why or say("Κάτι άλλαξε στο πρόγραμμα", "Something changed in the program")):
        return False
    if theirs:
        live.keep["recipes"][name] = {**live.keep["recipes"][name], "what": new}
    else:
        live.keep["routines"][name] = new
    live.save()
    if live.brain:
        live.brain.stop()  # it knows the old words by heart
    live.show(say("Το διόρθωσα", "Repaired"), "done")
    return True
